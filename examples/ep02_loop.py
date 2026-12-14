"""Episode 2: run the agent loop on one ticket and print how the run ended.

    python -m examples.ep02_loop                      # normal ticket
    CARRIER_DELAY_S=8 python -m examples.ep02_loop    # slow carrier: watch the 3 s timeout
"""

import json
import sys

from harness.loop import Limits, run_agent
from harness.model import OpenAIModel
from support.data import TICKETS
from support.tools import SUPPORT_TOOLS

SYSTEM = (
    "You are a support agent for an online store. Prepare a refund decision draft for a human "
    "reviewer. Look up the order and its shipping status before drafting. "
    "If the ticket lacks the information you need, call route_to_human."
)

if __name__ == "__main__":
    ticket = TICKETS[sys.argv[1] if len(sys.argv) > 1 else "simple"]
    result = run_agent(ticket, SUPPORT_TOOLS, OpenAIModel(), SYSTEM, Limits(max_steps=8, tool_timeout=3))

    for m in result.messages[1:]:
        if m["role"] == "assistant" and m.get("tool_calls"):
            for c in m["tool_calls"]:
                print(f"model → {c['function']['name']}({c['function']['arguments']})")
        elif m["role"] == "tool":
            mark = "✕" if m["content"].startswith('{"error"') else "✓"
            print(f"   {mark} {m['content'][:110]}")
    print("\n" + json.dumps(result.summary(), indent=2))
