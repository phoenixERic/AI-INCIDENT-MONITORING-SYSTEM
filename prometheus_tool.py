"""
prometheus_tool.py — A simple function to ask Prometheus a question.

This is the agent's only window into the real system. It can't see your
app directly — it has to query Prometheus, just like a human opening a
dashboard would.

PROMETHEUS_URL is read from an environment variable so this works both
ways: "http://localhost:9090" when running the agent directly on your
machine, or "http://prometheus:9090" when running inside Docker
(Docker's internal DNS resolves "prometheus" to that service's container).
"""

import os
import requests

PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://localhost:9090")


def query_prometheus(promql_query: str):
    """
    Run a PromQL query and return the result values.
    Returns an empty list if nothing matched or Prometheus is unreachable.
    """
    try:
        response = requests.get(
            f"{PROMETHEUS_URL}/api/v1/query",
            params={"query": promql_query},
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()
        return data["data"]["result"]
    except requests.exceptions.RequestException as e:
        return {"error": str(e)}


# A few ready-made queries matching the metrics you already have,
# so the agent doesn't need to write raw PromQL itself.
QUERIES = {
    "error_rate": 'sum(rate(http_requests_total{status=~"5.."}[1m]))',
    "request_count": "sum(http_requests_total)",
    "avg_latency": "rate(http_request_duration_seconds_sum[1m]) "
                    "/ rate(http_request_duration_seconds_count[1m])",
}


if __name__ == "__main__":
    # Quick manual test: run this file directly to see what Prometheus returns.
    for name, q in QUERIES.items():
        print(f"\n{name}: {q}")
        print(query_prometheus(q))
