# Project contributions

## Implementation and testing

| Area | Work completed | Verification |
| --- | --- | --- |
| Workspace inspection | `scanner.py` checks source metadata, cache contents and dependency records. | `tests/test_agent.py` and `tests/test_upgrade.py` cover missing evidence, mixed files and changed sources. |
| Decision making | `agent.py` manages approval sessions. `planner.py` ranks eligible items under two priorities. | `tests/test_session.py` and `tests/test_plan.py` cover stale approvals, ordering, cancellation and partial failures. |
| Recovery | `quarantine.py` records transfers in SQLite, checks held content and prevents restore conflicts. | `tests/check_recovery.py` compares the original and restored project contents. |
| Interfaces | `app.py`, `picker.py`, `web/` and `cli.py` expose the shared operations through the dashboard and terminal. | `tests/browser_check.py` verifies that each interface can restore an item moved by the other. |

This summary groups contributions by component. [AI usage](AI_USAGE.md) describes development assistance and corrections.

## Review process

Changes to cleanup rules need a test for an eligible item and a similar item that must stay in place. Transfer changes need checks for cancellation, failure and recovery. Interface changes need a cross-interface check against a temporary project.

The [test report](TEST_REPORT.md) records the verification commands and results. Local vaults, generated caches, private projects and credentials are excluded from version control.
