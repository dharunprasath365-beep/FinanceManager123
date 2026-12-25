"""FinanceManager FastAPI application entry point."""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.rate_limit import MemoryRateLimiter

settings = get_settings()
api_limiter = MemoryRateLimiter(settings.api_rate_limit_per_minute, 60)

app = FastAPI(
    title="FinanceManager API",
    description=(
        "Private admin-only loan and weekly collection management system. "
        "Business endpoints require an administrator session; only the "
        "health probe and controlled sign-in/OAuth callback routes are public."
    ),
    version=__version__,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    debug=settings.debug,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "Idempotency-Key"],
)

register_exception_handlers(app)
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.middleware("http")
async def rate_limit_requests(request: Request, call_next):
    """Coarse per-IP API limiter; login has an additional targeted guard."""

    path = request.url.path
    if path.startswith(settings.api_v1_prefix) and not path.endswith("/health"):
        ip = request.client.host if request.client else "unknown"
        allowed, retry_after = api_limiter.hit(ip)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "code": "rate_limited",
                        "message": "Too many requests. Please try again later.",
                        "details": {"retry_after": retry_after},
                    }
                },
            )
    return await call_next(request)


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {"name": "FinanceManager API", "version": __version__, "docs": "/docs"}
