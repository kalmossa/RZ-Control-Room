"""LiteLLM contre un faux fournisseur, en vrai HTTP : le format des appels d'outils est là où ça casse."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from mcp import Client

from rzcr import agents
from rzcr.llm import LiteLLMBrain
from rzcr.mcp_server import server

pytestmark = pytest.mark.usefixtures("ground")

CLAIM = {
    "true_result": "fighter1", "wrong_places": [], "confidence": 0.8, "summary": "La carte et les fiches concordent.",
    "evidence": [{"tool": "read_bout", "fact": "les trois sources concordent"}],
}  # fmt: skip


class Provider(BaseHTTPRequestHandler):
    requests: list[dict] = []  # noqa: RUF012

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        self.requests.append(body)
        name, arguments = ("submit", CLAIM) if len(self.requests) > 1 else ("read_bout", {"bout_id": 1})
        call = {"id": f"call_{len(self.requests)}", "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)}}  # fmt: skip
        answer = {
            "id": "x", "object": "chat.completion", "created": 0, "model": body["model"],
            "choices": [{"index": 0, "finish_reason": "tool_calls",
                         "message": {"role": "assistant", "content": None, "tool_calls": [call]}}],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 50, "total_tokens": 1050},
        }  # fmt: skip
        data = json.dumps(answer).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


@pytest.fixture
def provider(monkeypatch):
    Provider.requests = []
    http = HTTPServer(("127.0.0.1", 0), Provider)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setenv("OPENAI_API_BASE", f"http://127.0.0.1:{http.server_port}/v1")
    monkeypatch.setattr(agents.settings(), "investigator_model", "openai/gpt-4o-mini")
    yield Provider
    http.shutdown()


async def test_a_full_investigation_over_http(provider):
    async with Client(server) as tools:
        claim, step = await agents.investigate(LiteLLMBrain(), tools, 1, ["contradiction"])
    assert claim.true_result == "fighter1"
    assert [c["tool"] for c in step.tool_calls] == ["read_bout"]
    assert (step.tokens_in, step.tokens_out) == (2000, 100)
    assert step.cost_usd > 0
    second = provider.requests[1]["messages"]
    assert second[-1]["role"] == "tool" and second[-1]["tool_call_id"] == "call_1"
    assert '"bout_id"' in second[-1]["content"]
