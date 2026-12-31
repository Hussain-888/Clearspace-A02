import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import cli
from agent import Agent, PLAN_LIMIT
from planner import rank, rebuild_ease
from scanner import digest
from tests.make_fixtures import create_suite


class CleanupPlan(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root, self.labels = create_suite(base)
        self.agent = Agent(base / "storage")
        self.plan = self.agent.handle("scan", dict(folder=str(self.root)))
        self.items = [row for row in self.plan["rows"] if row["eligible"]]
        self.ids = [r["id"] for r in self.items[:2]]
        self.before = digest(self.root)

    def execute(self, ids, approved=True):
        return self.agent.handle("batch", dict(
            session=self.plan["session"], ids=ids, approved=approved
        ))

    def unchanged(self):
        self.assertEqual(self.before, digest(self.root))
        self.assertEqual(self.agent.vault.history(self.root), [])

    def test_batch_round_trip(self):
        # Submit in reverse order. The agent respects the original ranking.
        current = self.execute(self.ids[::-1])
        paths = [r["path"] for r in self.items[:2]]
        self.assertEqual(current["batch"]["moved"], paths)
        self.assertEqual(current["held"], sum(r["size"] for r in self.items[:2]))
        self.assertTrue(all(not (self.root / p).exists() for p in paths))
        self.assertTrue(all((self.root / p).exists() for p in self.labels.difference(paths)))
        for item in current["history"]:
            current = self.agent.handle("restore", dict(
                session=current["session"], id=item["id"], approved=True
            ))
        self.assertEqual(digest(self.root), self.before)
        self.assertEqual(current["held"], 0)

    def test_invalid_selection(self):
        for ids in (None, [], self.ids[0], self.ids * 2, [None], self.ids + ["unknown"],
                    ["id"] * (PLAN_LIMIT + 1)):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                self.execute(ids)
        self.unchanged()

    def test_mixed_selection_rejected(self):
        for status in ("protected", "review"):
            other = next(r for r in self.plan["rows"] if r["status"] == status)
            with self.assertRaises(ValueError):
                self.execute(self.ids + [other["id"]])
        self.unchanged()

    def test_explicit_approval(self):
        for value in (None, False, 1, "YES"):
            with self.assertRaises(ValueError):
                self.execute(self.ids, value)
        self.unchanged()

    def test_expired(self):
        self.agent.expires = 0
        with self.assertRaises(ValueError):
            self.execute(self.ids)
        self.unchanged()

    def test_other_scan_invalidates_batch(self):
        self.agent.handle("scan", dict(folder=str(self.root), priority="ease"))
        with self.assertRaises(ValueError):
            self.execute(self.ids)
        self.unchanged()

    def test_preflight_checks_last_item_before_moving_first(self):
        last = self.root / self.items[1]["path"]
        last.write_bytes(b"updated after preview")
        self.before = digest(self.root)
        with self.assertRaises(ValueError):
            self.execute(self.ids)
        self.unchanged()

    def test_failure_stops_remaining_items(self):
        move = self.agent.vault.move

        def simulate_lock(root, row, approved):
            if row["path"] == self.items[1]["path"]:
                raise PermissionError("File busy")
            return move(root, row, approved)

        with patch.object(self.agent.vault, "move", side_effect=simulate_lock):
            result = self.execute(self.ids + [self.items[2]["id"]])
        self.assertEqual(result["batch"]["stopped"], self.items[1]["path"])
        self.assertEqual(result["batch"]["moved"], [self.items[0]["path"]])
        self.assertEqual(result["history"][0]["state"], "held")
        self.assertTrue(all((self.root / r["path"]).exists() for r in self.items[1:]))
        with self.assertRaises(ValueError):
            self.execute(self.ids)

    def terminal(self, answers):
        output = io.StringIO()
        with redirect_stdout(output), patch("builtins.input", side_effect=answers):
            cli.run(self.agent, str(self.root))
        return output.getvalue()

    def test_cli_cancellation(self):
        text = self.terminal(["c", "1,2", "NO", "x"])
        self.assertIn("Cancelled", text)
        self.unchanged()

    def test_cli_select_all(self):
        text = self.terminal(["c", "all", "YES", "x"])
        self.assertIn("Quarantined 13 of 13", text)
        self.assertEqual({r["path"] for r in self.agent.vault.history(self.root)}, self.labels)

    def test_priority_changes_order_only(self):
        other = self.agent.handle("scan", dict(folder=str(self.root), priority="ease"))
        self.assertEqual({r["path"] for r in other["rows"] if r["eligible"]}, self.labels)
        self.assertIn("helper.", other["rows"][0]["path"])
        self.assertIn("inventory.", self.items[0]["path"])
        self.assertTrue(all("score" not in r for r in other["rows"] if not r["eligible"]))
        self.unchanged()


class Scoring(unittest.TestCase):
    def test_single_candidate_and_fixed_reference(self):
        row = dict(path="small", eligible=True, size=100, effort=1024, age_days=0)
        alone = rank([row.copy()], "ease")[0]
        other = dict(row, path="other", effort=1000000)
        with_other = rank([other, row.copy()], "ease")[0]
        self.assertEqual(alone["score"], 60)
        self.assertEqual(alone["score"], with_other["score"])

    def test_ease_decreases_with_effort(self):
        self.assertEqual(rebuild_ease(0), 1)
        self.assertEqual(rebuild_ease(1024), .5)
        self.assertLess(rebuild_ease(1000000), rebuild_ease(1024))
