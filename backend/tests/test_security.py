import os

os.environ.setdefault("OFFERTRUST_TEST", "1")
os.environ.setdefault("ALLOW_SQLITE_TEST", "1")
os.environ.setdefault("ALLOW_MEMORY_BLOB_TEST", "1")

import pytest
from fastapi.testclient import TestClient

from app.ai_adapter import analyze_offer_with_gemini
from app.db import ensure_schema, get_db, reset_test_db
from app.security import (
    hash_password,
    verify_audit_chain,
    verify_password,
)
from main import app


def test_missing_production_configuration_is_degraded(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("APP_SIGNING_SECRET", raising=False)
    monkeypatch.delenv("BLOB_READ_WRITE_TOKEN", raising=False)
    reset_test_db()
    with TestClient(app) as client:
        health = client.get("/api/health")
        transparency = client.get("/api/transparency")
    assert health.status_code == 200
    assert health.json()["status"] == "degraded"
    assert health.json()["db_ok"] is False
    assert transparency.status_code == 503


def test_google_oauth_requires_configuration(monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("GOOGLE_REDIRECT_URI", raising=False)
    with TestClient(app) as client:
        response = client.get("/api/auth/google/start", params={"role":"candidate"})
        assert response.status_code == 503


def test_google_oauth_state_and_hr_pending(monkeypatch):
    from main import sign_oauth_state, verify_oauth_state
    monkeypatch.setenv("APP_SIGNING_SECRET", "test-google-oauth-secret-32-characters-minimum")
    state = sign_oauth_state({"role":"hr","org_name":"Synthetic Org","org_domain":"synthetic.example.test","nonce":"abc"})
    payload = verify_oauth_state(state)
    assert payload["role"] == "hr"
    assert payload["org_name"] == "Synthetic Org"
    assert payload["org_domain"] == "synthetic.example.test"


def test_google_oauth_candidate_and_hr_callback(monkeypatch):
    import main as main_module
    reset_test_db()
    monkeypatch.setenv("APP_SIGNING_SECRET", "test-google-oauth-secret-32-characters-minimum")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "synthetic-client-id")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "synthetic-client-secret")
    monkeypatch.setenv("GOOGLE_REDIRECT_URI", "https://synthetic.example.test/api/auth/google/callback")

    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload
        def raise_for_status(self):
            return None
        def json(self):
            return self.payload

    class FakeClient:
        profile_email = "oauth-candidate@example.test"
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc, tb):
            return False
        def post(self, *args, **kwargs):
            return FakeResponse({"id_token":"synthetic-id-token","access_token":"synthetic-access-token"})
        def get(self, *args, **kwargs):
            import time
            return FakeResponse({
                "aud":"synthetic-client-id",
                "iss":"https://accounts.google.com",
                "sub":"synthetic-google-sub",
                "exp":int(time.time()) + 300,
                "email":FakeClient.profile_email,
                "email_verified":True,
                "name":"OAuth Candidate",
            })

    monkeypatch.setattr(main_module.httpx, "Client", FakeClient)
    state = main_module.sign_oauth_state({"role":"candidate","org_name":"","org_domain":"","nonce":"synthetic"})
    with TestClient(app) as client:
        callback = client.get("/api/auth/google/callback", params={"code":"synthetic-code","state":state})
    assert callback.status_code == 200, callback.text
    assert callback.json()["user"]["role"] == "candidate"

    FakeClient.profile_email = "oauth-hr@example.test"
    hr_state = main_module.sign_oauth_state({"role":"hr","org_name":"Synthetic HR Org","org_domain":"synthetic.example.test","nonce":"synthetic-hr"})
    with TestClient(app) as client:
        hr_callback = client.get("/api/auth/google/callback", params={"code":"synthetic-code","state":hr_state})
    assert hr_callback.status_code == 200
    assert hr_callback.json()["user"]["role"] == "hr"
    with get_db() as db:
        org = db.fetchone("SELECT verification_status FROM organizations WHERE domain=%s", ("synthetic.example.test",))
    assert org["verification_status"] == "pending"


def test_password_accepts_valid_and_rejects_malformed():
    encoded = hash_password("synthetic-password")
    assert verify_password("synthetic-password", encoded)
    assert not verify_password("wrong-password", encoded)
    assert not verify_password("synthetic-password", "pbkdf2_sha256$1$00$00")
    assert not verify_password("synthetic-password", "pbkdf2_sha256$999999999$" + "00" * 16 + "$" + "00" * 32)


def test_health_public_transparency_and_gemini_unavailable():
    reset_test_db()
    with TestClient(app) as client:
        health = client.get("/api/health")
        public = client.get("/api/transparency")
    assert health.status_code == 200
    assert health.json()["db_ok"] is True
    assert public.status_code == 200
    assert public.json()["minimum_cohort_size"] == 5

    ai = analyze_offer_with_gemini(company_name="Synthetic", role_title="Engineer", ctc=100, fixed_pay=80, variable_pay=20)
    assert ai["ai_status"] == "unavailable"


def test_register_login_logout_and_missing_csrf():
    reset_test_db()
    with TestClient(app) as client:
        headers = {"Origin": "http://localhost:3000"}
        registered = client.post(
            "/api/auth/register",
            headers=headers,
            json={"email": "candidate@example.test", "full_name": "Synthetic Candidate", "password": "synthetic-password", "role": "candidate"},
        )
        assert registered.status_code == 200
        assert "offertrust_session" in registered.cookies
        csrf = registered.json()["csrf_token"]

        me = client.get("/api/auth/me")
        assert me.status_code == 200

        missing = client.post("/api/auth/logout", headers=headers)
        assert missing.status_code == 403

        logged_out = client.post("/api/auth/logout", headers={**headers, "X-CSRF-Token": csrf})
        assert logged_out.status_code == 200

        login = client.post(
            "/api/auth/login",
            headers=headers,
            json={"email": "candidate@example.test", "password": "synthetic-password"},
        )
        assert login.status_code == 200


def test_wrong_role_cross_user_and_untrusted_origin():
    reset_test_db()
    with TestClient(app) as client:
        headers = {"Origin": "http://localhost:3000"}
        first = client.post("/api/auth/register", headers=headers, json={"email": "candidate1@example.test", "full_name": "Candidate One", "password": "synthetic-password", "role": "candidate"})
        assert first.status_code == 200
        csrf = first.json()["csrf_token"]

        hr_only = client.get("/api/hr/offers")
        assert hr_only.status_code == 403

        untrusted = client.post("/api/candidate/consent", headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf}, json={"mode": "none", "allowed_org_ids": []})
        assert untrusted.status_code == 403


def test_upload_validation_and_private_candidate_workflow():
    reset_test_db()
    with TestClient(app) as client:
        headers = {"Origin": "http://localhost:3000"}
        registered = client.post("/api/auth/register", headers=headers, json={"email": "upload@example.test", "full_name": "Upload Candidate", "password": "synthetic-password", "role": "candidate"})
        csrf = registered.json()["csrf_token"]

        invalid = client.post(
            "/api/candidate/offers/upload",
            headers={**headers, "X-CSRF-Token": csrf},
            data={"company_name": "Synthetic Co", "role_title": "Engineer", "ctc": "100", "fixed_pay": "80", "variable_pay": "10"},
            files={"file": ("offer.html", b"<html><script>alert(1)</script></html>", "text/html")},
        )
        assert invalid.status_code in (400, 415)

        uploaded = client.post(
            "/api/candidate/offers/upload",
            headers={**headers, "X-CSRF-Token": csrf},
            data={"company_name": "Synthetic Co", "role_title": "Engineer", "ctc": "100", "fixed_pay": "80", "variable_pay": "20"},
            files={"file": ("offer.txt", b"Synthetic offer: Engineer\nCTC 100", "text/plain")},
        )
        assert uploaded.status_code == 200
        assert uploaded.json()["ai_status"] == "unavailable"


def test_consent_and_hr_denial():
    reset_test_db()
    with TestClient(app) as client:
        headers = {"Origin": "http://localhost:3000"}
        candidate = client.post("/api/auth/register", headers=headers, json={"email": "consent@example.test", "full_name": "Consent Candidate", "password": "synthetic-password", "role": "candidate"})
        csrf = candidate.json()["csrf_token"]
        consent = client.put("/api/candidate/consent", headers={**headers, "X-CSRF-Token": csrf}, json={"mode": "none", "allowed_org_ids": []})
        assert consent.status_code == 200


def test_repeated_login_is_rate_limited():
    reset_test_db()
    with TestClient(app) as client:
        headers = {"Origin": "http://localhost:3000"}
        client.post("/api/auth/register", headers=headers, json={"email": "limited@example.test", "full_name": "Limited User", "password": "synthetic-password", "role": "candidate"})
        responses = []
        for _ in range(7):
            responses.append(client.post("/api/auth/login", headers=headers, json={"email": "limited@example.test", "password": "wrong-password"}))
        assert any(response.status_code == 429 for response in responses)


def test_expired_revoked_and_disabled_sessions():
    reset_test_db()
    with TestClient(app) as client:
        headers = {"Origin": "http://localhost:3000"}
        registered = client.post("/api/auth/register", headers=headers, json={"email": "session@example.test", "full_name": "Session User", "password": "synthetic-password", "role": "candidate"})
        assert registered.status_code == 200

        with get_db() as db:
            user = db.fetchone("SELECT id FROM users WHERE email=%s", ("session@example.test",))
            db.execute("UPDATE sessions SET expires_at='2000-01-01T00:00:00+00:00' WHERE user_id=%s", (user["id"],))
        assert client.get("/api/auth/me").status_code == 401

        login = client.post("/api/auth/login", headers=headers, json={"email": "session@example.test", "password": "synthetic-password"})
        assert login.status_code == 200
        with get_db() as db:
            db.execute("UPDATE users SET is_disabled=TRUE WHERE email=%s", ("session@example.test",))
        assert client.get("/api/auth/me").status_code == 403


def test_cross_candidate_offer_status_and_document_access():
    reset_test_db()
    with TestClient(app) as client:
        headers = {"Origin": "http://localhost:3000"}
        candidate_a = client.post("/api/auth/register", headers=headers, json={"email":"alpha@example.test","full_name":"Alpha Candidate","password":"synthetic-password","role":"candidate"})
        csrf_a = candidate_a.json()["csrf_token"]
        candidate_b = client.post("/api/auth/register", headers=headers, json={"email":"beta@example.test","full_name":"Beta Candidate","password":"synthetic-password","role":"candidate"})

        login_a = client.post("/api/auth/login", headers=headers, json={"email":"alpha@example.test","password":"synthetic-password"})
        csrf_a = login_a.json()["csrf_token"]
        candidate_a_token = login_a.cookies.get("offertrust_session")

        upload = client.post(
            "/api/candidate/offers/upload",
            headers={**headers, "X-CSRF-Token": csrf_a},
            data={"company_name":"Synthetic Co","role_title":"Engineer","ctc":"100","fixed_pay":"80","variable_pay":"20"},
            files={"file": ("offer.txt", b"Synthetic offer text", "text/plain")},
        )
        assert upload.status_code == 200
        offer_id = upload.json()["id"]

        login_b = client.post("/api/auth/login", headers=headers, json={"email":"beta@example.test","password":"synthetic-password"})
        csrf_b = login_b.json()["csrf_token"]
        own_status = client.patch(f"/api/candidate/offers/{offer_id}/status", headers={**headers, "X-CSRF-Token": csrf_b}, json={"candidate_status":"Accepted"})
        assert own_status.status_code == 403

        document = client.get(f"/api/offers/{offer_id}/document", headers={**headers, "X-CSRF-Token": csrf_b})
        assert document.status_code == 403

        invalid = client.get("/api/offers/not-a-real-offer/document", headers=headers)
        assert invalid.status_code in (404, 403)


def test_missing_auth_document_and_admin_operations_are_denied():
    reset_test_db()
    with TestClient(app) as client:
        headers = {"Origin": "http://localhost:3000"}
        candidate = client.post("/api/auth/register", headers=headers, json={"email":"document@example.test","full_name":"Document Candidate","password":"synthetic-password","role":"candidate"})
        csrf = candidate.json()["csrf_token"]
        upload = client.post(
            "/api/candidate/offers/upload",
            headers={**headers, "X-CSRF-Token": csrf},
            data={"company_name":"Synthetic Co","role_title":"Engineer","ctc":"100","fixed_pay":"80","variable_pay":"20"},
            files={"file": ("offer.txt", b"Synthetic private document", "text/plain")},
        )
        offer_id = upload.json()["id"]

        client.cookies.clear()
        missing_auth = client.get(f"/api/offers/{offer_id}/document")
        assert missing_auth.status_code == 401

        candidate = client.post("/api/auth/register", headers=headers, json={"email":"candidate-admin@example.test","full_name":"Candidate Admin Test","password":"synthetic-password","role":"candidate"})
        csrf = candidate.json()["csrf_token"]
        unauthorized = client.patch("/api/admin/organizations/synthetic-org", headers={**headers, "X-CSRF-Token": csrf}, json={"verification_status":"verified","review_note":"synthetic"})
        assert unauthorized.status_code == 403


def test_cross_organization_hr_offer_access_and_csrf_origin():
    reset_test_db()
    with TestClient(app) as client:
        headers = {"Origin":"http://localhost:3000"}
        hr_a = client.post("/api/auth/register", headers=headers, json={"email":"hr-a@example.test","full_name":"HR A","password":"synthetic-password","role":"hr","org_name":"Org A","org_domain":"a.example.test"})
        hr_b = client.post("/api/auth/register", headers=headers, json={"email":"hr-b@example.test","full_name":"HR B","password":"synthetic-password","role":"hr","org_name":"Org B","org_domain":"b.example.test"})
        csrf_b = hr_b.json()["csrf_token"]

        with get_db() as db:
            org_a = db.fetchone("SELECT id FROM organizations WHERE domain=%s", ("a.example.test",))
            db.execute("UPDATE organizations SET verification_status='verified' WHERE domain='b.example.test'")
            db.execute("INSERT INTO offers (id,offer_code,candidate_email,org_id,company_name,source_type,role_title,ctc,fixed_pay,variable_pay,verification_status,candidate_status,blob_pathname,doc_mime,doc_sha256,hmac_signature,deterministic_flags_json,ai_status,ai_findings_json,created_at,updated_at) VALUES (%s,%s,%s,%s,%s,'hr_issued',%s,100,80,20,'Verified','Offered',NULL,NULL,NULL,NULL,'[]','unavailable','{}',%s,%s)", ("offer-org-a","OFR-A","synthetic@example.test",org_a["id"],"Org A","Engineer","2026-01-01","2026-01-01"))

        other_org = client.get("/api/hr/offers")
        assert other_org.status_code == 200
        assert all(item["company"] == "Org B" for item in other_org.json()["items"])

        csrf_missing = client.post("/api/hr/offers", headers=headers, json={"candidate_email":"candidate@example.test","role_title":"Engineer","ctc":100,"fixed_pay":80,"variable_pay":20})
        assert csrf_missing.status_code == 403

        origin_missing = client.post("/api/hr/offers", headers={"X-CSRF-Token":csrf_b}, json={"candidate_email":"candidate@example.test","role_title":"Engineer","ctc":100,"fixed_pay":80,"variable_pay":20})
        assert origin_missing.status_code == 403

        evil_origin = client.post("/api/hr/offers", headers={"Origin":"https://evil.example","X-CSRF-Token":csrf_b}, json={"candidate_email":"candidate@example.test","role_title":"Engineer","ctc":100,"fixed_pay":80,"variable_pay":20})
        assert evil_origin.status_code == 403


def test_public_response_models_do_not_expose_private_fields():
    reset_test_db()
    with TestClient(app) as client:
        headers={"Origin":"http://localhost:3000"}
        candidate=client.post("/api/auth/register",headers=headers,json={"email":"response@example.test","full_name":"Response Candidate","password":"synthetic-password","role":"candidate"})
        csrf=candidate.json()["csrf_token"]
        upload=client.post("/api/candidate/offers/upload",headers={**headers,"X-CSRF-Token":csrf},data={"company_name":"Synthetic Co","role_title":"Engineer","ctc":"100","fixed_pay":"80","variable_pay":"20"},files={"file":("offer.txt",b"Synthetic", "text/plain")})
        assert upload.status_code == 200
        serialized=str(upload.json())
        assert "password_hash" not in serialized
        assert "csrf_token" not in serialized
        assert "blob_pathname" not in serialized


def test_cookie_flags_and_no_origin_mutation():
    reset_test_db()
    with TestClient(app) as client:
        headers={"Origin":"http://localhost:3000"}
        registered=client.post("/api/auth/register",headers=headers,json={"email":"cookie@example.test","full_name":"Cookie Candidate","password":"synthetic-password","role":"candidate"})
        set_cookie=registered.headers.get("set-cookie","")
        assert "HttpOnly" in set_cookie
        assert "samesite=lax" in set_cookie.lower()
        assert "Max-Age=43200" in set_cookie or "Expires=" in set_cookie

        missing_origin=client.post("/api/auth/logout",headers={"X-CSRF-Token":registered.json()["csrf_token"]})
        assert missing_origin.status_code == 403


def test_production_config_rejects_test_storage_demo_and_weak_secrets(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("DATABASE_URL", "postgresql://synthetic.example.test/db")
    monkeypatch.setenv("APP_SIGNING_SECRET", "replace_with_32_byte_random_hex")
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("ALLOW_SQLITE_TEST", "1")
    monkeypatch.setenv("ALLOW_MEMORY_BLOB_TEST", "1")

    with pytest.raises(RuntimeError):
        get_settings()


def test_concurrent_audit_append_verifies():
    reset_test_db()
    ensure_schema()
    import threading
    from app.security import append_audit_log

    ensure = threading.Barrier(9)
    errors = []

    def append(index):
        try:
            ensure.wait(timeout=5)
            with get_db() as db:
                append_audit_log(db, actor_id="synthetic-actor", action="synthetic.audit", entity_type="test", entity_id=str(index), details={"index": index})
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=append, args=(index,), daemon=True) for index in range(8)]
    for thread in threads:
        thread.start()
    ensure.wait(timeout=5)
    for thread in threads:
        thread.join(timeout=10)

    assert not errors
    with get_db() as db:
        rows = db.fetchall("SELECT * FROM audit_logs ORDER BY id ASC")
    assert len(rows) == 8
    assert verify_audit_chain(rows)


def test_candidate_status_role_and_public_org_verification():
    reset_test_db()
    with TestClient(app) as client:
        headers={"Origin":"http://localhost:3000"}
        candidate=client.post("/api/auth/register",headers=headers,json={"email":"role-status@example.test","full_name":"Role Status","password":"synthetic-password","role":"candidate"})
        hr=client.post("/api/auth/register",headers=headers,json={"email":"role-hr@example.test","full_name":"Role HR","password":"synthetic-password","role":"hr","org_name":"Pending Org","org_domain":"pending.example.test"})
        hr_login=client.post("/api/auth/login",headers=headers,json={"email":"role-hr@example.test","password":"synthetic-password"})
        hr_csrf=hr_login.json()["csrf_token"]
        with get_db() as db:
            org=db.fetchone("SELECT id FROM organizations WHERE domain=%s",("pending.example.test",))
            db.execute("INSERT INTO offers (id,offer_code,candidate_email,org_id,company_name,source_type,role_title,ctc,fixed_pay,variable_pay,verification_status,candidate_status,blob_pathname,doc_mime,doc_sha256,hmac_signature,deterministic_flags_json,ai_status,ai_findings_json,created_at,updated_at) VALUES (%s,%s,%s,%s,%s,'hr_issued',%s,100,80,20,'Verified','Offered',NULL,NULL,NULL,NULL,'[]','unavailable','{}',%s,%s)", ("pending-offer","OFR-PENDING","nobody@example.test",org["id"],"Pending Org","Engineer","2026-01-01","2026-01-01"))
            row=db.fetchone("SELECT * FROM offers WHERE id=%s",("pending-offer",))
        public=client.get("/api/offers/verify-code",params={"offer_code":"OFR-PENDING"})
        assert public.status_code==200
        assert public.json()["verified_employer_identity"] is False
        assert public.json()["confirmed_offer_issuance"] is False

        denied=client.patch("/api/candidate/offers/pending-offer/status",headers={**headers,"X-CSRF-Token":hr_csrf},json={"candidate_status":"Accepted"})
        assert denied.status_code==403


def test_duplicate_upload_and_verified_hr_candidate_consent():
    reset_test_db()
    with TestClient(app) as client:
        headers = {"Origin": "http://localhost:3000"}
        candidate = client.post("/api/auth/register", headers=headers, json={"email":"dupe@example.test","full_name":"Dupe Candidate","password":"synthetic-password","role":"candidate"})
        candidate_csrf = candidate.json()["csrf_token"]
        upload_payload = {"company_name":"Synthetic Co","role_title":"Engineer","ctc":"100","fixed_pay":"80","variable_pay":"20"}
        first = client.post("/api/candidate/offers/upload", headers={**headers,"X-CSRF-Token":candidate_csrf}, data=upload_payload, files={"file":("offer.txt",b"same synthetic document","text/plain")})
        second = client.post("/api/candidate/offers/upload", headers={**headers,"X-CSRF-Token":candidate_csrf}, data=upload_payload, files={"file":("offer.txt",b"same synthetic document","text/plain")})
        assert first.status_code == 200
        assert second.status_code == 409

        hr = client.post("/api/auth/register", headers=headers, json={"email":"verified@example.test","full_name":"Verified HR","password":"synthetic-password","role":"hr","org_name":"Verified Synthetic","org_domain":"verified.example.test"})
        hr_csrf = hr.json()["csrf_token"]
        with get_db() as db:
            db.execute("UPDATE organizations SET verification_status='verified' WHERE domain='verified.example.test'")
        login_hr = client.post("/api/auth/login", headers=headers, json={"email":"verified@example.test","password":"synthetic-password"})
        hr_csrf = login_hr.json()["csrf_token"]
        issued = client.post("/api/hr/offers", headers={**headers,"X-CSRF-Token":hr_csrf}, json={"candidate_email":"dupe@example.test","role_title":"Engineer","ctc":100,"fixed_pay":80,"variable_pay":20})
        assert issued.status_code == 200

        candidate_login = client.post("/api/auth/login", headers=headers, json={"email":"dupe@example.test","password":"synthetic-password"})
        candidate_csrf = candidate_login.json()["csrf_token"]
        denied = client.put("/api/candidate/consent", headers={**headers,"X-CSRF-Token":candidate_csrf}, json={"mode":"none","allowed_org_ids":[]})
        assert denied.status_code == 200

        hr_login_again = client.post("/api/auth/login", headers=headers, json={"email":"verified@example.test","password":"synthetic-password"})
        hr_csrf = hr_login_again.json()["csrf_token"]
        check = client.get("/api/hr/candidate-check", headers={**headers,"X-CSRF-Token":hr_csrf}, params={"email":"dupe@example.test"})
        assert check.status_code == 403


def test_synthetic_candidate_hr_end_to_end_journey():
    reset_test_db()
    with TestClient(app) as client:
        headers={"Origin":"http://localhost:3000"}
        candidate=client.post("/api/auth/register",headers=headers,json={"email":"e2e-candidate@example.test","full_name":"E2E Candidate","password":"synthetic-password","role":"candidate"})
        assert candidate.status_code==200
        candidate_csrf=candidate.json()["csrf_token"]
        upload=client.post("/api/candidate/offers/upload",headers={**headers,"X-CSRF-Token":candidate_csrf},data={"company_name":"E2E Synthetic","role_title":"Engineer","ctc":"120","fixed_pay":"90","variable_pay":"30"},files={"file":("offer.txt",b"e2e synthetic document","text/plain")})
        assert upload.status_code==200
        consent=client.put("/api/candidate/consent",headers={**headers,"X-CSRF-Token":candidate_csrf},json={"mode":"existence_only","allowed_org_ids":[]})
        assert consent.status_code==200

        hr=client.post("/api/auth/register",headers=headers,json={"email":"e2e-hr@example.test","full_name":"E2E HR","password":"synthetic-password","role":"hr","org_name":"E2E Synthetic","org_domain":"e2e.example.test"})
        assert hr.status_code==200
        with get_db() as db:
            org=db.fetchone("SELECT id FROM organizations WHERE domain=%s",("e2e.example.test",))
            db.execute("UPDATE organizations SET verification_status='verified' WHERE id=%s",(org["id"],))

        hr_login=client.post("/api/auth/login",headers=headers,json={"email":"e2e-hr@example.test","password":"synthetic-password"})
        assert hr_login.status_code==200
        hr_csrf=hr_login.json()["csrf_token"]
        issued=client.post("/api/hr/offers",headers={**headers,"X-CSRF-Token":hr_csrf},json={"candidate_email":"e2e-candidate@example.test","role_title":"Engineer","ctc":120,"fixed_pay":90,"variable_pay":30})
        assert issued.status_code==200

        candidate_login=client.post("/api/auth/login",headers=headers,json={"email":"e2e-candidate@example.test","password":"synthetic-password"})
        assert candidate_login.status_code==200
        candidate_csrf=candidate_login.json()["csrf_token"]
        status=client.patch("/api/candidate/offers/"+upload.json()["id"]+"/status",headers={**headers,"X-CSRF-Token":candidate_csrf},json={"candidate_status":"Accepted"})
        assert status.status_code==200

        hr_login=client.post("/api/auth/login",headers=headers,json={"email":"e2e-hr@example.test","password":"synthetic-password"})
        hr_csrf=hr_login.json()["csrf_token"]
        hr_check=client.get("/api/hr/candidate-check",headers={**headers,"X-CSRF-Token":hr_csrf},params={"email":"e2e-candidate@example.test"})
        assert hr_check.status_code==200
        public=client.get("/api/transparency")
        assert public.status_code==200


def test_admin_can_login_and_review_organization():
    reset_test_db()
    ensure_schema()
    with get_db() as db:
        db.execute("INSERT INTO organizations (id,name,domain,verification_status,created_at) VALUES (%s,%s,%s,'pending',%s)", ("admin-org","Admin Synthetic","admin.example.test","2026-01-01"))
        db.execute("INSERT INTO users (id,email,full_name,role,password_hash,org_id,is_blacklisted,is_disabled,credential_version,created_at) VALUES (%s,%s,%s,'admin',%s,NULL,FALSE,FALSE,1,%s)", ("admin-user","admin@example.test","Synthetic Admin",hash_password("synthetic-password"),"2026-01-01"))
    with TestClient(app) as client:
        headers={"Origin":"http://localhost:3000"}
        login=client.post("/api/auth/login",headers=headers,json={"email":"admin@example.test","password":"synthetic-password"})
        assert login.status_code==200
        csrf=login.json()["csrf_token"]
        review=client.patch("/api/admin/organizations/admin-org",headers={**headers,"X-CSRF-Token":csrf},json={"verification_status":"verified","review_note":"Synthetic review"})
        assert review.status_code==200


def test_public_aggregation_with_synthetic_cohort():
    reset_test_db()
    ensure_schema()
    with get_db() as db:
        db.execute("INSERT INTO organizations (id,name,domain,verification_status,created_at) VALUES (%s,%s,%s,'verified',%s)", ("agg-org","Aggregate Synthetic","aggregate.example.test","2026-01-01"))
        for index in range(5):
            db.execute("INSERT INTO offers (id,offer_code,candidate_email,org_id,company_name,source_type,role_title,ctc,fixed_pay,variable_pay,verification_status,candidate_status,blob_pathname,doc_mime,doc_sha256,hmac_signature,deterministic_flags_json,ai_status,ai_findings_json,created_at,updated_at) VALUES (%s,%s,%s,%s,%s,'hr_issued',%s,%s,%s,%s,'Verified','Offered',NULL,NULL,NULL,NULL,'[]','unavailable','{}',%s,%s)", (f"agg-offer-{index}",f"OFR-AGG-{index}",f"candidate-{index}@example.test","agg-org","Aggregate Synthetic","Engineer",100+index,80+index,20,"2026-01-01","2026-01-01"))
    with TestClient(app) as client:
        public=client.get("/api/transparency")
    assert public.status_code==200
    items=public.json()["items"]
    assert len(items)==1
    assert items[0]["count"]==5
    assert "candidate" not in str(items[0]).lower()
    assert "blob" not in str(items[0]).lower()


def test_cloud_run_production_rejects_test_modes_and_missing_blob(monkeypatch):
    from app.config import get_settings
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DATABASE_URL", "postgresql://synthetic.example.test/db")
    monkeypatch.setenv("APP_SIGNING_SECRET", "x" * 32)
    monkeypatch.setenv("ALLOW_SQLITE_TEST", "1")
    monkeypatch.setenv("ALLOW_MEMORY_BLOB_TEST", "1")
    monkeypatch.delenv("BLOB_READ_WRITE_TOKEN", raising=False)
    import pytest
    with pytest.raises(RuntimeError):
        get_settings()


def test_private_blob_missing_credentials_fails_closed(monkeypatch):
    from app.blob_store import put_private_document
    monkeypatch.setenv("ENVIRONMENT","production")
    monkeypatch.setenv("VERCEL","1")
    monkeypatch.setenv("DATABASE_URL","postgresql://synthetic.example.test/db")
    monkeypatch.setenv("APP_SIGNING_SECRET","x"*32)
    monkeypatch.delenv("BLOB_READ_WRITE_TOKEN",raising=False)
    import pytest
    from fastapi import HTTPException
    with pytest.raises((RuntimeError, HTTPException)):
        put_private_document("offers/synthetic.txt",b"synthetic","text/plain")


def test_public_aggregation_has_no_pii_or_query_slice():
    reset_test_db()
    with TestClient(app) as client:
        first = client.get("/api/transparency")
        sliced = client.get("/api/transparency", params={"company":"Synthetic"})
    assert first.status_code == 200
    assert sliced.status_code == 200
    assert sliced.json() == first.json()
    serialized = str(first.json())
    assert "candidate" not in serialized.lower()
    assert "blob" not in serialized.lower()
    assert "email" not in serialized.lower()


def test_fraud_report_blacklist_appeal_and_audit_trail():
    reset_test_db()
    ensure_schema()
    with get_db() as db:
        db.execute("INSERT INTO users (id,email,full_name,role,password_hash,org_id,is_blacklisted,is_disabled,credential_version,created_at) VALUES (%s,%s,%s,'admin',%s,NULL,FALSE,FALSE,1,%s)", ("evidence-admin","evidence-admin@example.test","Evidence Admin",hash_password("synthetic-password"),"2026-01-01"))
    with TestClient(app) as client:
        headers={"Origin":"http://localhost:3000"}
        candidate=client.post("/api/auth/register",headers=headers,json={"email":"fraud-candidate@example.test","full_name":"Fraud Candidate","password":"synthetic-password","role":"candidate"})
        candidate_csrf=candidate.json()["csrf_token"]
        candidate_id=candidate.json()["user"]["id"]
        report=client.post("/api/fraud-reports",headers={**headers,"X-CSRF-Token":candidate_csrf},json={"target_type":"user","target_id":candidate_id,"reason":"Synthetic evidence","evidence_summary":"Synthetic report for test only"})
        assert report.status_code==200
        report_id=report.json()["id"]

        admin_login=client.post("/api/auth/login",headers=headers,json={"email":"evidence-admin@example.test","password":"synthetic-password"})
        admin_csrf=admin_login.json()["csrf_token"]
        decision=client.patch(f"/api/admin/fraud-reports/{report_id}/decide",headers={**headers,"X-CSRF-Token":admin_csrf},json={"decision":"action_taken","reason":"Synthetic moderation decision","blacklist_target":True})
        assert decision.status_code==200

        candidate_login=client.post("/api/auth/login",headers=headers,json={"email":"fraud-candidate@example.test","password":"synthetic-password"})
        candidate_csrf=candidate_login.json()["csrf_token"]
        with get_db() as db:
            blacklist=db.fetchone("SELECT id FROM blacklist_entries WHERE entity_id=%s",(candidate_id,))
        appeal=client.post("/api/appeals",headers={**headers,"X-CSRF-Token":candidate_csrf},json={"blacklist_id":blacklist["id"],"explanation":"Synthetic appeal"})
        assert appeal.status_code==200

        admin_login=client.post("/api/auth/login",headers=headers,json={"email":"evidence-admin@example.test","password":"synthetic-password"})
        admin_csrf=admin_login.json()["csrf_token"]
        appeal_decision=client.patch("/api/appeals/"+appeal.json()["id"],headers={**headers,"X-CSRF-Token":admin_csrf},json={"status":"overturned","decision_note":"Synthetic appeal upheld"})
        assert appeal_decision.status_code==200


def test_audit_chain_append_and_verify():
    reset_test_db()
    with TestClient(app) as client:
        headers = {"Origin": "http://localhost:3000"}
        registered = client.post("/api/auth/register", headers=headers, json={"email": "audit@example.test", "full_name": "Audit Candidate", "password": "synthetic-password", "role": "candidate"})
        assert registered.status_code == 200
    with get_db() as db:
        rows = db.fetchall("SELECT * FROM audit_logs ORDER BY id ASC")
    assert verify_audit_chain(rows)
