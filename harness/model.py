"""The only file that talks to OpenAI. Everything else sees ToolCall and Reply."""

import os
from dataclasses import dataclass

from openai import OpenAI

DEFAULT_MODEL = os.environ.get("OPENAI_MODEL", "gpt-5.4-mini")
# /v1/chat/completions only accepts function tools with reasoning off ("none").
# Set OPENAI_REASONING_EFFORT="" for models that reject the parameter.
REASONING_EFFORT = os.environ.get("OPENAI_REASONING_EFFORT", "none")


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON text, exactly as the model wrote it


@dataclass
class Reply:
    text: str
    tool_calls: list[ToolCall]
    message: dict  # the assistant message to append to the history
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0


class OpenAIModel:
    def __init__(self, model: str = DEFAULT_MODEL, client=None, reasoning_effort: str = REASONING_EFFORT):
        # The SDK retries rate limits, timeouts and 5xx errors with backoff,
        # so those never reach the loop or the model.
        self.client = client or OpenAI(max_retries=4, timeout=60)
        self.model = model
        self.reasoning_effort = reasoning_effort

    def complete(self, system: str, user: str) -> str:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        return self.generate(messages).text

    def generate(self, messages: list[dict], tools=()) -> Reply:
        request = {"model": self.model, "messages": messages}
        if self.reasoning_effort:
            request["reasoning_effort"] = self.reasoning_effort
        if tools:
            request["tools"] = [t.schema() for t in tools]
        response = self.client.chat.completions.create(**request)

        msg = response.choices[0].message
        calls = [ToolCall(c.id, c.function.name, c.function.arguments) for c in msg.tool_calls or []]
        message = {"role": "assistant", "content": msg.content}
        if calls:
            message["tool_calls"] = [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                for c in calls
            ]

        usage = response.usage
        details = usage.prompt_tokens_details if usage else None
        return Reply(
            text=msg.content or "",
            tool_calls=calls,
            message=message,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
            cached_tokens=(details.cached_tokens or 0) if details else 0,
        )
