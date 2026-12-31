import json
import tempfile
from pathlib import Path

from agent import Agent
from scanner import digest
from tests.make_fixtures import create_suite


def verify():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        root, expected = create_suite(base)
        agent = Agent(base / "storage")
        original = digest(root)
        first = {}
        for priority in ("space", "ease"):
            plan = agent.handle("scan", dict(folder=str(root), priority=priority))
            first[priority] = plan["rows"][0]["path"]
        blocked = 0
        for row in plan["rows"]:
            if row["path"] in expected:
                continue
            try:
                agent.handle("move", dict(session=plan["session"], id=row["id"], approved=True))
            except ValueError as error:
                if str(error) != "Choose a recommendation from the current preview.":
                    raise
                blocked += 1
            else:
                raise AssertionError("Unexpected move of " + row["path"])
        if digest(root) != original or agent.vault.history(root):
            raise AssertionError("A rejected action changed the workspace or history")
        items = [row for row in plan["rows"] if row["path"] in expected]
        if {row["path"] for row in items} != expected:
            raise AssertionError("Missing a labeled item")
        plan = agent.handle("batch", dict(
            session=plan["session"], ids=[r["id"] for r in items], approved=True
        ))
        if set(plan["batch"]["moved"]) != expected or any((root / p).exists() for p in expected):
            raise AssertionError("Approved items did not all leave the workspace")
        restored = 0
        for record in plan["history"]:
            plan = agent.handle("restore", dict(
                session=plan["session"], id=record["id"], approved=True
            ))
            restored += 1
        if restored != len(expected) or plan["held"] or digest(root) != original:
            raise AssertionError("Restoration failed to reproduce the initial directory contents")
        return dict(first_choice=first, blocked_move_requests=blocked,
                    quarantined=len(items), restored=restored, matching_content=True)


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
