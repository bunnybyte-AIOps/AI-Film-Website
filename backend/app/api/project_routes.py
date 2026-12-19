from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.database import get_db
from app.core.security import get_current_user, require_project_owner

router = APIRouter(prefix="/projects", tags=["Projects Management"])


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: Optional[str] = Field(default="", max_length=5000)
    genre: Optional[str] = Field(default="Điện ảnh", max_length=80)


class ProjectUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=5000)
    genre: Optional[str] = Field(default=None, max_length=80)
    status: Optional[str] = Field(default=None, max_length=40)


class ProjectCloneInput(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=160)


_STEP_LABELS = {
    1: "Ý tưởng",
    2: "Kịch bản",
    3: "Nhân vật",
    4: "Bối cảnh",
    5: "Phân cảnh",
    6: "Tạo hình ảnh",
    7: "Tạo video",
    8: "Âm thanh",
    9: "Dựng & Xuất phim",
}


def compute_project_metrics(connection, project_row) -> dict:
    """Compute real 9-step production pipeline progress, storage, credits and status for a project."""
    pid = project_row["id"]
    row_dict = dict(project_row)

    scene_count = connection.execute(
        "SELECT COUNT(*) AS cnt FROM scenes WHERE project_id = ?", (pid,)
    ).fetchone()["cnt"]
    asset_stats = connection.execute(
        """
        SELECT
            COUNT(*) AS asset_count,
            COALESCE(SUM(CASE WHEN asset_type IN ('visual', 'background') AND status != 'failed' THEN 1 ELSE 0 END), 0) AS visual_count,
            COALESCE(SUM(CASE WHEN asset_type IN ('audio', 'sfx') AND status != 'failed' THEN 1 ELSE 0 END), 0) AS audio_count,
            COALESCE(SUM(CASE WHEN asset_type = 'video' AND status != 'failed' THEN 1 ELSE 0 END), 0) AS video_count,
            COALESCE(SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END), 0) AS failed_assets,
            COALESCE(SUM(CASE WHEN status = 'generating' THEN 1 ELSE 0 END), 0) AS generating_assets,
            COALESCE(SUM(file_size_mb), 0) AS storage_mb
        FROM assets WHERE project_id = ?
        """,
        (pid,),
    ).fetchone()
    character_count = connection.execute(
        "SELECT COUNT(*) AS cnt FROM characters WHERE project_id = ?", (pid,)
    ).fetchone()["cnt"]
    world_count = connection.execute(
        "SELECT COUNT(*) AS cnt FROM worlds WHERE project_id = ?", (pid,)
    ).fetchone()["cnt"]
    story_bible_count = connection.execute(
        "SELECT COUNT(*) AS cnt FROM story_bibles WHERE project_id = ?", (pid,)
    ).fetchone()["cnt"]
    story_count = connection.execute(
        "SELECT COUNT(*) AS cnt FROM stories WHERE project_id = ?", (pid,)
    ).fetchone()["cnt"]
    gen_stats = connection.execute(
        """
        SELECT
            COUNT(*) AS total_gens,
            COALESCE(SUM(CASE WHEN step = 'ideas' THEN 1 ELSE 0 END), 0) AS idea_gens,
            COALESCE(SUM(CASE WHEN step = 'script' THEN 1 ELSE 0 END), 0) AS script_gens
        FROM ai_generations WHERE project_id = ?
        """,
        (pid,),
    ).fetchone()
    render_stats = connection.execute(
        """
        SELECT
            COALESCE(SUM(CASE WHEN upper(status) IN ('READY', 'COMPLETED') THEN 1 ELSE 0 END), 0) AS ready_renders,
            COALESCE(SUM(CASE WHEN upper(status) = 'FAILED' THEN 1 ELSE 0 END), 0) AS failed_renders,
            COALESCE(SUM(CASE WHEN upper(status) IN ('QUEUED', 'PROCESSING', 'RENDERING') THEN 1 ELSE 0 END), 0) AS active_renders
        FROM video_renders WHERE project_id = ?
        """,
        (pid,),
    ).fetchone()
    cover_row = connection.execute(
        """
        SELECT thumbnail_url, file_url FROM assets
        WHERE project_id = ? AND asset_type IN ('visual', 'background')
          AND status != 'failed' AND (thumbnail_url IS NOT NULL OR file_url IS NOT NULL)
        ORDER BY id DESC LIMIT 1
        """,
        (pid,),
    ).fetchone()

    has_ideas = (
        (gen_stats["idea_gens"] > 0)
        or (story_bible_count > 0)
        or bool((row_dict.get("description") or "").strip())
    )
    has_script = (story_count > 0) or (gen_stats["script_gens"] > 0) or (story_bible_count > 0)
    has_characters = character_count > 0
    has_worlds = world_count > 0
    has_scenes = scene_count > 0
    has_visuals = int(asset_stats["visual_count"] or 0) > 0
    has_videos = (int(asset_stats["video_count"] or 0) > 0) or (int(render_stats["ready_renders"] or 0) > 0)
    has_audio = int(asset_stats["audio_count"] or 0) > 0
    has_final_render = int(render_stats["ready_renders"] or 0) > 0

    raw_done = {
        1: has_ideas,
        2: has_script,
        3: has_characters,
        4: has_worlds,
        5: has_scenes,
        6: has_visuals,
        7: has_videos,
        8: has_audio,
        9: has_final_render,
    }

    first_todo = next((step_idx for step_idx in range(1, 10) if not raw_done[step_idx]), None)
    completed_steps = sum(1 for done in raw_done.values() if done)
    steps_detail = {}
    for step_idx in range(1, 10):
        if raw_done[step_idx]:
            st = "done"
        elif step_idx == first_todo and (completed_steps > 0 or step_idx == 1):
            st = "in_progress"
        else:
            st = "todo"
        steps_detail[str(step_idx)] = {
            "step": step_idx,
            "label": _STEP_LABELS[step_idx],
            "status": st,
        }

    failed_tasks = int(asset_stats["failed_assets"] or 0) + int(render_stats["failed_renders"] or 0)
    generating_tasks = int(asset_stats["generating_assets"] or 0) + int(render_stats["active_renders"] or 0)
    current_step_number = first_todo if first_todo is not None else 9
    current_step_label = _STEP_LABELS[current_step_number]

    if failed_tasks > 0:
        ui_status = "Có tác vụ lỗi"
        ui_status_key = "error"
    elif completed_steps >= 9:
        ui_status = "Hoàn thành"
        ui_status_key = "completed"
    else:
        ui_status = "Đang làm"
        ui_status_key = "in_progress"

    return {
        **row_dict,
        "scene_count": int(scene_count),
        "asset_count": int(asset_stats["asset_count"] or 0),
        "character_count": int(character_count),
        "world_count": int(world_count),
        "visual_asset_count": int(asset_stats["visual_count"] or 0),
        "audio_asset_count": int(asset_stats["audio_count"] or 0),
        "video_asset_count": int(asset_stats["video_count"] or 0),
        "ready_video_count": int(render_stats["ready_renders"] or 0),
        "failed_task_count": failed_tasks,
        "generating_task_count": generating_tasks,
        "credits_used": int(gen_stats["total_gens"] or 0),
        "storage_mb": round(float(asset_stats["storage_mb"] or 0), 2),
        "cover_image_url": (cover_row["thumbnail_url"] or cover_row["file_url"]) if cover_row else None,
        "completed_steps": completed_steps,
        "total_steps": 9,
        "current_step_number": current_step_number,
        "current_step_label": current_step_label,
        "ui_status": ui_status,
        "ui_status_key": ui_status_key,
        "steps_detail": steps_detail,
    }


@router.get("/")
def list_projects(user: dict = Depends(get_current_user)) -> list[dict]:
    with get_db() as connection:
        rows = connection.execute(
            "SELECT * FROM projects WHERE user_id = ? ORDER BY id DESC",
            (user["id"],),
        ).fetchall()
        return [compute_project_metrics(connection, row) for row in rows]


@router.post("/", status_code=201)
def create_project(
    item: ProjectCreate, user: dict = Depends(get_current_user)
) -> dict:
    with get_db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO projects (user_id, title, description, genre, status)
            VALUES (?, ?, ?, ?, 'draft')
            """,
            (user["id"], item.title.strip(), item.description, item.genre),
        )
        project_id = cursor.lastrowid
        connection.execute(
            """
            INSERT INTO seasons (project_id, season_number, title)
            VALUES (?, 1, 'Mùa 1')
            """,
            (project_id,),
        )
        row = connection.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        return compute_project_metrics(connection, row)


@router.post("/{project_id}/clone", status_code=201)
def clone_project(
    project_id: int,
    item: ProjectCloneInput = Body(default=ProjectCloneInput()),
    user: dict = Depends(get_current_user),
) -> dict:
    """Clone an existing project along with its seasons, episodes, story bibles, characters, worlds, stories, and scenes."""
    require_project_owner(project_id, user["id"])
    with get_db() as connection:
        src = connection.execute(
            "SELECT * FROM projects WHERE id = ? AND user_id = ?",
            (project_id, user["id"]),
        ).fetchone()
        if src is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy dự án gốc.")

        new_title = (item.title or "").strip() if item and item.title else f"{src['title']} (Bản sao)"
        cursor = connection.execute(
            """
            INSERT INTO projects (user_id, title, description, genre, status)
            VALUES (?, ?, ?, ?, 'draft')
            """,
            (user["id"], new_title[:160], src["description"] or "", src["genre"] or "Điện ảnh"),
        )
        new_pid = cursor.lastrowid

        season_map: dict[int, int] = {}
        for season in connection.execute(
            "SELECT * FROM seasons WHERE project_id = ? ORDER BY season_number",
            (project_id,),
        ).fetchall():
            cur_s = connection.execute(
                """
                INSERT INTO seasons (project_id, season_number, title, synopsis, status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (new_pid, season["season_number"], season["title"], season["synopsis"], season["status"]),
            )
            season_map[season["id"]] = cur_s.lastrowid

        if not season_map:
            cur_s = connection.execute(
                "INSERT INTO seasons (project_id, season_number, title) VALUES (?, 1, 'Mùa 1')",
                (new_pid,),
            )
            season_map[0] = cur_s.lastrowid

        for ep in connection.execute(
            "SELECT * FROM episodes WHERE project_id = ? ORDER BY episode_number",
            (project_id,),
        ).fetchall():
            mapped_season = season_map.get(ep["season_id"], next(iter(season_map.values())))
            connection.execute(
                """
                INSERT INTO episodes (project_id, season_id, episode_number, title, synopsis, status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (new_pid, mapped_season, ep["episode_number"], ep["title"], ep["synopsis"], ep["status"]),
            )

        for bible in connection.execute(
            "SELECT * FROM story_bibles WHERE project_id = ?", (project_id,)
        ).fetchall():
            connection.execute(
                """
                INSERT INTO story_bibles (project_id, logline, theme, world_setting, character_profiles, data_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (new_pid, bible["logline"], bible["theme"], bible["world_setting"], bible["character_profiles"], bible["data_json"]),
            )

        for char in connection.execute(
            "SELECT * FROM characters WHERE project_id = ?", (project_id,)
        ).fetchall():
            connection.execute(
                """
                INSERT INTO characters
                    (project_id, name, role_type, age, voice_profile, visual_prompt,
                     personality, backstory, flux_prompt, edge_tts_voice, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_pid, char["name"], char["role_type"], char["age"],
                    char["voice_profile"], char["visual_prompt"], char["personality"],
                    char["backstory"], char["flux_prompt"], char["edge_tts_voice"], char["status"],
                ),
            )

        for world in connection.execute(
            "SELECT * FROM worlds WHERE project_id = ?", (project_id,)
        ).fetchall():
            connection.execute(
                """
                INSERT INTO worlds
                    (project_id, name, setting_description, time_period, technology_level, factions, locations, rules)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_pid, world["name"], world["setting_description"], world["time_period"],
                    world["technology_level"], world["factions"], world["locations"], world["rules"],
                ),
            )

        for story in connection.execute(
            "SELECT * FROM stories WHERE project_id = ?", (project_id,)
        ).fetchall():
            connection.execute(
                """
                INSERT INTO stories (project_id, episode_number, fountain_script, data_json)
                VALUES (?, ?, ?, ?)
                """,
                (new_pid, story["episode_number"], story["fountain_script"], story["data_json"]),
            )

        for scene in connection.execute(
            "SELECT * FROM scenes WHERE project_id = ? ORDER BY episode_number, scene_number",
            (project_id,),
        ).fetchall():
            connection.execute(
                """
                INSERT INTO scenes
                    (project_id, episode_number, scene_number, title, visual_prompt,
                     dialogue, camera_angle, sfx, duration, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft')
                """,
                (
                    new_pid, scene["episode_number"], scene["scene_number"], scene["title"],
                    scene["visual_prompt"], scene["dialogue"], scene["camera_angle"],
                    scene["sfx"], scene["duration"],
                ),
            )

        row = connection.execute("SELECT * FROM projects WHERE id = ?", (new_pid,)).fetchone()
        return compute_project_metrics(connection, row)


@router.put("/{project_id}")
def update_project(
    project_id: int,
    item: ProjectUpdate,
    user: dict = Depends(get_current_user),
) -> dict:
    require_project_owner(project_id, user["id"])
    updates = item.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Không có trường nào để cập nhật.")
    if "title" in updates:
        updates["title"] = updates["title"].strip()
        if not updates["title"]:
            raise HTTPException(status_code=422, detail="Tên dự án không được để trống.")
    assignments = ", ".join(f"{field} = ?" for field in updates)
    with get_db() as connection:
        connection.execute(
            f"UPDATE projects SET {assignments} WHERE id = ? AND user_id = ?",
            (*updates.values(), project_id, user["id"]),
        )
        row = connection.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        return compute_project_metrics(connection, row)


@router.delete("/{project_id}")
def delete_project(
    project_id: int, user: dict = Depends(get_current_user)
) -> dict[str, str]:
    require_project_owner(project_id, user["id"])
    child_tables = (
        "social_oauth_states",
        "social_connections",
        "story_bibles",
        "stories",
        "scenes",
        "episodes",
        "seasons",
        "characters",
        "worlds",
        "assets",
        "ai_generations",
        "analytics",
        "ai_recommendations",
        "video_renders",
    )
    with get_db() as connection:
        for table in child_tables:
            connection.execute(
                f"DELETE FROM {table} WHERE project_id = ?", (project_id,)
            )
        connection.execute(
            "DELETE FROM projects WHERE id = ? AND user_id = ?",
            (project_id, user["id"]),
        )
    return {"message": "Xóa dự án thành công"}
