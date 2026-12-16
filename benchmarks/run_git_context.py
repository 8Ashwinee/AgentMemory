"""Run with uv run --locked --with tiktoken==0.12.0 python -m benchmarks.run_git_context."""
import asyncio
import json
import os
import platform
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from agentmemory.git_intelligence.comparison import compare
from agentmemory.git_intelligence.service import scan
from .git_context import cases
from .git_metrics import encoded, measure, score, timings
from .git_workload import HEAD, fixture, git, public
from .run_handoff import ENCODINGS, client_for

BUDGETS = (1024,2048,4096,8192,16384,32768)


async def checkpoint(client):
    stored = await client.call_tool("memory_store", {"request":{
        "title":"Release", "body":"Review package version", "evidence_paths":["pyproject.toml"]}})
    assert stored.structured_content["decision_id"] == 1
    saved = await client.call_tool("session_checkpoint", {"request":{
        "request_key":"release", "objective":"Check the package",
        "remaining":["Confirm version"],"decision_ids":[1]}})
    return saved.structured_content["checkpoint_id"]


def scan_costs(memory):
    cold, warm, sizes = [], [], []
    for n in range(6):
        sandbox = replace(memory, database=memory.database.with_name(f"cold{n}.db"))
        start = perf_counter()
        scan(sandbox)
        middle = perf_counter()
        assert scan(sandbox)["cached"]
        end = perf_counter()
        if n:
            cold.append(1000*(middle-start))
            warm.append(1000*(end-middle))
            sizes.append(sandbox.database.stat().st_size)
    return dict(cold=timings(cold), warm=timings(warm), database_bytes=max(sizes))


async def ask(client, memory, tool, budget):
    if tool is None:
        # CLI comparison has no transport budget. Model a caller keeping whole events.
        data = compare(memory)
        rows = data.pop("items")
        data.update(items=[], omitted=len(rows))
        for row in rows:
            data["items"].append(row)
            if len(encoded(data).encode()) > budget:
                data["items"].pop()
                break
            data["omitted"] -= 1
        return data, encoded(data)
    name, params = tool
    args = ({"request":dict(params["request"],byte_budget=budget)}
            if name=="session_resume" else dict(params,byte_budget=budget))
    result = await client.call_tool(name,args)
    if result.is_error:
        raise RuntimeError(result.content)
    text = result.content[0].text
    assert json.loads(text) == result.structured_content
    return result.structured_content, text


async def run():
    import tiktoken
    enc = {k:tiktoken.get_encoding(k) for k in ENCODINGS}
    output = dict(commit=HEAD, python=platform.python_version(), os=platform.system(), tasks={})
    with TemporaryDirectory() as temp:
        base = Path(temp).resolve()
        os.environ.update(HOME=temp,LOCALAPPDATA=temp,XDG_DATA_HOME=temp,AGENTMEMORY_USAGE="0")
        real = public(base)
        async with client_for(real.directory,real.database) as author:
            key = await checkpoint(author)
        git(real.directory,"checkout","--detach","-q",HEAD)
        scan(real)
        output["scan"] = scan_costs(real)
        for memory in (real,fixture(base)):
            async with client_for(memory.directory,memory.database) as client:
                for name,tool,raw,gold,observe in cases(memory,memory==real,key):
                    rows = []
                    for budget in BUDGETS:
                        samples = []
                        for n in range(6 if budget == 4096 else 1):
                            start = perf_counter()
                            data, text = await ask(client,memory,tool,budget)
                            if n:
                                samples.append((perf_counter()-start)*1000)
                        metrics = measure(text,enc)
                        assert metrics["bytes"] <= budget, (name,budget,metrics)
                        if budget == 32768:
                            assert not any(data.get(k) for k in ("omitted", "omitted_decisions","checkpoint_omitted"))
                            assert not data.get("changes", {}).get("truncated")
                        facts = score(gold,observe(data))
                        assert not facts["extra"] and (budget<32768 or not facts["missing"]), (name,facts)
                        rows.append(dict(budget=budget,**metrics,**facts))
                        if samples:
                            latency = timings(samples)
                    for row in rows:
                        row["saved"] = {k:rows[-1][k]-row[k] for k in ["bytes",*ENCODINGS]}
                    output["tasks"][name] = dict(raw=measure(raw,enc), latency=latency, results=rows)
    return output


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()),indent=2))
