from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from pydantic import BaseModel

from app.telemetry import setup_telemetry

setup_telemetry()
tracer = trace.get_tracer(__name__)

app = FastAPI(title="LLM Observability & CI Demo")
FastAPIInstrumentor.instrument_app(app, excluded_urls="health")


class AskRequest(BaseModel):
    query: str


class AskResponse(BaseModel):
    answer: str
    input_tokens: int
    output_tokens: int


def call_llm(prompt: str) -> tuple[str, int, int]:
    """Stub LLM call — replace with vLLM/OpenAI client in production."""
    answer = f"Mocked response for: {prompt}"
    input_tokens = max(1, len(prompt.split()))
    output_tokens = max(1, len(answer.split()))
    return answer, input_tokens, output_tokens


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
async def ask(payload: AskRequest) -> AskResponse:
    with tracer.start_as_current_span("llm_generation") as span:
        span.set_attribute("gen_ai.operation.name", "chat")
        span.set_attribute("gen_ai.provider.name", "vllm")
        span.set_attribute("gen_ai.request.model", "Qwen/Qwen2.5-7B-Instruct")

        answer, input_tokens, output_tokens = call_llm(payload.query)

        span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
        span.set_attribute("gen_ai.usage.output_tokens", output_tokens)

    return AskResponse(
        answer=answer,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )
