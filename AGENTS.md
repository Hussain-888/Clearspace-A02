# Development guidelines

Clearspace runs on a single computer and operates on trusted, disposable development projects. Both clients use `Agent.handle` for decisions and actions.

## Repository layout

| Location | Responsibility |
| --- | --- |
| `agent.py`, `scanner.py`, `planner.py` | Session state, evidence checks and ranking |
| `quarantine.py` | Transfers, content checks and SQLite history |
| `app.py`, `picker.py`, `web/`, `cli.py` | HTTP service, native folder picker, dashboard and terminal |
| `tests/`, `test_workspace/`, `evidence/` | Automated checks, calculator example and recorded results |

## Coding conventions

Use small Python functions with descriptive names. Keep classification independent of utility scoring. Retain the standard-library runtime and shared interface behavior. Render paths and filenames as plain text in the browser.

## Operational constraints

- Never execute code from a scanned directory. Unknown content stays in place.
- Reject linked paths, stale sessions and unrecognized IDs. Keep the original evidence on the backend.
- Require approval for changes. Check every selected item before starting a plan and recheck each item at transfer time. Stop on failure and preserve the history of completed operations.
- Never overwrite an occupied restore destination. Permanent deletion requires a separate confirmation phrase.
- Use temporary directories for tests that change files. Exclude vaults, databases, personal data and credentials from version control.

## Verification

Run `python -m unittest -v`, `python -m tests.evaluate` and `python -m tests.check_recovery` after changes to the agent. Interface changes also require the [browser check](TEST_REPORT.md). Record the environment and observed results with each updated test report.
