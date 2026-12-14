"""A stand-in for the OpenAI client that replays scripted replies.

The tests go through the real OpenAIModel adapter, so they exercise the same parsing
code as a live run, without a network call or an API key.
"""

import json
from types import SimpleNamespace

from openai.types.chat import ChatCompletion

from harness.model import OpenAIModel


def text(content: str) -> dict:
    return {"content": content}


def calls(*pairs: tuple[str, dict]) -> dict:
    return {"calls": pairs}


class FakeClient:
    """`script` is a list of replies, or a function (call number, messages) -> reply."""

    def __init__(self, script, prompt_tokens: int = 100, completion_tokens: int = 20):
        self.script = script
        self.requests: list[dict] = []
        self.usage = {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
                      "total_tokens": prompt_tokens + completion_tokens}
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **request):
        self.requests.append({**request, "messages": list(request["messages"])})
        n = len(self.requests)
        reply = self.script(n, request["messages"]) if callable(self.script) else self.script[n - 1]
        message = {"role": "assistant", "content": reply.get("content")}
        if reply.get("calls"):
            message["tool_calls"] = [
                {"id": f"call_{n}_{i}", "type": "function",
                 "function": {"name": name, "arguments": json.dumps(args)}}
                for i, (name, args) in enumerate(reply["calls"])
            ]
        return ChatCompletion.model_validate({
            "id": f"fake-{n}", "object": "chat.completion", "created": 0, "model": "fake",
            "choices": [{"index": 0, "finish_reason": "tool_calls" if reply.get("calls") else "stop",
                         "message": message}],
            "usage": self.usage,
        })


def fake_model(script, **usage) -> tuple[OpenAIModel, FakeClient]:
    client = FakeClient(script, **usage)
    return OpenAIModel(model="fake", client=client), client
