import json
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.main import health_check
from app.schemas.ai_schemas import IdeaRequest
from app.services.ai_providers import get_ai_provider
from app.services.deepseek_service import DeepSeekOrchestrator
from app.services.openai_service import OpenAIOrchestrator


@pytest.mark.parametrize(
    ("orchestrator_type", "endpoint", "provider", "key_setting"),
    [
        (
            DeepSeekOrchestrator,
            "https://api.deepseek.com/chat/completions",
            "DeepSeek",
            "DEEPSEEK_API_KEY",
        ),
        (
            OpenAIOrchestrator,
            "https://api.openai.com/v1/chat/completions",
            "OpenAI",
            "OPENAI_API_KEY",
        ),
    ],
)
def test_new_ai_providers_use_their_configured_chat_endpoint(
    orchestrator_type, endpoint, provider, key_setting, monkeypatch
):
    monkeypatch.setattr(settings, key_setting, "private-test-key")
    response = MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps(
        {"choices": [{"message": {"content": '{"concepts": []}'}}]}
    ).encode("utf-8")
    orchestrator = orchestrator_type()
    orchestrator.api_key = "private-test-key"
    orchestrator.model = "test-model"

    with patch(
        "app.services.openai_compatible_service.urllib.request.urlopen",
        return_value=response,
    ) as urlopen:
        result = orchestrator._call_gemini("Return JSON.", "Create concepts.")

    assert result == '{"concepts": []}'
    request = urlopen.call_args.args[0]
    assert request.full_url == endpoint
    assert request.get_header("Authorization") == "Bearer private-test-key"
    payload = json.loads(request.data)
    assert payload["model"] == "test-model"
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["messages"][0]["content"] == "Return JSON."


@pytest.mark.parametrize(
    ("provider", "key_setting"),
    [
        ("deepseek", "DEEPSEEK_API_KEY"),
        ("openai", "OPENAI_API_KEY"),
    ],
)
def test_new_ai_providers_require_a_server_api_key(provider, key_setting, monkeypatch):
    monkeypatch.setattr(settings, key_setting, None)

    with pytest.raises(HTTPException) as exc_info:
        get_ai_provider(provider)

    assert exc_info.value.status_code == 503


@pytest.mark.parametrize(
    ("provider", "key_setting", "expected_type"),
    [
        ("deepseek", "DEEPSEEK_API_KEY", DeepSeekOrchestrator),
        ("openai", "OPENAI_API_KEY", OpenAIOrchestrator),
    ],
)
def test_provider_factory_selects_new_adapter(
    provider, key_setting, expected_type, monkeypatch
):
    monkeypatch.setattr(settings, key_setting, "configured-test-key")

    assert isinstance(get_ai_provider(provider), expected_type)


@pytest.mark.parametrize("provider", ["deepseek", "openai"])
def test_idea_request_accepts_new_provider_ids(provider):
    request = IdeaRequest.model_validate(
        {
            "project_id": 1,
            "raw_idea": "A story about a city after the final train",
            "ai_provider": provider,
        }
    )

    assert request.ai_provider == provider


def test_health_does_not_expose_provider_configuration(monkeypatch):
    monkeypatch.setattr(settings, "DEEPSEEK_API_KEY", "deepseek-secret")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "openai-secret")

    health = health_check()

    assert health == {"status": "healthy"}
    assert "deepseek-secret" not in repr(health)
    assert "openai-secret" not in repr(health)
