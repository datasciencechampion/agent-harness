"""A tool: what the model sees (name, description, parameters) and the function the harness runs."""

import json
from dataclasses import dataclass
from typing import Any, Callable


def error(message: str) -> str:
    return json.dumps({"error": message})


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict  # JSON Schema for the arguments
    fn: Callable[..., Any]
    read_only: bool = True

    def schema(self) -> dict:
        return {"type": "function", "function": {
            "name": self.name, "description": self.description, "parameters": self.parameters}}

    def run(self, arguments: str) -> str:
        try:
            return json.dumps(self.fn(**json.loads(arguments or "{}")))
        except Exception as e:
            return error(f"{self.name} failed: {e}")
