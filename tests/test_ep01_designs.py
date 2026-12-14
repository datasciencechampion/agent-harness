"""Episode 1: the behaviours shown on the 'Same task, three behaviours' slide."""

from examples.ep01_three_designs import design_a, design_b, design_c
from support.data import TICKETS
from tests.fakes import calls, fake_model, text

DRAFT = "Decision: APPROVE. Amount: $24.99 (O-1001, Desk lamp). Reason: damaged on arrival."


def test_a_is_one_call_and_sees_only_what_code_prefetched():
    model, client = fake_model([text(DRAFT)])
    design_a(TICKETS["two"], model)
    assert len(client.requests) == 1
    prompt = client.requests[0]["messages"][1]["content"]
    assert "O-1001" in prompt.split("Order record:")[1]
    assert "O-1002" not in prompt.split("Order record:")[1]


def test_a_with_no_order_id_sends_no_record():
    model, client = fake_model([text("Decision: HOLD")])
    design_a(TICKETS["noid"], model)
    assert client.requests[0]["messages"][1]["content"].endswith("Order record: null")


def test_b_is_two_model_calls_on_a_simple_ticket():
    model, client = fake_model([text('["O-1001"]'), text(DRAFT)])
    assert design_b(TICKETS["simple"], model) == DRAFT
    assert len(client.requests) == 2


def test_b_routes_two_orders_to_a_person_after_one_call():
    model, client = fake_model([text('["O-1001", "O-1002"]')])
    assert design_b(TICKETS["two"], model).startswith("ROUTED TO A PERSON")
    assert len(client.requests) == 1


def test_b_catches_an_invented_order_id():
    model, _ = fake_model([text('["O-1234"]')])
    assert "not in the ticket" in design_b(TICKETS["simple"], model)


def test_c_looks_up_then_drafts():
    model, client = fake_model([calls(("get_order", {"order_id": "O-1001"})), text(DRAFT)])
    assert design_c(TICKETS["simple"], model) == DRAFT
    assert client.requests[1]["messages"][-1]["role"] == "tool"


def test_c_looping_model_is_stopped_by_the_step_budget():
    model, client = fake_model(lambda n, m: calls(("get_order", {"order_id": "O-1001"})))
    assert design_c(TICKETS["simple"], model, max_steps=4) == "ROUTED TO A PERSON: step budget of 4 reached"
    assert len(client.requests) == 4
