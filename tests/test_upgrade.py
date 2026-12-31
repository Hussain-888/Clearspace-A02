import io
import os
import py_compile
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import cli
from agent import Agent
from scanner import digest, scan
from tests.make_fixtures import create_suite
from tests.evaluate import evaluate


class Upgrade(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root, self.labels = create_suite(self.base)
        self.agent = Agent(self.base / "state")
        self.cache = "Training/.pytest_cache"
        self.npm = "Web/node_modules"
        self.preview()

    def preview(self, idle=False):
        self.plan = self.agent.handle("scan", dict(folder=str(self.root), inactive=idle))
        self.rows = {r["path"]: r for r in self.plan["rows"]}

    def act(self, name, key, approved=True, phrase=""):
        self.plan = self.agent.handle(
            name, dict(id=key, session=self.plan["session"], approved=approved, phrase=phrase)
        )

    def move(self, path):
        self.act("move", self.rows[path]["id"])
        return self.plan["history"][0]["id"]

    def test_full_labels(self):
        self.assertEqual({p for p, r in self.rows.items() if r["eligible"]}, self.labels)
        self.assertEqual(self.plan["files"], 82)

    def test_snapshot_protects_new_document(self):
        (self.root / self.cache / "private.pdf").write_text("Keep")
        with self.assertRaises(ValueError):
            self.move(self.cache)

    def test_idle_is_required(self):
        self.assertFalse(self.rows[self.npm]["eligible"])
        with self.assertRaises(ValueError):
            self.move(self.npm)

    def test_npm_move_restore(self):
        self.preview(True)
        before = digest(self.root / self.npm)
        key = self.move(self.npm)
        self.assertFalse((self.root / self.npm).exists())
        self.assertEqual(digest(Path(self.plan["vault"]) / key), before)
        self.act("restore", key)
        self.assertEqual(digest(self.root / self.npm), before)

    def test_lock_changed(self):
        self.preview(True)
        (self.root / "Web/package-lock.json").write_text("{}")
        with self.assertRaises(ValueError):
            self.move(self.npm)

    def test_extra_personal_file(self):
        (self.root / self.npm / "sample/notes.pdf").write_text("keep")
        self.preview(True)
        self.assertFalse(self.rows[self.npm]["eligible"])

    def test_stale_approval(self):
        self.agent.expires = 0
        with self.assertRaises(ValueError):
            self.move(self.cache)

    def test_wrong_phrase(self):
        key = self.move(self.cache)
        with self.assertRaises(ValueError):
            self.act("purge", key, phrase="DELETE")
        self.assertTrue((Path(self.plan["vault"]) / key).exists())

    def test_delete_requires_approval(self):
        key = self.move(self.cache)
        with self.assertRaises(ValueError):
            self.act("purge", key, False, "DELETE " + self.cache)

    def test_confirmed_delete(self):
        key = self.move(self.cache)
        self.act("purge", key, phrase="DELETE " + self.cache)
        self.assertFalse((Path(self.plan["vault"]) / key).exists())
        self.assertEqual(self.plan["history"][0]["state"], "deleted")
        self.assertEqual(self.plan["held"], 0)
        with self.assertRaises(ValueError):
            self.act("restore", key)

    def test_tampered_folder(self):
        key = self.move(self.cache)
        (Path(self.plan["vault"]) / key / "extra").write_text("new")
        with self.assertRaises(ValueError):
            self.act("purge", key, phrase="DELETE " + self.cache)

    def test_restore_conflict(self):
        key = self.move(self.cache)
        (self.root / self.cache).mkdir()
        with self.assertRaises(ValueError):
            self.act("restore", key)

    def test_mixed_cache_preserves_notes(self):
        self.assertFalse(self.rows["Mixed/.pytest_cache"]["eligible"])
        self.assertFalse(self.rows["__pycache__/report.pdf"]["eligible"])

    def test_benchmark(self):
        baseline, agent = evaluate()
        self.assertGreater(agent["correct"], baseline["correct"])
        self.assertEqual(agent["unsafe"], 0)
        self.assertEqual(agent["blocked"], baseline["unsafe"])

    def test_independent_project_and_cli(self):
        root = self.base / "External Project"
        root.mkdir()
        for name in ["one", "two"]:
            src = root / (name + ".py")
            src.write_text('raise RuntimeError("must never execute")')
            py_compile.compile(str(src), doraise=True)
        target = root / "__pycache__"
        before = digest(target)
        output = io.StringIO()
        with redirect_stdout(output), patch("builtins.input", side_effect=["q", "1", "YES", "x"]):
            cli.run(self.agent, str(root))
        self.assertFalse(target.exists())
        fresh = Agent(self.agent.storage)
        result = fresh.handle("scan", dict(folder=str(root)))
        fresh.handle(
            "restore", dict(id=result["history"][0]["id"], approved=True, session=result["session"])
        )
        self.assertEqual(digest(target), before)

    def test_invalid_path(self):
        for path in ["", "  ", str(Path.home()), str(self.root / "missing")]:
            with self.assertRaises(ValueError):
                self.agent.handle("scan", dict(folder=path))

    def test_hardlink(self):
        try:
            os.link(self.root / "inventory.py", self.root / "alias")
        except OSError:
            self.skipTest("Hard links unsupported")
        self.preview()
        self.assertFalse(
            next(r for p, r in self.rows.items() if "inventory.cpython-" in p)["eligible"]
        )

    def test_quarantine_restart(self):
        key = self.move(self.cache)
        other = Agent(self.agent.storage)
        plan = other.handle("scan", dict(folder=str(self.root)))
        self.assertEqual(plan["history"][0]["id"], key)
        self.assertGreater(plan["held"], 0)

    def test_missing_parent(self):
        key = self.move(self.cache)
        (self.root / "Training").rmdir()
        with self.assertRaises(ValueError):
            self.act("restore", key)

    def test_no_move_on_scan(self):
        before = digest(self.root)
        self.preview(True)
        self.assertEqual(digest(self.root), before)
