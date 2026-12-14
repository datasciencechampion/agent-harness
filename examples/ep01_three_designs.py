"""Episode 1: one task, three designs.

Task: read a support ticket, check the order, draft a refund decision for a person to review.

    python -m examples.ep01_three_designs simple     # or: two, noid
"""

import json
import re
import sys

from harness.model import OpenAIModel
from support.data import ORDERS, TICKETS
from support.tools import SUPPORT_TOOLS

DRAFT_SYSTEM = (
    "You are a support assistant. Given a customer ticket and an order record, draft a short "
    "refund recommendation for a human reviewer: decision (approve / reject / hold), amount, "
    "and a one-sentence reason. If the order record is missing or incomplete, say so. "
    "Use only the facts given."
)
EXTRACT_SYSTEM = (
    "Extract order IDs (format O-1234) from the ticket. Reply with a JSON array of strings only, "
    'for example ["O-1234"]. Reply [] if there are none.'
)
AGENT_SYSTEM = (
    "You are a support agent. Prepare a refund decision draft for a human reviewer. "
    "Look up every order mentioned before drafting. Never invent order IDs. "
    "If the ticket lacks the information you need, call route_to_human."
)


def routed(reason: str) -> str:
    return f"ROUTED TO A PERSON: {reason}"


def design_a(ticket: str, model: OpenAIModel) -> str:
    """Single LLM call. Code prefetches the first order it finds; the model drafts. No harness."""
    ids = re.findall(r"O-\d{4}", ticket)
    order = ORDERS.get(ids[0]) if ids else None
    return model.complete(DRAFT_SYSTEM, f"Ticket: {ticket}\nOrder record: {json.dumps(order)}")


def design_b(ticket: str, model: OpenAIModel) -> str:
    """Workflow. Code owns the order of the steps and checks each one. A thin harness."""
    try:
        ids = json.loads(model.complete(EXTRACT_SYSTEM, ticket))
    except json.JSONDecodeError:
        return routed("could not read the extracted order IDs")
    if len(ids) != 1:
        return routed("no order ID in the ticket" if not ids else "more than one order: outside this workflow")
    if ids[0] not in ticket:
        return routed(f"{ids[0]} is not in the ticket")

    order = ORDERS.get(ids[0])
    if order is None:
        return routed("order lookup failed")

    draft = model.complete(DRAFT_SYSTEM, f"Ticket: {ticket}\nOrder record: {json.dumps(order)}")
    if order["order_id"] not in draft and order["item"].lower() not in draft.lower():
        return routed("the draft does not cite the order")
    return draft


def design_c(ticket: str, model: OpenAIModel, max_steps: int = 8) -> str:
    """Agent. The model picks the next action in a loop. A full harness: Episode 2 onwards."""
    tools = {t.name: t for t in SUPPORT_TOOLS}
    messages = [{"role": "system", "content": AGENT_SYSTEM}, {"role": "user", "content": f"Ticket: {ticket}"}]
    for _ in range(max_steps):
        reply = model.generate(messages, SUPPORT_TOOLS)
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text
        for call in reply.tool_calls:
            result = tools[call.name].run(call.arguments)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
            if call.name == "route_to_human":
                return routed(json.loads(call.arguments).get("reason", ""))
    return routed(f"step budget of {max_steps} reached")


if __name__ == "__main__":
    ticket = TICKETS[sys.argv[1] if len(sys.argv) > 1 else "simple"]
    model = OpenAIModel()
    print("Ticket:", ticket, "\n")
    for name, design in [("A · single call", design_a), ("B · workflow", design_b), ("C · agent", design_c)]:
        print(f"--- {name}\n{design(ticket, model)}\n")
