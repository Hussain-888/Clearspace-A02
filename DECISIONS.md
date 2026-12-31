# Engineering decisions

| Decision | Reason and trade-off |
| --- | --- |
| Share a synchronous Python agent | Both interfaces use the same session, validation and scoring logic in their own process. Disk history persists across processes. The server handles one request at a time. |
| Separate eligibility from ranking | A large unsafe folder must never win because of size. Incomplete evidence may cause missed opportunities. |
| Group verified artifacts | Whole directories can be moved with a single rename. Mixed Python folders require individual inspection. Unrecognized layouts remain protected or under review. |
| Ask about active use | File dates do not prove a project is idle. A user declaration is required for npm. This relies on accurate human input. |
| Choose SQLite over a flat log | Transactions record intent and enable lookup by workspace. Filesystem changes cannot share a single SQLite transaction, so interrupted operations require reconciliation. |
| Check SHA-256 content snapshots | Checking paths and bytes again can catch changed items. Hashing adds I/O and cannot guarantee future package availability or eliminate concurrent modification races. |
| Same-volume vault | Moves avoid copying large directories. They preserve the bytes needed for restore and produce no immediate disk savings. Permanent deletion is a separately authorized extension. |

## Ranking and approval

**Scoring.** Dividing rebuild effort by the maximum in a scan gave a lone cache an ease of zero. The fixed reference in `rebuild_ease` gives a 1,024-unit item half credit, even on its own. A simple smooth curve avoids a hard cutoff. The midpoint distinguishes small example modules. It has no direct conversion to seconds. The age term still saturates at 90 days and size remains relative. More space and Easier rebuild swap the weights for size and ease while preserving the eligible set.

**Batch approval.** One approval covers an explicit list of up to 100 recommendations. This keeps review manageable and requests below the local HTTP size limit. Rechecking before and during execution costs extra reads. It reduces the chance of acting on changed evidence. Earlier successful moves stay recoverable if a later transfer fails. Automatic rollback could encounter new files at the original paths.

**Evaluation.** A label comparison measures suggestions. A second experiment sends actual requests for every ineligible item in a temporary project and compares the content digest after restoring the eligible set. These two counts answer different questions.

## Related tests and references

The project exercises SQLite persistence and recovery, filesystem hard links, Python bytecode metadata and a browser-to-Python API. The tests `test_restore_after_restart`, `test_partial_move` and `test_changed_source` cover restart recovery, interrupted transfers and source validation.

Technical references for further inspection include the Python library documentation for [sqlite3](https://docs.python.org/3/library/sqlite3.html), [os.link](https://docs.python.org/3/library/os.html#os.link), [importlib](https://docs.python.org/3/library/importlib.html) and [hashlib](https://docs.python.org/3/library/hashlib.html). The course repository reference is [OSPilot Agent](https://github.com/omerfarooq223/ospilot-agent).
