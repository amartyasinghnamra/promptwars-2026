"""OfferTrust FastAPI application."""

from __future__ import annotations

import base64
import hmac
import json
import os
import secrets
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse, Response

from app.blob_store import get_private_document, is_blob_configured, put_private_document
from app.config import get_settings
from app.db import ensure_schema, get_db
from app.security import (
    SESSION_COOKIE_NAME,
    append_audit_log,
    check_rate_limit,
    create_session,
    hash_password,
    require_csrf,
    resolve_session,
    sign_offer,
    utc_iso,
    verify_offer_signature,
    verify_password,
)
from app.verifier import run_deterministic_checks, validate_upload
from app.ai_adapter import analyze_offer_with_gemini
import httpx

app = FastAPI(title="OfferTrust API", version="0.1.0")

trusted_origins = {
    origin.strip()
    for origin in os.getenv("TRUSTED_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
}
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(trusted_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


def security_headers(response: Response) -> Response:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


@app.middleware("http")
async def origin_and_security_middleware(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        host = request.headers.get("host")
        if origin:
            origin_host = origin.rstrip("/")
            if origin_host not in trusted_origins:
                return JSONResponse(status_code=403, content={"detail": "Untrusted origin."})
        elif host and not host.startswith("localhost"):
            return JSONResponse(status_code=403, content={"detail": "Missing origin for state-changing request."})
    response = await call_next(request)
    return security_headers(response)


@app.on_event("startup")
def startup() -> None:
    try:
        ensure_schema()
    except Exception:
        # Keep the app callable so /api/health can report configuration errors.
        return


@app.get("/api/health")
@app.get("/api/py/health")
def health() -> dict[str, Any]:
    import os
    db_ok = False
    database_configured = bool(os.getenv("DATABASE_URL", "").strip())
    blob_configured = bool(os.getenv("BLOB_READ_WRITE_TOKEN", "").strip()) or (
        bool(os.getenv("BLOB_STORE_ID", "").strip())
        and bool(os.getenv("VERCEL_OIDC_TOKEN", "").strip())
    )
    ai_status = "unavailable"
    try:
        settings = get_settings()
        ai_status = "available" if settings.gemini_api_key and settings.ai_external_enabled else "unavailable"
    except Exception:
        pass
    if database_configured:
        try:
            with get_db() as db:
                db.fetchone("SELECT 1 AS ok")
            db_ok = True
        except Exception:
            db_ok = False
    return {
        "status": "ok" if db_ok and blob_configured else "degraded",
        "database_configured": database_configured,
        "db_ok": db_ok,
        "blob_configured": blob_configured,
        "ai_status": ai_status,
    }


@app.get("/api/transparency")
@app.get("/api/py/transparency")
def transparency() -> dict[str, Any]:
    try:
        with get_db() as db:
            rows = db.fetchall(
            """
            SELECT company_name, role_title, COUNT(*) AS offer_count,
                   MIN(ctc) AS min_ctc, MAX(ctc) AS max_ctc
            FROM offers
            WHERE verification_status = 'Verified'
              AND source_type = 'hr_issued'
            GROUP BY company_name, role_title
            HAVING COUNT(*) >= 5
            ORDER BY company_name, role_title
            """,
            (),
            )
    except Exception:
        raise HTTPException(status_code=503, detail="Transparency data is temporarily unavailable.")
    results = [
        {
            "company": row["company_name"],
            "role": row["role_title"],
            "count": int(row["offer_count"]),
            "min_ctc": float(row["min_ctc"]),
            "max_ctc": float(row["max_ctc"]),
        }
        for row in rows
    ]
    return {"minimum_cohort_size": 5, "items": results}


def sign_oauth_state(payload: dict[str, Any]) -> str:
    secret = get_settings().app_signing_secret.encode("utf-8")
    payload = dict(payload)
    payload.setdefault("expires_at", int(time.time()) + 600)
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    encoded = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    signature = hmac_signature(encoded, secret)
    return f"{encoded}.{signature}"


def hmac_signature(value: str, secret: bytes) -> str:
    import hashlib
    import hmac
    return hmac.new(secret, value.encode("ascii"), hashlib.sha256).hexdigest()


def verify_oauth_state(state: str) -> dict[str, Any]:
    try:
        encoded, signature = state.rsplit(".", 1)
        secret = get_settings().app_signing_secret.encode("utf-8")
        if not hmac.compare_digest(signature, hmac_signature(encoded, secret)):
            raise HTTPException(status_code=400, detail="Invalid OAuth state.")
        padding = "=" * (-len(encoded) % 4)
        payload = json.loads(base64.urlsafe_b64decode((encoded + padding).encode("ascii")))
        expires_at = int(payload.get("expires_at", 0))
        if expires_at <= int(time.time()):
            raise HTTPException(status_code=400, detail="Expired OAuth state.")
        return payload
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid OAuth state.")


@app.get("/api/auth/google/start")
@app.get("/api/py/auth/google/start")
def google_start(role: str = "candidate", org_name: str = "", org_domain: str = ""):
    settings = get_settings()
    if not settings.google_client_id or not settings.google_client_secret or not settings.google_redirect_uri:
        raise HTTPException(status_code=503, detail="Google sign-in is not configured.")
    role = role.strip().lower()
    if role not in ("candidate", "hr"):
        raise HTTPException(status_code=400, detail="Invalid Google sign-in role.")
    if role == "hr" and (not org_name.strip() or "." not in org_domain.strip().lower()):
        raise HTTPException(status_code=400, detail="HR organization name and domain are required.")
    payload = {
        "role": role,
        "org_name": org_name.strip() if role == "hr" else "",
        "org_domain": org_domain.strip().lower() if role == "hr" else "",
        "nonce": secrets.token_urlsafe(18),
        "expires_at": int(time.time()) + 600,
    }
    state = sign_oauth_state(payload)
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    query = httpx.QueryParams(params)
    return RedirectResponse(url=f"https://accounts.google.com/o/oauth2/v2/auth?{query}", status_code=302)


@app.get("/api/auth/google/callback")
@app.get("/api/py/auth/google/callback")
def google_callback(code: str = "", state: str = ""):
    if not code or not state:
        raise HTTPException(status_code=400, detail="Google sign-in was not completed.")
    payload = verify_oauth_state(state)
    settings = get_settings()
    if not settings.google_client_id or not settings.google_client_secret or not settings.google_redirect_uri:
        raise HTTPException(status_code=503, detail="Google sign-in is not configured.")
    try:
        with httpx.Client(timeout=8.0) as client:
            token_response = client.post("https://oauth2.googleapis.com/token", data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri,
                "grant_type": "authorization_code",
            })
            token_response.raise_for_status()
            id_token = token_response.json().get("id_token")
            if not id_token:
                raise HTTPException(status_code=502, detail="Google did not return an identity token.")
            profile_response = client.get("https://oauth2.googleapis.com/tokeninfo", params={"id_token": id_token})
            profile_response.raise_for_status()
            profile = profile_response.json()
    except Exception:
        raise HTTPException(status_code=502, detail="Google sign-in is temporarily unavailable.")

    email = str(profile.get("email", "")).strip().lower()
    full_name = str(profile.get("name", "")).strip()
    exp = int(profile.get("exp", 0))
    if str(profile.get("aud", "")) != settings.google_client_id:
        raise HTTPException(status_code=403, detail="Google identity audience is invalid.")
    if profile.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise HTTPException(status_code=403, detail="Google identity issuer is invalid.")
    if exp <= int(time.time()) or not profile.get("sub"):
        raise HTTPException(status_code=403, detail="Google identity token is invalid or expired.")
    if not email or str(profile.get("email_verified", "false")).lower() not in ("true", "1"):
        raise HTTPException(status_code=403, detail="A verified Google email is required.")
    if not full_name:
        full_name = email.split("@", 1)[0][:120]

    role = payload["role"]
    with get_db() as db:
        user = db.fetchone("SELECT * FROM users WHERE email=%s", (email,))
        if user:
            if user["role"] != role:
                raise HTTPException(status_code=403, detail="This Google account is registered for a different role.")
            user_id = user["id"]
        else:
            user_id = str(uuid.uuid4())
            org_id = None
            if role == "hr":
                org_id = str(uuid.uuid4())
                db.execute("INSERT INTO organizations (id,name,domain,verification_status,created_at) VALUES (%s,%s,%s,'pending',%s)", (org_id, payload["org_name"], payload["org_domain"], utc_iso()))
            db.execute("INSERT INTO users (id,email,full_name,role,password_hash,org_id,is_blacklisted,is_disabled,credential_version,created_at) VALUES (%s,%s,%s,%s,%s,%s,FALSE,FALSE,1,%s)", (user_id, email, full_name, role, "oauth_google_only", org_id, utc_iso()))
        raw_token, csrf_token = create_session(db, user_id)
    response = JSONResponse({"ok": True, "user": {"email": email, "full_name": full_name, "role": role}, "csrf_token": csrf_token})
    set_session_cookie(response, raw_token)
    return response


@app.post("/api/auth/register")
@app.post("/api/py/auth/register")
async def register(request: Request) -> dict[str, Any]:
    body = await request.json()
    email = str(body.get("email", "")).strip().lower()
    full_name = str(body.get("full_name", "")).strip()
    password = str(body.get("password", ""))
    role = str(body.get("role", "candidate")).strip().lower()
    if len(email) > 254 or "@" not in email:
        raise HTTPException(status_code=400, detail="A valid email is required.")
    if not 8 <= len(password) <= 1024:
        raise HTTPException(status_code=400, detail="Password must be 8 to 1024 characters.")
    if not 2 <= len(full_name) <= 120:
        raise HTTPException(status_code=400, detail="Full name must be 2 to 120 characters.")
    if role not in ("candidate", "hr"):
        raise HTTPException(status_code=400, detail="Invalid role.")

    with get_db() as db:
        bucket = "register:" + hashlib_sha256(email)
        check_rate_limit(db, bucket, 10, 3600)
        if db.fetchone("SELECT id FROM users WHERE email = %s", (email,)):
            raise HTTPException(status_code=409, detail="An account already exists.")
        org_id = None
        if role == "hr":
            org_name = str(body.get("org_name", "")).strip()
            org_domain = str(body.get("org_domain", "")).strip().lower()
            if not org_name or "." not in org_domain:
                raise HTTPException(status_code=400, detail="Organization name and domain are required.")
            org_id = str(uuid.uuid4())
            db.execute(
                "INSERT INTO organizations (id, name, domain, verification_status, created_at) VALUES (%s,%s,%s,'pending',%s)",
                (org_id, org_name, org_domain, utc_iso()),
            )
        user_id = str(uuid.uuid4())
        db.execute(
            """
            INSERT INTO users (id,email,full_name,role,password_hash,org_id,is_blacklisted,is_disabled,credential_version,created_at)
            VALUES (%s,%s,%s,%s,%s,%s,FALSE,FALSE,1,%s)
            """,
            (user_id, email, full_name, role, hash_password(password), org_id, utc_iso()),
        )
        append_audit_log(db, actor_id=user_id, action="account.register", entity_type="user", entity_id=user_id, details={"role": role})
        raw_token, csrf_token = create_session(db, user_id)
    response = JSONResponse({"ok": True, "user": {"id": user_id, "email": email, "full_name": full_name, "role": role}, "csrf_token": csrf_token})
    set_session_cookie(response, raw_token)
    return response


@app.post("/api/auth/login")
@app.post("/api/py/auth/login")
async def login(request: Request) -> dict[str, Any]:
    body = await request.json()
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    with get_db() as db:
        bucket = "login:" + hashlib_sha256(email + ":" + (request.client.host if request.client else "unknown"))
        check_rate_limit(db, bucket, 5, 900)
        db.raw.commit()
        row = db.fetchone("SELECT * FROM users WHERE email = %s", (email,))
        if row is None or not verify_password(password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        if bool(row.get("is_disabled")) or bool(row.get("is_blacklisted")):
            raise HTTPException(status_code=403, detail="Account is disabled.")
        raw_token, csrf_token = create_session(db, row["id"])
    response = JSONResponse({"ok": True, "user": {"id": row["id"], "email": row["email"], "full_name": row["full_name"], "role": row["role"]}, "csrf_token": csrf_token})
    set_session_cookie(response, raw_token)
    return response


def set_session_cookie(response: Response, raw_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        max_age=12 * 60 * 60,
        expires=12 * 60 * 60,
        path="/",
    )


@app.post("/api/auth/logout")
@app.post("/api/py/auth/logout")
def logout(request: Request) -> dict[str, Any]:
    with get_db() as db:
        session = resolve_session(db, request)
        require_csrf(session, request)
        db.execute("DELETE FROM sessions WHERE token_hash = %s", (session["token_hash"],))
        append_audit_log(db, actor_id=session["id"], action="auth.logout", entity_type="session", entity_id=session["token_hash"][:16], details={})
    response = JSONResponse({"ok": True})
    settings = get_settings()
    response.delete_cookie(SESSION_COOKIE_NAME, path="/", httponly=True, secure=settings.is_production, samesite="lax")
    return response


@app.get("/api/auth/me")
@app.get("/api/py/auth/me")
def me(request: Request) -> dict[str, Any]:
    with get_db() as db:
        row = resolve_session(db, request)
    return {"id": row["id"], "email": row["email"], "full_name": row["full_name"], "role": row["role"], "org_id": row.get("org_id")}


@app.get("/api/candidate/offers")
@app.get("/api/py/candidate/offers")
def candidate_offers(request: Request) -> dict[str, Any]:
    with get_db() as db:
        session = resolve_session(db, request)
        if session["role"] != "candidate":
            raise HTTPException(status_code=403, detail="Forbidden.")
        rows = db.fetchall("SELECT * FROM offers WHERE candidate_id = %s ORDER BY created_at DESC", (session["id"],))
    return {"items": [public_offer(row) for row in rows]}


@app.post("/api/candidate/offers/upload")
@app.post("/api/py/candidate/offers/upload")
async def upload_offer(request: Request, file: UploadFile = File(...), company_name: str = Form(...), role_title: str = Form(...), ctc: float = Form(...), fixed_pay: float = Form(...), variable_pay: float = Form(...)):
    with get_db() as db:
        session = resolve_session(db, request)
        require_csrf(session, request)
        if session["role"] != "candidate":
            raise HTTPException(status_code=403, detail="Forbidden.")
        data = await file.read()
        ext, mime, digest = validate_upload(file.filename or "upload", file.content_type or "", data)
        if ctc <= 0 or fixed_pay < 0 or variable_pay < 0:
            raise HTTPException(status_code=400, detail="Invalid compensation values.")
        checks = run_deterministic_checks(db, candidate_email=session["email"], company_name=company_name, role_title=role_title, ctc=ctc, fixed_pay=fixed_pay, variable_pay=variable_pay, doc_sha256=digest)
        if checks["duplicate_of_offer_id"]:
            raise HTTPException(status_code=409, detail="An active duplicate offer already exists.")
        pathname = f"offers/{session['id']}/{uuid.uuid4().hex}{ext}"
        put_private_document(pathname, data, mime)
        offer_id = str(uuid.uuid4())
        offer_code = f"OFR-{datetime.now(timezone.utc):%Y}-{uuid.uuid4().hex[:8].upper()}"
        ai = analyze_offer_with_gemini(company_name=company_name, role_title=role_title, ctc=ctc, fixed_pay=fixed_pay, variable_pay=variable_pay, candidate_name=session["full_name"], candidate_email=session["email"])
        db.execute(
            """
            INSERT INTO offers (id,offer_code,candidate_id,candidate_email,org_id,company_name,issued_by_hr_id,source_type,role_title,ctc,fixed_pay,variable_pay,verification_status,candidate_status,blob_pathname,doc_mime,doc_sha256,hmac_signature,deterministic_flags_json,ai_status,ai_findings_json,duplicate_of_offer_id,created_at,updated_at)
            VALUES (%s,%s,%s,%s,NULL,%s,NULL,'candidate_uploaded',%s,%s,%s,%s,'Pending Verification','Offered',%s,%s,%s,'',%s,%s,%s,%s,%s,%s)
            """,
            (offer_id, offer_code, session["id"], session["email"], company_name, role_title, ctc, fixed_pay, variable_pay, pathname, mime, digest, json.dumps(checks["flags"]), ai["ai_status"], json.dumps(ai), checks["duplicate_of_offer_id"], utc_iso(), utc_iso()),
        )
        append_audit_log(db, actor_id=session["id"], action="offer.upload", entity_type="offer", entity_id=offer_id, details={"deterministic": True, "ai_status": ai["ai_status"]})
    return {"id": offer_id, "offer_code": offer_code, "verification_status": "Pending Verification", "deterministic_flags": checks["flags"], "ai_status": ai["ai_status"]}


@app.get("/api/hr/offers")
@app.get("/api/py/hr/offers")
def hr_offers(request: Request) -> dict[str, Any]:
    with get_db() as db:
        session = resolve_session(db, request)
        require_hr(db, session)
        rows = db.fetchall("SELECT * FROM offers WHERE org_id = %s ORDER BY created_at DESC", (session["org_id"],))
    return {"items": [public_offer(row) for row in rows]}


@app.post("/api/hr/offers")
@app.post("/api/py/hr/offers")
async def issue_offer(request: Request) -> dict[str, Any]:
    body = await request.json()
    candidate_email = str(body.get("candidate_email", "")).strip().lower()
    role_title = str(body.get("role_title", "")).strip()
    ctc = float(body.get("ctc", 0))
    fixed_pay = float(body.get("fixed_pay", 0))
    variable_pay = float(body.get("variable_pay", 0))
    if ctc <= 0 or fixed_pay < 0 or variable_pay < 0 or not role_title:
        raise HTTPException(status_code=400, detail="Invalid offer data.")
    with get_db() as db:
        session = resolve_session(db, request)
        require_csrf(session, request)
        require_hr(db, session)
        org = db.fetchone("SELECT name FROM organizations WHERE id = %s", (session["org_id"],))
        candidate = db.fetchone("SELECT id FROM users WHERE email = %s AND role = 'candidate'", (candidate_email,))
        if candidate:
            active_duplicate = db.fetchone("SELECT id FROM offers WHERE candidate_id=%s AND source_type='hr_issued' AND LOWER(company_name)=LOWER(%s) AND LOWER(role_title)=LOWER(%s) AND verification_status IN ('Verified','Pending Verification')", (candidate["id"], org["name"], role_title))
            if active_duplicate:
                raise HTTPException(status_code=409, detail="An active duplicate offer already exists.")
        candidate_id = candidate["id"] if candidate else None
        offer_id = str(uuid.uuid4())
        offer_code = f"OFR-{datetime.now(timezone.utc):%Y}-{uuid.uuid4().hex[:8].upper()}"
        doc_sha256 = str(body.get("doc_sha256", "") or "")
        hmac = sign_offer(offer_code=offer_code, org_id=session["org_id"], candidate_email=candidate_email, role_title=role_title, ctc=ctc, fixed_pay=fixed_pay, variable_pay=variable_pay, doc_sha256=doc_sha256)
        db.execute(
            """
            INSERT INTO offers (id,offer_code,candidate_id,candidate_email,org_id,company_name,issued_by_hr_id,source_type,role_title,ctc,fixed_pay,variable_pay,verification_status,candidate_status,blob_pathname,doc_mime,doc_sha256,hmac_signature,deterministic_flags_json,ai_status,ai_findings_json,duplicate_of_offer_id,created_at,updated_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,'hr_issued',%s,%s,%s,%s,'Verified','Offered',NULL,NULL,%s,%s,'[]','unavailable','{}',NULL,%s,%s)
            """,
            (offer_id, offer_code, candidate_id, candidate_email, session["org_id"], org["name"], session["id"], role_title, ctc, fixed_pay, variable_pay, doc_sha256, hmac, utc_iso(), utc_iso()),
        )
        append_audit_log(db, actor_id=session["id"], action="offer.issue", entity_type="offer", entity_id=offer_id, details={"organization_id": session["org_id"]})
    return {"id": offer_id, "offer_code": offer_code, "verification_status": "Verified"}


@app.get("/api/offers/verify-code")
@app.get("/api/py/offers/verify-code")
def verify_code(offer_code: str) -> dict[str, Any]:
    with get_db() as db:
        row = db.fetchone("SELECT * FROM offers WHERE offer_code = %s", (offer_code.strip(),))
        if row is None:
            raise HTTPException(status_code=404, detail="Offer not found.")
        org = db.fetchone("SELECT verification_status FROM organizations WHERE id=%s", (row.get("org_id"),)) if row.get("org_id") else None
        org_verified = bool(org and org["verification_status"] == "verified")
        return {
            "offer_code": row["offer_code"],
            "company": row["company_name"],
            "role": row["role_title"],
            "application_record_integrity": verify_offer_signature(row) if row["source_type"] == "hr_issued" else False,
            "verified_employer_identity": org_verified and row["verification_status"] == "Verified" and row["source_type"] == "hr_issued",
            "confirmed_offer_issuance": org_verified and row["source_type"] == "hr_issued" and row["verification_status"] == "Verified",
            "candidate_document_match": False,
            "official_record_document_hash_present": bool(row.get("doc_sha256")) and row["source_type"] == "hr_issued",
            "human_review_status": "pending" if row["verification_status"] == "Pending Verification" else "not_required",
        }


@app.get("/api/offers/{offer_id}/document")
@app.get("/api/py/offers/{offer_id}/document")
def download_document(offer_id: str, request: Request) -> Response:
    with get_db() as db:
        session = resolve_session(db, request)
        row = db.fetchone("SELECT * FROM offers WHERE id = %s", (offer_id,))
        if row is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        authorized = session["role"] == "admin" or row["candidate_id"] == session["id"]
        if session["role"] == "hr" and session.get("org_id") == row.get("org_id"):
            authorized = True
        if not authorized:
            raise HTTPException(status_code=403, detail="Forbidden.")
        pathname = row.get("blob_pathname")
        if not pathname:
            raise HTTPException(status_code=404, detail="Document not found.")
        data, content_type = get_private_document(pathname)
        append_audit_log(db, actor_id=session["id"], action="offer.document.access", entity_type="offer", entity_id=offer_id, details={"authorized": True})
    return Response(content=data, media_type=content_type, headers={"Content-Disposition": "attachment", "X-Content-Type-Options": "nosniff"})


@app.put("/api/candidate/consent")
@app.put("/api/py/candidate/consent")
async def set_consent(request: Request) -> dict[str, Any]:
    body = await request.json()
    mode = str(body.get("mode", "none"))
    allowed = body.get("allowed_org_ids", [])
    if mode not in ("none", "existence_only", "full_comp_verified_hr", "allowlist"):
        raise HTTPException(status_code=400, detail="Invalid consent mode.")
    if not isinstance(allowed, list):
        raise HTTPException(status_code=400, detail="allowed_org_ids must be a list.")
    with get_db() as db:
        session = resolve_session(db, request)
        require_csrf(session, request)
        if session["role"] != "candidate":
            raise HTTPException(status_code=403, detail="Forbidden.")
        db.execute(
            "INSERT INTO consent_policies (candidate_id,mode,allowed_org_ids_json,updated_at) VALUES (%s,%s,%s,%s) ON CONFLICT (candidate_id) DO UPDATE SET mode=EXCLUDED.mode, allowed_org_ids_json=EXCLUDED.allowed_org_ids_json, updated_at=EXCLUDED.updated_at",
            (session["id"], mode, json.dumps(allowed), utc_iso()),
        )
        append_audit_log(db, actor_id=session["id"], action="consent.update", entity_type="candidate", entity_id=session["id"], details={"mode": mode})
    return {"mode": mode, "allowed_org_ids": allowed}


@app.patch("/api/candidate/offers/{offer_id}/status")
@app.patch("/api/py/candidate/offers/{offer_id}/status")
async def candidate_offer_status(offer_id: str, request: Request) -> dict[str, Any]:
    body = await request.json()
    status = str(body.get("candidate_status", ""))
    if status not in ("Offered", "Accepted", "Declined", "Withdrawn", "Joined"):
        raise HTTPException(status_code=400, detail="Invalid candidate status.")
    with get_db() as db:
        session = resolve_session(db, request)
        require_csrf(session, request)
        if session["role"] != "candidate":
            raise HTTPException(status_code=403, detail="Candidate role required.")
        row = db.fetchone("SELECT * FROM offers WHERE id = %s", (offer_id,))
        if row is None:
            raise HTTPException(status_code=404, detail="Offer not found.")
        if row["candidate_id"] != session["id"]:
            raise HTTPException(status_code=403, detail="Forbidden.")
        db.execute("UPDATE offers SET candidate_status=%s, updated_at=%s WHERE id=%s", (status, utc_iso(), offer_id))
        append_audit_log(db, actor_id=session["id"], action="offer.status", entity_type="offer", entity_id=offer_id, details={"candidate_status": status})
    return {"id": offer_id, "candidate_status": status}


@app.get("/api/hr/candidate-check")
@app.get("/api/py/hr/candidate-check")
def hr_candidate_check(email: str, request: Request) -> dict[str, Any]:
    with get_db() as db:
        session = resolve_session(db, request)
        require_hr(db, session)
        candidate = db.fetchone("SELECT id FROM users WHERE email = %s", (email.strip().lower(),))
        if candidate is None:
            return {"exists": False}
        policy = db.fetchone("SELECT * FROM consent_policies WHERE candidate_id=%s", (candidate["id"],))
        mode = policy["mode"] if policy else "none"
        allowed = json.loads(policy["allowed_org_ids_json"] or "[]") if policy else []
        allowed_by_org = mode == "allowlist" and session["org_id"] in allowed
        if mode == "none" or (mode == "allowlist" and not allowed_by_org):
            raise HTTPException(status_code=403, detail="Candidate has not authorized this organization.")
        offers = db.fetchall("SELECT ctc,fixed_pay,variable_pay,role_title FROM offers WHERE candidate_id=%s AND verification_status='Verified'", (candidate["id"],))
        if mode == "existence_only":
            return {"exists": True, "offer_count": len(offers)}
        return {"exists": True, "offers": offers}


@app.post("/api/fraud-reports")
@app.post("/api/py/fraud-reports")
async def create_fraud_report(request: Request) -> dict[str, Any]:
    body = await request.json()
    target_type = str(body.get("target_type", ""))
    target_id = str(body.get("target_id", ""))
    reason = str(body.get("reason", ""))[:500]
    evidence = str(body.get("evidence_summary", ""))[:1000]
    if target_type not in ("offer", "user", "organization") or not target_id or not reason:
        raise HTTPException(status_code=400, detail="Invalid fraud report.")
    with get_db() as db:
        session = resolve_session(db, request)
        require_csrf(session, request)
        report_id = str(uuid.uuid4())
        db.execute("INSERT INTO fraud_reports (id,reporter_id,target_type,target_id,reason,evidence_summary,status,decision_note,created_at) VALUES (%s,%s,%s,%s,%s,%s,'under_review','',%s)", (report_id, session["id"], target_type, target_id, reason, evidence, utc_iso()))
        append_audit_log(db, actor_id=session["id"], action="fraud.report", entity_type="fraud_report", entity_id=report_id, details={"target_type": target_type, "target_id": target_id})
    return {"id": report_id, "status": "under_review"}


@app.patch("/api/admin/organizations/{org_id}")
@app.patch("/api/py/admin/organizations/{org_id}")
async def decide_organization(org_id: str, request: Request) -> dict[str, Any]:
    body = await request.json()
    status = str(body.get("verification_status", ""))
    note = str(body.get("review_note", ""))[:500]
    if status not in ("verified", "rejected", "pending"):
        raise HTTPException(status_code=400, detail="Invalid verification status.")
    with get_db() as db:
        session = resolve_session(db, request)
        require_csrf(session, request)
        if session["role"] != "admin":
            raise HTTPException(status_code=403, detail="Admin role required.")
        if db.fetchone("SELECT id FROM organizations WHERE id=%s", (org_id,)) is None:
            raise HTTPException(status_code=404, detail="Organization not found.")
        db.execute("UPDATE organizations SET verification_status=%s, reviewed_by=%s, review_note=%s WHERE id=%s", (status, session["id"], note, org_id))
        append_audit_log(db, actor_id=session["id"], action="organization.verify", entity_type="organization", entity_id=org_id, details={"status": status})
    return {"id": org_id, "verification_status": status}


@app.patch("/api/admin/fraud-reports/{report_id}/decide")
@app.patch("/api/py/admin/fraud-reports/{report_id}/decide")
async def decide_fraud_report(report_id: str, request: Request) -> dict[str, Any]:
    body = await request.json()
    decision = str(body.get("decision", ""))
    reason = str(body.get("reason", ""))[:500]
    if decision not in ("dismissed", "action_taken") or not reason:
        raise HTTPException(status_code=400, detail="Invalid decision.")
    with get_db() as db:
        session = resolve_session(db, request)
        require_csrf(session, request)
        if session["role"] != "admin":
            raise HTTPException(status_code=403, detail="Admin role required.")
        report = db.fetchone("SELECT * FROM fraud_reports WHERE id=%s", (report_id,))
        if report is None:
            raise HTTPException(status_code=404, detail="Report not found.")
        status = "dismissed" if decision == "dismissed" else "action_taken"
        db.execute("UPDATE fraud_reports SET status=%s, reviewed_by=%s, decision_note=%s, reviewed_at=%s WHERE id=%s", (status, session["id"], reason, utc_iso(), report_id))
        if body.get("blacklist_target") is True:
            target_type = report["target_type"]
            target_id = report["target_id"]
            blacklist_id = str(uuid.uuid4())
            db.execute("INSERT INTO blacklist_entries (id,entity_type,entity_id,fraud_report_id,reason,status,created_by,created_at) VALUES (%s,%s,%s,%s,%s,'active',%s,%s)", (blacklist_id, target_type, target_id, report_id, reason, session["id"], utc_iso()))
            append_audit_log(db, actor_id=session["id"], action="blacklist.create", entity_type="blacklist", entity_id=blacklist_id, details={"fraud_report_id": report_id})
        append_audit_log(db, actor_id=session["id"], action="fraud.decision", entity_type="fraud_report", entity_id=report_id, details={"status": status})
    return {"id": report_id, "status": status}


@app.post("/api/appeals")
@app.post("/api/py/appeals")
async def create_appeal(request: Request) -> dict[str, Any]:
    body = await request.json()
    blacklist_id = str(body.get("blacklist_id", ""))
    explanation = str(body.get("explanation", ""))[:1000]
    if not blacklist_id or not explanation:
        raise HTTPException(status_code=400, detail="Invalid appeal.")
    with get_db() as db:
        session = resolve_session(db, request)
        require_csrf(session, request)
        if db.fetchone("SELECT id FROM blacklist_entries WHERE id=%s AND entity_id=%s", (blacklist_id, session["id"])) is None:
            raise HTTPException(status_code=403, detail="Forbidden.")
        appeal_id = str(uuid.uuid4())
        db.execute("INSERT INTO appeals (id,blacklist_id,appellant_id,explanation,status,decision_note,created_at) VALUES (%s,%s,%s,%s,'pending','',%s)", (appeal_id, blacklist_id, session["id"], explanation, utc_iso()))
        append_audit_log(db, actor_id=session["id"], action="appeal.create", entity_type="appeal", entity_id=appeal_id, details={"blacklist_id": blacklist_id})
    return {"id": appeal_id, "status": "pending"}


@app.patch("/api/appeals/{appeal_id}")
@app.patch("/api/py/appeals/{appeal_id}")
async def decide_appeal(appeal_id: str, request: Request) -> dict[str, Any]:
    body = await request.json()
    status = str(body.get("status", ""))
    decision_note = str(body.get("decision_note", ""))[:500]
    if status not in ("upheld", "overturned"):
        raise HTTPException(status_code=400, detail="Invalid appeal decision.")
    with get_db() as db:
        session = resolve_session(db, request)
        require_csrf(session, request)
        if session["role"] != "admin":
            raise HTTPException(status_code=403, detail="Admin role required.")
        if db.fetchone("SELECT id FROM appeals WHERE id=%s", (appeal_id,)) is None:
            raise HTTPException(status_code=404, detail="Appeal not found.")
        db.execute("UPDATE appeals SET status=%s, reviewed_by=%s, decision_note=%s, reviewed_at=%s WHERE id=%s", (status, session["id"], decision_note, utc_iso(), appeal_id))
        append_audit_log(db, actor_id=session["id"], action="appeal.decision", entity_type="appeal", entity_id=appeal_id, details={"status": status})
    return {"id": appeal_id, "status": status}


@app.get("/api/admin/organizations")
@app.get("/api/py/admin/organizations")
def list_admin_organizations(request: Request) -> dict[str, Any]:
    with get_db() as db:
        session = resolve_session(db, request)
        if session["role"] != "admin":
            raise HTTPException(status_code=403, detail="Admin role required.")
        rows = db.fetchall("SELECT id,name,domain,verification_status,review_note,created_at FROM organizations ORDER BY created_at DESC")
    return {"items": rows}


def require_hr(db: Any, session: dict[str, Any]) -> None:
    if session["role"] != "hr" or not session.get("org_id"):
        raise HTTPException(status_code=403, detail="Verified HR organization required.")
    org = db.fetchone("SELECT verification_status FROM organizations WHERE id = %s", (session["org_id"],))
    if org is None or org["verification_status"] != "verified":
        raise HTTPException(status_code=403, detail="Verified HR organization required.")


def public_offer(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "offer_code": row["offer_code"],
        "company": row["company_name"],
        "role": row["role_title"],
        "ctc": float(row["ctc"]),
        "fixed_pay": float(row["fixed_pay"]),
        "variable_pay": float(row["variable_pay"]),
        "verification_status": row["verification_status"],
        "candidate_status": row["candidate_status"],
        "deterministic_flags": json.loads(row.get("deterministic_flags_json") or "[]"),
        "ai_status": row["ai_status"],
        "created_at": row["created_at"],
    }


def hashlib_sha256(value: str) -> str:
    import hashlib
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
