# Local semantic search

Install the optional CPU runtime and download the pinned multilingual E5 model once. Setup downloads about 135 MB of public model and tokenizer files and verifies their SHA-256 checksums. It takes no API key and does not access the memory database.

```powershell
uv sync --extra semantic
uv run --extra semantic agentmemory semantic-setup
```

After setup, run a query offline.

```powershell
uv run --offline --extra semantic agentmemory search --semantic --query "How can I pick up where I left off?" --limit 5
```

Search embeds the query and the current decision texts on the CPU. It compares their normalized vectors by cosine similarity. The existing FTS5 search remains the default. Both modes apply the selected project and archive state. Git evidence and decision conflict checks still determine which content can be shown. Add `--archived` to search archived decisions from the CLI.

For MCP, install the optional dependencies in the local environment that launches `agentmemory-mcp`. The configured Git worktree still determines the project. Use the existing `memory_search` tool with this request.

```json
{"request":{"query":"How can I pick up where I left off?","mode":"semantic","limit":5}}
```

The model lives under the standard local AgentMemory data directory. Set `AGENTMEMORY_MODEL_DIR` in the CLI or MCP server environment to use another location. SQLite backups contain the source decisions. Run model setup separately on a new installation.

This implementation scans the selected records and recomputes their vectors per query. It keeps model weights locally and stores no decision vectors. Processing time grows with project size. The model uses up to 512 tokens per input, and nearest results can be weak when the query is broad or unrelated. No relevance threshold is applied.

The optional integration tests exercise the real model in English and Turkish and through MCP stdio. Run them after setup.

```powershell
$env:AGENTMEMORY_TEST_SEMANTIC = "1"
uv run --offline --extra semantic pytest -q
```

[Multilingual E5 model card](https://huggingface.co/intfloat/multilingual-e5-small) · [Pinned quantized ONNX export](https://huggingface.co/Xenova/multilingual-e5-small/tree/761b726dd34fb83930e26aab4e9ac3899aa1fa78) · [ONNX Runtime CPU inference](https://onnxruntime.ai/docs/api/python/api_summary.html#load-and-run-a-model)
