# Verification and limitations

The controlled benchmark uses 82 files represented by 77 decision rows. A directory treated as one action receives one label. The expected set is defined by the fixture builder independently of the classifier. It includes twelve Python caches and one pytest cache. All other rows should remain in place with npm confirmation off. The name-only baseline recommends rows with a target component anywhere in their path. Both methods receive the same rows.

| Method | Correct | Accuracy | Recommended | Unsafe suggestions | Unsafe baseline suggestions prevented |
| --- | ---: | ---: | ---: | ---: | ---: |
| Name only | 48/77 | 62.34% | 42 | 29 | 0 |
| Agent | 77/77 | 100% | 13 | 0 | 29 |

The last column counts unsafe baseline suggestions that a method withheld. It does not count physical deletions. Review and protection both count as withholding. The test measures classification on designed cases. The baseline shares the scanner's grouping and cannot measure traversal omissions. These results cannot establish real-world accuracy. Several records are synthetic, including package metadata and document placeholders.

The 55 automated tests cover conflicts, altered content, partial transfers, approvals, matching, ranking and persistence. The optional Chromium test operates on an independent temporary Python project and checks actual restored bytes. The evidence was produced on Linux with CPython 3.12.16. The test environment did not cover the Windows folder picker or Windows filesystem permissions.

The central lesson is that identifying a generated item, safely moving it and freeing disk space are separate outcomes. A regenerated file can prevent restore. A lockfile cannot prove the absence of local package edits. Conservative rules can miss valid items. Future work could add more labeled independent projects, package-content validation, better interruption recovery and asynchronous scanning.

## Design lessons

A single small file exposed a weakness in relative effort scoring. Its ease became zero simply because it was the most expensive candidate in a group of one. A fixed reference now keeps that factor independent of other files. Changing priorities affects ordering only, which is easier to demonstrate with two different caches.

A batch can fail halfway through even when every item passed the initial checks. In the simulated file-lock test, the first item remained held and the remaining two stayed in place. Recording each move separately makes recovery possible. A future version could study actual rebuild times on independently labeled projects and compare those observations with the effort estimates.
