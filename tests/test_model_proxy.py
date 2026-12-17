import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from tool_reuse.model_proxy import create_model_proxy_server, _filter_models_response, _model_is_allowed


def test_model_is_allowed_accepts_plain_model() -> None:
    assert _model_is_allowed("gpt-5-mini", {"gpt-5-mini"})


def test_model_is_allowed_accepts_provider_prefixed_model() -> None:
    assert _model_is_allowed("openai/gpt-5-mini", {"gpt-5-mini"})


def test_model_is_allowed_rejects_other_model() -> None:
    assert not _model_is_allowed("gpt-5.4", {"gpt-5-mini"})


def test_filter_models_response_returns_only_allowed_models() -> None:
    payload = json.dumps(
        {
            "object": "list",
            "data": [
                {"id": "gpt-5-mini", "object": "model"},
                {"id": "gpt-5.4", "object": "model"},
            ],
        }
    ).encode("utf-8")

    filtered = json.loads(_filter_models_response(payload, {"gpt-5-mini"}))

    assert [model["id"] for model in filtered["data"]] == ["gpt-5-mini"]


class FakeUpstreamHandler(BaseHTTPRequestHandler):
    last_authorization: str | None = None
    last_body: dict | None = None

    def do_GET(self) -> None:
        payload = json.dumps(
            {
                "object": "list",
                "data": [
                    {"id": "gpt-5-mini", "object": "model"},
                    {"id": "gpt-5.4", "object": "model"},
                ],
            }
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self) -> None:
        length = int(self.headers.get("content-length", "0"))
        body = self.rfile.read(length)
        type(self).last_authorization = self.headers.get("authorization")
        type(self).last_body = json.loads(body)
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        return


def _start_server(server: ThreadingHTTPServer) -> None:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()


def test_proxy_filters_models_and_rejects_disallowed_model() -> None:
    upstream = ThreadingHTTPServer(("127.0.0.1", 0), FakeUpstreamHandler)
    proxy = create_model_proxy_server(
        host="127.0.0.1",
        port=0,
        target_base_url=f"http://127.0.0.1:{upstream.server_address[1]}/v1",
        allowed_models={"gpt-5-mini"},
    )
    _start_server(upstream)
    _start_server(proxy)

    models = json.loads(urlopen(f"http://127.0.0.1:{proxy.server_address[1]}/v1/models").read())
    assert [model["id"] for model in models["data"]] == ["gpt-5-mini"]

    request = Request(
        f"http://127.0.0.1:{proxy.server_address[1]}/v1/chat/completions",
        data=json.dumps({"model": "gpt-5.4"}).encode("utf-8"),
        headers={"content-type": "application/json"},
        method="POST",
    )
    try:
        urlopen(request)
    except HTTPError as exc:
        assert exc.code == 403
    else:
        raise AssertionError("disallowed model was not rejected")

    upstream.shutdown()
    proxy.shutdown()


def test_proxy_injects_upstream_key_and_disables_thinking() -> None:
    upstream = ThreadingHTTPServer(("127.0.0.1", 0), FakeUpstreamHandler)
    proxy = create_model_proxy_server(
        host="127.0.0.1",
        port=0,
        target_base_url=f"http://127.0.0.1:{upstream.server_address[1]}/v1",
        allowed_models={"deepseek-flash"},
        upstream_api_key="secret-upstream-key",
        disable_thinking=True,
    )
    _start_server(upstream)
    _start_server(proxy)

    request = Request(
        f"http://127.0.0.1:{proxy.server_address[1]}/v1/chat/completions",
        data=json.dumps(
            {"model": "deepseek-flash", "messages": [{"role": "user", "content": "hi"}]}
        ).encode("utf-8"),
        headers={"content-type": "application/json", "authorization": "Bearer dummy"},
        method="POST",
    )
    json.loads(urlopen(request).read())

    assert FakeUpstreamHandler.last_authorization == "Bearer secret-upstream-key"
    assert FakeUpstreamHandler.last_body["thinking"] == {"type": "disabled"}

    upstream.shutdown()
    proxy.shutdown()
