# Clearspace

**A02 · Safe Local Workspace Recovery Agent**

A development folder can contain source code, personal documents and thousands of generated files. A folder name alone is a poor guide to what can be rebuilt. Clearspace checks the evidence for each candidate, ranks eligible items and lets the user approve a cleanup plan. A local vault holds the selected items until they are restored or permanently deleted.

Clearspace runs locally. The web dashboard and command-line interface share the same Python decision logic and SQLite history. The scanner reads project files without importing modules or running package installers.

## Project team

| Member | Responsibility |
| --- | --- |
| Muhammad Hussain Subhnai | Intelligent agent, workspace scanning and rule-based classification |
| Abdul Hadi Noor | Backend, quarantine, recovery and file integrity |
| Husnain Suleiman | Utility scoring, recommendation ranking, benchmark evaluation and interface integration |

[Team responsibilities and testing](CONTRIBUTING.md)

## Requirements and startup

The application and unit tests use CPython 3.12 or later with SQLite. No third-party runtime packages or API keys are required. The native folder picker uses Tk when available. The dashboard also accepts a pasted folder path.

Both commands run from the directory containing `app.py` and `cli.py`.

| Interface | Command | Startup behavior |
| --- | --- | --- |
| Dashboard | `python app.py` | Opens a browser and prints the local address. The port is assigned at startup. |
| Terminal | `python cli.py` | Opens the interactive menu. An optional folder path starts a scan immediately. |

On Windows, `py` can replace `python`. The dashboard uses a local HTTP server bound to `127.0.0.1`. The `--no-browser` option suppresses automatic browser launch.

## Scanning and recovery

A workspace is the project folder under inspection. Use a trusted, backed-up test project with development servers and file watchers stopped. **New test workspace** creates a disposable example under `.local/examples/`. **Scan folder** previews the contents without moving anything.

| Decision | Meaning | Example |
| --- | --- | --- |
| Recommend | The candidate passes the evidence checks and can enter a plan. | Python bytecode with matching source metadata |
| Review | The folder stays in place because evidence or confirmation is missing. | An npm installation with unconfirmed activity |
| Protected | The item is excluded from cleanup. | A document stored inside a cache folder |

**Cleanup plan** lists eligible items with their reasons, sizes and utility scores. **More space** gives size the most weight. **Easier rebuild** gives estimated rebuild ease the most weight. Changing the priority triggers a fresh scan and clears the selection.

**Review selection** shows the paths, combined size and destination. **Approve quarantine** moves the selected items. A plan supports up to 100 items, expires after ten minutes and stops on the first transfer failure. Earlier successful moves remain recoverable through **Quarantine & history**. Restore operates on one held item at a time and refuses to overwrite an occupied path.

### Terminal controls

| Keys | Operation |
| --- | --- |
| `o` · `n` | Open a folder or generate a new example |
| `s` · `a` | Rescan or list every decision |
| `p` · `i` | Change ranking priority or review npm eligibility |
| `c` · `q` | Build a cleanup plan or quarantine a single recommendation |
| `h` · `r` · `d` | View history, restore an item or permanently delete a held item |
| `b` · `x` | Run the benchmark or exit |

The plan accepts comma-separated row numbers such as `1,2`, or `all` within the plan limit. Quarantine and restore require uppercase `YES`. History has its own row numbers. A permanent deletion requires a separate exact phrase containing the relative path.

## Example input and output

The included order calculator imports `prices.py`. With standard Python cache settings, the import writes a bytecode file under `test_workspace/__pycache__/`.

```powershell
python test_workspace/inventory.py
python cli.py --preview test_workspace
```

The calculator prints `Order total: 750`. The [sample scan](evidence/sample.txt) shows one eligible cache and four protected files. The interactive command `python cli.py test_workspace` opens the same folder for quarantine and restoration. Running the calculator again may regenerate the cache and cause a restore conflict.

## Storage and limitations

- **Quarantine frees 0 bytes immediately.** The vault stays on the source drive. Permanent deletion is irreversible. The measured change in free space can include other disk activity.
- SQLite history resides in `.local/vault/history.sqlite`. Held data resides in `.local/vault/` or, for a project on another volume, in its `.clearspace-vault/` directory. Both the history and the held data are necessary for recovery. Keep the original installation and project paths intact while items are held.
- Individual file transfers require hard-link support, such as NTFS. Linked paths, shared files, mounted subtrees and reserved folders are skipped. The scanner imposes a 50,000-entry traversal limit and an 8 MB limit on individual evidence files.
- Python cache recognition depends on interpreter compatibility. Rebuilding pytest metadata can lose previous test state. An npm installation requires consistent package records and explicit confirmation that projects are idle, backed up and free of local package edits. Removing dependencies may stop an application. Reinstallation may need network access.
- This is a single-user application for controlled projects. Use one client at a time for changes. If a transfer is interrupted, rescan and inspect the history and both file locations before retrying.

## Tests and documentation

```powershell
python -m unittest -v
python -m tests.evaluate
python -m tests.check_recovery
```

The [test report](TEST_REPORT.md) includes results, optional browser checks and known limitations. The [architecture and AI mapping](FLOW.md) follows a recommendation from scanning through restoration.

[Engineering decisions](DECISIONS.md) · [Reflection](REFLECTION.md) · [AI usage](AI_USAGE.md) · [Contributions](CONTRIBUTING.md) · [Development guidelines](AGENTS.md)
