# Agent Harness: companion code

A small, readable agent harness in Python, built one episode at a time alongside the Agent Harness video series on YouTube. It calls the OpenAI API through the official `openai` SDK.

Every episode adds one piece. Each piece has a git tag, so you can check out exactly what you watched:

```bash
git checkout ep-01
```

| Tag | Episode | What it adds |
|---|---|---|
| `ep-01` | How much harness do you need? | `examples/ep01_three_designs.py`: the same task as a single call, a workflow and an agent |
| `ep-02` | Inside the harness: the agent loop | `harness/loop.py`: step, cost and time budgets, parallel reads with timeouts, no-progress check, graceful stops |
| `ep-03` | Designing tools an agent can use reliably | `harness/tools.py` and `support/tools.py`: typed arguments checked before the call, errors the model can act on, an idempotency key on `issue_refund` |
| `ep-04` | The system prompt as harness code | `harness/prompt.py`: the prompt built for every run, stable blocks first; the prompt version in every trace; `evals/`: five saved tickets to run on every prompt change |

All data is invented: an online store with two orders (`O-1001`, `O-1002`) and two customers (`C-17`, `C-42`).

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export OPENAI_API_KEY=sk-...        # only needed for the examples
export OPENAI_MODEL=gpt-5.4-mini    # optional; any chat model that supports tool calls
export OPENAI_REASONING_EFFORT=none # optional; set to "" if your model rejects reasoning_effort
```

## Run the tests (no API key needed)

```bash
pytest
```

The tests replay scripted model replies through the real OpenAI adapter, so they cover the same code path as a live run. Each behaviour shown on a slide has a test.

## Run the examples (calls the API)

```bash
python -m examples.ep01_three_designs simple    # or: two, noid
python -m examples.ep02_loop                    # one run, then how it ended
CARRIER_DELAY_S=8 python -m examples.ep02_loop  # a slow tool, cut off after 3 s
python -m examples.ep03_tools                   # a bad order ID, corrected, then one refund
python -m examples.ep04_prompt --mode refund    # print the assembled prompt (no API call)
python -m evals.run_saved_tickets               # five saved tickets; exits 1 on any failure
```

## Layout

```
harness/     the harness itself: model adapter, tools, loop, prompt builder, traces
support/     the invented store: data, support tools, and the agent that puts it together
examples/    one runnable script per episode
evals/       saved tickets to run on every prompt change
tests/       offline tests, one file per episode
```

## License

MIT. See [LICENSE](LICENSE).
