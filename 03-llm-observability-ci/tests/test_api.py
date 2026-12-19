import os

os.environ["OTEL_MODE"] = "memory"

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.telemetry import memory_exporter


@pytest.fixture(autouse=True)
def clear_spans() -> None:
    memory_exporter.clear()


@pytest.mark.asyncio
async def test_health() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/health")

    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_ask_creates_otel_span(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.main.call_llm", lambda prompt: ("hello back", 12, 6))

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post("/ask", json={"query": "hello"})

    assert res.status_code == 200
    body = res.json()
    assert body["answer"] == "hello back"
    assert body["input_tokens"] == 12
    assert body["output_tokens"] == 6

    spans = memory_exporter.get_finished_spans()
    llm_spans = [s for s in spans if s.name == "llm_generation"]
    assert len(llm_spans) == 1

    attrs = llm_spans[0].attributes or {}
    assert attrs.get("gen_ai.provider.name") == "vllm"
    assert attrs.get("gen_ai.request.model") == "Qwen/Qwen2.5-7B-Instruct"
    assert attrs.get("gen_ai.usage.input_tokens") == 12
    assert attrs.get("gen_ai.usage.output_tokens") == 6
