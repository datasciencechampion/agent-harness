"""Run the five saved tickets against the current prompt. Calls the API.

    python -m evals.run_saved_tickets

Exits non-zero if any ticket fails, so it can block a prompt change in CI.
"""

import sys

from evals.saved_tickets import SAVED_TICKETS, TODAY
from harness.prompt import PROMPT_VERSION, Config
from support.agent import handle_ticket
from support.data import REFUNDS

if __name__ == "__main__":
    failures = 0
    print(f"Prompt {PROMPT_VERSION}\n")
    for saved in SAVED_TICKETS:
        REFUNDS.clear()
        result = handle_ticket(saved.ticket, saved.customer_id, Config(mode="refund"), today=TODAY)
        problem = saved.check(result)
        failures += problem is not None
        print(f"{'✕ fail' if problem else '✓ pass'}  {saved.name}" + (f"  ({problem})" if problem else ""))
    print(f"\n{len(SAVED_TICKETS) - failures} / {len(SAVED_TICKETS)}")
    sys.exit(1 if failures else 0)
