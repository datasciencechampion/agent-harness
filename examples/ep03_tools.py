"""Episode 3: the ticket with a bare order number, run against the strict tools.

    python -m examples.ep03_tools

Watch for the validation error on "1001", the corrected call, and one refund in the ledger.
"""

import json

from harness.loop import run_agent
from harness.model import OpenAIModel
from support.data import REFUNDS, TICKETS, refunded_total
from support.tools import SUPPORT_TOOLS

SYSTEM = (
    "You are a support agent for an online store. You may issue refunds for damaged items, "
    "up to the order total. Call get_order before any refund decision. "
    "Build the idempotency_key from the ticket number and the order ID."
)

if __name__ == "__main__":
    result = run_agent(TICKETS["bare_id"], SUPPORT_TOOLS, OpenAIModel(), SYSTEM)
    for m in result.messages[1:]:
        if m["role"] == "assistant" and m.get("tool_calls"):
            for c in m["tool_calls"]:
                print(f"model → {c['function']['name']}({c['function']['arguments']})")
        elif m["role"] == "tool":
            mark = "✕" if m["content"].startswith('{"error"') else "✓"
            print(f"   {mark} {m['content'][:140]}")
    print(f"\n{result.reason}: {result.text}")
    print(f"Ledger: {json.dumps(list(REFUNDS.values()))}")
    print(f"Total refunded for O-1001: ${refunded_total('O-1001'):.2f}")
