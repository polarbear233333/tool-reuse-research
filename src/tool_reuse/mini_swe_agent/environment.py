import json
import os
from pathlib import Path
import re
import shlex
import time
import uuid
from typing import Any

from minisweagent.environments.docker import DockerEnvironment, DockerEnvironmentConfig

from tool_reuse.mini_swe_agent.docker_image import (
    DOCKER_IMAGE_PREFIX_ENV,
    rewrite_docker_image,
)
from tool_reuse.mini_swe_agent.registration import (
    DEFAULT_REGISTER_COMMAND,
    DEFAULT_SKIP_COMMAND,
    extract_heredoc_payload,
    extract_register_tool_payload,
    extract_skip_tool_payload,
    register_tool_payload,
    register_tool_skip_payload,
)
from tool_reuse.reusable_tools import (
    append_reusable_tool_invocation,
    load_reusable_tool_exposures_for_task,
    output_summary,
    render_command_template,
    reusable_tool_public_view,
)
from tool_reuse.schema import (
    ReusableToolInvocationLog,
    ReusableToolInvocationRequest,
    ToolRegistrationContext,
)


SUBMIT_SENTINEL = "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"
DEFAULT_LIST_REUSABLE_TOOLS_COMMAND = "list_reusable_tools"
DEFAULT_RUN_REUSABLE_TOOL_COMMAND = "run_reusable_tool"
FINAL_GATE_MESSAGE = """Tool Registration Audit required before final submission.

No tool record or skip record exists for this run.

Before submitting:
- Register the best reproduction snippet, validation snippet, or diagnostic snippet that helped solve the task. The code field must include the snippet body, not only an official test launcher such as gradlew --tests, mvn -Dtest=, or cargo test.
- Temporary one-off scripts and inline snippets are valid tool candidates, usually with self_labeled_scope="issue".
- Do not skip if you created or ran a temporary script, inline snippet, repo CLI command, or test command to understand, reproduce, or verify the issue.
- Only run skip_tool_registration if your work used no such snippet or command sequence, and only used ordinary file viewing/search, direct source edits, patch creation, or final submission commands.
- Do not invent a tool just to satisfy the audit.

Skip template:
skip_tool_registration <<'EOF'
{
  "reason": "...",
  "nontrivial_methods_used": false,
  "best_candidate_summary": ""
}
EOF

After that, run the final submission command again.
"""


class ToolReuseDockerEnvironmentConfig(DockerEnvironmentConfig):
    tool_reuse_output_path: str = "data/raw/tools.jsonl"
    tool_reuse_skip_output_path: str = "data/raw/tool_registration_skips.jsonl"
    tool_reuse_command_name: str = DEFAULT_REGISTER_COMMAND
    tool_reuse_skip_command_name: str = DEFAULT_SKIP_COMMAND
    tool_reuse_list_command_name: str = DEFAULT_LIST_REUSABLE_TOOLS_COMMAND
    tool_reuse_run_command_name: str = DEFAULT_RUN_REUSABLE_TOOL_COMMAND
    tool_reuse_exposure_path: str = ""
    tool_reuse_invocation_log_path: str = ""
    tool_reuse_docker_image_prefix: str = ""
    tool_reuse_task_id: str = ""
    tool_reuse_repo: str = ""
    tool_reuse_separate_stderr: bool = False


class ToolReuseDockerEnvironment(DockerEnvironment):
    def __init__(self, **kwargs: Any) -> None:
        image_prefix = kwargs.get("tool_reuse_docker_image_prefix")
        if image_prefix is None:
            image_prefix = os.getenv(DOCKER_IMAGE_PREFIX_ENV, "")
            if image_prefix:
                kwargs["tool_reuse_docker_image_prefix"] = image_prefix

        if image_prefix and (image := kwargs.get("image")):
            kwargs["image"] = rewrite_docker_image(image, image_prefix)

        config_class = kwargs.pop("config_class", ToolReuseDockerEnvironmentConfig)
        super().__init__(config_class=config_class, **kwargs)

    def execute(self, action: dict, cwd: str = "", *, timeout: int | None = None) -> dict[str, Any]:
        command = action.get("command", "")
        if command.strip() in {"ls_reusable_tools", self._config_value(
            "tool_reuse_list_command_name",
            DEFAULT_LIST_REUSABLE_TOOLS_COMMAND,
        )}:
            return self._list_reusable_tools()

        reusable_tool_payload = extract_heredoc_payload(
            command,
            command_name=self._config_value(
                "tool_reuse_run_command_name",
                DEFAULT_RUN_REUSABLE_TOOL_COMMAND,
            ),
        )
        if reusable_tool_payload is not None:
            return self._run_reusable_tool(reusable_tool_payload, cwd=cwd)

        payload = extract_register_tool_payload(
            command,
            command_name=self.config.tool_reuse_command_name,
        )
        if payload is not None:
            return self._register_tool(payload)

        skip_payload = extract_skip_tool_payload(
            command,
            command_name=self.config.tool_reuse_skip_command_name,
        )
        if skip_payload is not None:
            return self._register_skip(skip_payload)

        hint = self._harness_command_hint(command)
        if hint is not None:
            return hint

        if self._is_submit_command(command) and self._should_block_final_submission():
            return self._final_gate_output()

        return super().execute(action, cwd=cwd, timeout=timeout)

    def _harness_command_hint(self, command: str) -> dict[str, Any] | None:
        """Catch bare register/skip probes so they do not fall through as bash command-not-found."""
        register_name = self.config.tool_reuse_command_name
        skip_name = self.config.tool_reuse_skip_command_name
        heads = [
            part.strip().split(None, 1)[0]
            for part in re.split(r"(?:&&|;|\n)", command)
            if part.strip()
        ]
        first = next((name for name in heads if name in {register_name, skip_name}), "")
        if first not in {register_name, skip_name}:
            return None
        if first == register_name:
            message = (
                f"{register_name} is a harness command, not a binary in PATH. "
                "Register with this exact shape:\n\n"
                f"{register_name} <<'EOF'\n"
                '{"tool_name": "...", "description": "...", "code": "...", '
                '"self_labeled_scope": "issue", "language": "python", '
                '"side_effects": "read_only", "expected_outputs": "..."}\n'
                "EOF\n"
            )
        else:
            message = (
                f"{skip_name} is a harness command, not a binary in PATH. "
                "Skip with this exact shape:\n\n"
                f"{skip_name} <<'EOF'\n"
                '{"reason": "...", "nontrivial_methods_used": false, '
                '"best_candidate_summary": ""}\n'
                "EOF\n"
            )
        return {"output": message, "returncode": 0, "exception_info": ""}

    def _list_reusable_tools(self) -> dict[str, Any]:
        exposure_path = self._exposure_path()
        if exposure_path is None:
            return self._json_output(
                {
                    "tools": [],
                    "message": "No reusable tools are configured for this run.",
                }
            )

        context = self._tool_registration_context()
        if context is None:
            return self._failure("list_reusable_tools failed: task context is unavailable")

        try:
            rows = load_reusable_tool_exposures_for_task(exposure_path, context.task_id)
        except Exception as exc:
            return self._failure(f"list_reusable_tools failed: {exc}")

        return self._json_output(
            {
                "tools": [reusable_tool_public_view(row) for row in rows],
            },
            extra={
                "tool_reuse": {
                    "listed_reusable_tools": True,
                    "tool_count": len(rows),
                    "exposure_path": str(exposure_path),
                }
            },
        )

    def _run_reusable_tool(self, payload: str, *, cwd: str = "") -> dict[str, Any]:
        exposure_path = self._exposure_path()
        if exposure_path is None:
            return self._failure("run_reusable_tool failed: no reusable tools are configured for this run")

        context = self._tool_registration_context()
        if context is None:
            return self._failure("run_reusable_tool failed: task context is unavailable")

        try:
            request = ReusableToolInvocationRequest.model_validate_json(payload)
            rows = load_reusable_tool_exposures_for_task(exposure_path, context.task_id)
            row = next((candidate for candidate in rows if candidate.tool_id == request.tool_id), None)
            if row is None:
                raise ValueError(f"Tool is not exposed to this task: {request.tool_id}")
            rendered_command = render_command_template(row, request.args)
        except Exception as exc:
            return self._failure(f"run_reusable_tool failed: {exc}")

        started = time.monotonic()
        stderr_output = ""
        if self._config_value("tool_reuse_separate_stderr", False):
            stderr_path = shlex.quote(f"/tmp/tool-reuse-{uuid.uuid4().hex}.stderr")
            wrapped_command = "{\n" + rendered_command + "\n} 2>" + stderr_path
            result = super().execute({"command": wrapped_command}, cwd=cwd, timeout=row.timeout_seconds)
            stderr_result = super().execute({"command": f"cat {stderr_path}; rm -f {stderr_path}"}, cwd=cwd, timeout=10)
            stderr_output = str(stderr_result.get("output", ""))
        else:
            result = super().execute({"command": rendered_command}, cwd=cwd, timeout=row.timeout_seconds)
        runtime_seconds = time.monotonic() - started
        output = str(result.get("output", ""))
        returncode = result.get("returncode")

        log_path = self._invocation_log_path()
        stderr_log_path = log_path.with_name("tool_stderr.jsonl") if log_path is not None else None
        if stderr_log_path is not None and stderr_output:
            stderr_log_path.parent.mkdir(parents=True, exist_ok=True)
            with stderr_log_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"task_id": context.task_id, "tool_id": row.tool_id, "stderr": stderr_output}, ensure_ascii=False) + "\n")
        if log_path is not None:
            append_reusable_tool_invocation(
                log_path,
                ReusableToolInvocationLog(
                    task_id=context.task_id,
                    repo=context.repo,
                    tool_id=row.tool_id,
                    args=request.args,
                    rendered_command=rendered_command,
                    returncode=returncode if isinstance(returncode, int) else None,
                    timeout_seconds=row.timeout_seconds,
                    output_summary=output_summary(output),
                    source_task_id=row.source_task_id,
                    source_repo=row.source_repo,
                    source_self_labeled_scope=row.source_self_labeled_scope,
                    reference_scope=row.reference_scope,
                    reuse_mode=row.reuse_mode,
                ),
            )

        extra = dict(result.get("extra") or {})
        tool_reuse_extra = dict(extra.get("tool_reuse") or {})
        tool_reuse_extra.update(
            {
                "ran_reusable_tool": True,
                "runtime_seconds": round(runtime_seconds, 6),
                "stderr_bytes": len(stderr_output.encode("utf-8")),
                "stderr_log_path": str(stderr_log_path) if stderr_log_path is not None else "",
                "tool_id": row.tool_id,
                "invocation_log_path": str(log_path) if log_path is not None else "",
            }
        )
        extra["tool_reuse"] = tool_reuse_extra

        result = dict(result)
        result["output"] = f"reusable tool {row.tool_id} returncode={returncode}\n{output}"
        result["extra"] = extra
        return result

    def _register_tool(self, payload: str) -> dict[str, Any]:
        output_path = Path(self.config.tool_reuse_output_path)
        try:
            record = register_tool_payload(payload, output_path, context=self._tool_registration_context())
        except Exception as exc:
            return {
                "output": f"register_tool failed: {exc}\n",
                "returncode": 1,
                "exception_info": "",
            }

        return {
            "output": f"registered tool record: {record.tool_name} -> {output_path}\n",
            "returncode": 0,
            "exception_info": "",
            "extra": {
                "tool_reuse": {
                    "registered": True,
                    "tool_name": record.tool_name,
                    "output_path": str(output_path),
                }
            },
        }

    def _register_skip(self, payload: str) -> dict[str, Any]:
        output_path = Path(self.config.tool_reuse_skip_output_path)
        try:
            record = register_tool_skip_payload(payload, output_path, context=self._tool_registration_context())
        except Exception as exc:
            return {
                "output": f"skip_tool_registration failed: {exc}\n",
                "returncode": 1,
                "exception_info": "",
            }

        return {
            "output": f"recorded tool registration skip -> {output_path}\n",
            "returncode": 0,
            "exception_info": "",
            "extra": {
                "tool_reuse": {
                    "skipped": True,
                    "reason": record.reason,
                    "output_path": str(output_path),
                }
            },
        }

    def _is_submit_command(self, command: str) -> bool:
        return SUBMIT_SENTINEL in command

    def _should_block_final_submission(self) -> bool:
        tools_path = Path(self.config.tool_reuse_output_path)
        skips_path = Path(self.config.tool_reuse_skip_output_path)
        return not _has_jsonl_entries(tools_path) and not _has_jsonl_entries(skips_path)

    def _final_gate_output(self) -> dict[str, Any]:
        return {
            "output": FINAL_GATE_MESSAGE,
            "returncode": 1,
            "exception_info": "",
            "extra": {
                "tool_reuse": {
                    "final_gate_blocked": True,
                    "tool_output_path": self.config.tool_reuse_output_path,
                    "skip_output_path": self.config.tool_reuse_skip_output_path,
                }
            },
        }

    def _tool_registration_context(self) -> ToolRegistrationContext | None:
        if not self.config.tool_reuse_task_id or not self.config.tool_reuse_repo:
            return None
        return ToolRegistrationContext(
            task_id=self.config.tool_reuse_task_id,
            repo=self.config.tool_reuse_repo,
        )

    def _exposure_path(self) -> Path | None:
        raw_path = self._config_value("tool_reuse_exposure_path", "")
        if not raw_path:
            return None
        return Path(raw_path)

    def _invocation_log_path(self) -> Path | None:
        raw_path = self._config_value("tool_reuse_invocation_log_path", "")
        if not raw_path:
            return None
        return Path(raw_path)

    def _config_value(self, name: str, default: Any) -> Any:
        return getattr(self.config, name, default)

    def _failure(self, output: str) -> dict[str, Any]:
        return {
            "output": output.rstrip() + "\n",
            "returncode": 1,
            "exception_info": "",
        }

    def _json_output(self, payload: dict[str, Any], *, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        result: dict[str, Any] = {
            "output": json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            "returncode": 0,
            "exception_info": "",
        }
        if extra is not None:
            result["extra"] = extra
        return result


def _has_jsonl_entries(path: Path) -> bool:
    if not path.exists():
        return False
    return any(line.strip() for line in path.read_text(encoding="utf-8").splitlines())
