import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scanner import scan
from planner import rank
from quarantine import Vault
from tests.make_fixtures import create


class Lab(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = create(self.base)
        self.rows = scan(self.root)
        self.item = self.rows[0]
        self.path = self.root / self.item["path"]
        self.vault = Vault(self.base / "vault")

    def test_generated(self):
        self.assertEqual(sum(row["eligible"] for row in self.rows), 2)

    def test_notes(self):
        self.assertFalse(next(r for r in self.rows if "notes" in r["path"])["eligible"])

    def test_source(self):
        self.assertFalse(next(r for r in self.rows if r["path"] == "helper.py")["eligible"])

    def test_no_source(self):
        (self.root / "helper.py").unlink()
        self.assertFalse(scan(self.root)[0]["eligible"])

    def test_bad_header(self):
        self.path.write_bytes(b"not Python")
        self.assertFalse(scan(self.root)[0]["eligible"])

    def test_link(self):
        try:
            (self.root / "link").symlink_to(self.base, target_is_directory=True)
        except OSError:
            self.skipTest("Symlink unavailable on this device")
        self.assertEqual(len(scan(self.root)), 9)

    def test_priorities(self):
        self.assertIn("inventory", rank(self.rows)[0]["path"])
        self.assertIn("helper", rank(self.rows, "ease")[0]["path"])

    def test_preview(self):
        rank(self.rows)
        self.assertEqual(self.rows, sorted(rank(scan(self.root)), key=lambda r: r["path"]))

    def move(self):
        return self.vault.move(self.root, self.item, True)

    def test_approval(self):
        with self.assertRaises(ValueError):
            self.vault.move(self.root, self.item)
        self.assertTrue(self.path.exists())

    def test_changed_source(self):
        (self.root / "helper.py").write_text("new = 1")
        with self.assertRaises(ValueError):
            self.move()

    def test_changed_cache(self):
        self.path.write_bytes(self.path.read_bytes() + b"x")
        with self.assertRaises(ValueError):
            self.move()

    def test_restore_after_restart(self):
        data = self.path.read_bytes()
        key = self.move()
        self.assertFalse(self.path.exists())
        self.assertTrue((self.root / self.rows[1]["path"]).exists())
        Vault(self.base / "vault").restore(self.root, key, True)
        self.assertEqual(self.path.read_bytes(), data)

    def test_conflict(self):
        key = self.move()
        self.path.write_bytes(b"new")
        with self.assertRaises(ValueError):
            self.vault.restore(self.root, key, True)
        self.assertEqual(self.path.read_bytes(), b"new")
        self.assertTrue((self.vault.folder / key).exists())

    def test_partial_move(self):
        with patch.object(Path, "unlink", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.move()
        self.assertEqual(self.vault.history(self.root)[0]["state"], "review")
        self.assertTrue(self.path.exists())

    def test_wrong_volume(self):
        with patch.object(os, "link", side_effect=OSError):
            with self.assertRaises(OSError):
                self.move()
        self.assertEqual(self.vault.history(self.root)[0]["state"], "in place")

    def test_held_content_changed(self):
        key = self.move()
        (self.vault.folder / key).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.vault.restore(self.root, key, True)
        self.assertFalse(self.path.exists())

    def test_restore_requires_approval(self):
        key = self.move()
        with self.assertRaises(ValueError):
            self.vault.restore(self.root, key)
        self.assertTrue((self.vault.folder / key).exists())

    def test_empty_project(self):
        empty = self.root / "empty"
        empty.mkdir()
        self.assertEqual(rank(scan(empty)), [])
