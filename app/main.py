from contextlib import asynccontextmanager
import logging
import logging.config

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi import _rate_limit_exceeded_handler

from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.lessons import router as lesson_router
from app.api.test import router as tests_router
from app.api.interview import router as interviews_router
from app.api.projects import router as projects_router
from app.api.notifications import router as notifications_router
from app.api.activity import router as activity_router
from app.api.health import router as health_router
from app.api.recommendations import router as recommendations_router

from app.core.config import settings
from app.core.limiter import limiter
from app.core.redis import redis_cache
from app.core.mongodb import connect_mongo, close_mongo
from app.middleware.logging_middleware import RequestLoggingMiddleware


LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {
            "format": "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "default",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "uvicorn": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "uvicorn.error": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "uvicorn.access": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "motor": {
            "level": "WARNING",
        },
        "pymongo": {
            "level": "WARNING",
        },
    },
}


logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await connect_mongo()
        logger.info("MongoDB connected successfully")

        await redis_cache.connect()
        logger.info("Redis connected successfully")

        yield

    finally:
        await redis_cache.disconnect()
        await close_mongo()
        logger.info("Application shutdown completed")


app = FastAPI(
    title="Orvion Backend",
    version="1.0.0",
    lifespan=lifespan,
)

# SlowAPI rate limiter setup
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# Enable HTTPS redirect only in production when FORCE_HTTPS=true
if settings.FORCE_HTTPS:
    app.add_middleware(HTTPSRedirectMiddleware)

app.add_middleware(RequestLoggingMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled error: {exc}")

    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": "Something went wrong. Please try again later.",
        },
    )


app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(lesson_router)
app.include_router(tests_router)
app.include_router(interviews_router)
app.include_router(projects_router)
app.include_router(notifications_router)
app.include_router(activity_router)
app.include_router(health_router)
app.include_router(recommendations_router)