# Context budget in a session handoff

This benchmark resumes a bilingual handoff for an invoice export retry fix. A writer saves a checkpoint with the objective, completed work, next actions, a testing blocker and five linked decisions. In a second Git worktree, the worker configuration changes and makes one decision stale. The prototype retry decision is archived after checkpoint creation. A fresh MCP process in the receiving worktree resumes the same checkpoint at each budget.

## Measurement

The reference is a 32 KiB `session_resume` budget that retained the complete response. Each row measures the actual pretty-printed MCP text block in UTF-8 and counts the same text locally with `tiktoken` 0.12.0. The encodings `o200k_base` and `cl100k_base` provide reproducible tokenizer counts. Model instruction text, tool definitions, chat history and any additional host formatting are outside this measurement. No model turns ran and no host token telemetry was collected.

Three fresh fixtures were run on Windows 11 with Python 3.12.15 and MCP SDK 2.3.0. The byte size and retained facts were identical across all runs. Token counts below are medians. Generated checkpoint IDs and Git commit hashes can shift token counts slightly between runs. The same IDs were used across budgets within each run.

## Results

| Budget | Response bytes | Bytes saved | `o200k_base` | `cl100k_base` | Checkpoint notes | Active decisions retained |
| ---: | ---: | ---: | ---: | ---: | --- | --- |
| 1 KiB | 696 | 3,133 | 248 | 248 | Omitted | None |
| 1.5 KiB | 1,407 | 2,422 | 394 | 395 | Omitted | Retry idempotency |
| 2 KiB | 1,822 | 2,007 | 483 | 509 | Complete | None |
| 2.5 KiB | 2,501 | 1,328 | 623 | 650 | Complete | CSV contract |
| 3 KiB | 2,533 | 1,296 | 629 | 656 | Complete | Retry idempotency |
| 3.25 KiB | 3,212 | 617 | 769 | 797 | Complete | Retry idempotency and CSV contract |
| 3.5 KiB | 3,212 | 617 | 769 | 797 | Complete | Retry idempotency and CSV contract |
| 4, 8 and 32 KiB | 3,829 | 0 | 900 | 928 | Complete | All three |

Every budget retained the stale configuration warning and the archived decision's unavailable ID. No stale or archived decision text was returned. A complete checkpoint retained every saved objective, completed item, next action and blocker.

3.25 KiB was the smallest tested budget that kept the checkpoint and both execution-critical decisions. It omitted only the supporting diagnostic logging decision and saved 16.1% of response bytes. The reduction was 131 tokens in each encoding, about 14.6% for `o200k_base` and 14.1% for `cl100k_base` relative to their median reference counts. The default 8 KiB budget delivered the same result as the 32 KiB reference.

Which individual decision survives can change as the budget grows. At 2.5 KiB the reply fit the shorter CSV decision. At 3 KiB it fit the earlier retry decision, leaving too little room for the CSV decision. At 2 KiB the saved next actions were present but both decision details were absent. This fixture measures preservation of specific facts in the response. It does not measure how a model would execute the task.

## Reproduce locally

The first run may download the pinned benchmark-only tokenizer package and its public vocabularies. Subsequent runs can use the local caches. AgentMemory and its lockfile have no new runtime dependency.

```powershell
uv run --locked --with tiktoken==0.12.0 python -m benchmarks.run_handoff
uv run --locked --offline --with tiktoken==0.12.0 python -m benchmarks.run_handoff > handoff-budget-results.json
```

The JSON report includes retention checks, omission counts, bytes and both tokenizer counts for each budget. All databases and worktrees are temporary.
