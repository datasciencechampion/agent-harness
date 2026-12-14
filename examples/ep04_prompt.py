"""Episode 4: print the system prompt the harness builds, and optionally run a ticket with it.

    python -m examples.ep04_prompt                                  # draft mode, email, C-17
    python -m examples.ep04_prompt --mode refund --channel chat --customer C-42
    python -m examples.ep04_prompt --run                            # also run a ticket (calls the API)
"""

import argparse
import json
from datetime import date

from harness.prompt import PROMPT_VERSION, Config, Env, build_system_prompt, tools_for
from support.agent import handle_ticket
from support.data import CUSTOMERS
from support.tools import SUPPORT_TOOLS

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["draft", "refund"], default="draft")
    ap.add_argument("--channel", choices=["email", "chat"], default="email")
    ap.add_argument("--customer", choices=sorted(CUSTOMERS), default="C-17")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args()

    config = Config(mode=a.mode, channel=a.channel)
    tools = tools_for(config, SUPPORT_TOOLS)
    print(f"--- {PROMPT_VERSION}\n{build_system_prompt(config, tools, Env(date.today(), CUSTOMERS[a.customer]))}\n")

    if a.run:
        result = handle_ticket("My desk lamp, order O-1001, arrived broken. Refund please.", a.customer, config)
        print(result.text)
        print("\nTrace written to traces.jsonl:", json.dumps({"prompt_version": PROMPT_VERSION, **result.summary()})[:200])
