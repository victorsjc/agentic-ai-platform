# app/observability/otel.py
"""OTel TracerProvider + MeterProvider factory — initialized once at startup."""
from __future__ import annotations

import os

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.semconv.resource import ResourceAttributes


def setup_otel(service_name: str, endpoint: str | None = None) -> None:
    """
    Initializes TracerProvider and MeterProvider with OTLP gRPC exporters.
    Must be called once during application startup before any spans are created.
    """
    endpoint = endpoint or os.getenv(
        "OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317"
    )

    resource = Resource.create(
        {
            ResourceAttributes.SERVICE_NAME: service_name,
            ResourceAttributes.SERVICE_VERSION: os.getenv("APP_VERSION", "1.0.0"),
            "deployment.environment": os.getenv("ENVIRONMENT", "local"),
        }
    )

    # ── Tracer ────────────────────────────────────────────────────────────────
    span_exporter = OTLPSpanExporter(endpoint=endpoint, insecure=True)
    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(BatchSpanProcessor(span_exporter))
    trace.set_tracer_provider(tracer_provider)

    # ── Meter ─────────────────────────────────────────────────────────────────
    metric_exporter = OTLPMetricExporter(endpoint=endpoint, insecure=True)
    meter_provider = MeterProvider(
        resource=resource,
        metric_readers=[PeriodicExportingMetricReader(metric_exporter)],
    )
    metrics.set_meter_provider(meter_provider)


def get_tracer(name: str = "agent") -> trace.Tracer:
    """Returns a named tracer from the global provider."""
    return trace.get_tracer(name)


def get_meter(name: str = "agent") -> metrics.Meter:
    """Returns a named meter from the global provider."""
    return metrics.get_meter(name)
