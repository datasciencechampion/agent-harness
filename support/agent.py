"""The support agent: the prompt, tools and loop put together for one ticket."""

from dataclasses import asdict
from datetime import date

from harness.loop import Limits, RunResult, run_agent
from harness.model import OpenAIModel
from harness.prompt import PROMPT_VERSION, Config, Env, build_system_prompt, tools_for
from harness.trace import write_trace
from support.data import CUSTOMERS
from support.tools import SUPPORT_TOOLS


def handle_ticket(ticket: str, customer_id: str, config: Config = Config(), model: OpenAIModel | None = None,
                  today: date | None = None, trace_path: str = "traces.jsonl") -> RunResult:
    model = model or OpenAIModel()
    tools = tools_for(config, SUPPORT_TOOLS)
    env = Env(today=today or date.today(), customer=CUSTOMERS[customer_id])
    result = run_agent(ticket, tools, model, build_system_prompt(config, tools, env), Limits())
    write_trace(trace_path, result, prompt_version=PROMPT_VERSION, model=model.model,
                tools=[t.name for t in tools], config=asdict(config))
    return result
