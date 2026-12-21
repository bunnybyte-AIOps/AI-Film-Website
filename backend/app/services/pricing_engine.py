"""Authoritative Xu pricing, model tiers, and top-up package definitions for CINAI.

Single source of truth shared by backend billing routes, catalog enrichment,
and Studio UI quote rendering. Never trust prices submitted by clients.
"""

from __future__ import annotations

from typing import Any

CURRENCY_UNIT = "xu"
BASE_VND_PER_XU = 520  # Starter / Creator baseline: 100 xu = 52,000 VND
DAILY_BONUS_XU = 50
DAILY_BONUS_COOLDOWN_SECONDS = 24 * 60 * 60
REFERRAL_BONUS_XU = 20
SIGNUP_BONUS_XU = 100

# Package quantities and VND prices match existing SePay integration tests.
TOPUP_PACKAGES: dict[str, dict[str, Any]] = {
    "starter": {
        "code": "starter",
        "name": "Gói Khởi Đầu",
        "credits": 100,
        "amount_vnd": 52_000,
        "unit_vnd": 520,
        "badge": "DÙNG THỬ",
        "bonus_note": "Tương đương ~50 giây video AI cơ bản",
        "savings_pct": 0,
        "recommended": False,
        "features": [
            "100 xu không giới hạn thời gian sử dụng",
            "Dùng cho toàn bộ 51 công cụ AI & model trả phí",
            "Hóa đơn tự động xác nhận qua SePay",
        ],
    },
    "creator": {
        "code": "creator",
        "name": "Gói Nhà Sáng Tạo",
        "credits": 250,
        "amount_vnd": 130_000,
        "unit_vnd": 520,
        "badge": "PHỔ BIẾN NHẤT",
        "bonus_note": "Tương đương ~125 giây video AI hoặc 250 ảnh",
        "savings_pct": 0,
        "recommended": True,
        "features": [
            "250 xu linh hoạt cho phim ngắn & kênh TikTok",
            "Mở ưu tiên hàng đợi model Cinema Pro",
            "Tặng kèm 10% hoa hồng khi giới thiệu bạn bè",
        ],
    },
    "studio": {
        "code": "studio",
        "name": "Gói Xưởng Phim Studio",
        "credits": 600,
        "amount_vnd": 260_000,
        "unit_vnd": 433,
        "badge": "TIẾT KIỆM 17%",
        "bonus_note": "Chỉ 433đ / xu — tối ưu cho dự án sản xuất dài",
        "savings_pct": 17,
        "recommended": False,
        "features": [
            "600 xu (~300 giây video AI hoặc 12+ phim ngắn)",
            "Giá mỗi xu giảm 17% so với gói lẻ",
            "Ưu tiên xử lý render & hỗ trợ kỹ thuật",
        ],
    },
}

# Business-grade tier table keyed by tool group.
# billing_mode: "free" | "per_run" | "per_second" | "per_image"
MODEL_TIERS_BY_GROUP: dict[str, list[dict[str, Any]]] = {
    "movie": [
        {
            "id": "cinai-script-free",
            "name": "CINAI Local Core",
            "badge": "FREE",
            "billing_mode": "free",
            "unit_price": 0,
            "base_fee": 0,
            "unit_label": "lượt",
            "rate_display": "0 xu/lượt",
            "speed_note": "Xử lý nội bộ tức thì",
        },
        {
            "id": "groq-llama-fast",
            "name": "Llama 3.3 Fast (Groq)",
            "badge": "TIẾT KIỆM",
            "billing_mode": "per_run",
            "unit_price": 1,
            "base_fee": 0,
            "unit_label": "lượt",
            "rate_display": "1 xu/lượt",
            "speed_note": "Siêu nhanh · tối ưu phác thảo",
        },
        {
            "id": "gemini-25-flash",
            "name": "Gemini 2.5 Flash",
            "badge": "CHUẨN",
            "billing_mode": "per_run",
            "unit_price": 2,
            "base_fee": 0,
            "unit_label": "lượt",
            "rate_display": "2 xu/lượt",
            "speed_note": "Cân bằng sáng tạo & ngữ cảnh dài",
        },
        {
            "id": "grok-cinema-pro",
            "name": "CINAI Cinema Pro",
            "badge": "PRO",
            "billing_mode": "per_run",
            "unit_price": 4,
            "base_fee": 0,
            "unit_label": "lượt",
            "rate_display": "4 xu/lượt",
            "speed_note": "Phân tích sâu chuẩn biên kịch Hollywood",
        },
    ],
    "image": [
        {
            "id": "cinai-canvas-free",
            "name": "CINAI Local Canvas",
            "badge": "FREE",
            "billing_mode": "free",
            "unit_price": 0,
            "base_fee": 0,
            "unit_label": "ảnh",
            "rate_display": "0 xu/ảnh",
            "speed_note": "Xử lý cơ bản miễn phí",
        },
        {
            "id": "flux-schnell",
            "name": "FLUX Schnell",
            "badge": "TIẾT KIỆM",
            "billing_mode": "per_image",
            "unit_price": 1,
            "base_fee": 0,
            "unit_label": "ảnh",
            "rate_display": "1 xu/ảnh",
            "speed_note": "Render nhanh 1–2s · storyboard",
        },
        {
            "id": "flux-dev-hd",
            "name": "FLUX Dev HD",
            "badge": "CHUẨN",
            "billing_mode": "per_image",
            "unit_price": 2,
            "base_fee": 0,
            "unit_label": "ảnh",
            "rate_display": "2 xu/ảnh",
            "speed_note": "Chi tiết điện ảnh & ánh sáng 2K",
        },
        {
            "id": "cinema-4k-pro",
            "name": "CINAI Concept 4K Pro",
            "badge": "PRO",
            "billing_mode": "per_image",
            "unit_price": 4,
            "base_fee": 0,
            "unit_label": "ảnh",
            "rate_display": "4 xu/ảnh",
            "speed_note": "Khung hình poster & nhất quán nhân vật",
        },
    ],
    "video": [
        {
            "id": "leo-free",
            "name": "CINAI Free Preview",
            "badge": "FREE",
            "billing_mode": "free",
            "unit_price": 0,
            "base_fee": 0,
            "unit_label": "giây",
            "rate_display": "0 xu/giây",
            "speed_note": "Dựng FFmpeg cục bộ / xem trước miễn phí",
        },
        {
            "id": "minimax-h3-max",
            "name": "MiniMax Hailuo Fast",
            "badge": "TIẾT KIỆM",
            "billing_mode": "per_second",
            "unit_price": 2,
            "base_fee": 0,
            "unit_label": "giây",
            "rate_display": "từ 2 xu/giây",
            "speed_note": "Chuyển động mượt · tiết kiệm chi phí",
        },
        {
            "id": "ltx-25-pro",
            "name": "LTX 2.5 Pro",
            "badge": "CHUẨN",
            "billing_mode": "per_second",
            "unit_price": 3,
            "base_fee": 0,
            "unit_label": "giây",
            "rate_display": "từ 3 xu/giây",
            "speed_note": "Độ nét 1080p · giữ bố cục cảnh quay",
        },
        {
            "id": "runway-gen4-turbo",
            "name": "Runway Gen-4 Turbo",
            "badge": "CHUẨN",
            "billing_mode": "per_second",
            "unit_price": 5,
            "base_fee": 0,
            "unit_label": "giây",
            "rate_display": "từ 5 xu/giây",
            "speed_note": "Camera điện ảnh · kiểm soát góc máy",
        },
        {
            "id": "venus-pair",
            "name": "Venus Frame Pair",
            "badge": "PRO",
            "billing_mode": "per_second",
            "unit_price": 5,
            "base_fee": 6,
            "unit_label": "giây",
            "base_label": "cặp khung",
            "rate_display": "5 xu/giây + 6/cặp",
            "speed_note": "Chuyển mượt khung đầu → khung cuối",
        },
        {
            "id": "kling-30-pro",
            "name": "Kling 3.0 Cinema Pro",
            "badge": "PRO",
            "billing_mode": "per_second",
            "unit_price": 6,
            "base_fee": 0,
            "unit_label": "giây",
            "rate_display": "từ 6 xu/giây",
            "speed_note": "Chất lượng cao nhất · ánh sáng & vật lý thật",
        },
    ],
    "audio": [
        {
            "id": "edge-tts-free",
            "name": "Edge TTS Local",
            "badge": "FREE",
            "billing_mode": "free",
            "unit_price": 0,
            "base_fee": 0,
            "unit_label": "giây",
            "rate_display": "0 xu/giây",
            "speed_note": "Giọng đọc tiếng Việt tiêu chuẩn miễn phí",
        },
        {
            "id": "cinai-voice-std",
            "name": "CINAI Studio Voice",
            "badge": "TIẾT KIỆM",
            "billing_mode": "per_second",
            "unit_price": 1,
            "base_fee": 0,
            "unit_label": "giây",
            "rate_display": "1 xu/giây",
            "speed_note": "Giọng truyền cảm · khử tạp âm sạch",
        },
        {
            "id": "eleven-cinema-pro",
            "name": "Cinema Dubbing Pro",
            "badge": "PRO",
            "billing_mode": "per_second",
            "unit_price": 2,
            "base_fee": 2,
            "unit_label": "giây",
            "base_label": "khởi tạo",
            "rate_display": "2 xu/giây + 2/lượt",
            "speed_note": "Ngữ điệu điện ảnh & nhân bản mẫu giọng",
        },
    ],
    "marketing": [
        {
            "id": "cinai-copy-free",
            "name": "CINAI Local Copy",
            "badge": "FREE",
            "billing_mode": "free",
            "unit_price": 0,
            "base_fee": 0,
            "unit_label": "lượt",
            "rate_display": "0 xu/lượt",
            "speed_note": "Mẫu kịch bản cơ bản miễn phí",
        },
        {
            "id": "marketing-flash",
            "name": "Gemini Copy Flash",
            "badge": "CHUẨN",
            "billing_mode": "per_run",
            "unit_price": 1,
            "base_fee": 0,
            "unit_label": "lượt",
            "rate_display": "1 xu/lượt",
            "speed_note": "Tối ưu hook TikTok, YouTube & caption",
        },
        {
            "id": "marketing-pro",
            "name": "Growth Strategist Pro",
            "badge": "PRO",
            "billing_mode": "per_run",
            "unit_price": 3,
            "base_fee": 0,
            "unit_label": "lượt",
            "rate_display": "3 xu/lượt",
            "speed_note": "Chiến dịch TVC & phân tích chuyển đổi sâu",
        },
    ],
    "dev": [
        {
            "id": "cinai-dev-local",
            "name": "CINAI Local Engine",
            "badge": "FREE",
            "billing_mode": "free",
            "unit_price": 0,
            "base_fee": 0,
            "unit_label": "lượt",
            "rate_display": "0 xu/lượt",
            "speed_note": "Xử lý nội bộ không tốn xu",
        },
        {
            "id": "agent-standard",
            "name": "Agent Planner Std",
            "badge": "CHUẨN",
            "billing_mode": "per_run",
            "unit_price": 2,
            "base_fee": 0,
            "unit_label": "lượt",
            "rate_display": "2 xu/lượt",
            "speed_note": "Tự động hóa pipeline & phân tích tài liệu",
        },
        {
            "id": "agent-autonomous-pro",
            "name": "Autonomous Agent Pro",
            "badge": "PRO",
            "billing_mode": "per_run",
            "unit_price": 5,
            "base_fee": 0,
            "unit_label": "lượt",
            "rate_display": "5 xu/lượt",
            "speed_note": "Lập kế hoạch 5 bước & thực thi đa công cụ",
        },
    ],
}

# Video engine pricing shown in Studio's "Tạo video" panel dropdown.
VIDEO_ENGINE_PRICING: list[dict[str, Any]] = [
    {
        "id": "cinai-local",
        "name": "FFmpeg Studio Local",
        "badge": "FREE",
        "unit_price": 0,
        "base_fee": 0,
        "rate_display": "0 xu/giây",
        "description": "Dựng video trực tiếp từ ảnh & audio đã duyệt trong dự án.",
    },
    {
        "id": "huggingface",
        "name": "Hugging Face Open",
        "badge": "TIẾT KIỆM",
        "unit_price": 1,
        "base_fee": 0,
        "rate_display": "từ 1 xu/giây",
        "description": "Model mã nguồn mở · chi phí thấp nhất cho bản thử nghiệm.",
    },
    {
        "id": "moneyprinterturbo",
        "name": "MoneyPrinterTurbo",
        "badge": "TIẾT KIỆM",
        "unit_price": 1,
        "base_fee": 2,
        "base_label": "video",
        "rate_display": "1 xu/giây + 2/video",
        "description": "Tự động ghép cảnh ngắn dọc 9:16 có phụ đề.",
    },
    {
        "id": "agnes",
        "name": "Agnes Video",
        "badge": "CHUẨN",
        "unit_price": 2,
        "base_fee": 0,
        "rate_display": "từ 2 xu/giây",
        "description": "Cân bằng tốc độ và chất lượng khung hình.",
    },
    {
        "id": "shortdeck",
        "name": "ShortDeck",
        "badge": "CHUẨN",
        "unit_price": 2,
        "base_fee": 0,
        "rate_display": "từ 2 xu/giây",
        "description": "Tối ưu nhịp cắt nhanh cho TikTok / Reels / Shorts.",
    },
    {
        "id": "narratoai",
        "name": "NarratoAI (Biên tập)",
        "badge": "CHUẨN",
        "unit_price": 2,
        "base_fee": 4,
        "base_label": "dự án",
        "rate_display": "2 xu/giây + 4/dự án",
        "description": "Tự động cắt dựng & thuyết minh lại video render sẵn.",
    },
    {
        "id": "replicate",
        "name": "Replicate Video",
        "badge": "CHUẨN",
        "unit_price": 3,
        "base_fee": 0,
        "rate_display": "từ 3 xu/giây",
        "description": "Hỗ trợ đa model mã nguồn mở độ phân giải cao.",
    },
    {
        "id": "fal",
        "name": "fal.ai Fast",
        "badge": "CHUẨN",
        "unit_price": 3,
        "base_fee": 0,
        "rate_display": "từ 3 xu/giây",
        "description": "Hạ tầng GPU tốc độ cao, độ trễ thấp.",
    },
    {
        "id": "luma",
        "name": "Luma Dream Machine",
        "badge": "PRO",
        "unit_price": 4,
        "base_fee": 0,
        "rate_display": "từ 4 xu/giây",
        "description": "Chuyển động máy quay điện ảnh & giữ nhất quán ánh sáng.",
    },
    {
        "id": "runway",
        "name": "Runway Gen-4 Turbo",
        "badge": "PRO",
        "unit_price": 5,
        "base_fee": 0,
        "rate_display": "từ 5 xu/giây",
        "description": "Chuẩn sản xuất phim ngắn & điều khiển chuyển động cao cấp.",
    },
]

VIDEO_ENGINE_DEFAULT_DURATION_SECONDS = 5


def calculate_video_engine_quote(
    engine_id: str,
    duration_seconds: int = VIDEO_ENGINE_DEFAULT_DURATION_SECONDS,
) -> dict[str, Any]:
    """Return the server-authoritative Xu quote for one video engine job."""
    engine = next(
        (item for item in VIDEO_ENGINE_PRICING if item["id"] == engine_id),
        None,
    )
    if engine is None:
        raise ValueError(f"Unknown video engine: {engine_id}")

    duration = max(1, min(600, int(duration_seconds)))
    unit_price = int(engine["unit_price"])
    base_fee = int(engine.get("base_fee") or 0)
    total = base_fee + unit_price * duration
    formula = (
        "Miễn phí · 0 xu"
        if total == 0
        else f"{unit_price} xu/giây × {duration} giây"
        + (f" + {base_fee} xu ({engine.get('base_label', 'phí cơ bản')})" if base_fee else "")
    )
    return {
        "engine_id": engine_id,
        "engine_name": engine["name"],
        "billing_mode": "free" if total == 0 else "per_second",
        "unit_price": unit_price,
        "base_fee": base_fee,
        "duration_seconds": duration,
        "total_xu": total,
        "vnd_estimate": total * BASE_VND_PER_XU,
        "formula_text": formula,
        "rate_display": engine["rate_display"],
    }


# Per-tool billing configuration overrides (default duration / quantity options).
TOOL_DURATION_OVERRIDES: dict[str, dict[str, Any]] = {
    "text-to-video": {"billing_mode": "per_second", "default_duration": 5, "duration_options": [5, 10, 15, 30]},
    "image-to-video": {"billing_mode": "per_second", "default_duration": 5, "duration_options": [5, 10, 15]},
    "video-to-video": {"billing_mode": "per_second", "default_duration": 5, "duration_options": [5, 10, 15, 30]},
    "video-upscaler": {"billing_mode": "per_second", "default_duration": 10, "duration_options": [5, 10, 30, 60]},
    "video-translator": {"billing_mode": "per_second", "default_duration": 15, "duration_options": [10, 15, 30, 60]},
    "video-scene-generator": {"billing_mode": "per_second", "default_duration": 5, "duration_options": [5, 10, 15, 30]},
    "video-editor": {"billing_mode": "per_run", "default_duration": 1, "duration_options": []},
    "video-summarizer": {"billing_mode": "per_run", "default_duration": 1, "duration_options": []},
    "subtitle-remover": {"billing_mode": "per_second", "default_duration": 15, "duration_options": [10, 15, 30, 60]},
    "video-logo-removal": {"billing_mode": "per_second", "default_duration": 15, "duration_options": [10, 15, 30, 60]},
    "voice-dubbing": {"billing_mode": "per_second", "default_duration": 10, "duration_options": [5, 10, 20, 30, 60]},
    "text-to-speech": {"billing_mode": "per_second", "default_duration": 10, "duration_options": [5, 10, 20, 30, 60]},
    "voice-cloning": {"billing_mode": "per_second", "default_duration": 10, "duration_options": [5, 10, 20, 30]},
    "voice-changer": {"billing_mode": "per_second", "default_duration": 10, "duration_options": [5, 10, 20, 30]},
    "podcast-generator": {"billing_mode": "per_second", "default_duration": 30, "duration_options": [15, 30, 60, 120]},
    "audio-translator": {"billing_mode": "per_second", "default_duration": 15, "duration_options": [10, 15, 30, 60]},
    "background-music": {"billing_mode": "per_second", "default_duration": 15, "duration_options": [10, 15, 30, 60]},
    "noise-reduction": {"billing_mode": "per_second", "default_duration": 15, "duration_options": [10, 15, 30, 60]},
    "image-generator": {"billing_mode": "per_image", "default_quantity": 1, "quantity_options": [1, 2, 4]},
    "image-editor": {"billing_mode": "per_image", "default_quantity": 1, "quantity_options": [1, 2, 4]},
    "background-remover": {"billing_mode": "per_image", "default_quantity": 1, "quantity_options": [1, 2, 4]},
    "background-changer": {"billing_mode": "per_image", "default_quantity": 1, "quantity_options": [1, 2, 4]},
    "image-upscaler": {"billing_mode": "per_image", "default_quantity": 1, "quantity_options": [1, 2, 4]},
    "inpainting": {"billing_mode": "per_image", "default_quantity": 1, "quantity_options": [1, 2, 4]},
    "logo-removal": {"billing_mode": "per_image", "default_quantity": 1, "quantity_options": [1, 2, 4]},
    "character-creator": {"billing_mode": "per_image", "default_quantity": 1, "quantity_options": [1, 2, 4]},
}


def get_models_for_tool(tool: dict[str, Any]) -> list[dict[str, Any]]:
    group = tool.get("group", "movie")
    base_models = MODEL_TIERS_BY_GROUP.get(group, MODEL_TIERS_BY_GROUP["movie"])
    override = TOOL_DURATION_OVERRIDES.get(tool["id"], {})
    tool_mode = override.get("billing_mode")

    # Video utilities like editor/summarizer should show per-run pricing cleanly.
    if group == "video" and tool_mode == "per_run":
        return [
            {
                "id": "cinai-edit-free",
                "name": "CINAI Local Cut",
                "badge": "FREE",
                "billing_mode": "free",
                "unit_price": 0,
                "base_fee": 0,
                "unit_label": "lượt",
                "rate_display": "0 xu/lượt",
                "speed_note": "Phân tích & cắt thô miễn phí",
            },
            {
                "id": "cinai-edit-std",
                "name": "Smart Pacing Engine",
                "badge": "CHUẨN",
                "billing_mode": "per_run",
                "unit_price": 2,
                "base_fee": 0,
                "unit_label": "lượt",
                "rate_display": "2 xu/lượt",
                "speed_note": "Tự động chọn highlight & nhịp chuyển cảnh",
            },
            {
                "id": "cinai-edit-pro",
                "name": "Director Montage Pro",
                "badge": "PRO",
                "billing_mode": "per_run",
                "unit_price": 5,
                "base_fee": 0,
                "unit_label": "lượt",
                "rate_display": "5 xu/lượt",
                "speed_note": "Trailer nhịp bass + đề xuất sound design",
            },
        ]

    # Voice-dubbing belongs to group "movie" visually but bills per second like audio.
    if tool["id"] == "voice-dubbing":
        return [dict(m) for m in MODEL_TIERS_BY_GROUP["audio"]]

    return [dict(m) for m in base_models]


def pick_default_model_id(tool: dict[str, Any], models: list[dict[str, Any]]) -> str:
    if not models:
        return "cinai-local"
    base_cost = int(tool.get("cost") or 0)
    badge = str(tool.get("badge") or "").upper()
    if badge == "PRO" and len(models) > 1:
        return models[-1]["id"]
    if base_cost >= 2 and len(models) > 2:
        return models[2]["id"]
    if base_cost >= 1 and len(models) > 1:
        return models[1]["id"]
    return models[0]["id"]


def build_card_rate_label(tool: dict[str, Any], models: list[dict[str, Any]]) -> str:
    override = TOOL_DURATION_OVERRIDES.get(tool["id"], {})
    mode = override.get("billing_mode")
    if not models:
        cost = int(tool.get("cost") or 0)
        return "0 xu/lượt" if cost == 0 else f"{cost} xu/lượt"

    default_model = next(
        (m for m in models if m["id"] == pick_default_model_id(tool, models)),
        models[0],
    )
    if mode == "per_second":
        if default_model["unit_price"] == 0:
            paid = [m["unit_price"] for m in models if m["unit_price"] > 0]
            return f"0–{max(paid)} xu/giây" if paid else "0 xu/giây"
        return f"từ {default_model['unit_price']} xu/giây"
    if mode == "per_image":
        if default_model["unit_price"] == 0:
            paid = [m["unit_price"] for m in models if m["unit_price"] > 0]
            return f"0–{max(paid)} xu/ảnh" if paid else "0 xu/ảnh"
        return f"từ {default_model['unit_price']} xu/ảnh"
    if default_model["unit_price"] == 0:
        return "0 xu/lượt"
    return f"{default_model['unit_price']} xu/lượt"


def calculate_tool_quote(
    tool: dict[str, Any],
    model_id: str | None = None,
    duration_seconds: int | None = None,
    quantity: int | None = None,
) -> dict[str, Any]:
    """Compute authoritative Xu cost on the server for executing a tool."""
    models = get_models_for_tool(tool)
    default_id = pick_default_model_id(tool, models)
    selected = next((m for m in models if m["id"] == model_id), None)
    if selected is None:
        selected = next((m for m in models if m["id"] == default_id), models[0])

    override = TOOL_DURATION_OVERRIDES.get(tool["id"], {})
    billing_mode = selected["billing_mode"]
    if billing_mode == "free":
        return {
            "currency": CURRENCY_UNIT,
            "model_id": selected["id"],
            "model_name": selected["name"],
            "model_badge": selected["badge"],
            "billing_mode": "free",
            "unit_price": 0,
            "base_fee": 0,
            "units": 1,
            "unit_label": selected["unit_label"],
            "total_xu": 0,
            "vnd_estimate": 0,
            "formula_text": "Miễn phí · 0 xu",
        }

    if billing_mode == "per_second":
        allowed = override.get("duration_options") or [5, 10, 15, 30, 60]
        default_dur = int(override.get("default_duration") or 5)
        try:
            dur = int(duration_seconds) if duration_seconds is not None else default_dur
        except (TypeError, ValueError):
            dur = default_dur
        dur = max(1, min(600, dur))
        if allowed and dur not in allowed and dur > max(allowed):
            dur = max(allowed)
        unit_price = int(selected["unit_price"])
        base_fee = int(selected.get("base_fee") or 0)
        total = base_fee + unit_price * dur
        base_part = f" + {base_fee} xu ({selected.get('base_label', 'khởi tạo')})" if base_fee else ""
        return {
            "currency": CURRENCY_UNIT,
            "model_id": selected["id"],
            "model_name": selected["name"],
            "model_badge": selected["badge"],
            "billing_mode": "per_second",
            "unit_price": unit_price,
            "base_fee": base_fee,
            "units": dur,
            "unit_label": "giây",
            "total_xu": total,
            "vnd_estimate": total * BASE_VND_PER_XU,
            "formula_text": f"{unit_price} xu/giây × {dur} giây{base_part}",
        }

    if billing_mode == "per_image":
        default_qty = int(override.get("default_quantity") or 1)
        try:
            qty = int(quantity) if quantity is not None else default_qty
        except (TypeError, ValueError):
            qty = default_qty
        qty = max(1, min(8, qty))
        unit_price = int(selected["unit_price"])
        base_fee = int(selected.get("base_fee") or 0)
        total = base_fee + unit_price * qty
        return {
            "currency": CURRENCY_UNIT,
            "model_id": selected["id"],
            "model_name": selected["name"],
            "model_badge": selected["badge"],
            "billing_mode": "per_image",
            "unit_price": unit_price,
            "base_fee": base_fee,
            "units": qty,
            "unit_label": "ảnh",
            "total_xu": total,
            "vnd_estimate": total * BASE_VND_PER_XU,
            "formula_text": f"{unit_price} xu/ảnh × {qty} ảnh",
        }

    # per_run fallback
    unit_price = int(selected["unit_price"])
    base_fee = int(selected.get("base_fee") or 0)
    total = base_fee + unit_price
    return {
        "currency": CURRENCY_UNIT,
        "model_id": selected["id"],
        "model_name": selected["name"],
        "model_badge": selected["badge"],
        "billing_mode": "per_run",
        "unit_price": unit_price,
        "base_fee": base_fee,
        "units": 1,
        "unit_label": "lượt",
        "total_xu": total,
        "vnd_estimate": total * BASE_VND_PER_XU,
        "formula_text": f"{total} xu/lượt",
    }


def enrich_tool_with_pricing(tool: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of a tool dict enriched with authoritative Xu pricing metadata."""
    enriched = dict(tool)
    override = TOOL_DURATION_OVERRIDES.get(tool["id"], {})
    models = get_models_for_tool(tool)
    default_model_id = pick_default_model_id(tool, models)
    quote = calculate_tool_quote(
        tool,
        model_id=default_model_id,
        duration_seconds=override.get("default_duration"),
        quantity=override.get("default_quantity"),
    )
    enriched["pricing"] = {
        "currency": CURRENCY_UNIT,
        "billing_mode": override.get("billing_mode", "per_run"),
        "default_model_id": default_model_id,
        "default_duration": override.get("default_duration"),
        "duration_options": override.get("duration_options", []),
        "default_quantity": override.get("default_quantity", 1),
        "quantity_options": override.get("quantity_options", []),
        "display_rate": build_card_rate_label(tool, models),
        "default_total_xu": quote["total_xu"],
        "vnd_per_xu": BASE_VND_PER_XU,
        "models": models,
    }
    enriched["display_cost"] = quote["total_xu"]
    enriched["display_rate"] = enriched["pricing"]["display_rate"]
    return enriched


def build_pricing_catalog_payload(tools: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "currency_unit": CURRENCY_UNIT,
        "vnd_per_xu": BASE_VND_PER_XU,
        "daily_bonus_xu": DAILY_BONUS_XU,
        "daily_bonus_cooldown_seconds": DAILY_BONUS_COOLDOWN_SECONDS,
        "signup_bonus_xu": SIGNUP_BONUS_XU,
        "referral_bonus_xu": REFERRAL_BONUS_XU,
        "packages": list(TOPUP_PACKAGES.values()),
        "video_engines": VIDEO_ENGINE_PRICING,
        "tools": [enrich_tool_with_pricing(t) for t in tools],
    }
