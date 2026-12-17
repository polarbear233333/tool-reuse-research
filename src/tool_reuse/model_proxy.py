from __future__ import annotations

import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_ALLOWED_MODEL = "gpt-5-mini"
DEFAULT_TARGET_BASE_URL = "http://127.0.0.1:4141/v1"


def _normalize_base_url(url: str) -> str:
    return url.rstrip("/")


def _model_is_allowed(model: str, allowed_models: set[str]) -> bool:
    return model in allowed_models or model.split("/", 1)[-1] in allowed_models


def _filter_models_response(payload: bytes, allowed_models: set[str]) -> bytes:
    data = json.loads(payload)
    if isinstance(data, dict) and isinstance(data.get("data"), list):
        data["data"] = [
            model
            for model in data["data"]
            if isinstance(model, dict)
            and isinstance(model.get("id"), str)
            and _model_is_allowed(model["id"], allowed_models)
        ]
    return json.dumps(data).encode("utf-8")


def _error_payload(message: str) -> bytes:
    return json.dumps({"error": {"message": message}}).encode("utf-8")


class ModelProxyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    target_base_url = DEFAULT_TARGET_BASE_URL
    allowed_models = {DEFAULT_ALLOWED_MODEL}
    upstream_api_key: str | None = None
    disable_thinking = False

    def do_GET(self) -> None:
        if self.path == "/v1/models":
            self._proxy_request(filter_models=True)
            return
        self._send_json(404, _error_payload("unsupported endpoint"))

    def do_POST(self) -> None:
        if self.path not in {"/v1/chat/completions", "/v1/responses"}:
            self._send_json(404, _error_payload("unsupported endpoint"))
            return

        body = self._read_body()
        try:
            request_data: dict[str, Any] = json.loads(body or b"{}")
        except json.JSONDecodeError:
            self._send_json(400, _error_payload("invalid JSON body"))
            return

        model = request_data.get("model")
        if not isinstance(model, str) or not _model_is_allowed(model, self.allowed_models):
            allowed = ", ".join(sorted(self.allowed_models))
            self._send_json(403, _error_payload(f"model not allowed; allowed models: {allowed}"))
            return

        if self.disable_thinking:
            request_data["thinking"] = {"type": "disabled"}
            body = json.dumps(request_data).encode("utf-8")
        self._proxy_request(body=body)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("content-length", "0"))
        return self.rfile.read(length) if length else b""

    def _proxy_request(self, *, body: bytes | None = None, filter_models: bool = False) -> None:
        target_url = f"{_normalize_base_url(self.target_base_url)}{self.path.removeprefix('/v1')}"
        headers = {
            key: value
            for key, value in self.headers.items()
            if key.lower()
            not in {"host", "content-length", "connection", "accept-encoding", "authorization"}
        }
        if self.upstream_api_key:
            headers["Authorization"] = f"Bearer {self.upstream_api_key}"
        request = Request(target_url, data=body, headers=headers, method=self.command)

        try:
            with urlopen(request, timeout=120) as response:
                payload = response.read()
                if filter_models:
                    payload = _filter_models_response(payload, self.allowed_models)
                self._send_response(response.status, payload, response.headers.get_content_type())
        except HTTPError as exc:
            self._send_response(exc.code, exc.read(), exc.headers.get_content_type())
        except URLError as exc:
            self._send_json(502, _error_payload(f"upstream request failed: {exc.reason}"))

    def _send_json(self, status: int, payload: bytes) -> None:
        self._send_response(status, payload, "application/json")

    def _send_response(self, status: int, payload: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("content-type", content_type)
        self.send_header("content-length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: Any) -> None:
        sys.stderr.write("%s - %s\n" % (self.log_date_time_string(), format % args))


def serve_model_proxy(
    *,
    host: str,
    port: int,
    target_base_url: str,
    allowed_models: set[str],
    upstream_api_key: str | None = None,
    disable_thinking: bool = False,
) -> None:
    server = create_model_proxy_server(
        host=host,
        port=port,
        target_base_url=target_base_url,
        allowed_models=allowed_models,
        upstream_api_key=upstream_api_key,
        disable_thinking=disable_thinking,
    )
    print(
        f"Serving model proxy on http://{host}:{port}/v1 -> {target_base_url}; "
        f"allowed models: {', '.join(sorted(allowed_models))}",
        flush=True,
    )
    server.serve_forever()


def create_model_proxy_server(
    *,
    host: str,
    port: int,
    target_base_url: str,
    allowed_models: set[str],
    upstream_api_key: str | None = None,
    disable_thinking: bool = False,
) -> ThreadingHTTPServer:
    handler = type(
        "ConfiguredModelProxyHandler",
        (ModelProxyHandler,),
        {
            "target_base_url": _normalize_base_url(target_base_url),
            "allowed_models": allowed_models,
            "upstream_api_key": upstream_api_key,
            "disable_thinking": disable_thinking,
        },
    )
    return ThreadingHTTPServer((host, port), handler)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Serve an OpenAI-compatible model allowlist proxy.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4142)
    parser.add_argument("--target-base-url", default=DEFAULT_TARGET_BASE_URL)
    parser.add_argument("--allow-model", action="append", default=[DEFAULT_ALLOWED_MODEL])
    parser.add_argument(
        "--upstream-api-key-env",
        help="Read the upstream bearer token from this environment variable.",
    )
    parser.add_argument(
        "--disable-thinking",
        action="store_true",
        help="Inject thinking.type=disabled into chat completion requests.",
    )
    args = parser.parse_args(argv)

    upstream_api_key = None
    if args.upstream_api_key_env:
        upstream_api_key = os.environ.get(args.upstream_api_key_env)
        if not upstream_api_key:
            parser.error(f"environment variable {args.upstream_api_key_env} is not set")

    serve_model_proxy(
        host=args.host,
        port=args.port,
        target_base_url=args.target_base_url,
        allowed_models=set(args.allow_model),
        upstream_api_key=upstream_api_key,
        disable_thinking=args.disable_thinking,
    )


if __name__ == "__main__":
    main()
