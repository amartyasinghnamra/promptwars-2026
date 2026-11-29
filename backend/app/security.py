"""Stateless authentication, CSRF, rate limiting, HMAC proofs, and audit chain."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, Request

from app.config import get_settings
from app.db import DBConnection

SESSION_COOKIE_NAME = "offertrust_session"
PBKDF2_ITERATIONS = 310_000
PBKDF2_MIN_ITERATIONS = 200_000
PBKDF2_MAX_ITERATIONS = 2_000_000
PBKDF2_SALT_BYTES = 16
PBKDF2_DIGEST_BYTES = 32
SESSION_TTL_HOURS = 12


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_iso(dt: datetime | None = None) -> str:
    return (dt or utc_now()).isoformat()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        if not isinstance(password, str) or len(password) > 1024:
            return False
        scheme, iters_s, salt_hex, hash_hex = encoded.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iters = int(iters_s)
        if not PBKDF2_MIN_ITERATIONS <= iters <= PBKDF2_MAX_ITERATIONS:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        if len(salt) != PBKDF2_SALT_BYTES or len(expected) != PBKDF2_DIGEST_BYTES:
            return False
    except (ValueError, TypeError, OverflowError):
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
    return hmac.compare_digest(candidate, expected)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def sign_offer(
    *,
    offer_code: str,
    org_id: str,
    candidate_email: str,
    role_title: str,
    ctc: float,
    fixed_pay: float,
    variable_pay: float,
    doc_sha256: str,
) -> str:
    secret = get_settings().app_signing_secret.encode("utf-8")
    payload = "|".join(
        [
            offer_code,
            org_id,
            candidate_email.strip().lower(),
            role_title.strip(),
            f"{ctc:.2f}",
            f"{fixed_pay:.2f}",
            f"{variable_pay:.2f}",
            doc_sha256 or "none",
        ]
    )
    return hmac.new(secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_offer_signature(offer: dict[str, Any]) -> bool:
    stored = offer.get("hmac_signature") or ""
    if not stored or not offer.get("org_id"):
        return False
    expected = sign_offer(
        offer_code=offer["offer_code"],
        org_id=offer["org_id"],
        candidate_email=offer["candidate_email"],
        role_title=offer["role_title"],
        ctc=float(offer["ctc"]),
        fixed_pay=float(offer["fixed_pay"]),
        variable_pay=float(offer["variable_pay"]),
        doc_sha256=offer.get("doc_sha256") or "",
    )
    return hmac.compare_digest(stored, expected)


def check_rate_limit(db: DBConnection, bucket_key: str, max_attempts: int, window_seconds: int) -> None:
    now = utc_now()
    reset_at_new = utc_iso(now + timedelta(seconds=window_seconds))

    if db.dialect == "sqlite":
        row = db.fetchone("SELECT attempt_count, window_reset_at FROM rate_limits WHERE bucket_key=%s", (bucket_key,))
        if row is None:
            db.execute("INSERT INTO rate_limits (bucket_key, attempt_count, window_reset_at) VALUES (%s,1,%s)", (bucket_key, reset_at_new))
            return
        reset_at = datetime.fromisoformat(row["window_reset_at"])
        if now >= reset_at:
            db.execute("UPDATE rate_limits SET attempt_count=1, window_reset_at=%s WHERE bucket_key=%s", (reset_at_new, bucket_key))
            return
        count = int(row["attempt_count"])
        if count >= max_attempts:
            raise HTTPException(status_code=429, detail="Too many attempts. Please wait and retry.")
        db.execute("UPDATE rate_limits SET attempt_count=%s WHERE bucket_key=%s", (count + 1, bucket_key))
        return

    row = db.fetchone(
        """
        INSERT INTO rate_limits (bucket_key, attempt_count, window_reset_at)
        VALUES (%s, 1, %s)
        ON CONFLICT (bucket_key) DO UPDATE
        SET attempt_count = CASE
                WHEN rate_limits.window_reset_at <= %s THEN 1
                ELSE rate_limits.attempt_count + 1
            END,
            window_reset_at = CASE
                WHEN rate_limits.window_reset_at <= %s THEN %s
                ELSE rate_limits.window_reset_at
            END
        RETURNING attempt_count
        """,
        (bucket_key, reset_at_new, utc_iso(now), utc_iso(now), reset_at_new),
    )
    if row and int(row["attempt_count"]) > max_attempts:
        raise HTTPException(status_code=429, detail="Too many attempts. Please wait and retry.")


def create_session(db: DBConnection, user_id: str) -> tuple[str, str]:
    raw_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(24)
    now = utc_now()
    expires_at = utc_iso(now + timedelta(hours=SESSION_TTL_HOURS))
    db.execute(
        """
        INSERT INTO sessions (token_hash, user_id, csrf_token, expires_at, created_at)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (hash_token(raw_token), user_id, csrf_token, expires_at, utc_iso(now)),
    )
    return raw_token, csrf_token


def resolve_session(db: DBConnection, request: Request) -> dict[str, Any]:
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(status_code=401, detail="Authentication required.")

    row = db.fetchone(
        """
        SELECT s.token_hash, s.csrf_token, s.expires_at,
               u.id, u.email, u.full_name, u.role, u.org_id, u.is_blacklisted, u.is_disabled,
               o.name AS org_name, o.domain AS org_domain, o.verification_status AS org_status
        FROM sessions s
        JOIN users u ON u.id = s.user_id
        LEFT JOIN organizations o ON o.id = u.org_id
        WHERE s.token_hash = %s
        """,
        (hash_token(raw_token),),
    )
    if row is None:
        raise HTTPException(status_code=401, detail="Session expired or invalid.")

    if bool(row.get("is_disabled")) or bool(row.get("is_blacklisted")):
        db.execute("DELETE FROM sessions WHERE token_hash = %s", (row["token_hash"],))
        raise HTTPException(status_code=403, detail="Account is disabled.")

    if utc_now() >= datetime.fromisoformat(row["expires_at"]):
        db.execute("DELETE FROM sessions WHERE token_hash = %s", (row["token_hash"],))
        raise HTTPException(status_code=401, detail="Session expired.")

    return row


def require_csrf(session_row: dict[str, Any], request: Request) -> None:
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    header_token = request.headers.get("X-CSRF-Token", "")
    if not header_token or not hmac.compare_digest(header_token, session_row["csrf_token"]):
        raise HTTPException(status_code=403, detail="Invalid or missing CSRF token.")


def append_audit_log(
    db: DBConnection,
    *,
    actor_id: str,
    action: str,
    entity_type: str,
    entity_id: str,
    details: dict[str, Any],
) -> str:
    if db.dialect == "postgres":
        db.execute("SELECT pg_advisory_xact_lock(hashtext('offertrust_audit'))")
    last = db.fetchone("SELECT entry_hash FROM audit_logs ORDER BY id DESC LIMIT 1")
    prev_hash = last["entry_hash"] if last else ("0" * 64)
    created_at = utc_iso()
    details_json = json.dumps(details, sort_keys=True, separators=(",", ":"))
    canonical = f"{prev_hash}|{actor_id}|{action}|{entity_type}|{entity_id}|{details_json}|{created_at}"
    entry_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    db.execute(
        """
        INSERT INTO audit_logs (actor_id, action, entity_type, entity_id, details_json, prev_hash, entry_hash, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (actor_id, action, entity_type, entity_id, details_json, prev_hash, entry_hash, created_at),
    )
    return entry_hash


def verify_audit_chain(rows: list[dict[str, Any]]) -> bool:
    expected_prev = "0" * 64
    for row in rows:
        if row["prev_hash"] != expected_prev:
            return False
        canonical = (
            f"{row['prev_hash']}|{row['actor_id']}|{row['action']}|"
            f"{row['entity_type']}|{row['entity_id']}|{row['details_json']}|{row['created_at']}"
        )
        recomputed = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(recomputed, row["entry_hash"]):
            return False
        expected_prev = row["entry_hash"]
    return True
