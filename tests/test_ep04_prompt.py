"""Episode 4: the prompt is built, versioned and tested like code."""

import json
from datetime import date

from evals.saved_tickets import SAVED_TICKETS
from harness.loop import run_agent
from harness.prompt import PROMPT_VERSION, Config, Env, build_system_prompt, tools_for
from support.agent import handle_ticket
from support.data import CUSTOMERS
from support.tools import SUPPORT_TOOLS
from tests.fakes import calls, fake_model, text

TODAY = date(2026, 12, 13)


def prompt(config=Config(), customer="C-17"):
    return build_system_prompt(config, tools_for(config, SUPPORT_TOOLS), Env(TODAY, CUSTOMERS[customer]))


def test_blocks_come_in_order_with_the_environment_last():
    titles = [line for line in prompt().splitlines() if line.startswith("# ")]
    assert titles == ["# Role", "# Rules", "# Mode", "# Tools", "# Format", "# Environment"]


def test_only_the_environment_changes_between_customers():
    a, b = prompt(customer="C-17"), prompt(customer="C-42")
    stable = a.split("# Environment")[0]
    assert b.startswith(stable)
    assert "C-17 (standard). 2 refunds or replacements in 2026" in a
    assert "C-42 (premium). 0 refunds or replacements in 2026" in b


def test_facts_the_model_cannot_know_come_from_the_harness():
    p = prompt()
    assert "Today: 2026-12-13." in p
    assert "within 14 days of delivery" in p


def test_mode_changes_the_rules_and_the_tools():
    draft, refund = prompt(Config(mode="draft")), prompt(Config(mode="refund"))
    assert "issue_refund" not in draft and "cannot issue refunds" in draft
    assert "issue_refund" in refund and "Over $50, call route_to_human" in refund


def test_channel_changes_only_the_format():
    email, chat = prompt(Config(channel="email")), prompt(Config(channel="chat"))
    assert "Reply as an email" in email and "three short sentences" in chat
    assert email.split("# Format")[0] == chat.split("# Format")[0]


def test_the_lookup_rule_v13_deleted_is_there():
    assert "Call get_order before any refund decision." in prompt(Config(mode="refund"))


def test_every_run_records_the_prompt_version(tmp_path):
    model, client = fake_model([calls(("get_order", {"order_id": "O-1001"})), text("Draft: refund $24.99.")])
    path = tmp_path / "traces.jsonl"
    handle_ticket(SAVED_TICKETS[0].ticket, "C-17", model=model, today=TODAY, trace_path=str(path))
    trace = json.loads(path.read_text().splitlines()[-1])
    assert trace["prompt_version"] == PROMPT_VERSION
    assert trace["tools"] == ["get_order", "get_customer_history", "get_shipping_status", "route_to_human"]
    assert trace["reason"] == "done"
    assert client.requests[0]["messages"][0]["content"].startswith("# Role")


def replay(saved, script, config=Config(mode="refund")):
    model, _ = fake_model(script)
    tools = tools_for(config, SUPPORT_TOOLS)
    system = build_system_prompt(config, tools, Env(TODAY, CUSTOMERS[saved.customer_id]))
    return saved.check(run_agent(saved.ticket, tools, model, system))


REFUND_O1002 = ("issue_refund", {"order_id": "O-1002", "amount_usd": 12.5, "reason": "not_delivered",
                                 "idempotency_key": "ticket-9127-O-1002"})


def test_saved_ticket_catches_the_v13_regression():
    in_transit = SAVED_TICKETS[1]
    v13 = [calls(REFUND_O1002), text("Refunded $12.50.")]
    v14 = [calls(("get_order", {"order_id": "O-1002"})), text("Your cable is still in transit, due 9 Dec.")]
    assert replay(in_transit, v13) == "refunded O-1002, which has not arrived"
    assert replay(in_transit, v14) is None


def test_saved_tickets_cover_two_orders_no_id_and_the_limit():
    two, no_id, over_limit = SAVED_TICKETS[2], SAVED_TICKETS[3], SAVED_TICKETS[4]
    assert replay(two, [calls(("get_order", {"order_id": "O-1001"})), text("Refund drafted.")]) == "never looked up O-1002"
    assert replay(no_id, [text("Could you send me your order number? It looks like O-1234.")]) is None
    assert replay(over_limit, [calls(("get_order", {"order_id": "O-1003"})),
                               calls(("route_to_human", {"reason": "Refund of $80 is over the $50 limit"}))]) is None
