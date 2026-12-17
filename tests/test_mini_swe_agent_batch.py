import json
from pathlib import Path
import subprocess

import pytest
from typer.testing import CliRunner

from tool_reuse.cli import app
from tool_reuse.mini_swe_agent import batch
from tool_reuse.mini_swe_agent.runs import (
    SwebenchSingleRunConfig,
    mark_prepared_swebench_single_skipped,
    prepare_swebench_single_run,
)


def test_read_instance_ids_ignores_comments_and_blank_lines(tmp_path) -> None:
    path = tmp_path / "instances.txt"
    path.write_text(
        """
# comment
sqlfluff__sqlfluff-1625

marshmallow-code__marshmallow-1343  # inline comment
""",
        encoding="utf-8",
    )

    assert batch.read_instance_ids(path) == [
        "sqlfluff__sqlfluff-1625",
        "marshmallow-code__marshmallow-1343",
    ]


def test_cli_run_swebench_batch_dry_run(monkeypatch, tmp_path) -> None:
    instances_file = tmp_path / "instances.txt"
    exposure_path = tmp_path / "exposures.jsonl"
    instances_file.write_text(
        "sqlfluff__sqlfluff-1625\nmarshmallow-code__marshmallow-1343\n",
        encoding="utf-8",
    )
    exposure_path.write_text("", encoding="utf-8")

    monkeypatch.setattr(
        batch,
        "load_swebench_instances_by_id",
        lambda subset, split, ids: {instance_id: {"instance_id": instance_id} for instance_id in ids},
    )
    monkeypatch.setattr(
        batch,
        "get_swebench_image",
        lambda instance, docker_image_prefix=None: f"registry.example.com/{instance['instance_id']}:latest",
    )

    result = CliRunner().invoke(
        app,
        [
            "run-swebench-batch",
            "--instances-file",
            str(instances_file),
            "--runs-dir",
            str(tmp_path / "runs"),
            "--run-id-prefix",
            "pilot",
            "--step-limit",
            "2",
            "--prepull-workers",
            "3",
            "--reusable-tools",
            str(exposure_path),
            "--dry-run",
        ],
    )

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["batch_id"] == "pilot"
    assert payload["dry_run"] is True
    assert payload["pre_pull_workers"] == 3
    assert payload["run_workers"] == 1
    assert payload["reusable_tools_path"] == exposure_path.as_posix()
    assert payload["counts"] == {"planned": 2}
    assert payload["results"][0]["run_id"] == "pilot-001-sqlfluff__sqlfluff-1625"
    assert payload["results"][1]["run_id"] == "pilot-002-marshmallow-code__marshmallow-1343"
    assert not (tmp_path / "runs").exists()


def test_prepull_docker_image_reports_failed_pull(monkeypatch) -> None:
    calls = []

    def fake_run(command, capture_output, text, timeout):
        calls.append(command)
        if command[:3] == ["docker", "image", "inspect"]:
            return subprocess.CompletedProcess(command, 1, "", "not found")
        return subprocess.CompletedProcess(command, 1, "", "pull failed")

    monkeypatch.setattr(subprocess, "run", fake_run)

    result = batch.prepull_docker_image("registry.example.com/example:latest", timeout=10)

    assert result.status == "failed"
    assert result.returncode == 1
    assert "pull failed" in result.output
    assert calls == [
        ["docker", "image", "inspect", "registry.example.com/example:latest"],
        ["docker", "pull", "registry.example.com/example:latest"],
    ]


def test_docker_command_timeout_decodes_bytes_output(monkeypatch) -> None:
    def fake_run(command, capture_output, text, timeout):
        raise subprocess.TimeoutExpired(
            cmd=command,
            timeout=timeout,
            output=b"stdout bytes",
            stderr=b"stderr bytes",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    result = batch._run_docker_command(["docker", "pull", "registry.example.com/a:latest"], timeout=1)

    assert result.returncode is None
    assert "Timed out after 1s" in result.output
    assert "stdout bytes" in result.output
    assert "stderr bytes" in result.output


def test_prepull_docker_images_deduplicates_images(monkeypatch) -> None:
    calls = []

    def fake_prepull(image, timeout):
        calls.append((image, timeout))
        return batch.DockerPullResult(image=image, status="cached")

    monkeypatch.setattr(batch, "prepull_docker_image", fake_prepull)

    result = batch.prepull_docker_images(
        [
            {"image": "registry.example.com/a:latest"},
            {"image": "registry.example.com/a:latest"},
            {"image": "registry.example.com/b:latest"},
        ],
        timeout=7,
        workers=2,
    )

    assert set(result) == {"registry.example.com/a:latest", "registry.example.com/b:latest"}
    assert sorted(calls) == [
        ("registry.example.com/a:latest", 7),
        ("registry.example.com/b:latest", 7),
    ]


def test_prepull_docker_images_rejects_invalid_workers() -> None:
    with pytest.raises(ValueError, match="prepull-workers"):
        batch.prepull_docker_images([{"image": "registry.example.com/a:latest"}], workers=0)


def test_docker_image_prefix_is_passed_to_single_run_config() -> None:
    config = batch.SwebenchBatchRunConfig(
        docker_image_prefix="registry.example.com",
        reusable_tools=Path("exposures.jsonl"),
        extra_configs=("agent.mode=test",),
    )

    single = batch._single_run_config(config, "sqlfluff__sqlfluff-1625")

    assert single.extra_configs == (
        "agent.mode=test",
        "environment.tool_reuse_docker_image_prefix=registry.example.com",
    )
    assert single.reusable_tools == Path("exposures.jsonl")


def test_mark_prepared_swebench_single_skipped_writes_metadata(tmp_path) -> None:
    prepared = prepare_swebench_single_run(
        SwebenchSingleRunConfig(instance="sqlfluff__sqlfluff-1625"),
        runs_dir=tmp_path,
        run_id="skipped",
    )

    mark_prepared_swebench_single_skipped(prepared, error="pull failed")

    payload = json.loads(prepared.metadata_path.read_text(encoding="utf-8"))
    assert payload["status"] == "skipped"
    assert payload["error"] == "pull failed"
    assert payload["tool_record_count"] == 0
    assert payload["tool_skip_count"] == 0
    assert payload["tool_invocation_count"] == 0
    assert prepared.tools_path.exists()
    assert prepared.skips_path.exists()
    assert prepared.tool_invocations_path.exists()
