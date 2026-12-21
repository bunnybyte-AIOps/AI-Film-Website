from pathlib import Path
from tempfile import TemporaryDirectory

import asyncio
import json
import sqlite3

import httpx
import pytest
from fastapi import HTTPException
from unittest.mock import AsyncMock, patch

from app.api.engine_routes import (
    EngineJobRequest,
    _charge_engine_job,
    _refund_engine_job,
    _require_service_url,
    _safe_result_path,
    _unwrap,
    get_engine_capabilities,
)
from app.core.config import settings
from app.services import video_api_providers
from app.services.pricing_engine import calculate_video_engine_quote


def _billing_connection(balance):
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript(
        """
        CREATE TABLE user_credits (
            user_id INTEGER PRIMARY KEY,
            balance INTEGER NOT NULL,
            total_spent INTEGER NOT NULL DEFAULT 0,
            total_earned INTEGER NOT NULL DEFAULT 0,
            tier TEXT,
            referral_code TEXT
        );
        CREATE TABLE credit_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            tx_type TEXT,
            amount INTEGER,
            balance_after INTEGER,
            description TEXT,
            reference_id TEXT,
            model_id TEXT
        );
        CREATE TABLE engine_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER,
            user_id INTEGER,
            engine_id TEXT,
            status TEXT,
            prompt TEXT,
            message TEXT,
            credits_cost INTEGER,
            billing_detail TEXT,
            credits_refunded INTEGER NOT NULL DEFAULT 0
        );
        """
    )
    connection.execute(
        "INSERT INTO user_credits (user_id, balance) VALUES (7, ?)",
        (balance,),
    )
    connection.commit()
    return connection


def test_video_engine_quote_calculates_unit_and_base_fees():
    quote = calculate_video_engine_quote("moneyprinterturbo", 5)

    assert quote["duration_seconds"] == 5
    assert quote["unit_price"] == 1
    assert quote["base_fee"] == 2
    assert quote["total_xu"] == 7
    assert quote["formula_text"] == "1 xu/giây × 5 giây + 2 xu (video)"


def test_engine_job_charge_refund_is_idempotent():
    connection = _billing_connection(100)
    quote = calculate_video_engine_quote("runway", 5)

    with connection:
        job_id, balance = _charge_engine_job(
            connection, 3, 7, "runway", "A sufficiently long video prompt", quote
        )
    assert balance == 75

    with connection:
        refunded_balance = _refund_engine_job(connection, job_id, 7)
    assert refunded_balance == 100

    with connection:
        second_refund = _refund_engine_job(connection, job_id, 7)
    assert second_refund is None
    balance_row = connection.execute(
        "SELECT balance, total_spent FROM user_credits WHERE user_id = 7"
    ).fetchone()
    assert (balance_row["balance"], balance_row["total_spent"]) == (100, 0)
    assert connection.execute(
        "SELECT COUNT(*) FROM credit_transactions WHERE user_id = 7"
    ).fetchone()[0] == 2
    connection.close()


def test_engine_job_charge_rejects_insufficient_balance_atomically():
    connection = _billing_connection(4)
    quote = calculate_video_engine_quote("runway", 5)

    with pytest.raises(HTTPException) as exc_info:
        with connection:
            _charge_engine_job(
                connection, 3, 7, "runway", "A sufficiently long video prompt", quote
            )

    assert exc_info.value.status_code == 402
    assert connection.execute(
        "SELECT balance FROM user_credits WHERE user_id = 7"
    ).fetchone()[0] == 4
    assert connection.execute("SELECT COUNT(*) FROM engine_jobs").fetchone()[0] == 0
    connection.close()


@pytest.mark.parametrize(
    "aspect_ratio",
    ["9:16", "4:5", "3:4", "2:3", "1:1", "4:3", "3:2", "16:9", "2.39:1"],
)
def test_engine_job_accepts_common_aspect_ratios(aspect_ratio):
    request = EngineJobRequest(
        engine_id="replicate",
        prompt="A paper boat crossing a quiet lake",
        aspect_ratio=aspect_ratio,
    )

    assert request.aspect_ratio == aspect_ratio


def test_engine_job_rejects_unknown_aspect_ratio():
    with pytest.raises(ValueError):
        EngineJobRequest(
            engine_id="replicate",
            prompt="A paper boat crossing a quiet lake",
            aspect_ratio="5:7",
        )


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
    assert {
        "replicate",
        "fal",
        "huggingface",
        "runway",
        "luma",
    }.issubset({engine["id"] for engine in capabilities["engines"]})


def test_video_provider_capabilities_report_configuration_without_secrets(monkeypatch):
    monkeypatch.setattr(settings, "REPLICATE_API_TOKEN", "private-test-token")
    monkeypatch.setattr(settings, "REPLICATE_VIDEO_MODEL", "owner/video-model")

    capabilities = video_api_providers.provider_capabilities()
    replicate = next(item for item in capabilities if item["id"] == "replicate")
    huggingface = next(item for item in capabilities if item["id"] == "huggingface")

    assert replicate["configured"] is True
    assert "private-test-token" not in repr(capabilities)
    assert huggingface["supports_image_input"] is False


def test_replicate_submission_uses_server_token_and_model_payload(monkeypatch):
    monkeypatch.setattr(settings, "REPLICATE_API_TOKEN", "private-test-token")
    monkeypatch.setattr(settings, "REPLICATE_VIDEO_MODEL", "owner/video-model")
    request_args = {}

    class AsyncClientStub:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def request(self, method, url, headers, json):
            request_args.update(
                method=method, url=url, headers=headers, payload=json
            )
            return httpx.Response(
                201,
                json={"id": "prediction-1", "status": "starting"},
                request=httpx.Request(method, url),
            )

    with patch.object(
        video_api_providers.httpx, "AsyncClient", return_value=AsyncClientStub()
    ):
        task_reference = asyncio.run(
            video_api_providers.submit_async_video(
                "replicate",
                "A paper boat on a quiet lake",
                "9:16",
                "https://images.example.test/boat.jpg",
            )
        )

    assert request_args["method"] == "POST"
    assert request_args["url"] == (
        "https://api.replicate.com/v1/models/owner/video-model/predictions"
    )
    assert request_args["headers"]["Authorization"] == "Bearer private-test-token"
    assert request_args["payload"]["input"] == {
        "prompt": "A paper boat on a quiet lake",
        "aspect_ratio": "9:16",
        "image": "https://images.example.test/boat.jpg",
    }
    assert json.loads(task_reference) == {
        "id": "prediction-1",
        "model": "owner/video-model",
    }


def test_replicate_polling_returns_only_https_video_outputs(monkeypatch):
    monkeypatch.setattr(settings, "REPLICATE_API_TOKEN", "private-test-token")
    monkeypatch.setattr(settings, "REPLICATE_VIDEO_MODEL", "owner/video-model")
    reference = json.dumps({"id": "prediction-1", "model": "owner/video-model"})

    with patch.object(
        video_api_providers,
        "_json_request",
        new=AsyncMock(
            return_value={
                "status": "succeeded",
                "output": ["https://cdn.example.test/video.mp4"],
            }
        ),
    ):
        result = asyncio.run(
            video_api_providers.poll_async_video("replicate", reference)
        )

    assert result == (
        "ready",
        100,
        "https://cdn.example.test/video.mp4",
        None,
    )


def test_video_provider_rejects_submission_without_credentials(monkeypatch):
    monkeypatch.setattr(settings, "REPLICATE_API_TOKEN", None)
    monkeypatch.setattr(settings, "REPLICATE_VIDEO_MODEL", "owner/video-model")

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            video_api_providers.submit_async_video(
                "replicate", "A sufficiently long video prompt", "9:16", None
            )
        )

    assert exc_info.value.status_code == 503


def test_huggingface_writes_returned_video_to_local_storage(monkeypatch):
    monkeypatch.setattr(settings, "HF_TOKEN", "private-hf-token")
    monkeypatch.setattr(settings, "HF_VIDEO_MODEL", "publisher/video-model")
    request_args = {}

    class StreamResponse:
        is_error = False
        headers = {"content-type": "video/mp4"}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def aiter_bytes(self):
            yield b"test-video-bytes"

    class AsyncClientStub:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def stream(self, method, url, headers, json):
            request_args.update(
                method=method, url=url, headers=headers, payload=json
            )
            return StreamResponse()

    with TemporaryDirectory() as directory:
        output_path = Path(directory) / "generated.mp4"
        with patch.object(
            video_api_providers.httpx,
            "AsyncClient",
            return_value=AsyncClientStub(),
        ):
            asyncio.run(
                video_api_providers.generate_huggingface_video(
                    "A quiet lake at sunrise", output_path
                )
            )

        assert output_path.read_bytes() == b"test-video-bytes"

    assert request_args["method"] == "POST"
    assert request_args["url"] == (
        "https://router.huggingface.co/hf-inference/models/publisher/video-model"
    )
    assert request_args["headers"]["Authorization"] == "Bearer private-hf-token"
    assert request_args["payload"] == {"inputs": "A quiet lake at sunrise"}
