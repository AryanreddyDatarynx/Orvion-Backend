import json
import logging

import httpx
from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)


def _extract_json_text(text: str) -> dict:
    try:
        return json.loads(text)

    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}") + 1

        if start == -1 or end == 0:
            raise

        return json.loads(text[start:end])


async def call_gemini_for_recommendations(context: dict):
    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Gemini API key is not configured.",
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

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.GEMINI_MODEL}:generateContent"
        f"?key={settings.GEMINI_API_KEY}"
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": json.dumps(prompt),
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": settings.LLM_TEMPERATURE,
            "maxOutputTokens": settings.LLM_MAX_TOKENS,
            "responseMimeType": "application/json",
        },
    }

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                url,
                json=payload,
            )

        response.raise_for_status()

        data = response.json()

        text = (
            data["candidates"][0]
            ["content"]["parts"][0]["text"]
        )

        result = _extract_json_text(text)

        return {
            "weak_areas": result.get("weak_areas", []),
            "strengths": result.get("strengths", []),
            "next_actions": result.get("next_actions", []),
            "readiness_level": result.get(
                "readiness_level",
                "Starter",
            ),
            "confidence_score": float(
                result.get("confidence_score", 0)
            ),
        }

    except json.JSONDecodeError:
        logger.exception("Gemini returned invalid JSON")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini returned invalid recommendation format.",
        )

    except httpx.HTTPStatusError as error:
        logger.exception(
            f"Gemini API status error: "
            f"{error.response.status_code} "
            f"{error.response.text}"
        )

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini recommendation service failed.",
        )

    except httpx.HTTPError as error:
        logger.exception(f"Gemini API request failed: {error}")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini recommendation service failed.",
        )