from tool_reuse.mini_swe_agent.docker_image import (
    normalize_docker_image_prefix,
    rewrite_docker_image,
)


def test_normalize_docker_image_prefix_accepts_registry_url() -> None:
    assert normalize_docker_image_prefix("https://registry.example.com/v2/") == "registry.example.com"


def test_rewrite_docker_image_rewrites_docker_hub_image() -> None:
    image = "docker.io/swebench/sweb.eval.x86_64.sqlfluff_1776_sqlfluff-1625:latest"

    assert (
        rewrite_docker_image(image, "registry.example.com")
        == "registry.example.com/swebench/sweb.eval.x86_64.sqlfluff_1776_sqlfluff-1625:latest"
    )


def test_rewrite_docker_image_rewrites_short_hub_image() -> None:
    image = "swebench/sweb.eval.x86_64.sqlfluff_1776_sqlfluff-1625:latest"

    assert (
        rewrite_docker_image(image, "docker.1ms.run")
        == "docker.1ms.run/swebench/sweb.eval.x86_64.sqlfluff_1776_sqlfluff-1625:latest"
    )


def test_rewrite_docker_image_leaves_other_registries_unchanged() -> None:
    image = "ghcr.io/example/project:latest"

    assert rewrite_docker_image(image, "registry.example.com") == image
