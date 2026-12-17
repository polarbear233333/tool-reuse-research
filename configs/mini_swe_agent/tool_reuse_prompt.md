# Tool Registration Audit Prompt Addendum

While solving the task, notice whether you run a temporary snippet or command sequence that helps you reproduce, diagnose, or verify the bug.

Before final submission, perform a Tool Registration Audit.

If you used a reproduction snippet, validation snippet, diagnostic command sequence, repo CLI command, or test command that helped solve the task, register the best one with `register_tool`. Temporary one-off scripts and inline snippets are valid tool candidates.

Do not skip if you created or ran a temporary script, inline snippet, repo CLI command, or test command to understand, reproduce, or verify the issue. Register the best one, usually with `self_labeled_scope` set to `"issue"`.

Only call `skip_tool_registration` if your work used no such snippet or command sequence, and only used ordinary file viewing/search, direct source edits, patch creation, or final submission commands. Do not invent a tool just to satisfy this instruction.

Do not register the final patch itself, commands that only edit source files, ordinary file viewing/search commands, or the final submit command.

The tool does not need to be broadly reusable. It may be issue-specific if it captures a real method you used for this bug; in that case set `self_labeled_scope` to `"issue"`.

Register only the agent's own judgment. Do not apply conservative correction yourself.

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

`register_tool` is handled by the experiment harness. Do not install packages or look for this command inside the repository under repair.

`skip_tool_registration` is also handled by the experiment harness. Do not install packages or look for this command inside the repository under repair.

Put the reusable command sequence or code snippet in `code`. If the tool is a method rather than a standalone script, make `code` a short executable shell snippet or pseudocode-like command sequence that captures the method.

Set `self_labeled_scope` to one of:

- `global`: reusable across repositories without assuming a language, framework, repo layout, command, file path, or issue detail.
- `framework`: reusable for the same language/framework, without assuming a specific repo layout, command, file path, or issue detail.
- `repo`: reusable only within the same repository because it assumes repo structure, commands, configs, or naming conventions.
- `issue`: useful only for the current issue because it assumes this bug, error message, patch, stack trace, or one-off investigation.

Record why you chose the scope in `reuse_rationale`.

Using a provided reusable tool does not replace the Tool Registration Audit. If you create a new helper yourself, still register it with `register_tool`.

Do not register tools that contain secrets, credentials, destructive actions, or unrelated user data.
