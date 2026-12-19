"""API routes for AI Tool Gallery, Execution Hub, Credits and History."""

import json
import hmac
import secrets
from typing import Optional, Dict, Any, Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_access_token, get_current_user
from app.services.tools_catalog import TOOLS_CATALOG, CATEGORIES
from app.services.tools_executor import execute_tool, get_tool_by_id

router = APIRouter(tags=["AI Tools & Gallery"])


def _ensure_tools_tables() -> None:
    """Ensure SQLite/DB tables exist for user_credits and tool_executions."""
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS user_credits (
                user_id INTEGER PRIMARY KEY,
                balance INTEGER NOT NULL DEFAULT 100,
                tier TEXT NOT NULL DEFAULT 'Creator Free',
                total_earned INTEGER NOT NULL DEFAULT 100,
                total_spent INTEGER NOT NULL DEFAULT 0,
                referral_code TEXT DEFAULT 'CINAI-CREATOR-VIP',
                last_daily_claim TEXT
            );
            CREATE TABLE IF NOT EXISTS tool_executions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 1,
                tool_id TEXT NOT NULL,
                tool_name TEXT NOT NULL,
                category TEXT,
                input_summary TEXT,
                output_data TEXT,
                credits_cost INTEGER DEFAULT 0,
                duration_ms INTEGER DEFAULT 0,
                status TEXT DEFAULT 'completed',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS credit_topup_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                package_code TEXT NOT NULL,
                credits INTEGER NOT NULL,
                amount_vnd INTEGER NOT NULL,
                payment_reference TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL DEFAULT 'pending',
                sepay_transaction_id TEXT UNIQUE,
                paid_amount_vnd INTEGER,
                paid_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_credit_topup_orders_user
                ON credit_topup_orders(user_id, id DESC);
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO user_credits (user_id, balance, tier, total_earned, total_spent, referral_code)
            VALUES (1, 100, 'Creator Free', 100, 0, 'CINAI-CREATOR-VIP');
            """
        )


def _resolve_session_user_id(request: Request) -> int:
    token = request.cookies.get("cinai_access_token")
    if not token:
        return 1
    try:
        payload = decode_access_token(token)
        return int(payload.get("sub") or 1)
    except Exception:
        return 1


def _ensure_user_credit_row(conn, user_id: int) -> None:
    conn.execute(
        """
        INSERT OR IGNORE INTO user_credits
            (user_id, balance, tier, total_earned, total_spent, referral_code)
        VALUES (?, 100, 'Creator Free', 100, 0, ?)
        """,
        (user_id, "CINAI-CREATOR-VIP" if user_id == 1 else f"CINAI-U{user_id}-VIP"),
    )


_ensure_tools_tables()


class ToolExecutionRequest(BaseModel):
    inputs: Dict[str, Any] = {}
    project_id: Optional[int] = None


class TopupRequest(BaseModel):
    package_code: Literal["starter", "creator", "studio"]


class SePayWebhookPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    transaction_id: str | int = Field(alias="id")
    transfer_type: str = Field(alias="transferType")
    transfer_amount: int = Field(alias="transferAmount", gt=0)
    content: str = Field(min_length=1)
    account_number: str = Field(alias="accountNumber", min_length=1)


class PromoCodeRequest(BaseModel):
    code: str


@router.get("/tools")
def list_tools(
    group: Optional[str] = Query(None, description="Filter by group: movie, image, video, audio, marketing, dev"),
    badge: Optional[str] = Query(None, description="Filter by badge: FREE, LOCAL, FREE TIER, PRO"),
    q: Optional[str] = Query(None, description="Search keyword in title, description, or group"),
):
    results = TOOLS_CATALOG
    if group and group != "all":
        results = [t for t in results if t["group"] == group]
    if badge and badge != "all":
        results = [t for t in results if t["badge"].upper() == badge.upper()]
    if q:
        kw = q.strip().lower()
        results = [
            t for t in results
            if kw in t["name"].lower()
            or kw in t["desc"].lower()
            or kw in t["group_name"].lower()
            or kw in t["id"].lower()
        ]
    return {"total": len(results), "tools": results}


@router.get("/tools/categories")
def get_categories():
    return {"categories": CATEGORIES}


@router.get("/tools/{tool_id}")
def get_tool_details(tool_id: str):
    tool = get_tool_by_id(tool_id)
    if not tool:
        raise HTTPException(status_code=404, detail="Không tìm thấy công cụ yêu cầu.")
    return tool


@router.post("/tools/{tool_id}/execute")
def run_tool(tool_id: str, body: ToolExecutionRequest, request: Request):
    tool = get_tool_by_id(tool_id)
    if not tool:
        raise HTTPException(status_code=404, detail="Không tìm thấy công cụ yêu cầu.")

    cost = tool.get("cost", 0)
    user_id = _resolve_session_user_id(request)

    with get_db() as conn:
        _ensure_user_credit_row(conn, user_id)
        row = conn.execute(
            "SELECT balance, total_spent FROM user_credits WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        current_balance = row[0] if row else 100
        total_spent = row[1] if row else 0

        if current_balance < cost:
            raise HTTPException(
                status_code=402,
                detail=(
                    f"Số dư Credits không đủ ({current_balance} < {cost} Credits). "
                    "Vui lòng nhận 50 Credits miễn phí hàng ngày hoặc nạp thêm để tiếp tục!"
                ),
            )

        new_balance = current_balance - cost
        conn.execute(
            "UPDATE user_credits SET balance = ?, total_spent = ? WHERE user_id = ?",
            (new_balance, total_spent + cost, user_id),
        )

    try:
        execution_output = execute_tool(tool_id, body.inputs)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi khi thực thi công cụ: {exc}")

    input_summary = ", ".join(f"{k}: {str(v)[:30]}" for k, v in body.inputs.items())[:200]
    output_json = json.dumps(execution_output.get("data", {}), ensure_ascii=False)

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO tool_executions
                (user_id, tool_id, tool_name, category, input_summary, output_data, credits_cost, duration_ms, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'completed')
            """,
            (
                user_id,
                tool_id,
                tool["name"],
                tool["group"],
                input_summary,
                output_json,
                cost,
                execution_output.get("duration_ms", 350),
            ),
        )

    return {
        "execution": execution_output,
        "remaining_credits": new_balance,
        "credits_deducted": cost,
        "message": f"Thực thi '{tool['name']}' thành công!",
    }


@router.get("/tools/history/list")
def list_execution_history(request: Request, limit: int = 30):
    user_id = _resolve_session_user_id(request)
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, tool_id, tool_name, category, input_summary, output_data, credits_cost, duration_ms, status, created_at
            FROM tool_executions
            WHERE user_id = ? OR user_id = 1
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()

    history = []
    for r in rows:
        data_obj = {}
        try:
            data_obj = json.loads(r[5]) if r[5] else {}
        except Exception:
            pass
        history.append(
            {
                "id": r[0],
                "tool_id": r[1],
                "tool_name": r[2],
                "category": r[3],
                "input_summary": r[4],
                "data": data_obj,
                "credits_cost": r[6],
                "duration_ms": r[7],
                "status": r[8],
                "created_at": r[9],
            }
        )
    return {"total": len(history), "history": history}


@router.get("/credits")
def get_user_credits(request: Request):
    user_id = _resolve_session_user_id(request)
    with get_db() as conn:
        _ensure_user_credit_row(conn, user_id)
        row = conn.execute(
            "SELECT balance, tier, total_earned, total_spent, referral_code, last_daily_claim FROM user_credits WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        return {
            "balance": row[0],
            "tier": row[1],
            "total_earned": row[2],
            "total_spent": row[3],
            "referral_code": row[4] or "CINAI-CREATOR-VIP",
            "last_daily_claim": row[5],
        }


@router.post("/credits/claim-daily")
def claim_daily_bonus(request: Request):
    user_id = _resolve_session_user_id(request)
    with get_db() as conn:
        _ensure_user_credit_row(conn, user_id)
        row = conn.execute(
            "SELECT balance, total_earned FROM user_credits WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        curr_balance = row[0] if row else 100
        curr_earned = row[1] if row else 100
        new_balance = curr_balance + 50
        conn.execute(
            "UPDATE user_credits SET balance = ?, total_earned = ?, last_daily_claim = CURRENT_TIMESTAMP WHERE user_id = ?",
            (new_balance, curr_earned + 50, user_id),
        )
    return {
        "message": "Chúc mừng! Bạn đã nhận thành công +50 Credits miễn phí hôm nay!",
        "bonus_added": 50,
        "new_balance": new_balance,
    }


@router.post("/credits/topup", status_code=201)
def topup_credits(
    body: TopupRequest,
    user: dict = Depends(get_current_user),
):
    packages = {
        "starter": {"credits": 100, "amount_vnd": 52_000},
        "creator": {"credits": 250, "amount_vnd": 130_000},
        "studio": {"credits": 600, "amount_vnd": 260_000},
    }
    package = packages[body.package_code]
    reference = f"CINAI{secrets.token_hex(6).upper()}"
    with get_db() as conn:
        cursor = conn.execute(
            """
            INSERT INTO credit_topup_orders
                (user_id, package_code, credits, amount_vnd, payment_reference)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                user["id"],
                body.package_code,
                package["credits"],
                package["amount_vnd"],
                reference,
            ),
        )
        order_id = cursor.lastrowid
    return {
        "order_id": order_id,
        "package_code": body.package_code,
        "credits": package["credits"],
        "amount_vnd": package["amount_vnd"],
        "payment_reference": reference,
        "status": "pending",
        "qr_url": "/payment-assets/payment-qr.png",
        "automatic_confirmation_configured": bool(
            settings.SEPAY_WEBHOOK_API_KEY and settings.SEPAY_BANK_ACCOUNT
        ),
        "message": "Đơn nạp đang chờ thanh toán. Credits chỉ được cộng sau khi SePay xác nhận tiền đã vào tài khoản.",
    }


@router.get("/credits/topup-orders/{order_id}")
def get_topup_order(
    order_id: int,
    user: dict = Depends(get_current_user),
):
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT id, package_code, credits, amount_vnd, payment_reference,
                status, created_at, paid_at
            FROM credit_topup_orders
            WHERE id = ? AND user_id = ?
            """,
            (order_id, user["id"]),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn nạp.")
    return dict(row)


@router.post("/payments/sepay/webhook")
def receive_sepay_webhook(payload: SePayWebhookPayload, request: Request):
    webhook_key = settings.SEPAY_WEBHOOK_API_KEY
    bank_account = settings.SEPAY_BANK_ACCOUNT
    if not webhook_key or not bank_account:
        raise HTTPException(
            status_code=503,
            detail="SePay chưa được cấu hình đầy đủ trên máy chủ.",
        )

    auth_scheme, separator, supplied_key = request.headers.get(
        "authorization", ""
    ).partition(" ")
    if (
        not separator
        or auth_scheme.casefold() != "apikey"
        or not hmac.compare_digest(supplied_key, webhook_key)
    ):
        raise HTTPException(status_code=401, detail="Webhook không được xác thực.")

    if payload.transfer_type.casefold() != "in":
        return {"status": "ignored", "reason": "not_incoming"}
    if not hmac.compare_digest(
        payload.account_number.strip(), bank_account.strip()
    ):
        return {"status": "ignored", "reason": "different_account"}

    transaction_id = str(payload.transaction_id)
    with get_db() as conn:
        previous = conn.execute(
            "SELECT id, status FROM credit_topup_orders WHERE sepay_transaction_id = ?",
            (transaction_id,),
        ).fetchone()
        if previous is not None:
            return {"status": "already_processed"}

        pending_orders = conn.execute(
            """
            SELECT id, user_id, credits, amount_vnd, payment_reference
            FROM credit_topup_orders
            WHERE status = 'pending'
            ORDER BY id
            """
        ).fetchall()
        order = next(
            (
                candidate
                for candidate in pending_orders
                if candidate["payment_reference"] in payload.content.upper()
            ),
            None,
        )
        if order is None:
            return {"status": "ignored", "reason": "no_matching_order"}
        if order["amount_vnd"] != payload.transfer_amount:
            return {"status": "ignored", "reason": "amount_mismatch"}

        updated = conn.execute(
            """
            UPDATE credit_topup_orders
            SET status = 'paid', sepay_transaction_id = ?,
                paid_amount_vnd = ?, paid_at = CURRENT_TIMESTAMP
            WHERE id = ? AND status = 'pending'
            """,
            (transaction_id, payload.transfer_amount, order["id"]),
        )
        if updated.rowcount != 1:
            return {"status": "already_processed"}

        _ensure_user_credit_row(conn, order["user_id"])
        conn.execute(
            """
            UPDATE user_credits
            SET balance = balance + ?, total_earned = total_earned + ?
            WHERE user_id = ?
            """,
            (order["credits"], order["credits"], order["user_id"]),
        )

    return {
        "status": "paid",
        "order_id": order["id"],
        "credits_added": order["credits"],
    }


@router.get("/affiliate")
def get_affiliate_info(request: Request):
    user_id = _resolve_session_user_id(request)
    with get_db() as conn:
        _ensure_user_credit_row(conn, user_id)
        row = conn.execute(
            "SELECT referral_code FROM user_credits WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        code = row[0] if row else "CINAI-CREATOR-VIP"
    return {
        "referral_link": f"https://cinai.vn/ref?code={code.lower()}",
        "referral_code": code,
        "tier": "Bạc (Tiêu chuẩn 10%)",
        "next_tier": "Vàng (15% - từ 1,000 credits)",
        "withdrawable_balance_credits": 0.0,
        "withdrawable_vnd": 0,
        "exchange_rate": "10 credits = 25,000 VNĐ",
        "min_withdraw": "50 credits (125,000 VNĐ)",
        "rules": [
            "Nhận 10% doanh thu nạp Credit từ mỗi nhà sáng tạo được bạn giới thiệu.",
            "Nhận thêm 10% Credits thưởng ngay khi người được giới thiệu thanh toán.",
            "Tỷ lệ quy đổi tiền mặt minh bạch: 10 Credits = 25,000 VNĐ.",
            "Hỗ trợ rút về mọi tài khoản ngân hàng Việt Nam hoặc ví điện tử trong 24h.",
        ],
    }


@router.post("/affiliate/apply-code")
def apply_promo_code(body: PromoCodeRequest, request: Request):
    code = body.code.strip().upper()
    if not code:
        raise HTTPException(status_code=400, detail="Vui lòng nhập mã giới thiệu.")
    user_id = _resolve_session_user_id(request)
    with get_db() as conn:
        _ensure_user_credit_row(conn, user_id)
        row = conn.execute(
            "SELECT balance, total_earned, referral_code FROM user_credits WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        own_code = (row[2] or "CINAI-CREATOR-VIP").upper() if row else "CINAI-CREATOR-VIP"
        if code == own_code or code == "CINAI-CREATOR-VIP":
            raise HTTPException(status_code=400, detail="Không được nhập mã của chính mình.")
        curr_balance = row[0] if row else 100
        curr_earned = row[1] if row else 100
        new_balance = curr_balance + 20
        conn.execute(
            "UPDATE user_credits SET balance = ?, total_earned = ? WHERE user_id = ?",
            (new_balance, curr_earned + 20, user_id),
        )
    return {
        "message": f"Áp dụng thành công mã '{code}'! Bạn được tặng thêm +20 Credits khởi đầu.",
        "bonus_added": 20,
        "new_balance": new_balance,
    }
