"""Native search tool calls for the autonomous search comparison."""
import json

import litellm
from minisweagent.exceptions import FormatError
from minisweagent.models.litellm_model import LitellmModel
from minisweagent.models.utils.actions_toolcall import BASH_TOOL


SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "repo_search",
        "description": "Search repository files and return candidate paths with match counts. Use when you need to locate code; optional.",
        "parameters": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string", "description": "Text or regular expression to locate"},
                "paths": {"type": "array", "items": {"type": "string"}, "description": "Repository paths to search"},
                "fixed": {"type": "boolean", "description": "Treat pattern as literal text"},
            },
            "required": ["pattern", "paths"],
        },
    },
}

EXPAND_TOOL = {
    "type": "function",
    "function": {
        "name": "repo_search_expand",
        "description": "Expand matching lines for one candidate file from a prior repo_search result.",
        "parameters": {
            "type": "object",
            "properties": {
                "search_id": {"type": "string"},
                "file": {"type": "string"},
            },
            "required": ["search_id", "file"],
        },
    },
}


class AutonomousSearchModel(LitellmModel):
    def _query(self, messages, **kwargs):
        return litellm.completion(
            model=self.config.model_name,
            messages=messages,
            tools=[BASH_TOOL, SEARCH_TOOL, EXPAND_TOOL],
            **(self.config.model_kwargs | kwargs),
        )

    def _parse_actions(self, response):
        calls = response.choices[0].message.tool_calls or []
        if not calls:
            raise FormatError({"role": "user", "content": "Call bash or repo_search to continue.",
                               "extra": {"interrupt_type": "FormatError"}})
        actions = []
        for call in calls:
            name = call.function.name
            try:
                args = json.loads(call.function.arguments)
                if not isinstance(args, dict):
                    raise ValueError("arguments must be an object")
                if name == "bash":
                    command = args["command"]
                elif name in ("repo_search", "repo_search_expand"):
                    command = name + " <<'EOF'\n" + json.dumps(args, ensure_ascii=False) + "\nEOF"
                else:
                    raise ValueError(f"unknown tool {name}")
                if not isinstance(command, str):
                    raise ValueError("command must be text")
            except (ValueError, KeyError, TypeError) as exc:
                raise FormatError({"role": "user", "content": f"Invalid tool call: {exc}",
                                   "extra": {"interrupt_type": "FormatError"}}) from exc
            actions.append({"command": command, "tool_call_id": call.id})
        return actions
