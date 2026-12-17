"""Invoke setup helper only after a custom ORM repro fails from environment setup."""
from __future__ import annotations

import json
import re
from typing import Any

from tool_reuse.mini_swe_agent.agent import ToolReuseDefaultAgent

BOOTSTRAP_CALL = "run_reusable_tool <<'EOF'\n" + '{"tool_id":"django_orm_repro_bootstrap_v1","args":{}}\n' + "EOF"
SETUP_ERROR = re.compile(
    r"ImproperlyConfigured|AppRegistryNotReady|ModuleNotFoundError|No module named|"
    r"settings are not configured|populate\(\) isn't reentrant|"
    r"model class .*doesn't declare an explicit app_label",
    re.I,
)


class BehaviorFailureAgent(ToolReuseDefaultAgent):
    """Use a script when the observed failure matches a learned setup stall."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._setup_triggered = False
        super().__init__(*args, **kwargs)

    def execute_actions(self, message: dict) -> list[dict]:
        observations = super().execute_actions(message)
        if self._setup_triggered:
            return observations
        actions = message.get('extra', {}).get('actions', [])
        if len(actions) != 1 or len(observations) != 1:
            return observations
        command = str(actions[0].get('command', ''))
        if 'run_reusable_tool' in command:
            return observations
        custom_repro = ('/tmp/repro' in command or 'settings.configure' in command) and (
            'python' in command or 'repro.py' in command
        )
        if not custom_repro:
            return observations
        output = str(observations[0].get('content', ''))
        if not SETUP_ERROR.search(output):
            return observations
        self._setup_triggered = True
        result = self.env.execute({'command': BOOTSTRAP_CALL})
        self.add_messages(self.model.format_message(
            role='user',
            content=(
                'Behavior pattern trigger: your custom Django reproduction failed with a setup/import error. '
                'The harness ran the reusable Django setup helper once. The prior command did run and fail; '
                'this is a new observation. Check the helper result, then rewrite your issue-specific repro '
                'using from reuse_orm_probe import setup, model, create_tables and PYTHONPATH=/tmp when relevant. '
                'If the error was an unrelated missing dependency or another backend is required, reject this '
                'helper and use the repository test runner. Do not call it again.\n'
                f'<triggered_tool_result>{json.dumps(result, ensure_ascii=False)}</triggered_tool_result>'
            ),
        ))
        return observations
