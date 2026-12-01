import logging
from time import perf_counter

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.responses import Response

log = logging.getLogger("uvicorn.error")
requests = Counter(
    "user_service_requests", "HTTP requests", ("method", "route", "status")
)
latency = Histogram("user_service_request_seconds", "HTTP duration", ("route",))


def register(app):
    @app.get("/metrics", include_in_schema=False)
    async def metrics():
        return Response(
            generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST}
        )

    @app.middleware("http")
    async def observe(request, call_next):
        start = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            if request.url.path != "/metrics":
                route = getattr(request.scope.get("route"), "path", "unmatched")
                elapsed = perf_counter() - start
                requests.labels(request.method, route, str(status)).inc()
                latency.labels(route).observe(elapsed)
                log.info(
                    "method=%s route=%s status=%s duration_ms=%.1f",
                    request.method,
                    route,
                    status,
                    elapsed * 1000,
                )
