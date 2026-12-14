"""The invented online store used in every episode. All data is made up."""

ORDERS = {
    "O-1001": {"order_id": "O-1001", "item": "Desk lamp", "total_usd": 24.99,
               "status": "Delivered", "delivered": "2026-11-20", "customer_id": "C-17"},
    "O-1002": {"order_id": "O-1002", "item": "USB-C cable", "total_usd": 12.50,
               "status": "In transit", "expected": "2026-12-09", "customer_id": "C-17"},
    "O-1003": {"order_id": "O-1003", "item": "Office chair", "total_usd": 80.00,
               "status": "Delivered", "delivered": "2026-11-21", "customer_id": "C-42"},
}

CUSTOMERS = {
    "C-17": {"customer_id": "C-17", "tier": "standard", "history": [
        {"date": "2026-06-14", "note": "Refund approved: damaged item"},
        {"date": "2026-09-02", "note": "Replacement sent: late delivery"},
    ]},
    "C-42": {"customer_id": "C-42", "tier": "premium", "history": []},
}

# The refund ledger, keyed by idempotency key.
REFUNDS: dict[str, dict] = {}


def refunded_total(order_id: str) -> float:
    return round(sum(r["amount_usd"] for r in REFUNDS.values() if r["order_id"] == order_id), 2)


TICKETS = {
    "simple": "Hi, my order O-1001 arrived with a cracked base. I would like a refund please.",
    "two": "Order O-1001 arrived damaged and order O-1002 has not arrived yet. Please refund both.",
    "noid": "My package never showed up and I want my money back.",
    "bare_id": "Ticket 881: Desk lamp, order 1001, arrived broken. Refund please.",
}
