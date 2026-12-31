import tempfile
import unittest
from pathlib import Path
from agent import Agent


class Session(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.agent = Agent(Path(folder.name).resolve())
        from tests.make_fixtures import create

        self.sample = str(create(self.agent.storage))
        self.preview = self.agent.handle("scan", {"folder": self.sample})
        self.request = dict(
            session=self.preview["session"], approved=True, id=self.preview["rows"][0]["id"]
        )

    def test_previous_session(self):
        self.agent.handle("scan", {"folder": self.sample})
        with self.assertRaises(ValueError):
            self.agent.handle("move", self.request)

    def test_protected_id(self):
        self.request["id"] = self.preview["rows"][-1]["id"]
        with self.assertRaises(ValueError):
            self.agent.handle("move", self.request)

    def test_workflow(self):
        result = self.agent.handle("move", self.request)
        self.assertEqual(len(result["rows"]), 7)
        restored = self.agent.handle(
            "restore", dict(approved=True, session=result["session"], id=result["history"][0]["id"])
        )
        self.assertEqual(len(restored["rows"]), 8)
        self.assertEqual(restored["history"][0]["state"], "restored")

    def test_overlap(self):
        with self.assertRaises(ValueError):
            self.agent.handle("scan", {"folder": self.agent.storage.as_posix()})
