import secrets
import time
import shutil
import sqlite3
from scanner import scan
from planner import WEIGHTS, rank
from quarantine import Vault
from tests.make_fixtures import create_suite
from tests.evaluate import evaluate


PLAN_LIMIT = 100


class Agent:
    def __init__(self, storage):
        self.storage = storage
        self.vault = Vault(storage / "vault")
        self.root = None
        self.plan = {}
        self.session = None

    def execute_plan(self, ids, approved):
        """Resolve current recommendations only. Stop at the first transfer error."""
        if approved is not True:
            raise ValueError("Please approve the cleanup plan first.")
        if not isinstance(ids, list) or not 1 <= len(ids) <= PLAN_LIMIT:
            raise ValueError(f"Select between 1 and {PLAN_LIMIT} recommendations.")
        if any(not isinstance(key, str) or key not in self.plan for key in ids):
            raise ValueError("Select only recommendations from the current scan.")
        selected = set(ids)
        if len(selected) != len(ids):
            raise ValueError("Duplicate item in cleanup plan.")
        # Resolve IDs in rank order using the original scan evidence.
        rows = [row for key, row in self.plan.items() if key in selected]
        for row in rows:
            self.vault.check_move(self.root, row)
        if time.monotonic() > self.expires:
            raise ValueError("Preview expired. Scan again.")
        self.session = None
        moved = []
        for row in rows:
            try:
                self.vault.move(self.root, row, approved)
            except (OSError, ValueError, sqlite3.Error) as exc:
                return dict(moved=moved, total=len(rows), stopped=row["path"], error=str(exc))
            moved.append(row["path"])
        return dict(moved=moved, total=len(rows), stopped=None)

    def handle(self, action, data):
        if action == "compare":
            return list(evaluate())
        if action == "example":
            return str(create_suite(self.storage / "examples")[0])
        freed = None
        batch = None
        if action == "scan":
            self.session = None
            self.plan.clear()
            self.root = self.vault.validate(data.get("folder", ""))
            self.inactive = data.get("inactive") is True
            self.priority = data.get("priority", "space")
            if self.priority not in WEIGHTS:
                raise ValueError("Choose space or ease.")
        elif action in ("move", "restore", "purge", "batch"):
            if (
                not self.session
                or data.get("session") != self.session
                or time.monotonic() > self.expires
            ):
                raise ValueError("Preview expired. Scan again.")
            key = data.get("id")
            if action in ("restore", "purge") and key not in self.held_ids:
                raise ValueError("Select a held item from this preview.")
            if action == "batch":
                batch = self.execute_plan(data.get("ids"), data.get("approved"))
            elif action == "move":
                row = self.plan.get(key)
                if not row:
                    raise ValueError("Choose a recommendation from the current preview.")
                self.vault.move(self.root, row, data.get("approved"))
            elif action == "restore":
                self.vault.restore(self.root, key, data.get("approved"))
            else:
                before = shutil.disk_usage(self.root).free
                self.vault.purge(self.root, key, data.get("approved"), data.get("phrase"))
                freed = shutil.disk_usage(self.root).free - before
        else:
            raise ValueError("Unknown action.")
        self.session = None
        self.plan.clear()
        start = time.monotonic()
        rows = rank(scan(self.root, self.inactive), self.priority)
        public = []
        for row in rows:
            key = secrets.token_hex(12)
            if row["eligible"]:
                self.plan[key] = row
            public.append(dict(id=key, **{k: v for k, v in row.items() if k != "proof"}))
        history = self.vault.history(self.root)
        self.held_ids = {item["id"] for item in history if item["state"] == "held"}
        self.session = secrets.token_hex(12)
        self.expires = time.monotonic() + 600
        return dict(
            session=self.session,
            batch=batch,
            plan_limit=PLAN_LIMIT,
            folder=str(self.root),
            rows=public,
            history=history,
            vault=str(self.vault.location(self.root)),
            elapsed=round(time.monotonic() - start, 3),
            free_delta=freed,
            files=sum(r["files"] for r in rows),
            size=sum(r["size"] for r in rows),
            potential=sum(r["size"] for r in rows if r["eligible"]),
            held=sum(r["size"] for r in history if r["state"] == "held"),
        )
