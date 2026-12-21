"""Backend-only Google Gemini API adapter with deterministic fallback."""

import logging

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


async def generate_risk_narrative(prompt_context: str) -> tuple[str | None, str]:
    """Generate a concise human-readable risk narrative using Gemini if configured.

    Never alters numeric scores. Returns (narrative_or_none, ai_mode_used).
    """
    settings = get_settings()
    if not settings.is_gemini_configured:
        return None, "deterministic_fallback"

    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "You are a concise financial fraud analyst assistant for TrustLoop. "
                            "Summarize the following structured, evidence-based risk findings in 2-3 clear sentences. "
                            "Do NOT invent any facts, do NOT claim any account is externally verified, and do NOT state "
                            "that a pattern alone proves fraud.\n\n"
                            f"{prompt_context}"
                        )
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 220,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                endpoint,
                params={"key": settings.gemini_api_key},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            candidates = data.get("candidates") or []
            if candidates:
                parts = (candidates[0].get("content") or {}).get("parts") or []
                text = " ".join(p.get("text", "") for p in parts).strip()
                if text:
                    return text, "gemini_api"
    except Exception as exc:
        logger.warning("Gemini API call failed (%s); falling back to deterministic summary.", exc.__class__.__name__)

    return None, "deterministic_fallback"
