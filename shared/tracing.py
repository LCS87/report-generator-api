import logging
import os

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.botocore import BotocoreInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

logger = logging.getLogger("tracing")

_configured = False


def configure_tracing(service_name: str, engine=None) -> bool:
    """Liga tracing OTLP quando OTEL_EXPORTER_OTLP_ENDPOINT está definido.

    Desligado por padrão (testes e ambientes sem coletor). Retorna True se ligou.
    """
    global _configured
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").rstrip("/")
    if _configured or not endpoint:
        return False

    exporter_endpoint = (
        endpoint if endpoint.endswith("/v1/traces") else f"{endpoint}/v1/traces"
    )
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=exporter_endpoint)))
    trace.set_tracer_provider(provider)

    RedisInstrumentor().instrument()
    BotocoreInstrumentor().instrument()
    if engine is not None:
        SQLAlchemyInstrumentor().instrument(engine=engine)

    _configured = True
    logger.info(
        "tracing habilitado",
        extra={"service_name": service_name, "endpoint": exporter_endpoint},
    )
    return True
