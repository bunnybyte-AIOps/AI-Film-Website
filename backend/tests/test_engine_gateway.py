import pytest
from fastapi import HTTPException

from app.api.engine_routes import (
    _require_service_url,
    _safe_result_path,
    _unwrap,
    get_engine_capabilities,
)
from app.core.config import settings


def test_moneyprinter_result_path_is_limited_to_its_task_files():
    result = _safe_result_path(
        "moneyprinterturbo",
        "https://mpt.example",
        "task-1",
        {"videos": ["https://mpt.example/tasks/task-1/final.mp4"]},
    )

    assert result == "/tasks/task-1/final.mp4"


@pytest.mark.parametrize(
    "candidate",
    [
        "https://attacker.example/video.mp4",
        "https://mpt.example/storage/private.mp4",
        "javascript:alert(1)",
    ],
)
def test_moneyprinter_rejects_untrusted_result_urls(candidate):
    with pytest.raises(HTTPException) as exc_info:
        _safe_result_path(
            "moneyprinterturbo",
            "https://mpt.example",
            "task-1",
            {"videos": [candidate]},
        )

    assert exc_info.value.status_code == 502


def test_unwrap_supports_engine_task_state_envelopes():
    state = {"id": "task-1", "status": "completed"}

    assert _unwrap({"state": state}) == state
    assert _unwrap({"data": state}) == state


def test_engine_is_not_configured_without_service_token(monkeypatch):
    monkeypatch.setattr(settings, "MONEYPRINTERTURBO_URL", "https://mpt.example")
    monkeypatch.setattr(settings, "MONEYPRINTERTURBO_API_KEY", None)

    with pytest.raises(HTTPException) as exc_info:
        _require_service_url("moneyprinterturbo")

    assert exc_info.value.status_code == 503


def test_capabilities_do_not_expose_unprotected_engine_services(monkeypatch):
    for engine_id in ("moneyprinterturbo", "agnes", "shortdeck", "narratoai"):
        monkeypatch.setattr(settings, {
            "moneyprinterturbo": "MONEYPRINTERTURBO_URL",
            "agnes": "AGNES_VIDEO_URL",
            "shortdeck": "SHORTDECK_URL",
            "narratoai": "NARRATOAI_BRIDGE_URL",
        }[engine_id], "https://engine.example")
        monkeypatch.setattr(settings, {
            "moneyprinterturbo": "MONEYPRINTERTURBO_API_KEY",
            "agnes": "AGNES_SERVICE_TOKEN",
            "shortdeck": "SHORTDECK_SERVICE_TOKEN",
            "narratoai": "NARRATOAI_BRIDGE_TOKEN",
        }[engine_id], None)

    capabilities = get_engine_capabilities()

    assert not any(engine["configured"] for engine in capabilities["engines"])
