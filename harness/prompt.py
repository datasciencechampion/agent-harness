"""Episode 4: the system prompt, built by code for every run."""

from dataclasses import dataclass
from datetime import date
from typing import Literal

PROMPT_VERSION = "support-agent@v14"

ROLE = "You are a support agent for an online store. You resolve refund tickets."

RULES = """\
- Never refund more than the order total.
- If get_order returns not found, ask the customer to confirm the order ID. Never guess an order.
- If the ticket mentions more than one order, look up and decide each order separately.
- If you are unsure, call route_to_human."""

MODE = {
    "draft": "You cannot issue refunds. Draft a decision for a person to approve.",
    "refund": "You may issue refunds up to $50. Over $50, call route_to_human.",
}

FORMAT = {
    "email": "Reply as an email: greeting, decision, next steps, signed \"Support Team\".",
    "chat": "Reply in at most three short sentences. No greeting or signature.",
}


@dataclass(frozen=True)
class Config:
    mode: Literal["draft", "refund"] = "draft"
    channel: Literal["email", "chat"] = "email"


@dataclass(frozen=True)
class Env:
    today: date
    customer: dict
    policy_days: int = 14


def tools_for(config: Config, tools: list) -> list:
    return [t for t in tools if config.mode == "refund" or t.name != "issue_refund"]


def build_system_prompt(config: Config, tools: list, env: Env) -> str:
    # Stable blocks first and run-specific facts last: providers cache the
    # longest identical start of a prompt, so the order is a cost decision.
    blocks = [
        ("Role", ROLE),
        ("Rules", RULES),
        ("Mode", MODE[config.mode]),
        ("Tools", f"Tools: {', '.join(t.name for t in tools)}.\nCall get_order before any refund decision."),
        ("Format", FORMAT[config.channel]),
        ("Environment", environment(env)),
    ]
    return "\n\n".join(f"# {title}\n{text}" for title, text in blocks)


def environment(env: Env) -> str:
    c = env.customer
    gestures = sum(1 for h in c["history"] if h["date"].startswith(str(env.today.year)))
    return (f"Today: {env.today.isoformat()}.\n"
            f"Customer: {c['customer_id']} ({c['tier']}). {gestures} refunds or replacements in {env.today.year}.\n"
            f"Policy: damage must be reported within {env.policy_days} days of delivery.")
