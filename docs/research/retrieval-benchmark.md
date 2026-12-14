# Local retrieval benchmark

Run the benchmark from the repository root with the optional local model installed.

```powershell
uv sync --locked --extra semantic
uv run --locked --extra semantic agentmemory semantic-setup
uv run --locked --offline --extra semantic python -m benchmarks.run_retrieval --rounds 10 --limit 3 > retrieval-results.json
```

The runner uses real MCP stdio servers and a fixed synthetic Git worktree. Each search mode has its own temporary SQLite database and process. The benchmark never opens the default memory database. The pinned fixture includes exact technical terms, English and Turkish paraphrases, a changed evidence file, competing decision values, an archived record, and a record in a separate project.

- **Quality:** Precision@K, Recall@K and mean reciprocal rank use the first warm round. A result marked for review still occupies its rank. It can never count as an active hit. Abstention records the fraction of queries with no eligible match that returned no active result. The JSON separately counts empty result lists on the three unrelated queries, excluding the two queries that are expected to return review metadata.
- **Timing:** Startup measures the interval from launching the client to completing the MCP handshake. The first query runs against an empty vector cache in that process. Warm P50 and P95 use the following repetitions, in a fixed query order. These include MCP round-trip overhead. The OS filesystem cache is left in its normal state.
- **Vector cache:** The model stays loaded while the runner clears only the temporary vectors, runs the same query twice and verifies identical results. Each model-based mode reports three pairs of empty and populated cache timings.
- **Isolation:** Any returned archived or foreign-project record counts as a violation. A stale or conflicted result counts as a violation if it is presented as active or its title or body is exposed. A run with any violation exits with status 1 after printing JSON.

The JSON includes runtime versions, Git revision and dirty state, per-query result labels, database size growth and sample counts. The small fixture measures one local workflow. It does not characterize large databases, live agent handoffs, token savings or other operating systems.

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
