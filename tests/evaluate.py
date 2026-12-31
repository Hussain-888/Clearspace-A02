import json
import tempfile
from pathlib import Path
from tests.make_fixtures import create_suite
from scanner import scan


def evaluate():
    with tempfile.TemporaryDirectory() as temp:
        root, expected = create_suite(Path(temp).resolve())
        rows = scan(root)
        names = {"__pycache__", "cache", "node_modules", ".pytest_cache", ".next", "build", ".venv"}
        if not expected.issubset({r["path"] for r in rows}):
            raise RuntimeError("Fixture incomplete")
        for label in ["Name only", "Agent"]:
            right = blocked = unsafe = recommended = 0
            for row in rows:
                path = row["path"]
                baseline = bool(names.intersection(path.split("/")))
                decision = baseline if label == "Name only" else row["eligible"]
                right += decision == (path in expected)
                unsafe += decision and path not in expected
                recommended += decision
                blocked += baseline and path not in expected and not decision
            yield dict(
                method=label,
                correct=right,
                total=len(rows),
                recommended=recommended,
                unsafe=unsafe,
                blocked=blocked,
                accuracy=round(100 * right / len(rows), 2),
                files=sum(p.is_file() for p in root.rglob("*")),
            )


if __name__ == "__main__":
    print(json.dumps(list(evaluate()), indent=2))
