"""
simple_app.py — A tiny API with a few endpoints, plus simple functions
to simulate common problems: slow response, server error, DB failure, CPU spike.

Run:
    uvicorn simple_app:app --reload

Test:
    curl http://localhost:8000/orders/1
    curl http://localhost:8000/orders/1?break_as=latency
    curl http://localhost:8000/orders/1?break_as=error
    curl http://localhost:8000/orders/1?break_as=db_failure
    curl http://localhost:8000/orders/1?break_as=cpu_spike
"""
import time
import random
from fastapi import FastAPI, HTTPException

# --- Prometheus: exposes a /metrics endpoint Prometheus can read directly ---
from prometheus_fastapi_instrumentator import Instrumentator

# --- OpenTelemetry: traces each request automatically ---
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

app = FastAPI()

# 1. Set up tracing. For now traces just print to the console — simplest
#    possible setup, no extra services needed to see them working.
trace.set_tracer_provider(TracerProvider())
trace.get_tracer_provider().add_span_processor(
    BatchSpanProcessor(ConsoleSpanExporter())
)
tracer = trace.get_tracer(__name__)

# 2. Turn on auto-tracing for every request this app receives.
FastAPIInstrumentor.instrument_app(app)

# 3. Turn on Prometheus metrics. This adds a "/metrics" endpoint automatically
#    that tracks request count, latency, and status codes per route.
Instrumentator().instrument(app).expose(app)


# ---------- simple functions to simulate problems ----------

def simulate_latency():
    """Pretend the server is slow (like a slow database or slow network call)."""
    delay = random.randint(5,15)  # seconds
    time.sleep(delay)
    return f"Responded slowly after {delay}s"


def simulate_error():
    """Pretend something crashed."""
    raise HTTPException(status_code=500, detail="Something went wrong")


def simulate_db_failure():
    """Pretend the database is unreachable."""
    raise HTTPException(status_code=503, detail="Database connection failed")


def simulate_cpu_spike():
    """Pretend heavy computation is happening (burns CPU for a few seconds)."""
    start = time.time()
    total = 0
    while time.time() - start < 3:
        total += 1
    return f"Did {total} loops of busywork"


# ---------- one place that decides what to do ----------

def maybe_break(break_as: str | None):
    if break_as is None:
        return None

    # Wrap the failure in a span so it's clearly labeled and easy to find
    # when looking at traces later.
    with tracer.start_as_current_span("simulated_problem") as span:
        span.set_attribute("problem_type", break_as)

        if break_as == "latency":
            return simulate_latency()
        if break_as == "error":
            simulate_error()
        if break_as == "db_failure":
            simulate_db_failure()
        if break_as == "cpu_spike":
            return simulate_cpu_spike()

    return None


# ---------- simple endpoints ----------

@app.get("/orders/{order_id}")
def get_order(order_id: int, break_as: str | None = None):
    note = maybe_break(break_as)
    return {"order_id": order_id, "status": "ok", "note": note}


@app.get("/payments/{payment_id}")
def get_payment(payment_id: int, break_as: str | None = None):
    note = maybe_break(break_as)
    return {"payment_id": payment_id, "status": "ok", "note": note}


@app.get("/users/{user_id}")
def get_user(user_id: int, break_as: str | None = None):
    note = maybe_break(break_as)
    return {"user_id": user_id, "status": "ok", "note": note}
