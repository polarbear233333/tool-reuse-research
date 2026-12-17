"""Agent-requested repository search with separately logged runtime recovery."""
import json
import re
import shlex
import time
from pathlib import Path
from typing import Any

from tool_reuse.mini_swe_agent.environment import ToolReuseDockerEnvironment, ToolReuseDockerEnvironmentConfig
from tool_reuse.mini_swe_agent.registration import extract_heredoc_payload


class AutonomousSearchConfig(ToolReuseDockerEnvironmentConfig):
    search_arm: str = "A"
    search_script_path: str = ""
    search_log_path: str = ""
    search_max_files: int = 8
    search_max_lines: int = 12


class AutonomousSearchEnvironment(ToolReuseDockerEnvironment):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(config_class=AutonomousSearchConfig, **kwargs)
        self._search_results: dict[str, dict] = {}
        self._search_serial = 0

    def execute(self, action: dict, cwd: str = "", *, timeout: int | None = None) -> dict[str, Any]:
        command = action.get("command", "")
        request = extract_heredoc_payload(command, command_name="repo_search")
        if request is not None:
            return self._search(request, cwd)
        request = extract_heredoc_payload(command, command_name="repo_search_expand")
        if request is not None:
            return self._expand(request)
        return super().execute(action, cwd=cwd, timeout=timeout)

    def _search(self, payload: str, cwd: str) -> dict[str, Any]:
        self._log("model_requested_search", raw_payload=payload[:3000])
        if self.config.search_arm == "A":
            return self._fail("repo_search is unavailable in arm A")
        try:
            request = json.loads(payload)
            pattern = request["pattern"]
            paths = request.get("paths", ["."])
            fixed = request.get("fixed", False)
            if not isinstance(pattern, str) or not pattern or len(pattern) > 300:
                raise ValueError("pattern must be a nonempty string of at most 300 characters")
            if not isinstance(paths, list) or not paths or len(paths) > 6 or any(not isinstance(p, str) or not p or p.startswith("-") or "\x00" in p for p in paths):
                raise ValueError("paths must contain 1–6 nonempty repository paths")
            if not isinstance(fixed, bool):
                raise ValueError("fixed must be boolean")
        except (ValueError, KeyError, TypeError) as exc:
            self._log("invalid_search_request", error=str(exc))
            return self._fail(f"invalid repo_search request: {exc}")

        args = (["-F"] if fixed else []) + ["-n", pattern, *paths]
        check = super().execute({"command": "command -v rg >/dev/null 2>&1"}, cwd=cwd, timeout=10)
        rg_available = check.get("returncode") == 0
        if rg_available:
            backend = "rg"
            reason = "rg_available"
            command = "rg " + " ".join(shlex.quote(x) for x in args)
        elif self.config.search_arm in ("B", "D"):
            backend = "stable_python_search" if self.config.search_arm == "B" else "learned_python_fallback"
            reason = "stable_search_backend" if self.config.search_arm == "B" else "rg_missing_in_target_environment"
            code = Path(self.config.search_script_path).read_text(encoding="utf-8")
            command = "/opt/miniconda3/envs/testbed/bin/python - " + " ".join(shlex.quote(x) for x in args) + " <<'REPO_SEARCH_CODE'\n" + code + "\nREPO_SEARCH_CODE"
            if self.config.search_arm == "D":
                self._log("system_fallback", reason=reason)
        else:
            backend = "rg_unavailable"
            reason = "rg_missing_in_target_environment"
            self._log("search_backend_unavailable", reason=reason)
            return self._json({"status": "error", "reason": reason, "backend": backend,
                               "message": "rg is unavailable in this repository environment."}, returncode=1)

        started = time.monotonic()
        result = super().execute({"command": command}, cwd=cwd, timeout=90)
        raw = str(result.get("output", ""))
        code = result.get("returncode")
        lines = raw.splitlines()
        file_counts: dict[str, int] = {}
        for line in lines:
            match = re.match(r"^(.*?):([0-9]+):", line)
            if match:
                file_counts[match.group(1)] = file_counts.get(match.group(1), 0) + 1
        self._search_serial += 1
        search_id = f"s{self._search_serial}"
        self._search_results[search_id] = {"lines": lines, "files": file_counts}
        candidates = sorted(file_counts.items(), key=lambda x: (-x[1], x[0]))[:self.config.search_max_files]
        response = {"search_id": search_id, "status": "ok" if code == 0 else "no_match" if code == 1 else "error",
                    "backend": backend, "reason": reason, "total_matches": len(lines),
                    "candidate_files": [{"path": p, "matches": count} for p, count in candidates],
                    "candidate_files_truncated": len(file_counts) > len(candidates),
                    "next": "repo_search_expand with search_id and file for selected lines"}
        if code not in (0, 1):
            response["error_excerpt"] = raw[-600:]
        self._log("search_result", search_id=search_id, backend=backend, reason=reason,
                  result_returncode=code, total_matches=len(lines), candidate_files=len(file_counts),
                  seconds=round(time.monotonic() - started, 3))
        return self._json(response, returncode=0 if code in (0, 1) else 1)

    def _expand(self, payload: str) -> dict[str, Any]:
        self._log("model_requested_expand", raw_payload=payload[:1000])
        try:
            request = json.loads(payload)
            search_id = request["search_id"]
            file = request["file"]
            if search_id not in self._search_results or file not in self._search_results[search_id]["files"]:
                raise ValueError("unknown search_id or file")
        except (ValueError, KeyError, TypeError) as exc:
            self._log("invalid_expand_request", error=str(exc))
            return self._fail(f"invalid repo_search_expand request: {exc}")
        matches = [line for line in self._search_results[search_id]["lines"] if line.startswith(file + ":")]
        shown = matches[:self.config.search_max_lines]
        self._log("expand_result", search_id=search_id, file=file, shown_lines=len(shown), total_lines=len(matches))
        return self._json({"search_id": search_id, "file": file, "total_lines": len(matches),
                           "lines": shown, "truncated": len(matches) > len(shown)})

    def _log(self, event: str, **details: Any) -> None:
        if not self.config.search_log_path:
            return
        path = Path(self.config.search_log_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"event": event, "arm": self.config.search_arm,
                                     "task_id": self.config.tool_reuse_task_id, **details}, ensure_ascii=False) + "\n")

    @staticmethod
    def _json(data: dict, returncode: int = 0) -> dict[str, Any]:
        return {"output": json.dumps(data, ensure_ascii=False) + "\n", "returncode": returncode, "exception_info": ""}

    @staticmethod
    def _fail(message: str) -> dict[str, Any]:
        return {"output": message + "\n", "returncode": 1, "exception_info": ""}
