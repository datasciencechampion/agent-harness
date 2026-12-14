"""Episode 3: a tool the model can use reliably.

The model sees the name, description and parameters. The harness validates the
arguments before the function runs, and every error comes back as an instruction.
"""

import json
from dataclasses import dataclass
from typing import Any, Callable

from pydantic import BaseModel, ValidationError


class ToolError(Exception):
    """An error the model can act on. The message goes back to the model as is."""


def error(message: str) -> str:
    return json.dumps({"error": message})


@dataclass
class Tool:
    name: str
    description: str
    args: type[BaseModel]  # the parameters: types, patterns, enums and limits
    fn: Callable[..., Any]
    read_only: bool = True

    def schema(self) -> dict:
        return {"type": "function", "function": {
            "name": self.name, "description": self.description,
            "parameters": self.args.model_json_schema()}}

    def run(self, arguments: str) -> str:
        try:
            args = self.args.model_validate_json(arguments or "{}")
        except ValidationError as e:
            return error(self.explain(e))
        try:
            return json.dumps(self.fn(**args.model_dump()))
        except ToolError as e:
            return error(str(e))
        except Exception:
            return error(f"{self.name} failed with an internal error. Do not retry; call route_to_human.")

    def explain(self, e: ValidationError) -> str:
        problems = []
        for err in e.errors():
            field = str(err["loc"][0]) if err["loc"] else "arguments"
            hint = self.args.model_fields[field].description if field in self.args.model_fields else None
            problems.append(f"{field}: {err['msg']}" + (f". Expected: {hint.rstrip('.')}" if hint else ""))
        return f"Invalid arguments for {self.name}. " + "; ".join(problems) + ". Fix the arguments and call again."
