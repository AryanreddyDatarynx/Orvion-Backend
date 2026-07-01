import logging

from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)


async def generate_llm_recommendations(context: dict):
    provider = settings.LLM_PROVIDER

    if provider == "claude":
        from app.services.claude_service import (
            call_claude_for_recommendations,
        )

        return await call_claude_for_recommendations(context)

    if provider == "gemini":
        from app.services.gemini_service import (
            call_gemini_for_recommendations,
        )

        return await call_gemini_for_recommendations(context)

    logger.error(f"Unsupported LLM provider: {provider}")

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Unsupported LLM provider configured.",
    )