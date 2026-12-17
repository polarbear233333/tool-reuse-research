"""Trigger one reusable setup tool at an observed repeated reproduction-setup stall."""
from __future__ import annotations

import json
import re
from typing import Any

from tool_reuse.mini_swe_agent.agent import ToolReuseDefaultAgent


BOOTSTRAP_CALL = (
    "run_reusable_tool <<'EOF'\n"
    '{"tool_id":"django_orm_repro_bootstrap_v1","args":{}}\n'
    "EOF"
)


class BehaviorTriggerAgent(ToolReuseDefaultAgent):
    """Execute the bootstrap script once when the agent starts a custom ORM repro.

    This is a harness-initiated call. The interrupted action is not executed; the
    agent receives the tool output and must choose its next action. Invocation
    logs identify the script call, while trajectories identify the trigger.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._bootstrap_triggered = False
        super().__init__(*args, **kwargs)

    @staticmethod
    def _is_custom_repro(command: str) -> bool:
        if "run_reusable_tool" in command:
            return False
        writes_python = bool(re.search(r"(?:cat\s*>|tee\s+|python\s+-\s*<<)", command))
        repro_path = bool(re.search(r"(?:/tmp/|tests/)[\w./-]*repro[\w./-]*\.py", command, re.I))
        django_setup = "settings.configure" in command or "DJANGO_SETTINGS_MODULE" in command
        return writes_python and (repro_path or django_setup)

    def execute_actions(self, message: dict) -> list[dict]:
        actions = message.get("extra", {}).get("actions", [])
        if not self._bootstrap_triggered and len(actions) == 1:
            command = str(actions[0].get("command", ""))
            if self._is_custom_repro(command):
                self._bootstrap_triggered = True
                result = self.env.execute({"command": BOOTSTRAP_CALL})
                observation = {
                    **result,
                    "exception_info": result.get("exception_info", ""),
                    "output": (
                        "BEHAVIOR TRIGGER: Your previous command was NOT executed. "
                        "You were about to create a custom Django reproduction, so the harness "
                        "ran the reusable setup script once. Inspect its result and now write "
                        "your issue-specific reproduction, importing the helper from /tmp if "
                        "the smoke check succeeded. If SQLite is unsuitable, explain that "
                        "and use the needed backend. Do not repeat the setup call.\n"
                        f"<triggered_tool_result>{json.dumps(result, ensure_ascii=False)}</triggered_tool_result>"
                    ),
                }
                return self.add_messages(*self.model.format_observation_messages(
                    message, [observation], self.get_template_vars()
                ))
        return super().execute_actions(message)
