"""Episode 2: the agent loop, with limits."""

import json
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as ToolTimeout
from dataclasses import asdict, dataclass, field

from harness.model import ToolCall
from harness.tools import Tool, error

HANDOFF_TOOL = "route_to_human"

# Shared by every run. A timed-out tool keeps its thread until it returns,
# so the pool is larger than the number of tools one reply usually asks for.
_pool = ThreadPoolExecutor(max_workers=16)


@dataclass
class Limits:
    max_steps: int = 8
    max_tokens: int = 50_000  # the cost budget for one task
    max_seconds: float = 120.0
    tool_timeout: float = 3.0
    max_repeats: int | None = 3  # identical tool calls in a row before no_progress


@dataclass
class RunResult:
    status: str = "running"  # finished or stopped
    reason: str = ""  # done, handoff, max_steps, max_cost, timeout, no_progress
    text: str = ""
    steps: int = 0
    model_calls: int = 0
    tool_calls: int = 0
    tokens: int = 0
    done: list[str] = field(default_factory=list)
    open: list[str] = field(default_factory=list)
    next: str | None = None
    messages: list[dict] = field(default_factory=list, repr=False)

    def summary(self) -> dict:
        return {k: v for k, v in asdict(self).items() if k != "messages"}


def run_agent(task: str, tools: list[Tool], model, system: str, limits: Limits = Limits()) -> RunResult:
    by_name = {t.name: t for t in tools}
    messages = [{"role": "system", "content": system}, {"role": "user", "content": task}]
    run = RunResult(messages=messages)
    started = time.monotonic()
    last_calls, repeats = None, 0

    for step in range(1, limits.max_steps + 1):
        if time.monotonic() - started > limits.max_seconds:
            return stop(run, "timeout", task)
        if run.tokens >= limits.max_tokens:
            return stop(run, "max_cost", task)

        run.steps = step
        reply = model.generate(messages, tools)
        run.model_calls += 1
        run.tokens += reply.input_tokens + reply.output_tokens
        messages.append(reply.message)

        if not reply.tool_calls:
            return finish(run, "done", reply.text)

        this_calls = [(c.name, c.arguments) for c in reply.tool_calls]
        repeats = repeats + 1 if this_calls == last_calls else 1
        last_calls = this_calls
        if limits.max_repeats and repeats >= limits.max_repeats:
            return stop(run, "no_progress", task)

        results = run_tools(reply.tool_calls, by_name, limits.tool_timeout)
        run.tool_calls += len(results)
        messages.extend(results)
        run.done += [f"{c.name} {c.arguments}" for c, r in zip(reply.tool_calls, results) if succeeded(r)]

        if any(c.name == HANDOFF_TOOL for c in reply.tool_calls):
            run.next = HANDOFF_TOOL
            return finish(run, "handoff", reply.text)

    return stop(run, "max_steps", task)


def finish(run: RunResult, reason: str, text: str) -> RunResult:
    run.status, run.reason, run.text = "finished", reason, text
    return run


def stop(run: RunResult, reason: str, task: str) -> RunResult:
    """A graceful stop: the reason, what was done, what is open, and who picks it up."""
    run.status, run.reason, run.next = "stopped", reason, HANDOFF_TOOL
    run.open = [f"Not finished: {task}"]
    return run


def run_tools(calls: list[ToolCall], tools: dict[str, Tool], timeout: float) -> list[dict]:
    """Reads run in parallel. Writes run one at a time, in order. Every tool has a timeout."""
    results = {}

    reads = [c for c in calls if c.name in tools and tools[c.name].read_only]
    futures = {c.id: _pool.submit(tools[c.name].run, c.arguments) for c in reads}
    deadline = time.monotonic() + timeout
    for c in reads:
        results[c.id] = wait_for(futures[c.id], deadline - time.monotonic(), tools[c.name], timeout)

    for c in calls:
        if c.id in results:
            continue
        tool = tools.get(c.name)
        if tool is None:
            results[c.id] = error(f"Unknown tool {c.name}. Available tools: {', '.join(tools)}.")
        else:
            results[c.id] = wait_for(_pool.submit(tool.run, c.arguments), timeout, tool, timeout)

    return [{"role": "tool", "tool_call_id": c.id, "content": results[c.id]} for c in calls]


def wait_for(future, seconds: float, tool: Tool, timeout: float) -> str:
    try:
        return future.result(timeout=max(0.0, seconds))
    except ToolTimeout:
        if tool.read_only:
            return error(f"{tool.name} timed out after {timeout:g} s. Continue without it, or retry once.")
        return error(f"{tool.name} timed out after {timeout:g} s. The write may have happened. "
                     "Retry only with the same idempotency_key.")


def succeeded(result: dict) -> bool:
    content = json.loads(result["content"])
    return not (isinstance(content, dict) and "error" in content)
