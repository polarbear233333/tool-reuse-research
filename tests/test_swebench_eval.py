import json
import sys

import pytest

from tool_reuse.swebench_eval import build_swebench_eval_command, read_prediction_instance_ids


def test_build_swebench_eval_command_uses_prediction_instance_ids(tmp_path) -> None:
    predictions = tmp_path / "predictions.jsonl"
    predictions.write_text(
        "\n".join(
            [
                json.dumps({"instance_id": "a__a-1", "model_patch": "diff", "model_name_or_path": "m"}),
                json.dumps({"instance_id": "b__b-2", "model_patch": "diff", "model_name_or_path": "m"}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    command = build_swebench_eval_command(
        predictions_path=predictions,
        dataset_name="princeton-nlp/SWE-bench_Lite",
        run_id="eval",
        max_workers=3,
        split="dev",
        extra_args=("--timeout", "60"),
    )

    assert command[:3] == [sys.executable, "-m", "swebench.harness.run_evaluation"]
    assert "--dataset_name" in command
    assert "princeton-nlp/SWE-bench_Lite" in command
    assert "--predictions_path" in command
    assert predictions.as_posix() in command
    assert "--max_workers" in command
    assert "3" in command
    assert "--split" in command
    assert "dev" in command
    assert command[command.index("--instance_ids") + 1 : command.index("--timeout")] == ["a__a-1", "b__b-2"]


def test_read_prediction_instance_ids_rejects_missing_instance(tmp_path) -> None:
    predictions = tmp_path / "predictions.jsonl"
    predictions.write_text(json.dumps({"model_patch": "diff"}) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Missing instance_id"):
        read_prediction_instance_ids(predictions)
