"""Search tools with concise, task-triggered descriptions; no forced calls."""

import litellm
from minisweagent.models.utils.actions_toolcall import BASH_TOOL
from tool_reuse.mini_swe_agent.autonomous_search_model import AutonomousSearchModel


SEARCH = {
    "type": "function",
    "function": {
        "name": "repo_search",
        "description": "Locate source code when an issue names a behavior or symbol but not its exact file. Returns candidate paths and match counts; call it before broad bash grep/find when the exact source file is not named.",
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
        "description": "After repo_search returns candidates, inspect the matching lines of one likely file using its search_id and exact path. Call this on the most plausible candidate before editing when repo_search found multiple files.",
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


class AutonomousSearchModelV3(AutonomousSearchModel):
    def _query(self, messages, **kwargs):
        return litellm.completion(
            model=self.config.model_name,
            messages=messages,
            tools=[SEARCH, EXPAND, BASH_TOOL],
            **(self.config.model_kwargs | kwargs),
        )
