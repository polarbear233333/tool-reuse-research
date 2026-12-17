"""Search tools with concise, task-triggered descriptions; no forced calls."""

import litellm
from minisweagent.models.utils.actions_toolcall import BASH_TOOL
from tool_reuse.mini_swe_agent.autonomous_search_model import AutonomousSearchModel


SEARCH = {
    "type": "function",
    "function": {
        "name": "repo_search",
        "description": "Locate source code when an issue names a behavior or symbol but not its exact file. Returns candidate paths and match counts; use it only when localization is uncertain.",
        "parameters": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string", "description": "Specific symbol or short regular expression from the issue or reproduction"},
                "paths": {"type": "array", "items": {"type": "string"}, "description": "Repository paths; use ['.'] if the subtree is unknown"},
                "fixed": {"type": "boolean", "description": "True for literal text, false for a regular expression"},
            },
            "required": ["pattern", "paths"],
        },
    },
}

EXPAND = {
    "type": "function",
    "function": {
        "name": "repo_search_expand",
        "description": "After repo_search returns candidates, inspect the matching lines of one likely file using its search_id and exact path. Use this before opening a large file when the candidate list alone is insufficient.",
        "parameters": {
            "type": "object",
            "properties": {
                "search_id": {"type": "string", "description": "ID returned by repo_search"},
                "file": {"type": "string", "description": "Exact candidate path returned by repo_search"},
            },
            "required": ["search_id", "file"],
        },
    },
}


class AutonomousSearchModelV2(AutonomousSearchModel):
    def _query(self, messages, **kwargs):
        return litellm.completion(
            model=self.config.model_name,
            messages=messages,
            tools=[BASH_TOOL, SEARCH, EXPAND],
            **(self.config.model_kwargs | kwargs),
        )
