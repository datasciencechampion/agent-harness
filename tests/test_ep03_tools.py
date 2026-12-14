"""Episode 3: the four rules for tools, each checked with bad inputs, duplicates and timeouts."""

import json
import time

from harness.loop import Limits, run_agent
from harness.tools import Tool
from support.data import REFUNDS, TICKETS, refunded_total
from support.tools import SUPPORT_TOOLS, OrderArgs, RefundArgs
from tests.fakes import calls, fake_model, text

TOOLS = {t.name: t for t in SUPPORT_TOOLS}
REFUND = {"order_id": "O-1001", "amount_usd": 24.99, "reason": "damaged", "idempotency_key": "ticket-881-O-1001"}


def run(tool: str, **args) -> dict:
    return json.loads(TOOLS[tool].run(json.dumps(args)))


def test_rule1_names_show_the_risk():
    assert [t.name for t in SUPPORT_TOOLS if not t.read_only] == ["issue_refund", "route_to_human"]
    assert all(t.name.startswith("get_") for t in SUPPORT_TOOLS if t.read_only)


def test_rule2_schema_carries_the_constraints_the_model_sees():
    params = TOOLS["issue_refund"].schema()["function"]["parameters"]
    assert params["properties"]["order_id"]["pattern"] == r"^O-\d{4}$"
    assert params["properties"]["reason"]["enum"] == ["damaged", "not_delivered", "wrong_item"]
    assert set(params["required"]) == {"order_id", "amount_usd", "reason", "idempotency_key"}


def test_rule2_a_bad_id_is_rejected_before_the_function_runs():
    ran = []
    tool = Tool("get_order", "test", OrderArgs, lambda order_id: ran.append(order_id))
    for bad in ["1001", "order 1001 from yesterday", "O-99999"]:
        result = json.loads(tool.run(json.dumps({"order_id": bad})))
        assert "Expected: letter O, dash, four digits, e.g. O-1234" in result["error"]
    assert ran == []


def test_rule3_not_found_says_what_to_do():
    err = run("get_order", order_id="O-9999")["error"]
    assert err == ('order_id "O-9999" not found. IDs look like O-1234 (letter O, dash, four digits). '
                   "Ask the customer to confirm.")


def test_rule3_internal_failures_are_not_retried():
    def broken(order_id):
        raise ConnectionError("db down")
    err = json.loads(Tool("get_order", "test", OrderArgs, broken).run('{"order_id": "O-1001"}'))["error"]
    assert "Do not retry" in err and "db down" not in err


def test_rule4_a_retry_with_the_same_key_refunds_once():
    first = run("issue_refund", **REFUND)
    retry = run("issue_refund", **REFUND)
    assert first["refund_id"] == retry["refund_id"] == "RF-201"
    assert retry["status"] == "already_processed"
    assert refunded_total("O-1001") == 24.99


def test_rule4_writes_need_a_key_and_respect_the_order_total():
    no_key = {k: v for k, v in REFUND.items() if k != "idempotency_key"}
    assert "idempotency_key" in run("issue_refund", **no_key)["error"]
    assert "more than the order total" in run("issue_refund", **{**REFUND, "amount_usd": 49.98})["error"]
    assert REFUNDS == {}


def test_a_write_that_times_out_tells_the_model_how_to_retry_safely():
    def slow_refund(**args):
        time.sleep(0.3)
        return {"status": "processed"}
    tool = Tool("issue_refund", "test", RefundArgs, slow_refund, read_only=False)

    model, client = fake_model([calls(("issue_refund", REFUND)), text("Routing to a person.")])
    run_agent(TICKETS["bare_id"], [tool], model, "system", Limits(tool_timeout=0.1))
    err = json.loads(client.requests[1]["messages"][-1]["content"])["error"]
    assert "may have happened" in err and "same idempotency_key" in err


def test_same_ticket_strict_tools_one_refund():
    """The right-hand side of the 'Same ticket, two tool sets' slide."""
    model, client = fake_model([
        calls(("get_order", {"order_id": "1001"})),
        calls(("get_order", {"order_id": "O-1001"})),
        calls(("issue_refund", REFUND)),
        calls(("issue_refund", REFUND)),  # the agent retries
        text("Refunded $24.99 for O-1001 (RF-201)."),
    ])
    r = run_agent(TICKETS["bare_id"], SUPPORT_TOOLS, model, "system")
    assert r.reason == "done"
    first_error = json.loads(client.requests[1]["messages"][-1]["content"])["error"]
    assert first_error.startswith("Invalid arguments for get_order")
    assert refunded_total("O-1001") == 24.99
