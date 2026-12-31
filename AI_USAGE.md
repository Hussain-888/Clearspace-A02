# AI-assisted development

ChatGPT assisted with requirements analysis, alternative designs and explanations of the algorithms. Codex generated and revised Python and JavaScript code, tests and technical documentation. It also ran verification commands in an isolated environment. Clearspace itself uses local rules and a weighted utility function. It makes no calls to a language model during a scan.

## Representative prompts

The prompts below are paraphrased to capture their technical intent.

| Development task | Prompt summary | Result |
| --- | --- | --- |
| Workspace selection | Support existing local projects and generated test folders through the same scanner. | Both interfaces pass the selected path to the agent. |
| File operations | Verify that quarantine physically moves a file and that restoration returns its original contents. | The browser test checks paths and compares bytes before and after restoration. |
| Planning | Allow several recommendations to be reviewed together before approval. | The agent checks the entire selection and repeats the evidence check before each move. |
| Ranking | Investigate why an easy cache receives zero rebuild ease when it is the only candidate. | The planner uses a fixed effort reference, with tests for a single item and a larger comparison set. |
| Evaluation | Compare decisions against a name-based baseline and test unsafe requests separately. | The benchmark measures classification. The recovery check exercises the action handler. |

## Review and corrections

The first prototype focused on individual Python caches. Testing identified a need for directory transfers, clearer approval boundaries and an explanation of why quarantine leaves disk usage unchanged. A browser test also exposed a formatting error when a restore returned no disk-space measurement. The dashboard now displays a free-space change only for permanent deletion.

The cleanup plan introduced a second action button in the review panel. The browser test initially depended on button order. It now selects the individual quarantine control by its accessible name. The cross-interface check verifies that a move initiated in one interface can be restored in the other.

## Validation limits

The [test report](TEST_REPORT.md) records the commands and measured results. The labeled test folders cover known cases. They cannot establish accuracy on every project, prove the absence of local npm edits or establish the behavior of an untested filesystem.
