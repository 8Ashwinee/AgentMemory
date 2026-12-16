# Git context benchmark for RC3

The smallest tested budget that preserved every scored fact was **2,048 bytes per response**. The three public-history questions use AgentMemory commit `05987a25f48d8b007e9a3efa2f20ec8cf748dc1b` and its first parent. The remaining five use a small controlled repository. All checkpoints and decisions are synthetic.

## How much fits?

These totals sum eight independent questions. Savings use the 32,768-byte responses as the reference. The raw row measures task-specific Git output and a short evidence mapping. A targeted Git command can be much shorter than structured context. Raw output does not carry the same review state, provenance or omission signals.

| Per call | Bytes | o200k_base | cl100k_base | Bytes saved | o200k saved | cl100k saved | Facts | Extra |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw | 1968 | 740 | 715 | — | — | — | — | — |
| 1024 | 6831 | 2308 | 2307 | 3791 | 1119 | 1118 | 9/12 | 0 |
| 2048 | 10622 | 3427 | 3425 | 0 | 0 | 0 | 12/12 | 0 |
| 4096 | 10622 | 3427 | 3425 | 0 | 0 | 0 | 12/12 | 0 |
| 8192 | 10622 | 3427 | 3425 | 0 | 0 | 0 | 12/12 | 0 |
| 16384 | 10622 | 3427 | 3425 | 0 | 0 | 0 | 12/12 | 0 |
| 32768 | 10622 | 3427 | 3425 | 0 | 0 | 0 | 12/12 | 0 |

At 1,024 bytes the changes answer lost the pyproject.toml path and the dependency answer lost both addition citations (Redis and ui). The Redis removal remained. Scoring checks selected facts and commit IDs, including an empty file query and an unknown revert reason. It does not establish that every field survived or that a model will reach the correct conclusion.

## Workload

| Question | Raw bytes | Full bytes | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: |
| changes | 216 | 2038 | 932.92 | 1020.59 |
| impact | 241 | 2038 | 895.45 | 937.32 |
| absent | 0 | 558 | 817.32 | 832.86 |
| dependencies | 944 | 1422 | 786.44 | 882.63 |
| rename | 162 | 1785 | 758.25 | 812.4 |
| package | 83 | 757 | 713.32 | 866.15 |
| reason | 122 | 896 | 758.95 | 812.83 |
| comparison | 200 | 1128 | 452.78 | 465.83 |

Changes and impact score separate questions over the same resume request. Absent checks a missing file. The controlled tasks cover dependency events, two exact renames, a workspace edge, an unexplained revert and consecutive snapshots. Seven questions use MCP stdio. Comparison calls the CLI service and simulates a caller fitting whole events. Sizes count UTF-8 response text once, excluding transport envelopes.

On Windows with Python 3.12.15, a fresh database scan took 1768.62 ms median and 2488.71 ms p95. Cached scans took 544.38 and 710.31 ms respectively. Maximum database size was 1,789,952 bytes. Timings use one warm-up and five samples at 4,096 bytes for queries. Nearest-rank p95 is the maximum of five. Local test activity and filesystem caches may affect timing.

## Reproduce from a checkout containing the pinned commit

```sh
uv run --locked --with tiktoken==0.12.0 python -m benchmarks.run_git_context
```

The first tokenizer run may download vocabulary files. No model API or personal session database is needed. See [questions and scoring](../benchmarks/git_context.py) and [runner](../benchmarks/run_git_context.py).
