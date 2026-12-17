DOCKER_IMAGE_PREFIX_ENV = "TOOL_REUSE_DOCKER_IMAGE_PREFIX"

_DOCKER_HUB_PREFIXES = ("docker.io/", "index.docker.io/")


def normalize_docker_image_prefix(prefix: str) -> str:
    prefix = prefix.strip()
    for scheme in ("https://", "http://"):
        if prefix.startswith(scheme):
            prefix = prefix.removeprefix(scheme)
            break
    prefix = prefix.rstrip("/")
    if prefix.endswith("/v2"):
        prefix = prefix.removesuffix("/v2").rstrip("/")
    return prefix


def rewrite_docker_image(image: str, prefix: str) -> str:
    prefix = normalize_docker_image_prefix(prefix)
    if not prefix:
        return image

    for docker_hub_prefix in _DOCKER_HUB_PREFIXES:
        if image.startswith(docker_hub_prefix):
            return f"{prefix}/{image.removeprefix(docker_hub_prefix)}"

    first = image.split("/", 1)[0]
    if "." in first or ":" in first:
        return image

    return f"{prefix}/{image}"
