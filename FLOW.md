# System architecture

```mermaid
flowchart TD
  A[CLI in cli.py] --> C[Agent.handle]
  B[Dashboard in web] --> H[Local HTTP in app.py]
  H --> C
  C --> S[scanner.py observes workspace]
  S --> L[Evidence rules]
  L --> P[planner.py ranks eligible items]
  P --> V[Preview with reasons and scores]
  V --> T[Select one item or build a cleanup plan]
  T --> D{User approves selection?}
  D -->|No| E[Leave unchanged]
  D -->|Yes| R[Recheck preview and file evidence]
  R --> K{All selected items valid?}
  K -->|No| E
  K -->|Yes| Q[Recheck and move each item through quarantine.py]
  Q --> F[Local filesystem]
  Q --> J[SQLite history]
  Q --> S
```

## Data flow

The dashboard submits JSON to a loopback HTTP server with host, origin and per-process token checks. The CLI calls the same handler directly. Browse uses a local Tk dialog. The server normalizes the selected path and rejects invalid workspaces. Traversal examines directories using an explicit stack. Grouped rows contain a file count and total size. The public plan carries an opaque identifier and reason for each entry. Only eligible identifiers are stored in the agent's approval map.

The agent expires old previews after ten minutes and replaces the session after each scan or successful action. On approval, the vault repeats classification and compares evidence, including content digests. SQL records the intended operation before transfer. Directories move by rename and individual files use a hard link followed by removal of the original name. Restore checks the original path, parent and digest. If the destination exists, restore stops. Permanent deletion uses a separate phrase and checks the held digest. A fresh scan and history follow each successful operation.

## Three course topics

| Concept | Implementation | Evidence |
| --- | --- | --- |
| Agent and environment | agent.py coordinates observations, plan, approval, action and fresh observations | tests/test_session.py and cross-interface checks |
| Logic and knowledge representation | scanner.py checks paths, metadata, signatures and support records. A missing premise blocks eligibility | Bad header, missing source, extra document and lockfile tests |
| Decision utility | planner.py scores and orders eligible actions under two preferences | test_priorities changes the first recommendation |

### PEAS

- Performance measures include correct recommendations, unsafe suggestions blocked, successful restoration and eligible bytes.
- Environment consists of a local test project, user, available storage and SQLite history.
- Actuators display a plan, quarantine an approved item, restore it or delete a separately confirmed held item.
- Sensors read names, sizes, modification times, source evidence, npm records, hashes and user confirmations.

### Decision rule

For supported Python bytecode, eligibility requires a valid path, matching source and consistent header. For an npm installation it requires a user declaration of inactivity plus matching installation evidence. Missing evidence produces protection or review. Neither group enters the utility ranking.

Score = 100 × (wS × size + wE × ease + 0.05 × age + 0.10 × local rebuild).

Size is bytes divided by the largest eligible item. Ease is 1024 / (1024 + effort). At 1024 effort units the ease factor is 0.5. A single small cache keeps a high ease value. Adding another candidate can change the relative size term. Effort uses total Python source bytes, 500 heuristic units for pytest and 1,000,000 for npm. Age is days since the item was modified divided by 90 and capped at one. Local rebuild is one for supported caches and zero for npm. Space mode uses weights 0.70 and 0.15. Ease mode swaps them. Paths break ties. Scores describe relative priority within this scan, never probability of safety.

## Cleanup plan execution

| Step | Implementation | Data and behavior |
| --- | --- | --- |
| Observe | `scanner.scan` and `classify` | Each candidate has a relative path, size, effort, reason and private evidence. |
| Rank | `planner.rank` | The two preferences change ordering. They never grant eligibility. |
| Preview | `Agent.handle` in `agent.py` | The agent keeps proof in memory and sends display rows with temporary IDs. |
| Confirm | `cleanupPanel` in `web/ui.js`, or `cleanup` in `cli.py` | The client sends selected IDs, current session and explicit approval. The browser uses POST `/batch`. |
| Act | `Agent.execute_plan`, `Vault.check_move` and `Vault.move` | The backend rejects repeated or unknown IDs. It rechecks the whole set and then checks each transfer again in rank order. |
| Observe again | `Vault.history` and `scan` | Both clients display the updated folder and SQLite records, including earlier successes if a later item failed. |

### Transfer states

```mermaid
stateDiagram-v2
    [*] --> moving
    moving --> held
    held --> restoring
    restoring --> restored
    held --> deleting
    deleting --> deleted
    moving --> review: unresolved interruption
    restoring --> review: unresolved interruption
    deleting --> review: interrupted
```

Each approved move has its own stored ID. A restore requires a matching held item, unchanged contents, an existing parent and an unoccupied original path. A new scan reconciles interrupted operations when possible. Unresolved records require manual inspection of the original path and vault.
