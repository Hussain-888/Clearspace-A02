import argparse
import sqlite3
import sys
from pathlib import Path
from agent import Agent


def size(n):
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if abs(n) < 1024 or unit == "TiB":
            return f"{n:g} {unit}" if unit == "B" else f"{n:.2f} {unit}"
        n /= 1024


def show(plan, complete=False):
    print("\nWorkspace", plan["folder"])
    print(
        f"{plan['files']} files measured | {size(plan['size'])} inspected | "
        f"{size(plan['potential'])} eligible | {size(plan['held'])} in quarantine"
    )
    print("Same-drive quarantine releases no disk space.")
    if plan["free_delta"] is not None:
        print(
            "Observed change in disk free space (includes other activity):",
            size(plan["free_delta"]),
        )
    for number, row in enumerate(plan["rows"], 1):
        if complete or row["status"] != "protected":
            print(f"{number:3}  {row['status'].upper():10} {row['path']} ({size(row['size'])})")
            print("     ", row["reason"])
            if row["eligible"]:
                print(f"      Utility {row['score']}/100: {row['formula']}")
    if not any(r["eligible"] for r in plan["rows"]):
        print("No eligible items. Use a to inspect all entries.")
    print(sum(r["status"] == "protected" for r in plan["rows"]), "protected entries")


def history(plan):
    print("Vault:", plan["vault"])
    if not plan["history"]:
        print("No moves for this workspace.")
    for n, item in enumerate(plan["history"], 1):
        print(n, item["created"], "UTC", item["state"], item["path"], size(item["size"]))
        if item["state"] == "held":
            print("  Stored as", item["id"])


def cleanup(plan):
    """Preview selected rows and ask once for quarantine only."""
    eligible = {i: r for i, r in enumerate(plan["rows"], 1) if r["eligible"]}
    if not eligible:
        print("No recommendations to select.")
        return
    for i, row in eligible.items():
        print(i, row["path"], size(row["size"]))
    answer = input("Numbers separated by commas, all, or 0 to cancel > ").strip()
    if answer in ("", "0"):
        return
    numbers = list(eligible) if answer.lower() == "all" else [int(x) for x in answer.split(",")]
    if len(numbers) != len(set(numbers)) or not set(numbers).issubset(eligible):
        raise ValueError("Use distinct recommended item numbers.")
    if len(numbers) > plan["plan_limit"]:
        raise ValueError(f"Choose at most {plan['plan_limit']} items at a time.")
    rows = [row for i, row in eligible.items() if i in numbers]
    print("Cleanup plan for", plan["folder"])
    for row in rows:
        print(f"{row['path']} | {size(row['size'])} | score {row['score']}/100")
        print("  ", row["reason"])
    total = sum(r["size"] for r in rows)
    print(f"Quarantine {len(rows)} items ({size(total)}). Immediate space freed: 0 B.")
    print("Vault:", plan["vault"])
    if input("Type YES to quarantine this selection > ") == "YES":
        return dict(ids=[r["id"] for r in rows], session=plan["session"], approved=True)
    print("Cancelled.")


def choose(plan, action):
    if action == "move":
        rows = plan["rows"]
        show(plan)
    else:
        history(plan)
        rows = plan["history"]
    number = int(input("Item number (0 cancels) > "))
    if not number:
        return
    if not 1 <= number <= len(rows):
        raise ValueError("Unknown number.")
    row = rows[number - 1]
    if not (row.get("eligible") if action == "move" else row.get("state") == "held"):
        raise ValueError("This action is unavailable for that item.")
    print(action.upper(), Path(plan["folder"]) / row["path"], size(row["size"]))
    if action == "move":
        print("Destination vault:", plan["vault"])
    phrase = "YES"
    if action == "purge":
        print("Permanent deletion cannot be undone. Only the held copy will be deleted.")
        phrase = "DELETE " + row["path"]
    if input(f"Type {phrase} to confirm > ") == phrase:
        return dict(id=row["id"], session=plan["session"], approved=True, phrase=phrase)
    print("Cancelled.")


def run(agent, folder=None, preview=False):
    plan, priority, inactive = None, "space", False
    command = "s" if folder else ""
    while True:
        try:
            if not command:
                print("\n[o] Open folder   [n] New test workspace   [b] Benchmark   [x] Exit")
                if plan:
                    print(
                        "[s] Rescan   [a] All entries   [p] Switch priority   [i] Review npm eligibility"
                    )
                    print("[c] Cleanup plan (multiple items)")
                    print("[q] Quarantine   [h] History   [r] Restore   [d] Delete held item")
                command = input("Choose > ").strip().lower()
            if command == "x":
                return
            if command == "b":
                for result in agent.handle("compare", {}):
                    print(result)
                continue
            if command in ("o", "n"):
                folder = (
                    input("Test folder path > ") if command == "o" else agent.handle("example", {})
                )
                plan, inactive = None, False
                command = "s"
            if command == "s" or (plan and command in ("p", "i")):
                if command == "p":
                    priority = "ease" if priority == "space" else "space"
                if command == "i":
                    inactive = (
                        input(
                            "All npm projects idle, backed up and free of local package edits? Type YES > "
                        )
                        == "YES"
                    )
                plan = None
                plan = agent.handle(
                    "scan", dict(folder=folder, priority=priority, inactive=inactive)
                )
                print("Priority:", priority, "| npm confirmation:", inactive)
                show(plan, preview)
                if preview:
                    return
            elif plan and command == "a":
                show(plan, True)
            elif plan and command == "h":
                history(plan)
            elif plan and command == "c":
                request = cleanup(plan)
                if request:
                    plan = agent.handle("batch", request)
                    result = plan["batch"]
                    print(f"Quarantined {len(result['moved'])} of {result['total']} items.")
                    if result["stopped"]:
                        print("Stopped at", result["stopped"], result["error"], "Check history.")
                    history(plan)
                    show(plan)
            elif plan and command in ("q", "r", "d"):
                action = {"q": "move", "r": "restore", "d": "purge"}[command]
                request = choose(plan, action)
                if request:
                    plan = agent.handle(action, request)
                    print(
                        {
                            "move": "Quarantined",
                            "restore": "Restored",
                            "purge": "Permanently deleted",
                        }[action]
                    )
                    history(plan)
                    show(plan)
            else:
                print("Choose a listed option.")
        except (ValueError, OSError, sqlite3.Error) as exc:
            if preview:
                raise
            print("Action stopped.", exc, "Rescan and check history.")
        finally:
            command = ""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Clearspace local workspace review")
    parser.add_argument("folder", nargs="?")
    parser.add_argument("--preview", action="store_true", help="Show all decisions once and exit")
    args = parser.parse_args()
    if args.preview and not args.folder:
        parser.error("--preview needs a folder")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    try:
        run(Agent(Path(__file__).resolve().parent / ".local"), args.folder, args.preview)
    except (EOFError, KeyboardInterrupt):
        print("\nSession ended.")
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.exit(1, str(exc) + "\n")
