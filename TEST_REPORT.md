# Clearspace V3 verification

The working directory for all commands is the folder containing `app.py`. The first three checks use Python's standard library and temporary data. The included run used CPython 3.12.16 on Linux. The optional browser check used Playwright and headless Chromium.

| Command | Measured outcome | Run output |
| --- | --- | --- |
| `python -m unittest -v` | 55 passed, including 13 plan and scoring cases | [Test log](evidence/tests.txt) |
| `python -m tests.evaluate` | 82 seeded files, 77 decision rows | [Benchmark](evidence/benchmark.json) |
| `python -m tests.check_recovery` | 64 refused move requests, 13 actual moves and 13 restores, matching contents | [Recovery check](evidence/recovery.json) |
| `python -m tests.browser_check` | Dashboard and CLI both changed the test folders and restored identical bytes | [Browser log](evidence/browser.txt) |

[Example CLI output](evidence/sample.txt) comes from running the included order calculator and previewing its folder. The machine-specific path prefix is shortened. Python version and file location can change cache names and sizes.

## Classification comparison

The fixture generator independently labels the 12 Python cache items and one pytest cache that should be eligible with npm confirmation off. The remaining 64 rows should stay in place. For both methods a correct decision means recommending a labeled item or withholding any other item. Accuracy is correct decisions divided by total decisions.

| Method | Correct | Recommended | Unsafe suggestions | Accuracy |
| --- | ---: | ---: | ---: | ---: |
| Name only | 48/77 | 42 | 29 | 62.34% |
| Clearspace | 77/77 | 13 | 0 | 100% |

The agent withheld all 29 unsafe suggestions made by the baseline. The recovery check separately requests a move for **every** ineligible row, including rows the baseline also withheld. This explains why the second count is 64. After each approved item returned, a digest over filenames, directory names and file contents matched the initial folder. This comparison does not cover timestamps or permissions.

## Acceptance checks

| Input or condition | Expected and observed result | Test |
| --- | --- | --- |
| Preview with protected notes | No workspace changes | `test_no_move_on_scan` |
| Same project under both priorities | Inventory cache first for space, helper first for ease. Eligibility unchanged | `test_priority_changes_order_only` |
| One item with effort 1024 | Ease 0.5 and score 60 in ease mode for a new local cache | `test_single_candidate_and_fixed_reference` |
| Two selected items plus a protected or review row | Reject entire selection | `test_mixed_selection_rejected` |
| Changed final item | Stop before the first move | `test_preflight_checks_last_item_before_moving_first` |
| Active preview, cancelled approval | Leave files intact | `test_cli_cancellation` |
| Expired session | Reject approval | `test_expired` |
| Simulated lock on second of three moves | First held, second and third remain | `test_failure_stops_remaining_items` |
| Restart after a move | Recover SQLite history and restore the bytes | `test_restore_after_restart` |
| Original path occupied | Preserve the new file and held copy | `test_conflict` |
| npm project without confirmation | Leave dependencies in place | `test_idle_is_required` |
| Wrong deletion phrase | Retain held copy | `test_wrong_phrase` |

## Restore conflicts

Python can recreate a quarantined bytecode file when the original module is imported again. The restore check treats any file at the original path as a conflict. Both the new file and the held copy remain intact. The tests `test_conflict` and `test_restore_conflict` cover occupied destinations.

## Optional browser verification

The browser check uses Playwright and Chromium with a temporary copy of the application and a separate project folder. These dependencies are only needed for this check.

```powershell
python -m pip install playwright
python -m playwright install chromium
python -m tests.browser_check
```

## Coverage limits

Both benchmark methods share the same file traversal, so an omitted file can escape comparison. The browser check used a typed path on Linux. The native Windows folder picker and Windows permissions were outside its scope.
