import json
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

import httpx
from fastapi import HTTPException, status

from app.core.config import settings


PROVIDER_IDS = ("replicate", "fal", "huggingface", "runway", "luma")
PROVIDER_LABELS = {
    "replicate": "Replicate",
    "fal": "fal.ai",
    "huggingface": "Hugging Face",
    "runway": "Runway",
    "luma": "Luma AI",
}


def _credentials(provider: str) -> tuple[str | None, str]:
    values = {
        "replicate": (settings.REPLICATE_API_TOKEN, settings.REPLICATE_VIDEO_MODEL),
        "fal": (settings.FAL_KEY, settings.FAL_VIDEO_MODEL),
        "huggingface": (settings.HF_TOKEN, settings.HF_VIDEO_MODEL),
        "runway": (settings.RUNWAYML_API_SECRET, settings.RUNWAY_VIDEO_MODEL),
        "luma": (settings.LUMA_API_KEY, settings.LUMA_VIDEO_MODEL),
    }
    return values[provider]


def provider_capabilities() -> list[dict[str, Any]]:
    capabilities = []
    for provider in PROVIDER_IDS:
        token, model = _credentials(provider)
        missing = []
        if not token:
            missing.append("API key")
        if not model:
            missing.append("model")
        capabilities.append(
            {
                "id": provider,
                "name": PROVIDER_LABELS[provider],
                "configured": not missing,
                "missing": missing,
                "supports_image_input": provider != "huggingface",
            }
        )
    return capabilities


def _require_provider_config(provider: str) -> tuple[str, str]:
    token, model = _credentials(provider)
    if not token or not model:
        missing = []
        if not token:
            missing.append("API key")
        if not model:
            missing.append("model ID")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{PROVIDER_LABELS[provider]} is missing " + " and ".join(missing),
        )
    return token, model


def _headers(provider: str, token: str) -> dict[str, str]:
    if provider == "fal":
        return {"Authorization": f"Key {token}", "Content-Type": "application/json"}
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    if provider == "runway":
        headers["X-Runway-Version"] = "2024-11-06"
    return headers


async def _json_request(
    method: str,
    url: str,
    headers: dict[str, str],
    *,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.request(method, url, headers=headers, json=payload)
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The video provider timed out. Try again later.",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not connect to the video provider.",
        ) from exc

    if response.is_error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"{response.request.url.host} returned HTTP {response.status_code}.",
        )
    try:
        data = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The video provider returned an invalid response.",
        ) from exc
    if not isinstance(data, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The video provider returned an invalid response.",
        )
    return data


def _task_reference(data: dict[str, Any], provider: str, model: str) -> str:
    task_id = data.get("id") or data.get("request_id")
    if not isinstance(task_id, str) or not task_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"{PROVIDER_LABELS[provider]} did not return a task ID.",
        )
    return json.dumps({"id": task_id, "model": model}, separators=(",", ":"))


async def submit_async_video(
    provider: str,
    prompt: str,
    aspect_ratio: str,
    image_url: str | None,
) -> str:
    token, model = _require_provider_config(provider)
    headers = _headers(provider, token)
    encoded_model = quote(model, safe="/")

    if provider == "replicate":
        video_input: dict[str, Any] = {"prompt": prompt, "aspect_ratio": aspect_ratio}
        if image_url:
            video_input[settings.REPLICATE_VIDEO_IMAGE_FIELD or "image"] = image_url
        data = await _json_request(
            "POST",
            f"https://api.replicate.com/v1/models/{encoded_model}/predictions",
            {**headers, "Prefer": "wait=1"},
            payload={"input": video_input},
        )
    elif provider == "fal":
        video_input = {"prompt": prompt, "aspect_ratio": aspect_ratio}
        if image_url:
            video_input["image_url"] = image_url
        data = await _json_request(
            "POST",
            f"https://queue.fal.run/{encoded_model}",
            headers,
            payload=video_input,
        )
    elif provider == "runway":
        ratio = {
            "16:9": "1280:720",
            "9:16": "720:1280",
            "4:5": "1024:1280",
            "3:4": "960:1280",
            "2:3": "960:1440",
            "1:1": "1024:1024",
            "4:3": "1280:960",
            "3:2": "1440:960",
            "2.39:1": "1920:804",
        }[aspect_ratio]
        endpoint = "image_to_video" if image_url else "text_to_video"
        video_input = {
            "model": model,
            "promptText": prompt,
            "ratio": ratio,
            "duration": 5,
        }
        if image_url:
            video_input["promptImage"] = image_url
        data = await _json_request(
            "POST",
            f"https://api.dev.runwayml.com/v1/{endpoint}",
            headers,
            payload=video_input,
        )
    elif provider == "luma":
        video_input = {
            "prompt": prompt,
            "model": model,
            "aspect_ratio": aspect_ratio,
            "duration": "5s",
        }
        if image_url:
            video_input["keyframes"] = {
                "frame0": {"type": "image", "url": image_url}
            }
        data = await _json_request(
            "POST",
            "https://api.lumalabs.ai/dream-machine/v1/generations",
            headers,
            payload=video_input,
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This provider uses synchronous video generation.",
        )

    return _task_reference(data, provider, model)


def _decode_task_reference(raw_reference: str) -> tuple[str, str]:
    try:
        reference = json.loads(raw_reference)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The saved provider task reference is invalid.",
        )
    task_id = reference.get("id") if isinstance(reference, dict) else None
    model = reference.get("model") if isinstance(reference, dict) else None
    if not isinstance(task_id, str) or not isinstance(model, str):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The saved provider task reference is invalid.",
        )
    return task_id, model


def _video_url(value: Any) -> str | None:
    candidates = []
    if isinstance(value, str):
        candidates.append(value)
    elif isinstance(value, list):
        candidates.extend(item for item in value if isinstance(item, str))
        candidates.extend(
            item.get("url")
            for item in value
            if isinstance(item, dict) and isinstance(item.get("url"), str)
        )
    elif isinstance(value, dict):
        candidates.extend(
            item
            for item in (value.get("url"), value.get("video_url"), value.get("video"))
            if isinstance(item, str)
        )
    for candidate in candidates:
        parsed = urlsplit(candidate)
        if (
            parsed.scheme == "https"
            and parsed.hostname
            and not parsed.username
            and not parsed.password
        ):
            return candidate
    return None


async def poll_async_video(
    provider: str, raw_reference: str
) -> tuple[str, int, str | None, str | None]:
    token, _ = _require_provider_config(provider)
    task_id, model = _decode_task_reference(raw_reference)
    headers = _headers(provider, token)

    if provider == "replicate":
        data = await _json_request(
            "GET",
            f"https://api.replicate.com/v1/predictions/{quote(task_id, safe='')}",
            headers,
        )
        state = str(data.get("status", "")).lower()
        if state == "succeeded":
            video_url = _video_url(data.get("output"))
            return ("ready", 100, video_url, None) if video_url else (
                "failed", 0, None, "Provider completed without a video URL."
            )
        if state in ("failed", "canceled"):
            return "failed", 0, None, str(data.get("error") or "Video generation failed.")
        return "processing", 35, None, None

    if provider == "fal":
        base = f"https://queue.fal.run/{quote(model, safe='/')}/requests/{quote(task_id, safe='')}"
        status_data = await _json_request("GET", f"{base}/status", headers)
        state = str(status_data.get("status", "")).lower()
        if state in ("failed", "cancelled"):
            return "failed", 0, None, "Video generation failed at fal.ai."
        if state not in ("completed", "succeeded"):
            return "processing", 35, None, None
        result = await _json_request("GET", base, headers)
        video = result.get("video") or result.get("output") or result.get("video_url")
        video_url = _video_url(video)
        return ("ready", 100, video_url, None) if video_url else (
            "failed", 0, None, "Provider completed without a video URL."
        )

    if provider == "runway":
        data = await _json_request(
            "GET",
            f"https://api.dev.runwayml.com/v1/tasks/{quote(task_id, safe='')}",
            headers,
        )
        state = str(data.get("status", "")).upper()
        if state == "SUCCEEDED":
            video_url = _video_url(data.get("output"))
            return ("ready", 100, video_url, None) if video_url else (
                "failed", 0, None, "Provider completed without a video URL."
            )
        if state in ("FAILED", "CANCELED", "CANCELLED"):
            return "failed", 0, None, str(data.get("failure") or "Video generation failed.")
        return "processing", 35, None, None

    if provider == "luma":
        data = await _json_request(
            "GET",
            f"https://api.lumalabs.ai/dream-machine/v1/generations/{quote(task_id, safe='')}",
            headers,
        )
        state = str(data.get("state") or data.get("status") or "").lower()
        if state in ("failed", "error"):
            return "failed", 0, None, str(data.get("failure_reason") or "Video generation failed.")
        if state not in ("completed", "succeeded"):
            return "processing", 35, None, None
        assets = data.get("assets")
        video = assets.get("video") if isinstance(assets, dict) else None
        video_url = _video_url(video) or _video_url(data.get("video_url"))
        return ("ready", 100, video_url, None) if video_url else (
            "failed", 0, None, "Provider completed without a video URL."
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unsupported asynchronous video provider.",
    )


async def generate_huggingface_video(prompt: str, output_path: Path) -> None:
    token, model = _require_provider_config("huggingface")
    url = f"https://router.huggingface.co/hf-inference/models/{quote(model, safe='/')}"
    headers = {"Authorization": f"Bearer {token}"}
    try:
        async with httpx.AsyncClient(timeout=150.0) as client:
            async with client.stream(
                "POST", url, headers=headers, json={"inputs": prompt}
            ) as response:
                if response.is_error:
                    await response.aread()
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"Hugging Face returned HTTP {response.status_code}.",
                    )
                content_type = response.headers.get("content-type", "").lower()
                if "json" in content_type or "text/" in content_type:
                    await response.aread()
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Hugging Face did not return a video file.",
                    )
                total_bytes = 0
                with output_path.open("wb") as output_file:
                    async for chunk in response.aiter_bytes():
                        total_bytes += len(chunk)
                        if total_bytes > 256 * 1024 * 1024:
                            raise HTTPException(
                                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                                detail="Generated video exceeds the 256 MB limit.",
                            )
                        output_file.write(chunk)
                if total_bytes == 0:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Hugging Face returned an empty video.",
                    )
    except httpx.TimeoutException as exc:
        output_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Hugging Face video generation timed out.",
        ) from exc
    except httpx.RequestError as exc:
        output_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not connect to Hugging Face.",
        ) from exc
    except HTTPException:
        output_path.unlink(missing_ok=True)
        raise
