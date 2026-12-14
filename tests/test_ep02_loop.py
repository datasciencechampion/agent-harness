"""Episode 2: every scenario on 'The loop, with limits' slide, plus the timeline and stop reasons."""

import json
import time

from harness.loop import Limits, run_agent
from harness.tools import Tool
from support.data import TICKETS
from support.tools import SUPPORT_TOOLS
from tests.fakes import calls, fake_model, text

TICKET = TICKETS["simple"]
GET_O1001 = ("get_order", {"order_id": "O-1001"})


def sleeper(name, seconds, read_only=True, log=None):
    def fn(order_id):
        if log is not None:
            log.append(("start", name))
        time.sleep(seconds)
        if log is not None:
            log.append(("end", name))
        return {"tool": name, "order_id": order_id}
    params = {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}
    return Tool(name, f"{name} (test)", params, fn, read_only=read_only)


def test_normal_ticket_finishes_with_reason_done():
    model, _ = fake_model([
        calls(GET_O1001),
        calls(("get_customer_history", {"customer_id": "C-17"})),
        text("Draft: refund $24.99, damaged on arrival. For review."),
    ])
    r = run_agent(TICKET, SUPPORT_TOOLS, model, "system")
    assert (r.status, r.reason) == ("finished", "done")
    assert (r.steps, r.model_calls, r.tool_calls) == (3, 3, 2)


def test_stuck_model_is_stopped_by_the_no_progress_check():
    model, _ = fake_model(lambda n, m: calls(GET_O1001))
    r = run_agent(TICKET, SUPPORT_TOOLS, model, "system", Limits(max_repeats=3))
    assert (r.status, r.reason, r.next) == ("stopped", "no_progress", "route_to_human")
    assert (r.model_calls, r.tool_calls) == (3, 2)  # the third identical call is never run
    assert r.done == ['get_order {"order_id": "O-1001"}'] * 2


def test_stuck_model_without_the_check_is_stopped_by_the_step_budget():
    model, _ = fake_model(lambda n, m: calls(GET_O1001))
    r = run_agent(TICKET, SUPPORT_TOOLS, model, "system", Limits(max_steps=4, max_repeats=None))
    assert (r.status, r.reason, r.model_calls) == ("stopped", "max_steps", 4)


def test_slow_tool_comes_back_as_a_timeout_result_and_the_run_finishes():
    slow = sleeper("get_shipping_status", 2.0)
    model, client = fake_model([
        calls(GET_O1001, ("get_shipping_status", {"order_id": "O-1001"})),
        text("Draft: refund $24.99. Shipping status unavailable, flagged for the reviewer."),
    ])
    t0 = time.monotonic()
    r = run_agent(TICKET, SUPPORT_TOOLS[:1] + [slow], model, "system", Limits(tool_timeout=0.2))
    assert time.monotonic() - t0 < 1.0
    assert r.reason == "done"
    seen_by_model = [m["content"] for m in client.requests[1]["messages"] if m["role"] == "tool"]
    assert "Desk lamp" in seen_by_model[0]
    assert "timed out after 0.2 s" in json.loads(seen_by_model[1])["error"]


def test_reads_run_in_parallel():
    tools = [sleeper("read_a", 0.3), sleeper("read_b", 0.3), sleeper("read_c", 0.3)]
    model, _ = fake_model([calls(*[(t.name, {"order_id": "O-1001"}) for t in tools]), text("ok")])
    t0 = time.monotonic()
    run_agent(TICKET, tools, model, "system")
    assert time.monotonic() - t0 < 0.6  # one after another would take 0.9 s


def test_writes_run_one_at_a_time_in_order():
    log = []
    tools = [sleeper("write_a", 0.05, read_only=False, log=log), sleeper("write_b", 0.05, read_only=False, log=log)]
    model, _ = fake_model([calls(("write_a", {"order_id": "O-1001"}), ("write_b", {"order_id": "O-1001"})), text("ok")])
    run_agent(TICKET, tools, model, "system")
    assert log == [("start", "write_a"), ("end", "write_a"), ("start", "write_b"), ("end", "write_b")]


def test_handoff_tool_ends_the_run_with_reason_handoff():
    model, _ = fake_model([calls(("route_to_human", {"reason": "No order number in the ticket"}))])
    r = run_agent(TICKETS["noid"], SUPPORT_TOOLS, model, "system")
    assert (r.status, r.reason, r.next) == ("finished", "handoff", "route_to_human")


def test_cost_budget_stops_the_run():
    model, _ = fake_model(lambda n, m: calls(("get_order", {"order_id": f"O-100{n}"})),
                          prompt_tokens=400, completion_tokens=100)
    r = run_agent(TICKET, SUPPORT_TOOLS, model, "system", Limits(max_tokens=1_000))
    assert (r.reason, r.model_calls, r.tokens) == ("max_cost", 2, 1_000)


def test_time_limit_stops_the_run():
    slow = sleeper("get_order", 0.15)
    model, _ = fake_model(lambda n, m: calls(("get_order", {"order_id": f"O-{1000 + n}"})))
    r = run_agent(TICKET, [slow], model, "system", Limits(max_seconds=0.25))
    assert r.reason == "timeout"
    assert r.model_calls == 2


def test_unknown_tool_is_reported_to_the_model_not_raised():
    model, client = fake_model([calls(("refund_everything", {})), text("Sorry, routing to a person.")])
    r = run_agent(TICKET, SUPPORT_TOOLS, model, "system")
    assert r.reason == "done"
    assert "Unknown tool refund_everything" in client.requests[1]["messages"][-1]["content"]


def test_graceful_stop_summary_has_no_message_history():
    model, _ = fake_model(lambda n, m: calls(GET_O1001))
    s = run_agent(TICKET, SUPPORT_TOOLS, model, "system").summary()
    assert set(s) == {"status", "reason", "text", "steps", "model_calls", "tool_calls", "tokens", "done", "open", "next"}
    assert s["open"] == [f"Not finished: {TICKET}"]
