from app.services.pricing_engine import SIGNUP_BONUS_XU


def record_credit_transaction(
    connection,
    user_id: int,
    tx_type: str,
    amount: int,
    balance_after: int,
    description: str,
    reference_id: str | None = None,
    model_id: str | None = None,
) -> None:
    connection.execute(
        """
        INSERT INTO credit_transactions
            (user_id, tx_type, amount, balance_after, description, reference_id, model_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            tx_type,
            int(amount),
            int(balance_after),
            description,
            reference_id,
            model_id,
        ),
    )


def ensure_user_credit_row(connection, user_id: int) -> None:
    cursor = connection.execute(
        """
        INSERT OR IGNORE INTO user_credits
            (user_id, balance, tier, total_earned, total_spent, referral_code)
        VALUES (?, ?, 'Creator Free', ?, 0, ?)
        """,
        (
            user_id,
            SIGNUP_BONUS_XU,
            SIGNUP_BONUS_XU,
            "CINAI-CREATOR-VIP" if user_id == 1 else f"CINAI-U{user_id}-VIP",
        ),
    )
    if cursor.rowcount == 1:
        record_credit_transaction(
            connection,
            user_id,
            "signup_bonus",
            SIGNUP_BONUS_XU,
            SIGNUP_BONUS_XU,
            f"Quà chào mừng tài khoản mới (+{SIGNUP_BONUS_XU} xu)",
        )
