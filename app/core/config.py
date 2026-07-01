import os
from dotenv import load_dotenv

load_dotenv()


def get_bool_env(key: str, default: bool = False) -> bool:
    value = os.getenv(key)

    if value is None:
        return default

    return value.strip().lower() in ("true", "1", "yes", "y", "on")


def get_int_env(key: str, default: int) -> int:
    value = os.getenv(key)

    if value is None or value.strip() == "":
        return default

    try:
        return int(value)
    except ValueError:
        raise RuntimeError(f"{key} must be a valid integer.")


def get_float_env(key: str, default: float) -> float:
    value = os.getenv(key)

    if value is None or value.strip() == "":
        return default

    try:
        return float(value)
    except ValueError:
        raise RuntimeError(f"{key} must be a valid number.")


def get_list_env(key: str, default: str) -> list[str]:
    value = os.getenv(key, default)

    return [
        item.strip()
        for item in value.split(",")
        if item.strip()
    ]


class Settings:
    ENV = os.getenv("ENV", "development").strip().lower()

    MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
    MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "orvion_db")

    SECRET_KEY = os.getenv("SECRET_KEY")
    ALGORITHM = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES = get_int_env(
        "ACCESS_TOKEN_EXPIRE_MINUTES",
        60,
    )

    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", REDIS_URL)
    CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", REDIS_URL)

    CACHE_ENABLED = get_bool_env("CACHE_ENABLED", True)
    CACHE_DEFAULT_TTL = get_int_env("CACHE_DEFAULT_TTL", 300)

    DASHBOARD_CACHE_TTL = get_int_env("DASHBOARD_CACHE_TTL", 300)
    INSIGHTS_CACHE_TTL = get_int_env("INSIGHTS_CACHE_TTL", 21600)
    LEADERBOARD_CACHE_TTL = get_int_env("LEADERBOARD_CACHE_TTL", 600)
    LEVEL_MAP_CACHE_TTL = get_int_env("LEVEL_MAP_CACHE_TTL", 600)

    LLM_PROVIDER = os.getenv("LLM_PROVIDER", "claude").strip().lower()

    CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY")
    CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-20250514")

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-pro")

    LLM_MAX_TOKENS = get_int_env("LLM_MAX_TOKENS", 1200)
    LLM_TEMPERATURE = get_float_env("LLM_TEMPERATURE", 0.2)

    ALLOWED_ORIGINS = get_list_env(
        "ALLOWED_ORIGINS",
        "http://localhost:3000,http://localhost:5173",
    )

    FORCE_HTTPS = get_bool_env("FORCE_HTTPS", False)
    AUTH_RATE_LIMIT = os.getenv("AUTH_RATE_LIMIT", "10/minute")

    def validate(self):
        if not self.SECRET_KEY:
            raise RuntimeError("SECRET_KEY environment variable is required.")

        if self.ENV == "production" and self.SECRET_KEY == "mysecretkey":
            raise RuntimeError(
                "SECRET_KEY cannot be the default value in production."
            )

        if self.ENV == "production" and len(self.SECRET_KEY) < 32:
            raise RuntimeError(
                "SECRET_KEY must be at least 32 characters in production."
            )

        if self.ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
            raise RuntimeError(
                "ACCESS_TOKEN_EXPIRE_MINUTES must be greater than 0."
            )

        if self.LLM_MAX_TOKENS <= 0:
            raise RuntimeError("LLM_MAX_TOKENS must be greater than 0.")

        if not 0 <= self.LLM_TEMPERATURE <= 2:
            raise RuntimeError("LLM_TEMPERATURE must be between 0 and 2.")


settings = Settings()
settings.validate()