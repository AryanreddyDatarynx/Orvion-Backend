import json
import logging

import httpx
from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)

CLAUDE_API_URL = "https://api.anthropic.com/v1/messages"


def _extract_json_text(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}") + 1

        if start == -1 or end == 0:
            raise

        return json.loads(text[start:end])


async def call_claude_for_recommendations(context: dict):
    if not settings.CLAUDE_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Claude API key is not configured.",
        )

    prompt = {
        "instruction": (
            "You are an education analytics assistant. Analyze the student learning "
            "context and return valid JSON only. Do not include markdown, prose, "
            "or explanations outside JSON."
        ),
        "required_output_schema": {
            "weak_areas": [
                {
                    "topic": "string",
                    "reason": "string",
                    "priority": "low | medium | high",
                }
            ],
            "strengths": [
                {
                    "topic": "string",
                    "reason": "string",
                }
            ],
            "next_actions": [
                "string"
            ],
            "readiness_level": "Starter | Beginner | Intermediate | Advanced",
            "confidence_score": 0,
        },
        "student_context": context,
    }

    headers = {
        "x-api-key": settings.CLAUDE_API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    payload = {
        "model": settings.CLAUDE_MODEL,
        "max_tokens": settings.LLM_MAX_TOKENS,
        "temperature": settings.LLM_TEMPERATURE,
        "messages": [
            {
                "role": "user",
                "content": json.dumps(prompt),
            }
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                CLAUDE_API_URL,
                headers=headers,
                json=payload,
            )

        response.raise_for_status()

        data = response.json()
        text = data["content"][0]["text"]

        result = _extract_json_text(text)

        return {
            "weak_areas": result.get("weak_areas", []),
            "strengths": result.get("strengths", []),
            "next_actions": result.get("next_actions", []),
            "readiness_level": result.get("readiness_level", "Starter"),
            "confidence_score": float(result.get("confidence_score", 0)),
        }

    except json.JSONDecodeError:
        logger.exception("Claude returned invalid JSON")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Claude returned invalid recommendation format.",
        )

    except httpx.HTTPStatusError as error:
        logger.exception(
            f"Claude API status error: {error.response.status_code} {error.response.text}"
        )

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Claude recommendation service failed.",
        )

    except httpx.HTTPError as error:
        logger.exception(f"Claude API request failed: {error}")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Claude recommendation service failed.",
        )