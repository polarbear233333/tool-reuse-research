"""Experimental executable applicability contract for reusable tools.

Contracts live outside exposure JSONL so existing tool records remain unchanged.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from minisweagent.environments.docker import DockerEnvironment

from tool_reuse.mini_swe_agent.environment import ToolReuseDockerEnvironment
from tool_reuse.schema import ReusableToolInvocationRequest


CONTRACT_PATH_ENV = "TOOL_REUSE_CONTRACT_PATH"


class ConditionalContractDockerEnvironment(ToolReuseDockerEnvironment):
    def _contract_for(self, tool_id: str) -> dict[str, Any] | None:
        raw = os.getenv(CONTRACT_PATH_ENV, "")
        if not raw:
            return None
        context = self._tool_registration_context()
        if context is None:
            return None
        data = json.loads(Path(raw).read_text(encoding="utf-8"))
        if data.get("schema") != "executable-applicability-contract-v1":
            raise ValueError("Unsupported applicability contract schema")
        matches = [row for row in data.get("contracts", [])
                   if row.get("target_task") == context.task_id and row.get("tool_id") == tool_id]
        if len(matches) > 1:
            raise ValueError(f"Duplicate applicability contract: {tool_id}")
        return matches[0] if matches else None

    def _list_reusable_tools(self) -> dict[str, Any]:
        result = super()._list_reusable_tools()
        if result.get("returncode") != 0:
            return result
        payload = json.loads(result["output"])
        for tool in payload.get("tools", []):
            contract = self._contract_for(tool["tool_id"])
            if contract:
                tool["applicability"] = {
                    "condition": contract["condition"],
                    "check": contract["precheck_command"],
                    "on_failed_check": contract["failure_guidance"],
                }
        result = dict(result)
        result["output"] = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        return result

    def _run_reusable_tool(self, payload: str, *, cwd: str = "") -> dict[str, Any]:
        try:
            request = ReusableToolInvocationRequest.model_validate_json(payload)
            contract = self._contract_for(request.tool_id)
        except Exception as exc:
            return self._failure(f"applicability contract failed: {exc}")
        if contract is None:
            return super()._run_reusable_tool(payload, cwd=cwd)
        check = contract["precheck_command"]
        if not isinstance(check, str) or not check.strip():
            return self._failure("applicability contract has no precheck command")
        result = DockerEnvironment.execute(self, {"command": check}, cwd=cwd, timeout=20)
        returncode = result.get("returncode")
        if returncode != 0:
            return {
                "output": (f"reusable tool {request.tool_id} blocked by applicability precheck "
                           f"(returncode={returncode}).\n"
                           f"{contract['failure_guidance']}\n"
                           f"Check output: {str(result.get('output', ''))[:1000]}\n"),
                "returncode": 2,
                "exception_info": "",
                "extra": {"tool_reuse": {"applicability_precheck_failed": True,
                                         "tool_id": request.tool_id,
                                         "precheck_returncode": returncode,
                                         "ran_reusable_tool": False}},
            }
        return super()._run_reusable_tool(payload, cwd=cwd)
