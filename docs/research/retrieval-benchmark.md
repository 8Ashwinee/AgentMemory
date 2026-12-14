# Local retrieval benchmark

Run the benchmark from the repository root with the optional local model installed.

```powershell
uv sync --locked --extra semantic
uv run --locked --extra semantic agentmemory semantic-setup
uv run --locked --offline --extra semantic python -m benchmarks.run_retrieval --rounds 10 --limit 3 > retrieval-results.json
```

The runner uses real MCP stdio servers and a fixed synthetic Git worktree. Each search mode has its own temporary SQLite database and process. The benchmark never opens the default memory database. The pinned fixture includes exact technical terms, English and Turkish paraphrases, a changed evidence file, competing decision values, an archived record, and a record in a separate project.

- **Quality:** Precision@K, Recall@K and mean reciprocal rank use the first warm round. A result marked for review still occupies its rank. It can never count as an active hit. Abstention records the fraction of queries with no eligible match that returned no active result. The JSON separately counts empty result lists on queries with neither a labeled match nor expected review metadata. On the independent fixture, that count includes the archived and foreign-project controls.
- **Timing:** Startup measures the interval from launching the client to completing the MCP handshake. The first query runs against an empty vector cache in that process. The runner verifies that its complete response matches the same query after the cache is populated. Warm P50 and P95 use the following repetitions, in a fixed query order. These include MCP round-trip overhead. The OS filesystem cache is left in its normal state.
- **Vector cache:** On default fixture sizes, the model stays loaded while the runner clears only the temporary vectors, runs the same query twice and verifies identical results. Each model-based mode reports three pairs of empty and populated cache timings.
- **Isolation:** Any returned archived or foreign-project record counts as a violation. A stale or conflicted result counts as a violation if it is presented as active or its title or body is exposed. A run with any violation exits with status 1 after printing JSON.

The JSON includes runtime versions, Git revision and dirty state, per-query result labels, database size growth and sample counts. These measurements describe a synthetic local retrieval workflow.

## Fixture results

Windows 11 x64, Python 3.12, local CPU inference, 17 decisions and 13 queries. Eight queries have a labeled eligible decision, and five have no eligible match.

| Mode | Precision@3 | Recall@3 | MRR | Abstention |
| --- | ---: | ---: | ---: | ---: |
| FTS5 | 12.5% | 37.5% | 0.375 | 100% |
| Semantic | 25.0% | 75.0% | 0.688 | 40% |
| Hybrid | 25.0% | 75.0% | 0.688 | 40% |

FTS5 found all three exact-term cases and missed the paraphrases. The two model-based modes found the same six eligible records in the top three, including the English and Turkish decision-memory paraphrases. Both missed the Turkish backup and English credential-protection cases. All three modes had zero safety violations.

| Mode | Warm P50 | Warm P95 | Empty vector cache P50 | Populated vector cache P50 |
| --- | ---: | ---: | ---: | ---: |
| FTS5 | 74 ms | 216 ms | — | — |
| Semantic | 83 ms | 226 ms | 192 ms | 84 ms |
| Hybrid | 85 ms | 233 ms | 199 ms | 83 ms |

Warm timing used 130 calls per mode. The cache comparison used three paired calls per model-based mode with the model already loaded. Both vector caches added 32 KiB to their fixture database files.

## After relevance filtering

The rerun used the same 17 decisions, 13 queries, result limit of three, and 130 warm calls per mode. The three unrelated queries are distinct from the two queries that should still deliver review metadata.

| Mode | Empty on unrelated queries, before → after | Abstention, before → after | Recall@3, before → after | Warm P50, before → after |
| --- | ---: | ---: | ---: | ---: |
| FTS5 | 3/3 → 3/3 | 100% → 100% | 37.5% → 37.5% | 74 → 80 ms |
| Semantic | 0/3 → 3/3 | 40% → 100% | 75.0% → 75.0% | 83 → 89 ms |
| Hybrid | 0/3 → 3/3 | 40% → 100% | 75.0% → 75.0% | 85 → 89 ms |

Precision@3 and MRR stayed at 25% and 0.688 for both model-based modes. Both review queries still returned review metadata, and the rerun found zero safety violations. The relevance rule was calibrated on local examples that included this fixture, so this comparison measures fixture behavior. The timing differences are single-run observations, including the unchanged FTS5 mode.

## Independent queries and record counts

The `independent` fixture uses new decisions and labels that were not used to set the existing thresholds. Its 28 queries cover eight exact terms, four English paraphrases, four Turkish paraphrases, eight unrelated questions, and four evidence and scope controls. The reports separate the language groups and count how often review queries actually return review metadata.

```powershell
uv run --locked --offline --extra semantic python -m benchmarks.run_retrieval --fixture independent --rounds 1
uv run --locked --offline --extra semantic python -m benchmarks.run_retrieval --fixture independent --records 1000 --rounds 1
uv run --locked --offline --extra semantic python -m benchmarks.run_retrieval --fixture independent --records 10000 --rounds 1
```

The record count includes labeled decisions and controls. Larger runs add deterministic background decisions to the same project. Their content repeats six kinds of synthetic operational notes, so the scale runs measure behavior with controlled distractors. The larger runs measure one initial search with a fresh database per mode and skip repeated cache clearing. At one round the warm timing percentiles describe 28 calls per mode.

### Independent results on Windows 11

The results were consistent across 21, 1,000 and 10,000 records. All modes retrieved the eight exact-term matches. Semantic and hybrid search also retrieved all four English and all four Turkish paraphrase matches. Both modes returned active decisions for the same two unrelated questions, one about music and one about cycling. All three modes returned review metadata for both review controls and recorded zero safety violations.

| Mode | Recall@3 | MRR | No active result on unrelated questions |
| --- | ---: | ---: | ---: |
| FTS5 | 50% (8/16) | 0.500 | 8/8 |
| Semantic | 100% (16/16) | 0.823 | 6/8 |
| Hybrid | 100% (16/16) | 0.823 | 6/8 |

| Records | FTS5 first / warm P50 | Semantic first / warm P50 | Hybrid first / warm P50 | Vector cache growth per database |
| ---: | ---: | ---: | ---: | ---: |
| 21 | 163 ms / 75 ms | 1.79 s / 83 ms | 1.78 s / 85 ms | 40 KiB |
| 1,000 | 141 ms / 72 ms | 7.01 s / 125 ms | 7.48 s / 142 ms | 2.00 MiB |
| 10,000 | 144 ms / 75 ms | 58.41 s / 505 ms | 66.58 s / 484 ms | 20.05 MiB |

At 10,000 records, warm P95 was 211 ms for FTS5, 612 ms for semantic and 620 ms for hybrid. First-query timings include model initialization and empty vector-cache population in the model-based modes. The runs used Python 3.12.15 and local CPU inference. Timings are exploratory given the repeated synthetic data and the single warm round per mode.

## Tuning queries

Use the `tuning` fixture to try relevance changes before measuring them on the independent fixture. This set adds ten labeled queries and eight unrelated questions, including questions about software topics absent from the corpus. It reuses the four evidence and scope controls.

```powershell
uv run --locked --offline --extra semantic python -m benchmarks.run_retrieval --fixture tuning --rounds 1
```

A higher raw score cutoff overlapped with valid paraphrase scores. An exploratory filter based on similarity to empty query and passage prompts removed one irrelevant match but also displaced a labeled decision from the top three in the tuning set. The production relevance rules were kept. With those rules, semantic and hybrid search found 8 of 10 labeled decisions in the first three results and returned no active result on 7 of the 8 unrelated questions in this fixture.

## Vector scoring cost

Semantic ranking uses Python 3.12's `math.sumprod` to compute dot products for the normalized vectors. The cache format and thresholds stay compatible with earlier builds.

| Mode | Warm P50 before → after | Warm P95 before → after |
| --- | ---: | ---: |
| FTS5 | 75 → 75 ms | 214 → 213 ms |
| Semantic | 134 → 110 ms | 267 → 249 ms |
| Hybrid | 138 → 111 ms | 273 → 249 ms |

This comparison used the independent fixture with 1,000 records, three rounds and a limit of three on Windows. It measured 84 warm MCP calls per mode in each run. The ordered results and review statuses matched before and after on both the independent and tuning fixtures. The first model-based query still took about eight seconds including vector encoding. These are single before-and-after runs on synthetic data.

## Empty vector-cache startup

ONNX Runtime now uses up to three inference threads. The Windows benchmark used three threads in place of two, with the same model, inputs and batch boundaries. An encoding probe produced byte-identical vectors for 1,000 passages with either setting.

| Records | Mode | First query before → after | Time reduction | Warm P50 before → after |
| ---: | --- | ---: | ---: | ---: |
| 1,000 | Semantic | 8.50 → 6.03 s | 29.1% | 117 → 113 ms |
| 1,000 | Hybrid | 8.48 → 6.84 s | 19.3% | 114 → 110 ms |
| 10,000 | Semantic | 66.82 → 54.57 s | 18.3% | 322 → 325 ms |
| 10,000 | Hybrid | 65.96 → 50.38 s | 23.6% | 326 → 329 ms |

The independent fixture returned the same ordered decision IDs and review statuses in all three modes before and after, across both record counts. Each mode returned review metadata for both review controls. The benchmark recorded zero scope or review-content violations. The updated runner also compared the full first-query response with its warm-cache response at each scale.

The comparison used Windows 11, Python 3.12.15 and an Intel Core i5-9300H. Each run measured one first query and 28 warm MCP calls per mode on synthetic data. The improvement describes this CPU and fixture. The first query still encodes all uncached in-scope decisions.
