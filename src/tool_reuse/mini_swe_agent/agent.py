from typing import Any
from pathlib import Path

from minisweagent import Environment, Model
from minisweagent.agents.default import AgentConfig, DefaultAgent


DEFAULT_TOOL_REUSE_PROMPT_ADDENDUM = """
## Tool Registration Audit

While solving the task, notice whether you run a temporary snippet or command sequence that helps you reproduce, diagnose, or verify the bug.

Before final submission, perform a Tool Registration Audit.

If you used a reproduction snippet, validation snippet, diagnostic command sequence, repo CLI command, or test command that helped solve the task, register the best one with `register_tool`. Temporary one-off scripts and inline snippets are valid tool candidates.

Do not skip if you created or ran a temporary script, inline snippet, repo CLI command, or test command to understand, reproduce, or verify the issue. Register the best one, usually with `self_labeled_scope` set to `"issue"`.

Only call `skip_tool_registration` if your work used no such snippet or command sequence, and only used ordinary file viewing/search, direct source edits, patch creation, or final submission commands. Do not invent a tool just to satisfy this instruction.

Do not register the final patch itself, commands that only edit source files, ordinary file viewing/search commands, or the final submit command.

The tool does not need to be broadly reusable. It may be issue-specific if it captures a real method you used for this bug; in that case set `self_labeled_scope` to `"issue"`.

Register only your own judgment. Do not apply conservative correction yourself.

If the useful tool is a script file you created or ran, put the script content itself in `code`. Do not only write the command or file name, such as `python reproduce.py`. If the tool depends on a helper file whose content you cannot include in `code`, call `skip_tool_registration` instead.

Do not register a tool whose `code` is only an official test launcher. Examples that must go to `skip_tool_registration` instead: `./gradlew ... --tests ...`, `mvn -Dtest=...`, `cargo test ...`, `npm test`, `pytest path/to/official/test_module.py` with no captured assertion body, or any command that only selects an upstream test class. The `code` field must contain the snippet body you actually used (inputs, setup, and checks), not a wrapper that delegates to the repository test suite.

Use this workflow in a single bash action, preferably soon after creating or using the reusable helper.

The JSON below is only a format example. Do not copy the example scope, language, framework, or side_effects unless they are true for your tool:

```bash
register_tool <<'EOF'
{
  "tool_name": "...",
  "description": "...",
  "code": "...",
  "self_labeled_scope": "issue",
  "language": "python",
  "framework": null,
  "side_effects": "read_only",
  "expected_inputs": "...",
  "expected_outputs": "...",
  "reuse_rationale": "..."
}
EOF
```

Submit only this draft JSON. The experiment harness records task metadata separately. Do not guess `task_id` or `repo`.

If there is truly no tool worth recording, use this workflow before final submission:

```bash
skip_tool_registration <<'EOF'
{
  "reason": "...",
  "nontrivial_methods_used": false,
  "best_candidate_summary": ""
}
EOF
```

Choose `self_labeled_scope` from `global`, `framework`, `repo`, or `issue`.

Record why you chose the scope in `reuse_rationale`.

`register_tool` is handled by the experiment harness. Do not install packages or look for this command inside the repository under repair.

`skip_tool_registration` is also handled by the experiment harness. Do not install packages or look for this command inside the repository under repair.

Using a provided reusable tool does not replace the Tool Registration Audit. If you create a new helper yourself, still register it with `register_tool`.

Do not register tools that contain secrets, credentials, destructive actions, or unrelated user data.
""".strip()


class ToolReuseAgentConfig(AgentConfig):
    tool_reuse_prompt_addendum: str = DEFAULT_TOOL_REUSE_PROMPT_ADDENDUM
    auto_list_reusable_tools: bool = False
    initial_diagnostic_observation_path: str = ""


class ToolReuseDefaultAgent(DefaultAgent):
    def __init__(
        self,
        model: Model,
        env: Environment,
        *,
        config_class: type = ToolReuseAgentConfig,
        **kwargs: Any,
    ) -> None:
        addendum = kwargs.get("tool_reuse_prompt_addendum", DEFAULT_TOOL_REUSE_PROMPT_ADDENDUM).strip()
        instance_template = kwargs.get("instance_template", "")
        if addendum and addendum not in instance_template:
            kwargs["instance_template"] = f"{instance_template.rstrip()}\n\n{addendum}\n"
        super().__init__(model, env, config_class=config_class, **kwargs)

    def step(self) -> list[dict]:
        if self.n_calls == 0 and self.config.auto_list_reusable_tools:
            listed = self.env.execute({"command": "list_reusable_tools"})
            self.add_messages(self.model.format_message(
                role="user",
                content=("Initial reusable tool catalog from the experiment harness. "
                         "Use it only when relevant; check applicability conditions before calling.\n"
                         f"<catalog_returncode>{listed.get('returncode')}</catalog_returncode>\n"
                         f"<catalog>{listed.get('output', '')}</catalog>"),
            ))
            if self.config.initial_diagnostic_observation_path:
                observation = Path(self.config.initial_diagnostic_observation_path).read_text()
                self.add_messages(self.model.format_message(
                    role="user",
                    content=("Controlled diagnostic observation from this task's preselected action. "
                             "Use the output when relevant, then repair the issue.\n"
                             f"<diagnostic_observation>{observation}</diagnostic_observation>"),
                ))
        return super().step()
