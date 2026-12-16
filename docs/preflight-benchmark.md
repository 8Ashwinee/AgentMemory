# RC4 preflight benchmark

Seven questions use disposable Git histories and seeded decisions. The eighth uses the public AgentMemory commit `05987a25f48d8b007e9a3efa2f20ec8cf748dc1b` for onboarding. The runner creates independent databases. No personal sessions or external model calls are involved.

## Context budget

Each budget applies per MCP response. Totals count UTF-8 response JSON once per question, excluding transport framing. Repeated requests test different facts. The scoring functions compare selected facts and citations, including the manifest HEAD, both exact moves, user isolation and the stale decision flag.

| Bytes per call | Total bytes | o200k_base | cl100k_base | Retained | Unexpected |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1024 | 7526 | 2397 | 2382 | 7/11 | 0 |
| 2048 | 12082 | 3990 | 3966 | 10/11 | 0 |
| 4096 | 15838 | 5324 | 5294 | 11/11 | 0 |
| 8192 | 19816 | 6660 | 6628 | 11/11 | 0 |
| 16384 | 28105 | 9574 | 9541 | 11/11 | 0 |
| 32768 | 44367 | 14757 | 14720 | 11/11 | 0 |

## Per question

| Question | Missing at 1,024 | Missing at 2,048 | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: |
| isolation | 0 | 0 | 1425.13 | 2153.5 |
| dependency | 3 | 1 | 1208.8 | 1756.87 |
| revert | 0 | 0 | 1191.77 | 1201.29 |
| renames | 0 | 0 | 1690.97 | 2084.68 |
| workspace | 0 | 0 | 1614.55 | 2325.88 |
| stale | 0 | 0 | 1703.47 | 2278.57 |
| error | 1 | 0 | 1326.45 | 1414.73 |
| onboarding | 0 | 0 | 1627.1 | 2191.96 |

The default 8,192-byte report covered every scored fact. Compared with the same requests at 32,768 bytes, it saved 24,551 bytes and 8,097 o200k_base tokens. At 1,024 bytes all three dependency events and the prior error solution were absent. At 2,048 bytes one dependency event was missing. At 4,096 all eleven selected facts survived. This does not guarantee that all records fit. Unexpected counts only measure the selected fields. A passing result cannot establish how often a coding agent will prevent a regression. These questions differ from the [RC3 workload](git-context-benchmark.md).

Windows timings use one warm-up and five calls at 8,192 bytes. Nearest-rank p95 is the maximum of five. Other local tests ran concurrently. The sample database occupied 266,240 bytes after scanning and 266,240 bytes after seeding records and links. Allocated pages can absorb small writes. The public scan database occupied 1,830,912 bytes.

## Reproduce

Run from a checkout containing the pinned commit with Python 3.12 and Git. The first tokenizer run may download vocabulary data.

```sh
uv run --locked --with tiktoken==0.12.0 python -m benchmarks.run_preflight
```

[Workload and assertions](../benchmarks/run_preflight.py)
