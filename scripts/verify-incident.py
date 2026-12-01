"""Run from a Kubernetes pod with access to the four lab Services."""

import json
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


def api(service, path, **params):
    suffix = "?" + urlencode(params) if params else ""
    with urlopen(f"http://{service}{path}{suffix}", timeout=5) as response:
        return json.load(response)["data"]


def wait_for(check, description, timeout=100):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except (URLError, TimeoutError):
            pass
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {description}")


def rules_loaded():
    data = api("lab-loki:3100", "/prometheus/api/v1/rules")
    return any(
        rule["name"] == "LabIncidentErrors"
        for group in data["groups"]
        for rule in group["rules"]
    )


def incident_lines(start):
    streams = api(
        "lab-loki:3100",
        "/loki/api/v1/query_range",
        query='{app="lab-incident"} |= "ERROR"',
        start=start,
        limit=20,
    )["result"]
    return sorted(item for stream in streams for item in stream["values"])


def alert_firing():
    alerts = api("lab-loki:3100", "/prometheus/api/v1/alerts")["alerts"]
    return any(
        alert["labels"]["alertname"] == "LabIncidentErrors"
        and alert["state"] == "firing"
        for alert in alerts
    )


def counter():
    rows = api(
        "lab-prometheus:9090",
        "/api/v1/query",
        query='sum(lab_incident_requests_total{status="503"})',
    )["result"]
    return int(float(rows[0]["value"][1])) if rows else 0


def prometheus_ready(since):
    rows = api(
        "lab-prometheus:9090",
        "/api/v1/query",
        query='timestamp(up{job="lab-incident"} == 1)',
    )["result"]
    return bool(rows and float(rows[0]["value"][1]) >= since)


def main():
    wait_for(rules_loaded, "Loki rule")
    wait_for(lambda: not alert_firing(), "the previous alert to clear")
    since = time.time()
    wait_for(lambda: prometheus_ready(since), "a fresh Prometheus scrape")
    before = counter()
    start = time.time_ns()
    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print("Test start (UTC):", started_at)
    for number in range(1, 7):
        try:
            urlopen("http://lab-incident:8080/simulate", timeout=5).close()
        except HTTPError as error:
            if error.code == 503:
                print(f"Request {number}: HTTP 503")
                error.close()
                continue
            raise
        raise RuntimeError("Expected HTTP 503")
    wait_for(alert_firing, "LabIncidentErrors to fire", timeout=55)
    print("Loki alert LabIncidentErrors: firing")
    lines = wait_for(
        lambda: (values if len(values := incident_lines(start)) >= 6 else None),
        "six log entries",
    )
    print(f"Loki query returned {len(lines)} ERROR entries")
    for timestamp, line in (lines[0], lines[-1]):
        stamp = datetime.fromtimestamp(int(timestamp) / 1e9, timezone.utc)
        print(stamp.isoformat(timespec="milliseconds"), line.rstrip())
    count = wait_for(
        lambda: (value if (value := counter() - before) >= 6 else None),
        "Prometheus counter increment",
    )
    print(f"Prometheus HTTP 503 counter delta: {count}")
    trend = api(
        "lab-prometheus:9090",
        "/api/v1/query",
        query='sum(increase(lab_incident_requests_total{status="503"}[2m]))',
    )["result"]
    plotted = float(trend[0]["value"][1]) if trend else 0
    if plotted <= 0:
        raise RuntimeError("The dashboard query did not show an increase")
    print("Prometheus dashboard increase(): positive")


if __name__ == "__main__":
    main()
