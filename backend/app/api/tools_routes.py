"""API routes for AI Tool Gallery, Execution Hub, Xu Billing, Ledger, and History."""

import hmac
import json
import secrets
from datetime import datetime, timezone
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_access_token, get_current_user
from app.services.credits_service import (
    ensure_user_credit_row as _ensure_user_credit_row,
    record_credit_transaction as _record_tx,
)
from app.services.pricing_engine import (
    BASE_VND_PER_XU,
    CURRENCY_UNIT,
    DAILY_BONUS_COOLDOWN_SECONDS,
    DAILY_BONUS_XU,
    REFERRAL_BONUS_XU,
    SIGNUP_BONUS_XU,
    TOPUP_PACKAGES,
    build_pricing_catalog_payload,
    calculate_tool_quote,
    enrich_tool_with_pricing,
)
from app.services.tools_catalog import CATEGORIES, TOOLS_CATALOG
from app.services.tools_executor import execute_tool, get_tool_by_id

router = APIRouter(tags=["AI Tools & Gallery"])


def _safe_add_column(conn, table: str, column: str, definition: str) -> None:
    try:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    except Exception:
        # Column already exists (SQLite & PostgreSQL safe fallback)
        pass


def _ensure_tools_tables() -> None:
    """Ensure DB tables exist for user_credits, tool_executions, topup orders, and Xu ledger."""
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
                model_id TEXT,
                model_name TEXT,
                billing_detail TEXT,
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
            CREATE TABLE IF NOT EXISTS credit_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                tx_type TEXT NOT NULL,
                amount INTEGER NOT NULL,
                balance_after INTEGER NOT NULL,
                description TEXT NOT NULL,
                reference_id TEXT,
                model_id TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_credit_topup_orders_user
                ON credit_topup_orders(user_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_credit_transactions_user
                ON credit_transactions(user_id, id DESC);
            """
        )
        _safe_add_column(conn, "tool_executions", "model_id", "TEXT")
        _safe_add_column(conn, "tool_executions", "model_name", "TEXT")
        _safe_add_column(conn, "tool_executions", "billing_detail", "TEXT")
        conn.execute(
            """
            INSERT OR IGNORE INTO user_credits
                (user_id, balance, tier, total_earned, total_spent, referral_code)
            VALUES (1, ?, 'Creator Free', ?, 0, 'CINAI-CREATOR-VIP');
            """,
            (SIGNUP_BONUS_XU, SIGNUP_BONUS_XU),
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


def _daily_claim_status(last_claim_raw: str | None) -> tuple[bool, int]:
    if not last_claim_raw:
        return True, 0
    raw = str(last_claim_raw).strip()
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        try:
            parsed = datetime.strptime(raw[:19], "%Y-%m-%d %H:%M:%S").replace(
                tzinfo=timezone.utc
            )
        except ValueError:
            return True, 0
    elapsed = (datetime.now(timezone.utc) - parsed).total_seconds()
    remaining = int(max(0, DAILY_BONUS_COOLDOWN_SECONDS - elapsed))
    return remaining == 0, remaining


def _format_wait_duration(seconds: int) -> str:
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    if hours > 0:
        return f"{hours} giờ {minutes} phút"
    return f"{max(1, minutes)} phút"


_ensure_tools_tables()


class ToolExecutionRequest(BaseModel):
    inputs: Dict[str, Any] = {}
    project_id: Optional[int] = None
    model_id: Optional[str] = Field(default=None, max_length=64)
    duration_seconds: Optional[int] = Field(default=None, ge=1, le=600)
    quantity: Optional[int] = Field(default=None, ge=1, le=8)


class ToolQuoteRequest(BaseModel):
    model_id: Optional[str] = Field(default=None, max_length=64)
    duration_seconds: Optional[int] = Field(default=None, ge=1, le=600)
    quantity: Optional[int] = Field(default=None, ge=1, le=8)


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


@router.get("/pricing/catalog")
def get_pricing_catalog():
    """Return authoritative Xu pricing catalog for tools, video engines, and top-up packs."""
    return build_pricing_catalog_payload(TOOLS_CATALOG)


@router.get("/credits/packages")
def get_credit_packages():
    return {
        "currency_unit": CURRENCY_UNIT,
        "vnd_per_xu": BASE_VND_PER_XU,
        "packages": list(TOPUP_PACKAGES.values()),
    }


@router.get("/tools")
def list_tools(
    group: Optional[str] = Query(
        None, description="Filter by group: movie, image, video, audio, marketing, dev"
    ),
    badge: Optional[str] = Query(
        None, description="Filter by badge: FREE, LOCAL, FREE TIER, PRO"
    ),
    q: Optional[str] = Query(
        None, description="Search keyword in title, description, or group"
    ),
):
    results = TOOLS_CATALOG
    if group and group != "all":
        results = [t for t in results if t["group"] == group]
    if badge and badge != "all":
        results = [t for t in results if t["badge"].upper() == badge.upper()]
    if q:
        kw = q.strip().lower()
        results = [
            t
            for t in results
            if kw in t["name"].lower()
            or kw in t["desc"].lower()
            or kw in t["group_name"].lower()
            or kw in t["id"].lower()
        ]
    return {
        "total": len(results),
        "currency_unit": CURRENCY_UNIT,
        "tools": [enrich_tool_with_pricing(t) for t in results],
    }


@router.get("/tools/categories")
def get_categories():
    return {"categories": CATEGORIES}


@router.get("/tools/{tool_id}")
def get_tool_details(tool_id: str):
    tool = get_tool_by_id(tool_id)
    if not tool:
        raise HTTPException(status_code=404, detail="Không tìm thấy công cụ yêu cầu.")
    return enrich_tool_with_pricing(tool)


@router.post("/tools/{tool_id}/quote")
def quote_tool(tool_id: str, body: ToolQuoteRequest, request: Request):
    tool = get_tool_by_id(tool_id)
    if not tool:
        raise HTTPException(status_code=404, detail="Không tìm thấy công cụ yêu cầu.")

    quote = calculate_tool_quote(
        tool,
        model_id=body.model_id,
        duration_seconds=body.duration_seconds,
        quantity=body.quantity,
    )
    user_id = _resolve_session_user_id(request)
    with get_db() as conn:
        _ensure_user_credit_row(conn, user_id)
        row = conn.execute(
            "SELECT balance FROM user_credits WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    return {
        "quote": quote,
        "remaining_credits": int(row["balance"] if row else 0),
    }


@router.post("/tools/{tool_id}/execute")
def run_tool(tool_id: str, body: ToolExecutionRequest, request: Request):
    tool = get_tool_by_id(tool_id)
    if not tool:
        raise HTTPException(status_code=404, detail="Không tìm thấy công cụ yêu cầu.")

    quote = calculate_tool_quote(
        tool,
        model_id=body.model_id,
        duration_seconds=body.duration_seconds,
        quantity=body.quantity,
    )
    cost = int(quote["total_xu"])
    user_id = _resolve_session_user_id(request)

    with get_db() as conn:
        _ensure_user_credit_row(conn, user_id)
        if cost > 0:
            updated = conn.execute(
                """
                UPDATE user_credits
                SET balance = balance - ?, total_spent = total_spent + ?
                WHERE user_id = ? AND balance >= ?
                """,
                (cost, cost, user_id, cost),
            )
            if updated.rowcount != 1:
                curr_row = conn.execute(
                    "SELECT balance FROM user_credits WHERE user_id = ?",
                    (user_id,),
                ).fetchone()
                curr_balance = curr_row[0] if curr_row else 0
                raise HTTPException(
                    status_code=402,
                    detail=(
                        f"Số dư xu không đủ ({curr_balance:,} < {cost:,} xu cho "
                        f"{quote['model_name']} · {quote['formula_text']}). "
                        "Vui lòng nhận quà hàng ngày hoặc nạp thêm xu để tiếp tục."
                    ),
                )
        row = conn.execute(
            "SELECT balance FROM user_credits WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        new_balance = row[0] if row else 0
        if cost > 0:
            _record_tx(
                conn,
                user_id,
                "tool_charge",
                -cost,
                new_balance,
                f"{tool['name']} · {quote['model_name']} ({quote['formula_text']})",
                reference_id=tool_id,
                model_id=quote["model_id"],
            )

    try:
        execution_output = execute_tool(tool_id, body.inputs)
    except Exception as exc:
        if cost > 0:
            with get_db() as conn:
                conn.execute(
                    """
                    UPDATE user_credits
                    SET balance = balance + ?, total_spent = MAX(0, total_spent - ?)
                    WHERE user_id = ?
                    """,
                    (cost, cost, user_id),
                )
                ref_row = conn.execute(
                    "SELECT balance FROM user_credits WHERE user_id = ?",
                    (user_id,),
                ).fetchone()
                refund_balance = ref_row[0] if ref_row else new_balance + cost
                _record_tx(
                    conn,
                    user_id,
                    "tool_refund",
                    cost,
                    refund_balance,
                    f"Hoàn xu tự động do lỗi tác vụ: {tool['name']}",
                    reference_id=tool_id,
                    model_id=quote["model_id"],
                )
        raise HTTPException(
            status_code=500,
            detail=(
                f"Lỗi khi thực thi công cụ: {exc}"
                + (f" (Đã hoàn lại +{cost} xu vào ví.)" if cost > 0 else "")
            ),
        )

    input_summary = ", ".join(f"{k}: {str(v)[:30]}" for k, v in body.inputs.items())[:200]
    output_json = json.dumps(execution_output.get("data", {}), ensure_ascii=False)

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO tool_executions
                (user_id, tool_id, tool_name, category, input_summary, output_data,
                 credits_cost, duration_ms, status, model_id, model_name, billing_detail)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'completed', ?, ?, ?)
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
                quote["model_id"],
                quote["model_name"],
                quote["formula_text"],
            ),
        )

    cost_msg = "miễn phí (0 xu)" if cost == 0 else f"đã trừ {cost:,} xu"
    return {
        "execution": execution_output,
        "quote": quote,
        "currency": CURRENCY_UNIT,
        "remaining_credits": new_balance,
        "credits_deducted": cost,
        "message": f"Thực thi '{tool['name']}' thành công ({cost_msg}).",
    }


@router.get("/tools/history/list")
def list_execution_history(request: Request, limit: int = 30):
    user_id = _resolve_session_user_id(request)
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, tool_id, tool_name, category, input_summary, output_data,
                   credits_cost, duration_ms, status, created_at,
                   model_id, model_name, billing_detail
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
                "currency": CURRENCY_UNIT,
                "duration_ms": r[7],
                "status": r[8],
                "created_at": r[9],
                "model_id": r[10],
                "model_name": r[11],
                "billing_detail": r[12],
            }
        )
    return {"total": len(history), "currency_unit": CURRENCY_UNIT, "history": history}


@router.get("/credits")
def get_user_credits(request: Request):
    user_id = _resolve_session_user_id(request)
    with get_db() as conn:
        _ensure_user_credit_row(conn, user_id)
        row = conn.execute(
            """
            SELECT balance, tier, total_earned, total_spent, referral_code, last_daily_claim
            FROM user_credits WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()
    can_claim, wait_seconds = _daily_claim_status(row[5])
    return {
        "balance": row[0],
        "tier": row[1],
        "total_earned": row[2],
        "total_spent": row[3],
        "referral_code": row[4] or "CINAI-CREATOR-VIP",
        "last_daily_claim": row[5],
        "currency_unit": CURRENCY_UNIT,
        "vnd_per_xu": BASE_VND_PER_XU,
        "daily_bonus_xu": DAILY_BONUS_XU,
        "daily_claim_available": can_claim,
        "daily_claim_wait_seconds": wait_seconds,
    }


@router.get("/credits/ledger")
def list_credit_ledger(request: Request, limit: int = Query(50, ge=1, le=200)):
    user_id = _resolve_session_user_id(request)
    with get_db() as conn:
        _ensure_user_credit_row(conn, user_id)
        rows = conn.execute(
            """
            SELECT id, tx_type, amount, balance_after, description, reference_id, model_id, created_at
            FROM credit_transactions
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    return {
        "currency_unit": CURRENCY_UNIT,
        "total": len(rows),
        "transactions": [
            {
                "id": r[0],
                "tx_type": r[1],
                "amount": r[2],
                "balance_after": r[3],
                "description": r[4],
                "reference_id": r[5],
                "model_id": r[6],
                "created_at": r[7],
            }
            for r in rows
        ],
    }


@router.post("/credits/claim-daily")
def claim_daily_bonus(request: Request):
    user_id = _resolve_session_user_id(request)
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        _ensure_user_credit_row(conn, user_id)
        row = conn.execute(
            "SELECT balance, total_earned, last_daily_claim FROM user_credits WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        curr_balance = row[0] if row else SIGNUP_BONUS_XU
        curr_earned = row[1] if row else SIGNUP_BONUS_XU
        can_claim, wait_seconds = _daily_claim_status(row[2] if row else None)
        if not can_claim:
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Bạn đã nhận +{DAILY_BONUS_XU} xu hôm nay. "
                    f"Vui lòng quay lại sau {_format_wait_duration(wait_seconds)}."
                ),
            )
        new_balance = curr_balance + DAILY_BONUS_XU
        conn.execute(
            """
            UPDATE user_credits
            SET balance = ?, total_earned = ?, last_daily_claim = ?
            WHERE user_id = ?
            """,
            (new_balance, curr_earned + DAILY_BONUS_XU, now_iso, user_id),
        )
        _record_tx(
            conn,
            user_id,
            "daily_bonus",
            DAILY_BONUS_XU,
            new_balance,
            f"Điểm danh hàng ngày (+{DAILY_BONUS_XU} xu)",
        )
    return {
        "message": f"Đã nhận +{DAILY_BONUS_XU} xu điểm danh hôm nay.",
        "bonus_added": DAILY_BONUS_XU,
        "new_balance": new_balance,
        "currency_unit": CURRENCY_UNIT,
        "next_claim_in_seconds": DAILY_BONUS_COOLDOWN_SECONDS,
    }


@router.post("/credits/topup", status_code=201)
def topup_credits(
    body: TopupRequest,
    user: dict = Depends(get_current_user),
):
    package = TOPUP_PACKAGES[body.package_code]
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
        "package_name": package["name"],
        "credits": package["credits"],
        "currency_unit": CURRENCY_UNIT,
        "amount_vnd": package["amount_vnd"],
        "payment_reference": reference,
        "status": "pending",
        "qr_url": "/payment-assets/payment-qr.png",
        "automatic_confirmation_configured": bool(
            settings.SEPAY_WEBHOOK_API_KEY and settings.SEPAY_BANK_ACCOUNT
        ),
        "message": (
            f"Đơn nạp {package['credits']} xu ({package['amount_vnd']:,}đ) đang chờ thanh toán. "
            "Xu chỉ được cộng sau khi SePay xác nhận tiền đã vào tài khoản."
        ),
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
            SELECT id, user_id, credits, amount_vnd, payment_reference, package_code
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
        bal_row = conn.execute(
            "SELECT balance FROM user_credits WHERE user_id = ?",
            (order["user_id"],),
        ).fetchone()
        _record_tx(
            conn,
            order["user_id"],
            "topup_paid",
            order["credits"],
            bal_row[0] if bal_row else order["credits"],
            f"Nạp thành công {order['credits']} xu ({order['amount_vnd']:,}đ) qua SePay",
            reference_id=order["payment_reference"],
        )

    return {
        "status": "paid",
        "order_id": order["id"],
        "credits_added": order["credits"],
        "currency_unit": CURRENCY_UNIT,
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
        "next_tier": "Vàng (15% - từ 1,000 xu)",
        "withdrawable_balance_credits": 0.0,
        "withdrawable_vnd": 0,
        "exchange_rate": f"100 xu = {100 * BASE_VND_PER_XU:,} VNĐ",
        "min_withdraw": "250 xu (130,000 VNĐ)",
        "rules": [
            "Nhận 10% doanh thu nạp xu từ mỗi nhà sáng tạo được bạn giới thiệu.",
            "Nhận thêm 10% xu thưởng ngay khi người được giới thiệu thanh toán.",
            f"Tỷ lệ quy đổi chuẩn: 1 xu = {BASE_VND_PER_XU:,} VNĐ (gói Studio chỉ 433 VNĐ/xu).",
            "Hỗ trợ rút hoa hồng về tài khoản ngân hàng Việt Nam khi đạt mốc tối thiểu.",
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
        already = conn.execute(
            "SELECT 1 FROM credit_transactions WHERE user_id = ? AND tx_type = 'referral_bonus' LIMIT 1",
            (user_id,),
        ).fetchone()
        if already is not None:
            raise HTTPException(
                status_code=400,
                detail="Tài khoản này đã áp dụng mã giới thiệu trước đó.",
            )
        row = conn.execute(
            "SELECT balance, total_earned, referral_code FROM user_credits WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        own_code = (row[2] or "CINAI-CREATOR-VIP").upper() if row else "CINAI-CREATOR-VIP"
        if code == own_code or code == "CINAI-CREATOR-VIP":
            raise HTTPException(status_code=400, detail="Không được nhập mã của chính mình.")
        curr_balance = row[0] if row else SIGNUP_BONUS_XU
        curr_earned = row[1] if row else SIGNUP_BONUS_XU
        new_balance = curr_balance + REFERRAL_BONUS_XU
        conn.execute(
            "UPDATE user_credits SET balance = ?, total_earned = ? WHERE user_id = ?",
            (new_balance, curr_earned + REFERRAL_BONUS_XU, user_id),
        )
        _record_tx(
            conn,
            user_id,
            "referral_bonus",
            REFERRAL_BONUS_XU,
            new_balance,
            f"Áp dụng mã giới thiệu '{code}' (+{REFERRAL_BONUS_XU} xu)",
            reference_id=code,
        )
    return {
        "message": f"Áp dụng thành công mã '{code}'. Bạn được tặng +{REFERRAL_BONUS_XU} xu khởi đầu.",
        "bonus_added": REFERRAL_BONUS_XU,
        "new_balance": new_balance,
        "currency_unit": CURRENCY_UNIT,
    }
