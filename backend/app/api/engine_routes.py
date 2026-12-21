"""Authenticated gateway for the optional, separately hosted video engines."""

import math
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urljoin, urlsplit

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user, require_project_owner
from app.services.credits_service import (
    ensure_user_credit_row,
    record_credit_transaction,
)
from app.services.pricing_engine import (
    VIDEO_ENGINE_DEFAULT_DURATION_SECONDS,
    calculate_video_engine_quote,
)
from app.services.video_api_providers import (
    PROVIDER_IDS,
    generate_huggingface_video,
    poll_async_video,
    provider_capabilities,
    submit_async_video,
)

router = APIRouter(prefix="/media", tags=["Video Engines"])

EngineId = Literal[
    "moneyprinterturbo",
    "agnes",
    "shortdeck",
    "narratoai",
    "replicate",
    "fal",
    "huggingface",
    "runway",
    "luma",
]
AspectRatio = Literal[
    "9:16",
    "4:5",
    "3:4",
    "2:3",
    "1:1",
    "4:3",
    "3:2",
    "16:9",
    "2.39:1",
]


class EngineJobRequest(BaseModel):
    engine_id: EngineId
    prompt: str = Field(min_length=8, max_length=5000)
    aspect_ratio: AspectRatio = "9:16"
    confirm_external_processing: bool = False
    source_render_id: int | None = Field(default=None, gt=0)
    image_url: str | None = Field(default=None, max_length=2048)


class EngineJobQuoteRequest(BaseModel):
    engine_id: EngineId
    source_render_id: int | None = Field(default=None, gt=0)


def _engine_config(engine_id: str) -> tuple[str, str | None]:
    if engine_id in PROVIDER_IDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use the configured provider adapter for this engine.",
        )
    mapping = {
        "moneyprinterturbo": (
            settings.MONEYPRINTERTURBO_URL,
            settings.MONEYPRINTERTURBO_API_KEY,
        ),
        "agnes": (settings.AGNES_VIDEO_URL, settings.AGNES_SERVICE_TOKEN),
        "shortdeck": (settings.SHORTDECK_URL, settings.SHORTDECK_SERVICE_TOKEN),
        "narratoai": (
            settings.NARRATOAI_BRIDGE_URL,
            settings.NARRATOAI_BRIDGE_TOKEN,
        ),
    }
    return mapping[engine_id]


def _engine_headers(engine_id: str, token: str | None) -> dict[str, str]:
    if not token:
        return {}
    if engine_id == "moneyprinterturbo":
        return {"x-api-key": token}
    return {"x-cinai-service-token": token}


def _require_service_url(engine_id: str) -> tuple[str, str | None]:
    base_url, token = _engine_config(engine_id)
    if not base_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Dịch vụ {engine_id} chưa được cấu hình.",
        )
    if not token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Thiếu service token cho {engine_id}.",
        )
    return base_url, token


def _response_json(response: httpx.Response) -> dict[str, Any]:
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Engine từ chối yêu cầu. Kiểm tra cấu hình và log của dịch vụ.",
        ) from exc
    try:
        payload = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Engine trả về dữ liệu không hợp lệ.",
        ) from exc
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Engine trả về dữ liệu không hợp lệ.",
        )
    return payload


def _unwrap(payload: dict[str, Any]) -> dict[str, Any]:
    for key in ("data", "state"):
        value = payload.get(key)
        if isinstance(value, dict):
            return value
    return payload


def _safe_result_path(engine_id: str, base_url: str, external_id: str, data: dict[str, Any]) -> str | None:
    if engine_id == "moneyprinterturbo":
        videos = data.get("videos")
        if not isinstance(videos, list) or not videos or not isinstance(videos[0], str):
            return None
        candidate = videos[0]
        base = urlsplit(base_url)
        parsed = urlsplit(urljoin(f"{base_url}/", candidate))
        if (
            parsed.scheme != base.scheme
            or parsed.netloc != base.netloc
            or not parsed.path.startswith("/tasks/")
        ):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Engine trả về đường dẫn video không hợp lệ.",
            )
        return parsed.path + (f"?{parsed.query}" if parsed.query else "")
    if engine_id == "agnes":
        return f"/api/video/{external_id}"
    if engine_id == "shortdeck":
        return "/api/result"
    return f"/api/cinai/tasks/{external_id}/result"


async def _submit_remote(
    engine_id: str,
    base_url: str,
    token: str | None,
    prompt: str,
    aspect_ratio: str,
    source_video_path: Path | None = None,
    title: str = "",
) -> str:
    headers = _engine_headers(engine_id, token)
    timeout = httpx.Timeout(connect=20, read=120, write=120, pool=20)

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
        try:
            if engine_id == "moneyprinterturbo":
                response = await client.post(
                    f"{base_url}/api/v1/videos",
                    headers=headers,
                    json={
                        "video_subject": title or prompt[:160],
                        "video_script": prompt,
                        "video_aspect": aspect_ratio,
                        "video_count": 1,
                        "video_clip_duration": 5,
                    },
                )
                payload = _response_json(response)
                data = _unwrap(payload)
                task_id = data.get("task_id")
            elif engine_id == "agnes":
                dimensions = {
                    "9:16": (720, 1280),
                    "4:5": (1024, 1280),
                    "3:4": (960, 1280),
                    "2:3": (960, 1440),
                    "1:1": (1024, 1024),
                    "4:3": (1280, 960),
                    "3:2": (1440, 960),
                    "16:9": (1280, 720),
                    "2.39:1": (1920, 804),
                }[aspect_ratio]
                response = await client.post(
                    f"{base_url}/api/tasks/simple",
                    headers=headers,
                    data={
                        "prompt": prompt,
                        "duration": "5",
                        "video_width": str(dimensions[0]),
                        "video_height": str(dimensions[1]),
                    },
                )
                payload = _response_json(response)
                task_id = payload.get("task_id") or _unwrap(payload).get("task_id")
            elif engine_id == "shortdeck":
                response = await client.post(
                    f"{base_url}/api/cinai/generate",
                    headers=headers,
                    json={
                        "input": prompt,
                        "resolution": {
                            "9:16": "1080x1920",
                            "4:5": "1024x1280",
                            "3:4": "960x1280",
                            "2:3": "960x1440",
                            "1:1": "1080x1080",
                            "4:3": "1280x960",
                            "3:2": "1440x960",
                            "16:9": "1920x1080",
                            "2.39:1": "1920x804",
                        }[aspect_ratio],
                        "autoInfoCards": True,
                    },
                )
                payload = _response_json(response)
                task_id = _unwrap(payload).get("id")
            else:
                if source_video_path is None:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="NarratoAI cần video render hoàn tất của dự án.",
                    )
                with source_video_path.open("rb") as source_video:
                    response = await client.post(
                        f"{base_url}/api/cinai/tasks",
                        headers=headers,
                        data={
                            "title": title,
                            "plot": prompt,
                            "language": "vi",
                            "aspect_ratio": aspect_ratio,
                        },
                        files={
                            "video": (
                                source_video_path.name,
                                source_video,
                                "video/mp4",
                            )
                        },
                    )
                payload = _response_json(response)
                task_id = payload.get("task_id")
        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Hết thời gian chờ khi kết nối engine.",
            ) from exc
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Không thể kết nối tới engine đã cấu hình.",
            ) from exc

    if not isinstance(task_id, str) or not task_id.strip():
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Engine không trả về mã tác vụ.",
        )
    return task_id.strip()


async def _read_remote_status(
    engine_id: str,
    base_url: str,
    token: str | None,
    external_id: str,
) -> dict[str, Any]:
    if engine_id in PROVIDER_IDS:
        provider_status, progress, result_path, error = await poll_async_video(
            engine_id, external_id
        )
        return {
            "status": provider_status,
            "progress": progress,
            "message": error or (
                "Video đã hoàn tất."
                if provider_status == "ready"
                else "Provider đang xử lý video."
            ),
            "result_path": result_path,
        }

    endpoint = {
        "moneyprinterturbo": f"/api/v1/tasks/{external_id}",
        "agnes": f"/api/tasks/{external_id}",
        "shortdeck": "/api/task",
        "narratoai": f"/api/cinai/tasks/{external_id}",
    }[engine_id]
    timeout = httpx.Timeout(connect=20, read=30, write=20, pool=20)
    try:
        async with httpx.AsyncClient(
            timeout=timeout, follow_redirects=False
        ) as client:
            response = await client.get(
                f"{base_url}{endpoint}",
                headers=_engine_headers(engine_id, token),
            )
        payload = _response_json(response)
    except HTTPException:
        raise
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Hết thời gian chờ khi truy vấn trạng thái engine.",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Không thể kết nối tới engine đã cấu hình.",
        ) from exc

    data = _unwrap(payload)
    if engine_id == "shortdeck" and data.get("id") != external_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tác vụ ShortDeck không còn là tác vụ hiện tại của dịch vụ.",
        )

    raw_status = data.get("state") if engine_id == "moneyprinterturbo" else data.get("status")
    if engine_id == "moneyprinterturbo":
        is_done = raw_status == 1
        is_failed = raw_status == -1
        progress = data.get("progress", 100 if is_done else 0)
    else:
        normalized = str(raw_status or "").lower()
        is_done = normalized in {"complete", "completed", "success", "succeeded"}
        is_failed = normalized in {"failed", "error", "cancelled", "canceled"}
        progress = data.get("progress", 100 if is_done else 0)

    try:
        progress = max(0, min(100, int(float(progress))))
    except (TypeError, ValueError):
        progress = 100 if is_done else 0

    if is_done:
        normalized_status = "ready"
        message = "Video đã hoàn tất."
    elif is_failed:
        normalized_status = "failed"
        message = "Engine báo tác vụ thất bại. Kiểm tra log của dịch vụ."
    else:
        normalized_status = "processing"
        message = str(
            data.get("message")
            or data.get("current_message")
            or data.get("current_step")
            or "Engine đang xử lý video."
        )[:240]

    result_path = (
        _safe_result_path(engine_id, base_url, external_id, data)
        if is_done
        else None
    )
    if is_done and not result_path:
        normalized_status = "processing"
        message = "Engine hoàn tất xử lý, đang chờ đường dẫn video."
        progress = min(progress, 99)

    return {
        "status": normalized_status,
        "progress": progress,
        "message": message,
        "result_path": result_path,
    }


def _source_render_path(project_id: int, render_id: int) -> Path:
    with get_db() as connection:
        row = connection.execute(
            """
            SELECT file_url FROM video_renders
            WHERE id = ? AND project_id = ? AND status = 'ready'
            """,
            (render_id, project_id),
        ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy video render hoàn tất trong dự án.",
        )

    file_url = str(row["file_url"] or "")
    prefix = f"/storage/projects/{project_id}/"
    if not file_url.startswith(prefix):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Video nguồn không nằm trong storage của dự án.",
        )
    storage_root = Path(settings.STORAGE_LOCAL_DIR).resolve()
    source = (storage_root / file_url.removeprefix("/storage/")).resolve()
    if not source.is_relative_to(storage_root) or not source.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tệp video nguồn không còn khả dụng trên máy chủ.",
        )
    return source


def _video_duration_seconds(video_path: Path) -> int:
    ffmpeg_path = Path(settings.FFMPEG_PATH)
    ffmpeg_binary = (
        str(ffmpeg_path)
        if ffmpeg_path.is_file()
        else shutil.which(settings.FFMPEG_PATH)
    )
    if not ffmpeg_binary:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể xác định thời lượng video vì máy chủ thiếu FFmpeg.",
        )

    ffprobe_name = "ffprobe.exe" if os.name == "nt" else "ffprobe"
    ffprobe_path = Path(ffmpeg_binary).with_name(ffprobe_name)
    ffprobe_binary = (
        str(ffprobe_path) if ffprobe_path.is_file() else shutil.which("ffprobe")
    )
    if not ffprobe_binary:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể xác định thời lượng video vì máy chủ thiếu FFprobe.",
        )

    try:
        result = subprocess.run(
            [
                ffprobe_binary,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(video_path),
            ],
            capture_output=True,
            check=True,
            text=True,
            timeout=10,
        )
        duration = float(result.stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Không thể đọc thời lượng video nguồn để báo giá.",
        ) from exc

    if not math.isfinite(duration) or duration <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Thời lượng video nguồn không hợp lệ để báo giá.",
        )
    return math.ceil(duration)


def _engine_job_quote(
    project_id: int,
    engine_id: str,
    source_render_id: int | None,
    source_video_path: Path | None = None,
) -> dict[str, Any]:
    duration = VIDEO_ENGINE_DEFAULT_DURATION_SECONDS
    if engine_id == "narratoai":
        if source_render_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Chọn video render nguồn để tính chi phí NarratoAI.",
            )
        video_path = source_video_path or _source_render_path(
            project_id, source_render_id
        )
        duration = _video_duration_seconds(video_path)
    try:
        return calculate_video_engine_quote(engine_id, duration)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Không tìm thấy bảng giá cho engine đã chọn.",
        ) from exc


def _charge_engine_job(
    connection,
    project_id: int,
    user_id: int,
    engine_id: str,
    prompt: str,
    quote: dict[str, Any],
) -> tuple[int, int]:
    ensure_user_credit_row(connection, user_id)
    cost = int(quote["total_xu"])
    cursor = connection.execute(
        """
        INSERT INTO engine_jobs
            (project_id, user_id, engine_id, status, prompt, message,
             credits_cost, billing_detail)
        VALUES (?, ?, ?, 'queued', ?, 'Đang gửi yêu cầu tới engine.', ?, ?)
        """,
        (
            project_id,
            user_id,
            engine_id,
            prompt,
            cost,
            quote["formula_text"],
        ),
    )
    job_id = cursor.lastrowid

    if cost:
        updated = connection.execute(
            """
            UPDATE user_credits
            SET balance = balance - ?, total_spent = total_spent + ?
            WHERE user_id = ? AND balance >= ?
            """,
            (cost, cost, user_id, cost),
        )
        if updated.rowcount != 1:
            balance_row = connection.execute(
                "SELECT balance FROM user_credits WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            balance = int(balance_row["balance"] if balance_row else 0)
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=(
                    f"Số dư không đủ: cần {cost:,} xu cho "
                    f"{quote['engine_name']} ({quote['formula_text']}), "
                    f"hiện có {balance:,} xu."
                ),
            )
        balance_row = connection.execute(
            "SELECT balance FROM user_credits WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        balance = int(balance_row["balance"] if balance_row else 0)
        record_credit_transaction(
            connection,
            user_id,
            "engine_charge",
            -cost,
            balance,
            f"{quote['engine_name']} · {quote['formula_text']}",
            reference_id=str(job_id),
            model_id=engine_id,
        )
    else:
        balance_row = connection.execute(
            "SELECT balance FROM user_credits WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        balance = int(balance_row["balance"] if balance_row else 0)

    return int(job_id), balance


def _refund_engine_job(connection, job_id: int, user_id: int) -> int | None:
    job = connection.execute(
        """
        SELECT engine_id, credits_cost, credits_refunded
        FROM engine_jobs
        WHERE id = ? AND user_id = ?
        """,
        (job_id, user_id),
    ).fetchone()
    if not job or not int(job["credits_cost"] or 0) or job["credits_refunded"]:
        return None

    cost = int(job["credits_cost"])
    refunded = connection.execute(
        """
        UPDATE engine_jobs
        SET credits_refunded = 1
        WHERE id = ? AND user_id = ? AND credits_refunded = 0
        """,
        (job_id, user_id),
    )
    if refunded.rowcount != 1:
        return None

    connection.execute(
        """
        UPDATE user_credits
        SET balance = balance + ?, total_spent = MAX(0, total_spent - ?)
        WHERE user_id = ?
        """,
        (cost, cost, user_id),
    )
    balance_row = connection.execute(
        "SELECT balance FROM user_credits WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    balance = int(balance_row["balance"] if balance_row else cost)
    record_credit_transaction(
        connection,
        user_id,
        "engine_refund",
        cost,
        balance,
        f"Hoàn xu do tác vụ engine thất bại: {job['engine_id']}",
        reference_id=str(job_id),
        model_id=job["engine_id"],
    )
    return balance


@router.get("/engine-capabilities")
def get_engine_capabilities():
    engines = []
    for engine_id in ("moneyprinterturbo", "agnes", "shortdeck", "narratoai"):
        base_url, token = _engine_config(engine_id)
        engines.append(
            {
                "id": engine_id,
                "configured": bool(base_url and token),
                "requires_source_render": engine_id == "narratoai",
            }
        )
    engines.extend(provider_capabilities())
    return {"engines": engines}


@router.post("/projects/{project_id}/engine-jobs/quote")
def quote_engine_job(
    project_id: int,
    body: EngineJobQuoteRequest,
    user: dict[str, Any] = Depends(get_current_user),
):
    require_project_owner(project_id, user["id"])
    quote = _engine_job_quote(
        project_id,
        body.engine_id,
        body.source_render_id,
    )
    with get_db() as connection:
        ensure_user_credit_row(connection, user["id"])
        balance_row = connection.execute(
            "SELECT balance FROM user_credits WHERE user_id = ?",
            (user["id"],),
        ).fetchone()
    return {
        "quote": quote,
        "remaining_credits": int(balance_row["balance"] if balance_row else 0),
    }


@router.post(
    "/projects/{project_id}/engine-jobs",
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_engine_job(
    project_id: int,
    body: EngineJobRequest,
    user: dict[str, Any] = Depends(get_current_user),
):
    if not body.confirm_external_processing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Xác nhận gửi nội dung tới dịch vụ AI bên ngoài trước khi tiếp tục.",
        )

    project = require_project_owner(project_id, user["id"])
    is_provider = body.engine_id in PROVIDER_IDS
    if body.image_url:
        parsed_image_url = urlsplit(body.image_url)
        if (
            parsed_image_url.scheme != "https"
            or not parsed_image_url.hostname
            or parsed_image_url.username
            or parsed_image_url.password
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Ảnh tham chiếu cần có URL HTTPS công khai hợp lệ.",
            )
        if not is_provider:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="URL ảnh chỉ được hỗ trợ với các API video bên ngoài.",
            )
        if body.engine_id == "huggingface":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Hugging Face hiện chỉ hỗ trợ tạo video từ văn bản.",
            )

    base_url = token = None
    if not is_provider:
        base_url, token = _require_service_url(body.engine_id)
    source_video = None
    if body.engine_id == "narratoai":
        if body.source_render_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Chọn một video render hoàn tất để NarratoAI biên tập.",
            )
        source_video = _source_render_path(project_id, body.source_render_id)

    quote = _engine_job_quote(
        project_id,
        body.engine_id,
        body.source_render_id,
        source_video,
    )
    with get_db() as connection:
        job_id, remaining_credits = _charge_engine_job(
            connection,
            project_id,
            user["id"],
            body.engine_id,
            body.prompt,
            quote,
        )

    try:
        if body.engine_id == "huggingface":
            storage_root = Path(settings.STORAGE_LOCAL_DIR).resolve()
            relative_output = Path(
                "projects", str(project_id), "provider-jobs", f"{job_id}.mp4"
            )
            output_path = (storage_root / relative_output).resolve()
            if not output_path.is_relative_to(storage_root):
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Không thể tạo đường dẫn đầu ra an toàn.",
                )
            output_path.parent.mkdir(parents=True, exist_ok=True)
            await generate_huggingface_video(body.prompt, output_path)
            result_path = "storage/" + relative_output.as_posix()
            with get_db() as connection:
                connection.execute(
                    """
                    UPDATE engine_jobs
                    SET status = 'ready', progress = 100,
                        result_path = ?, message = 'Video đã hoàn tất.',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND user_id = ?
                    """,
                    (result_path, job_id, user["id"]),
                )
            return {
                "id": job_id,
                "engine_id": body.engine_id,
                "status": "ready",
                "progress": 100,
                "message": "Video đã hoàn tất.",
                "video_url": f"/api/media/projects/{project_id}/engine-jobs/{job_id}/video",
                "credits_deducted": quote["total_xu"],
                "billing_detail": quote["formula_text"],
                "remaining_credits": remaining_credits,
            }
        if is_provider:
            external_id = await submit_async_video(
                body.engine_id,
                body.prompt,
                body.aspect_ratio,
                body.image_url,
            )
        else:
            external_id = await _submit_remote(
                body.engine_id,
                base_url,
                token,
                body.prompt,
                body.aspect_ratio,
                source_video,
                str(project.get("title") or ""),
            )
    except HTTPException as exc:
        with get_db() as connection:
            connection.execute(
                """
                UPDATE engine_jobs
                SET status = 'failed', error_message = ?, message = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND user_id = ?
                """,
                (exc.detail, "Không thể khởi chạy engine.", job_id, user["id"]),
            )
            refunded_balance = _refund_engine_job(connection, job_id, user["id"])
        if refunded_balance is not None:
            exc.detail = f"{exc.detail} Đã hoàn lại {quote['total_xu']:,} xu."
        raise
    except OSError as exc:
        with get_db() as connection:
            connection.execute(
                """
                UPDATE engine_jobs
                SET status = 'failed', error_message = ?, message = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND user_id = ?
                """,
                (
                    "Không thể lưu video đầu ra trên máy chủ.",
                    "Không thể lưu video đầu ra trên máy chủ.",
                    job_id,
                    user["id"],
                ),
            )
            refunded_balance = _refund_engine_job(connection, job_id, user["id"])
        refund_note = (
            f" Đã hoàn lại {quote['total_xu']:,} xu."
            if refunded_balance is not None
            else ""
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Không thể lưu video đầu ra trên máy chủ.{refund_note}",
        ) from exc

    with get_db() as connection:
        connection.execute(
            """
            UPDATE engine_jobs
            SET external_task_id = ?, status = 'processing',
                progress = 0, message = 'Engine đã nhận tác vụ.',
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND user_id = ?
            """,
            (external_id, job_id, user["id"]),
        )
    return {
        "id": job_id,
        "engine_id": body.engine_id,
        "external_task_id": external_id,
        "status": "processing",
        "message": "Engine đã nhận tác vụ.",
        "credits_deducted": quote["total_xu"],
        "billing_detail": quote["formula_text"],
        "remaining_credits": remaining_credits,
    }


@router.get("/projects/{project_id}/engine-jobs/{job_id}")
async def get_engine_job(
    project_id: int,
    job_id: int,
    user: dict[str, Any] = Depends(get_current_user),
):
    require_project_owner(project_id, user["id"])
    with get_db() as connection:
        row = connection.execute(
            """
            SELECT * FROM engine_jobs
            WHERE id = ? AND project_id = ? AND user_id = ?
            """,
            (job_id, project_id, user["id"]),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ engine.")

    job = dict(row)
    if job["external_task_id"] and job["status"] not in {"ready", "failed"}:
        if job["engine_id"] in PROVIDER_IDS:
            base_url = token = None
        else:
            base_url, token = _require_service_url(job["engine_id"])
        remote = await _read_remote_status(
            job["engine_id"], base_url, token, job["external_task_id"]
        )
        with get_db() as connection:
            updated = connection.execute(
                """
                UPDATE engine_jobs
                SET status = ?, progress = ?, message = ?, result_path = ?,
                    error_message = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND project_id = ? AND user_id = ?
                    AND status NOT IN ('ready', 'failed')
                """,
                (
                    remote["status"],
                    remote["progress"],
                    remote["message"],
                    remote["result_path"],
                    remote["message"] if remote["status"] == "failed" else None,
                    job_id,
                    project_id,
                    user["id"],
                ),
            )
            if updated.rowcount and remote["status"] == "failed":
                _refund_engine_job(connection, job_id, user["id"])
            refreshed = connection.execute(
                """
                SELECT credits_cost, billing_detail, credits_refunded
                FROM engine_jobs
                WHERE id = ? AND project_id = ? AND user_id = ?
                """,
                (job_id, project_id, user["id"]),
            ).fetchone()
            balance_row = connection.execute(
                "SELECT balance FROM user_credits WHERE user_id = ?",
                (user["id"],),
            ).fetchone()
        job.update(remote)
        if refreshed:
            job.update(dict(refreshed))
        job["remaining_credits"] = (
            int(balance_row["balance"]) if balance_row else 0
        )
        if remote["status"] == "failed":
            job["error_message"] = remote["message"]

    if "remaining_credits" not in job:
        with get_db() as connection:
            balance_row = connection.execute(
                "SELECT balance FROM user_credits WHERE user_id = ?",
                (user["id"],),
            ).fetchone()
        job["remaining_credits"] = (
            int(balance_row["balance"]) if balance_row else 0
        )

    return {
        "id": job_id,
        "engine_id": job["engine_id"],
        "status": job["status"],
        "progress": job["progress"],
        "message": job["message"],
        "error_message": job["error_message"],
        "credits_cost": job.get("credits_cost", 0),
        "billing_detail": job.get("billing_detail"),
        "credits_refunded": bool(job.get("credits_refunded", 0)),
        "remaining_credits": job.get("remaining_credits"),
        "video_url": (
            f"/api/media/projects/{project_id}/engine-jobs/{job_id}/video"
            if job["status"] == "ready" and job["result_path"]
            else None
        ),
    }


@router.get("/projects/{project_id}/engine-jobs/{job_id}/video")
async def stream_engine_video(
    project_id: int,
    job_id: int,
    range_header: str | None = Header(default=None, alias="Range"),
    user: dict[str, Any] = Depends(get_current_user),
):
    require_project_owner(project_id, user["id"])
    with get_db() as connection:
        row = connection.execute(
            """
            SELECT engine_id, external_task_id, result_path, status
            FROM engine_jobs
            WHERE id = ? AND project_id = ? AND user_id = ?
            """,
            (job_id, project_id, user["id"]),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ engine.")
    if row["status"] != "ready" or not row["result_path"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Video chưa sẵn sàng để phát.",
        )

    if row["engine_id"] in PROVIDER_IDS:
        if row["engine_id"] == "huggingface":
            storage_root = Path(settings.STORAGE_LOCAL_DIR).resolve()
            result_path = str(row["result_path"])
            if not result_path.startswith("storage/"):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Không tìm thấy video đã tạo.",
                )
            local_path = (storage_root / result_path[len("storage/") :]).resolve()
            if not local_path.is_relative_to(storage_root) or not local_path.is_file():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Tệp video không còn khả dụng trên máy chủ.",
                )
            return FileResponse(local_path, media_type="video/mp4")
        parsed_video_url = urlsplit(str(row["result_path"]))
        if (
            parsed_video_url.scheme != "https"
            or not parsed_video_url.hostname
            or parsed_video_url.username
            or parsed_video_url.password
        ):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Provider trả về đường dẫn video không hợp lệ.",
            )
        return RedirectResponse(str(row["result_path"]), status_code=307)

    base_url, token = _require_service_url(row["engine_id"])
    if row["engine_id"] == "shortdeck":
        remote = await _read_remote_status(
            row["engine_id"], base_url, token, row["external_task_id"]
        )
        if remote["status"] != "ready":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Kết quả ShortDeck không còn khả dụng.",
            )
    video_url = urljoin(f"{base_url}/", str(row["result_path"]).lstrip("/"))
    request_headers = _engine_headers(row["engine_id"], token)
    if range_header:
        request_headers["Range"] = range_header
    client = httpx.AsyncClient(
        timeout=httpx.Timeout(connect=20, read=None, write=None, pool=20),
        follow_redirects=False,
    )
    try:
        upstream_request = client.build_request(
            "GET", video_url, headers=request_headers
        )
        upstream = await client.send(upstream_request, stream=True)
    except httpx.RequestError as exc:
        await client.aclose()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Không thể tải video từ engine.",
        ) from exc

    if upstream.status_code not in {200, 206}:
        await upstream.aclose()
        await client.aclose()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Engine chưa thể cung cấp tệp video.",
        )

    response_headers = {
        name: upstream.headers[name]
        for name in ("content-length", "content-range", "accept-ranges")
        if name in upstream.headers
    }

    async def close_upstream() -> None:
        await upstream.aclose()
        await client.aclose()

    return StreamingResponse(
        upstream.aiter_bytes(),
        status_code=upstream.status_code,
        media_type=upstream.headers.get("content-type", "video/mp4"),
        headers=response_headers,
        background=BackgroundTask(close_upstream),
    )
