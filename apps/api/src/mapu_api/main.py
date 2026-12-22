import json
import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from mapu_api.api.v1.health import ops_router
from mapu_api.api.v1.health import router as health_router
from mapu_api.core.config import settings
from mapu_api.core.errors import (
    AppError,
    app_error_handler,
    error_payload,
    unhandled_error_handler,
    validation_error_handler,
)
from mapu_api.core.metrics import ops_metrics
from mapu_api.modules.access_control.router import router as access_router
from mapu_api.modules.assignments.router import router as assignments_router
from mapu_api.modules.audit.router import router as audit_router
from mapu_api.modules.consent.router import router as consent_router
from mapu_api.modules.gappa.router import router as gappa_router
from mapu_api.modules.geospatial.router import router as geospatial_router
from mapu_api.modules.governance.router import router as governance_router
from mapu_api.modules.identity.router import auth_router, users_router
from mapu_api.modules.imports.router import router as imports_router
from mapu_api.modules.intelligence.router import router as intelligence_router
from mapu_api.modules.organisation.router import router as org_router
from mapu_api.modules.questionnaires.router import router as questionnaires_router
from mapu_api.modules.reports.router import router as reports_router
from mapu_api.modules.research_summaries.router import router as research_summaries_router
from mapu_api.modules.surveys.router import router as surveys_router

MAX_REQUEST_BODY_BYTES = 1_048_576  # 1 MiB

logger = logging.getLogger("mapu_api.access")

_enable_docs = settings.environment == "development"
app = FastAPI(
    title="mapU API",
    version="0.5.0",
    docs_url="/docs" if _enable_docs else None,
    redoc_url="/redoc" if _enable_docs else None,
    openapi_url="/openapi.json" if _enable_docs else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.cors_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "Idempotency-Key"],
)


@app.middleware("http")
async def security_and_observability_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid4())
    request.state.request_id = request_id
    started = time.perf_counter()

    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > MAX_REQUEST_BODY_BYTES:
        response = JSONResponse(
            status_code=413,
            content=error_payload(
                "PAYLOAD_TOO_LARGE",
                f"Request body exceeds maximum allowed size ({MAX_REQUEST_BODY_BYTES} bytes).",
                request_id,
            ),
        )
    else:
        response = await call_next(request)

    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    ops_metrics.record_http(request.url.path, response.status_code, elapsed_ms)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    response.headers.setdefault(
        "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
    )
    if request.url.path.startswith("/api/v1/"):
        response.headers.setdefault("Cache-Control", "no-store")

    # Structured metadata-only access log (never logs query strings, cookies, tokens, or bodies)
    logger.info(
        json.dumps(
            {
                "event": "http_request",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "latency_ms": elapsed_ms,
            }
        )
    )
    return response


app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(Exception, unhandled_error_handler)

app.include_router(health_router, prefix="/api")
app.include_router(ops_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(access_router, prefix="/api/v1")
app.include_router(org_router, prefix="/api/v1")
app.include_router(questionnaires_router, prefix="/api/v1")
app.include_router(assignments_router, prefix="/api/v1")
app.include_router(consent_router, prefix="/api/v1")
app.include_router(surveys_router, prefix="/api/v1")
app.include_router(audit_router, prefix="/api/v1")
app.include_router(intelligence_router, prefix="/api/v1")
app.include_router(reports_router, prefix="/api/v1")
app.include_router(research_summaries_router, prefix="/api/v1")
app.include_router(gappa_router, prefix="/api/v1")
app.include_router(geospatial_router, prefix="/api/v1")
app.include_router(governance_router, prefix="/api/v1")
app.include_router(imports_router, prefix="/api/v1")
