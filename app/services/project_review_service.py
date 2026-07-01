import json
import logging

import httpx
from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)


async def review_project_with_gemini(project_data: dict):
    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Gemini API key is not configured.",
        )

    github_url = project_data.get("github_url", "")
    project_id = project_data.get("project_id", "")

    prompt = f"""You are a senior software engineer reviewing a student project submission.

Project ID: {project_id}
GitHub URL: {github_url}

Based on the GitHub repository URL provided, evaluate the project and return a JSON review.
Consider: code structure, README quality, use of best practices, project complexity, and completeness.

Return ONLY valid JSON in exactly this format, no extra text:
{{
  "score": <integer 0-100>,
  "strengths": ["strength 1", "strength 2"],
  "weaknesses": ["weakness 1", "weakness 2"],
  "suggestions": ["suggestion 1", "suggestion 2"]
}}"""

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.GEMINI_MODEL}:generateContent"
        f"?key={settings.GEMINI_API_KEY}"
    )

    payload = {
        "contents": [
            {
                "parts": [{"text": prompt}]
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 1000,
            "responseMimeType": "application/json",
        },
    }

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(url, json=payload)

        response.raise_for_status()

        data = response.json()

        text = (
            data["candidates"][0]["content"]["parts"][0]["text"]
        )

        # Strip markdown fences if Gemini wraps in ```json ... ```
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("```")[1]
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
            cleaned = cleaned.strip()

        result = json.loads(cleaned)

        # Normalise — ensure all expected keys exist
        return {
            "score": int(result.get("score", 70)),
            "strengths": result.get("strengths", []),
            "weaknesses": result.get("weaknesses", []),
            "suggestions": result.get("suggestions", []),
        }

    except (json.JSONDecodeError, KeyError, IndexError) as error:
        logger.warning(f"Gemini returned unexpected format: {error}")
        # Return a sensible fallback instead of crashing the submission
        return {
            "score": 70,
            "strengths": ["Project submitted successfully"],
            "weaknesses": ["Could not analyse repository automatically"],
            "suggestions": ["Ensure your GitHub repo is public for AI review"],
        }

    except httpx.HTTPStatusError as error:
        logger.exception(
            f"Gemini API error: {error.response.status_code} {error.response.text}"
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini review service failed.",
        )

    except httpx.HTTPError as error:
        logger.exception(f"Gemini request failed: {error}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini review service failed.",
        )