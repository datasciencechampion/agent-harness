"""The support tools the agent can call."""

from harness.tools import Tool
from support.data import CUSTOMERS, ORDERS


def get_order(order_id):
    return ORDERS.get(order_id) or {"error": "not found"}


def get_customer_history(customer_id):
    return CUSTOMERS.get(customer_id) or {"error": "not found"}


def route_to_human(reason):
    return {"status": "routed", "reason": reason}


def _one_string(name):
    return {"type": "object", "properties": {name: {"type": "string"}}, "required": [name]}


SUPPORT_TOOLS = [
    Tool("get_order", "Look up one order by its ID.", _one_string("order_id"), get_order),
    Tool("get_customer_history", "Look up a customer's past refunds and replacements.",
         _one_string("customer_id"), get_customer_history),
    Tool("route_to_human", "Hand the ticket to a person, with the reason.",
         _one_string("reason"), route_to_human, read_only=False),
]
