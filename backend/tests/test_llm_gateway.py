import httpx
import pytest

from app.adapters.llm import LLMGateway, LLMUnavailableError
from app.core.config import get_settings


async def test_provider_failure_with_key_raises_503_not_canned_fallback(monkeypatch):
    """With a key set, a Gemini timeout/5xx must surface as a retryable 503, never the dev canned fallback."""
    settings = get_settings()
    monkeypatch.setattr(settings, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(settings, "ALLOW_STRUCTURED_LOCAL_FALLBACK", True)

    async def boom(self, *args, **kwargs):
        raise httpx.ReadTimeout("")

    monkeypatch.setattr(LLMGateway, "_call_gemini", boom)

    with pytest.raises(LLMUnavailableError) as exc:
        await LLMGateway().generate_json(
            None, user_id=None, feature="chat_discovery", system_prompt="s", user_payload={}
        )
    assert exc.value.status_code == 503
