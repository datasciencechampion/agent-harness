"""The support tools the agent can call."""

import os
import time

from harness.tools import Tool
from support.data import CUSTOMERS, ORDERS

# Seconds the invented carrier API takes to answer. Set to 8 to see the timeout on screen.
CARRIER_DELAY_S = float(os.environ.get("CARRIER_DELAY_S", "0.2"))


def get_order(order_id):
    return ORDERS.get(order_id) or {"error": "not found"}


def get_customer_history(customer_id):
    return CUSTOMERS.get(customer_id) or {"error": "not found"}


def get_shipping_status(order_id):
    time.sleep(CARRIER_DELAY_S)
    order = ORDERS.get(order_id)
    return {"order_id": order_id, "carrier_status": order["status"]} if order else {"error": "not found"}


def route_to_human(reason):
    return {"status": "routed", "reason": reason}


def _one_string(name):
    return {"type": "object", "properties": {name: {"type": "string"}}, "required": [name]}


SUPPORT_TOOLS = [
    Tool("get_order", "Look up one order by its ID.", _one_string("order_id"), get_order),
    Tool("get_customer_history", "Look up a customer's past refunds and replacements.",
         _one_string("customer_id"), get_customer_history),
    Tool("get_shipping_status", "Ask the carrier where an order is.",
         _one_string("order_id"), get_shipping_status),
    Tool("route_to_human", "Hand the ticket to a person, with the reason.",
         _one_string("reason"), route_to_human, read_only=False),
]
