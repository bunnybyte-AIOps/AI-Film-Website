"""Authenticated gateway for the optional, separately hosted video engines."""

import os
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urljoin, urlsplit

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user, require_project_owner

router = APIRouter(prefix="/media", tags=["Video Engines"])

EngineId = Literal["moneyprinterturbo", "agnes", "shortdeck", "narratoai"]
AspectRatio = Literal["9:16", "16:9", "1:1"]


class EngineJobRequest(BaseModel):
    engine_id: EngineId
    prompt: str = Field(min_length=8, max_length=5000)
    aspect_ratio: AspectRatio = "9:16"
    confirm_external_processing: bool = False
    source_render_id: int | None = Field(default=None, gt=0)


def _engine_config(engine_id: str) -> tuple[str, str | None]:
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
                    "16:9": (1280, 720),
                    "1:1": (1024, 1024),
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
                            "16:9": "1920x1080",
                            "1:1": "1080x1080",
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
    return {"engines": engines}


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
    base_url, token = _require_service_url(body.engine_id)
    source_video = None
    if body.engine_id == "narratoai":
        if body.source_render_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Chọn một video render hoàn tất để NarratoAI biên tập.",
            )
        source_video = _source_render_path(project_id, body.source_render_id)

    with get_db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO engine_jobs
                (project_id, user_id, engine_id, status, prompt, message)
            VALUES (?, ?, ?, 'queued', ?, 'Đang gửi yêu cầu tới engine.')
            """,
            (project_id, user["id"], body.engine_id, body.prompt),
        )
        job_id = cursor.lastrowid

    try:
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
        raise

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
        base_url, token = _require_service_url(job["engine_id"])
        remote = await _read_remote_status(
            job["engine_id"], base_url, token, job["external_task_id"]
        )
        with get_db() as connection:
            connection.execute(
                """
                UPDATE engine_jobs
                SET status = ?, progress = ?, message = ?, result_path = ?,
                    error_message = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND project_id = ? AND user_id = ?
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
        job.update(remote)

    return {
        "id": job_id,
        "engine_id": job["engine_id"],
        "status": job["status"],
        "progress": job["progress"],
        "message": job["message"],
        "error_message": job["error_message"],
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
