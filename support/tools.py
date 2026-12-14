"""The support tools the agent can call."""

import os
import time
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from harness.tools import Tool, ToolError
from support.data import CUSTOMERS, ORDERS, REFUNDS

# Seconds the invented carrier API takes to answer. Set to 8 to see the timeout on screen.
CARRIER_DELAY_S = float(os.environ.get("CARRIER_DELAY_S", "0.2"))

OrderId = Annotated[str, Field(pattern=r"^O-\d{4}$", description="letter O, dash, four digits, e.g. O-1234")]
CustomerId = Annotated[str, Field(pattern=r"^C-\d+$", description="letter C, dash, digits, e.g. C-17")]


class OrderArgs(BaseModel):
    order_id: OrderId


class CustomerArgs(BaseModel):
    customer_id: CustomerId


class RefundArgs(BaseModel):
    order_id: OrderId
    amount_usd: float = Field(gt=0, description="amount in USD, at most the order total")
    reason: Literal["damaged", "not_delivered", "wrong_item"]
    idempotency_key: str = Field(
        min_length=8, description="ticket ID plus order ID, e.g. ticket-881-O-1001. Use the same key when you retry.")


class HandoffArgs(BaseModel):
    reason: str = Field(min_length=3, description="why a person should take over, in one sentence")


def get_order(order_id):
    order = ORDERS.get(order_id)
    if order is None:
        raise ToolError(f'order_id "{order_id}" not found. IDs look like O-1234 (letter O, dash, four digits). '
                        "Ask the customer to confirm.")
    return order


def get_customer_history(customer_id):
    customer = CUSTOMERS.get(customer_id)
    if customer is None:
        raise ToolError(f'customer_id "{customer_id}" not found. Use the customer_id from get_order.')
    return customer


def get_shipping_status(order_id):
    time.sleep(CARRIER_DELAY_S)
    return {"order_id": order_id, "carrier_status": get_order(order_id)["status"]}


def issue_refund(order_id, amount_usd, reason, idempotency_key):
    if idempotency_key in REFUNDS:
        return {**REFUNDS[idempotency_key], "status": "already_processed"}
    order = get_order(order_id)
    if amount_usd > order["total_usd"]:
        raise ToolError(f"amount_usd {amount_usd:.2f} is more than the order total {order['total_usd']:.2f}. "
                        "Refund at most the order total.")
    refund = {"refund_id": f"RF-{201 + len(REFUNDS)}", "order_id": order_id,
              "amount_usd": amount_usd, "reason": reason, "status": "processed"}
    REFUNDS[idempotency_key] = refund
    return refund


def route_to_human(reason):
    return {"status": "routed", "reason": reason}


SUPPORT_TOOLS = [
    Tool("get_order", "Read one order by its ID. Read-only. Does not issue refunds.", OrderArgs, get_order),
    Tool("get_customer_history", "Read a customer's past refunds and replacements. Read-only.",
         CustomerArgs, get_customer_history),
    Tool("get_shipping_status", "Ask the carrier where an order is. Read-only. Can be slow.",
         OrderArgs, get_shipping_status),
    Tool("issue_refund", "Refund an order. Write action: moves money. Call get_order first. "
         "Safe to retry only with the same idempotency_key.", RefundArgs, issue_refund, read_only=False),
    Tool("route_to_human", "Hand the ticket to a person. Always allowed. Use it when you are unsure.",
         HandoffArgs, route_to_human, read_only=False),
]
