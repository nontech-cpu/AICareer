import json
import logging
import time
from typing import Any, Dict, Optional

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import AIUsageLog, PromptTemplate

logger = logging.getLogger("llm_gateway")


class LLMNotConfiguredError(RuntimeError):
    pass


class LLMUnavailableError(HTTPException):
    """Provider failed (timeout/5xx/bad JSON). Surfaces as a retryable 503; nothing is committed for the request."""

    def __init__(self) -> None:
        super().__init__(status_code=503, detail="The AI is busy right now. Please try again in a few seconds.")


def _parse_json_lenient(raw_text: str) -> Dict[str, Any]:
    """Strip optional markdown code fences cleanly without brittle regexes and parse JSON."""
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        first_nl = cleaned.find("\n")
        if first_nl != -1:
            cleaned = cleaned[first_nl + 1 :]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Expected top-level JSON object from LLM")
    return parsed


class LLMGateway:
    async def get_system_prompt(self, db: AsyncSession, prompt_key: str) -> str:
        res = await db.execute(select(PromptTemplate).where(PromptTemplate.prompt_key == prompt_key))
        row = res.scalar_one_or_none()
        if not row:
            raise RuntimeError(f"Prompt template '{prompt_key}' is missing from database. Run load_knowledge.")
        return row.system_prompt

    async def generate_json(
        self,
        db: AsyncSession,
        *,
        user_id: Optional[str],
        feature: str,
        system_prompt: str,
        user_payload: Dict[str, Any],
        use_reasoning: bool = False,
    ) -> Optional[Dict[str, Any]]:
        settings = get_settings()
        if not settings.LLM_API_KEY:
            if settings.ALLOW_STRUCTURED_LOCAL_FALLBACK and settings.APP_ENV != "production":
                return None
            raise LLMNotConfiguredError("LLM_API_KEY is required when structured local fallback is disabled.")

        model = settings.LLM_REASONING_MODEL if use_reasoning else settings.LLM_FAST_MODEL
        started = time.perf_counter()
        prompt_text = json.dumps(user_payload, ensure_ascii=False)
        provider = settings.LLM_PROVIDER.lower().strip()

        candidate_models = [model]
        if settings.LLM_REASONING_MODEL and settings.LLM_REASONING_MODEL != model:
            candidate_models.append(settings.LLM_REASONING_MODEL)
        else:
            candidate_models.append(model)

        per_attempt_timeout = min(settings.LLM_TIMEOUT_SECONDS, 30 if use_reasoning else 20)
        parsed: Optional[Dict[str, Any]] = None
        pt = ct = 0
        used_model = model
        last_exc: Optional[Exception] = None

        for attempt_model in candidate_models:
            try:
                if provider == "gemini":
                    parsed, pt, ct = await self._call_gemini(
                        settings.LLM_API_KEY, attempt_model, system_prompt, prompt_text, per_attempt_timeout
                    )
                elif provider in {"openai", "openai_compatible"}:
                    base_url = settings.LLM_BASE_URL.rstrip("/") if settings.LLM_BASE_URL else "https://api.openai.com/v1"
                    parsed, pt, ct = await self._call_openai_compatible(
                        settings.LLM_API_KEY, base_url, attempt_model, system_prompt, prompt_text, per_attempt_timeout
                    )
                else:
                    raise ValueError(f"Unsupported LLM_PROVIDER: {settings.LLM_PROVIDER}")
                used_model = attempt_model
                break
            except (httpx.HTTPError, json.JSONDecodeError, KeyError, IndexError, ValueError) as exc:
                last_exc = exc
                logger.warning("LLM attempt on %s failed (%r); trying fallback/retry if available", attempt_model, exc)

        if parsed is None:
            # Local fallback is only for "no key configured". With a key, a provider failure must not be
            # disguised as canned output (it silently ended discovery interviews), so surface a retryable 503.
            logger.warning("All LLM attempts failed for %s (%r)", feature, last_exc)
            raise LLMUnavailableError() from last_exc

        latency_ms = int((time.perf_counter() - started) * 1000)
        db.add(
            AIUsageLog(
                user_id=user_id,
                feature=feature,
                provider=provider,
                model=used_model,
                prompt_tokens=pt,
                completion_tokens=ct,
                latency_ms=latency_ms,
            )
        )
        await db.flush()
        return parsed

    async def _call_gemini(
        self, api_key: str, model: str, system_prompt: str, user_text: str, timeout: int
    ) -> tuple[Dict[str, Any], int, int]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                url,
                headers={"x-goog-api-key": api_key},  # header, not ?key=, so the key never lands in error logs
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_text}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
                },
            )
            resp.raise_for_status()
            data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        usage = data.get("usageMetadata", {})
        return _parse_json_lenient(text), int(usage.get("promptTokenCount", 0)), int(usage.get("candidatesTokenCount", 0))

    async def _call_openai_compatible(
        self, api_key: str, base_url: str, model: str, system_prompt: str, user_text: str, timeout: int
    ) -> tuple[Dict[str, Any], int, int]:
        url = f"{base_url}/chat/completions"
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "response_format": {"type": "json_object"},
                    "temperature": 0.2,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_text},
                    ],
                },
            )
            resp.raise_for_status()
            data = resp.json()
        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        return _parse_json_lenient(content), int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0))
