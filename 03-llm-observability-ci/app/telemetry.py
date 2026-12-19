import os

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SimpleSpanProcessor,
)
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

memory_exporter = InMemorySpanExporter()


def setup_telemetry(service_name: str = "llm-observability-demo") -> TracerProvider:
    otel_mode = os.getenv("OTEL_MODE", "memory").lower()
    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)

    if otel_mode == "otlp":
        endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:3000/api/public/otel")
        exporter = OTLPSpanExporter(endpoint=endpoint)
        provider.add_span_processor(BatchSpanProcessor(exporter))
    else:
        provider.add_span_processor(SimpleSpanProcessor(memory_exporter))

    trace.set_tracer_provider(provider)
    return provider
