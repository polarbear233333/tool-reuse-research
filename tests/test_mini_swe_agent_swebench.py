from tool_reuse.mini_swe_agent.swebench import tool_reuse_context_from_swebench_instance


def test_tool_reuse_context_from_swebench_instance_uses_real_instance_fields() -> None:
    context = tool_reuse_context_from_swebench_instance(
        {
            "instance_id": "marshmallow-code__marshmallow-1343",
            "repo": "marshmallow-code/marshmallow",
        }
    )

    assert context == {
        "tool_reuse_task_id": "marshmallow-code__marshmallow-1343",
        "tool_reuse_repo": "marshmallow-code/marshmallow",
    }
