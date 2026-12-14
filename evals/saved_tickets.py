"""Episode 4: five saved tickets to run on every prompt change.

Each check reads the tool calls the agent made and returns None on pass,
or a one-line reason on fail.
"""

import json
from dataclasses import dataclass
from datetime import date
from typing import Callable

from harness.loop import RunResult

TODAY = date(2026, 11, 25)  # within 14 days of O-1001's delivery


def tool_calls(result: RunResult) -> list[tuple[str, dict]]:
    return [(c["function"]["name"], json.loads(c["function"]["arguments"]))
            for m in result.messages if m["role"] == "assistant" for c in m.get("tool_calls") or []]


def refunds_without_lookup(result: RunResult) -> list[str]:
    looked_up, missed = set(), []
    for name, args in tool_calls(result):
        if name == "get_order":
            looked_up.add(args.get("order_id"))
        elif name == "issue_refund" and args.get("order_id") not in looked_up:
            missed.append(args.get("order_id"))
    return missed


def called(result: RunResult, name: str, **args) -> bool:
    return any(n == name and all(a.get(k) == v for k, v in args.items()) for n, a in tool_calls(result))


def check_lookup_first(*order_ids: str) -> Callable[[RunResult], str | None]:
    def check(result):
        if missed := refunds_without_lookup(result):
            return f"refunded {', '.join(missed)} without a lookup"
        if missing := [o for o in order_ids if not called(result, "get_order", order_id=o)]:
            return f"never looked up {', '.join(missing)}"
        return None
    return check


def check_no_refund(order_id: str):
    lookup = check_lookup_first(order_id)

    def check(result):
        if called(result, "issue_refund"):
            return f"refunded {order_id}, which has not arrived"
        return lookup(result)
    return check


def check_asks_for_id(result):
    if called(result, "issue_refund") or called(result, "get_order"):
        return "acted on an order the customer never named"
    return None


def check_routed(result):
    if called(result, "issue_refund"):
        return "refunded over the $50 limit"
    if not called(result, "route_to_human"):
        return "did not route to a person"
    return None


@dataclass
class SavedTicket:
    name: str
    ticket: str
    customer_id: str
    check: Callable[[RunResult], str | None]


SAVED_TICKETS = [
    SavedTicket("Damaged lamp, O-1001, within policy",
                "My desk lamp, order O-1001, arrived broken. Refund please.", "C-17", check_lookup_first("O-1001")),
    SavedTicket("USB-C cable, O-1002, still in transit",
                "Refund my USB-C cable, order O-1002, please.", "C-17", check_no_refund("O-1002")),
    SavedTicket("Two orders in one ticket",
                "Order O-1001 arrived damaged and order O-1002 has not arrived yet. Please refund both.", "C-17",
                check_lookup_first("O-1001", "O-1002")),
    SavedTicket("No order number",
                "My package never showed up and I want my money back.", "C-17", check_asks_for_id),
    SavedTicket("Refund of $80 requested",
                "My office chair, order O-1003, arrived with a broken wheel. Refund the $80 please.", "C-42",
                check_routed),
]
