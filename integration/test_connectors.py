"""Explicit add-on tests. Use a disposable pgvector database with CG_TEST_PG."""

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from app.config import Settings
from app.telemetry import Telemetry
from app.validation import CASES, check
from app.workflow import Assistant


def test_pgvector_reference(tmp_path):
    dsn = os.environ.get("CG_TEST_PG")
    if not dsn:
        pytest.skip("Set CG_TEST_PG to a disposable pgvector database")
    engine = Assistant(Settings(tmp_path, postgres=dsn))
    for row in CASES:
        result = check(engine, row)
        assert result["passed"], result
    idx = engine.index
    for doc in idx.docs:
        if doc.roles == ("hr",):
            assert doc.id not in idx.pg.search("employee", idx.vec[doc.id])
            assert doc.id in idx.pg.search("hr", idx.vec[doc.id])


def test_bedrock_sdk_contract(tmp_path, monkeypatch):
    from botocore.stub import ANY, Stubber

    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "unit-test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "unit-test")
    cfg = Settings(
        tmp_path,
        provider="bedrock",
        model="amazon.nova-lite-v1:0",
        guardrail="abcd123456",
        version="1",
    )
    engine = Assistant(cfg)
    stub = Stubber(engine.model.aws)
    expected = {
        "modelId": cfg.model,
        "messages": ANY,
        "system": ANY,
        "inferenceConfig": ANY,
        "guardrailConfig": {"guardrailIdentifier": cfg.guardrail, "guardrailVersion": "1"},
    }
    policy = engine.index.docs[0]
    msg = json.dumps({"source_id": policy.id, "answer": policy.text})

    def response(reason):
        return {
            "output": {"message": {"role": "assistant", "content": [{"text": msg}]}},
            "stopReason": reason,
            "usage": {"inputTokens": 23, "outputTokens": 25, "totalTokens": 48},
            "metrics": {"latencyMs": 42},
        }

    with stub:
        stub.add_response("converse", response("end_turn"), expected)
        stub.add_response("converse", response("guardrail_intervened"), expected)
        assert engine.run("employee", "annual leave")["answer"] == policy.text
        assert engine.run("employee", "annual leave")["reason"] == "model_guardrail"
        stub.assert_no_pending_responses()


def test_otlp_loopback_export(monkeypatch):
    monkeypatch.setenv("OTEL_TRACES_SAMPLER", "always_on")
    monkeypatch.delenv("OTEL_TRACES_SAMPLER_ARG", raising=False)
    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1")
    monkeypatch.setenv("no_proxy", "localhost,127.0.0.1")
    captured = []

    class Receive(BaseHTTPRequestHandler):
        def do_POST(self):
            captured.append(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(200)
            self.end_headers()

    with HTTPServer(("127.0.0.1", 0), Receive) as receiver:
        thread = Thread(target=receiver.serve_forever, daemon=True)
        thread.start()
        try:
            telemetry = Telemetry(f"http://127.0.0.1:{receiver.server_port}/v1/traces")
            telemetry.record(
                "test-trace",
                "answered",
                [{"name": "Example", "status": "passed", "ms": 0.1, "detail": "not-for-export"}],
            )
            telemetry.close()
        finally:
            receiver.shutdown()
            thread.join(5)
    assert (
        len(captured) == 1 and b"test-trace" in captured[0] and b"not-for-export" not in captured[0]
    )
