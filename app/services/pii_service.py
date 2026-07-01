import re


EMAIL_PATTERN = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
PHONE_PATTERN = r"\+?\d[\d\s\-]{7,}\d"


def sanitize_llm_context(data):
    if isinstance(data, dict):
        return {
            key: sanitize_llm_context(value)
            for key, value in data.items()
            if key.lower() not in {
                "email",
                "name",
                "phone",
                "contact",
                "address",
            }
        }

    if isinstance(data, list):
        return [sanitize_llm_context(item) for item in data]

    if isinstance(data, str):
        cleaned = re.sub(EMAIL_PATTERN, "[REDACTED_EMAIL]", data)
        cleaned = re.sub(PHONE_PATTERN, "[REDACTED_PHONE]", cleaned)
        return cleaned

    return data