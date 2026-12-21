"""Optional OpenTelemetry pipeline. No prompts, model text, tool parameters or PII."""


class Telemetry:
    def __init__(self, endpoint):
        self.provider = None
        if endpoint:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
            from opentelemetry.sdk.resources import Resource
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import BatchSpanProcessor

            self.provider = TracerProvider(resource=Resource.create({"service.name": "policydesk"}))
            self.provider.add_span_processor(
                BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, timeout=3))
            )
            self.tracer = self.provider.get_tracer("policydesk.workflow")

    def record(self, trace, decision, steps):
        if self.provider:
            with self.tracer.start_as_current_span("workspace.question") as span:
                span.set_attribute("request.id", trace)
                span.set_attribute("decision", decision)
                for step in steps:
                    span.add_event(step["name"], {"status": step["status"], "elapsed.ms": step["ms"]})

    def close(self):
        if self.provider:
            self.provider.shutdown()
