"""Deterministic upload validation and offer integrity checks (never mislabeled as AI)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.db import DBConnection
from app.security import verify_offer_signature

MAX_UPLOAD_BYTES = 4 * 1024 * 1024  # 4 MB (< 4.5 MB Vercel serverless payload limit)

ALLOWED_UPLOAD_TYPES: dict[str, tuple[str, ...]] = {
    ".pdf": ("application/pdf",),
    ".png": ("image/png",),
    ".jpg": ("image/jpeg",),
    ".jpeg": ("image/jpeg",),
    ".txt": ("text/plain",),
}


def validate_upload(filename: str, content_type: str, data: bytes) -> tuple[str, str, str]:
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file cannot be empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds the 4 MB serverless limit.")

    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_UPLOAD_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Allowed formats: .pdf, .png, .jpg, .jpeg, .txt.",
        )

    # Magic-byte validation to reject disguised HTML/scripts/executables
    if ext == ".pdf" and not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="Invalid PDF header signature.")
    if ext == ".png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(status_code=415, detail="Invalid PNG header signature.")
    if ext in (".jpg", ".jpeg") and not data.startswith(b"\xff\xd8\xff"):
        raise HTTPException(status_code=415, detail="Invalid JPEG header signature.")
    if ext == ".txt":
        try:
            text_sample = data[:4096].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=415, detail="Text offer file must be valid UTF-8.") from exc
        if "<script" in text_sample.lower() or "<html" in text_sample.lower():
            raise HTTPException(status_code=415, detail="HTML/script content is not permitted in text offers.")

    canonical_mime = ALLOWED_UPLOAD_TYPES[ext][0]
    digest = hashlib.sha256(data).hexdigest()
    return ext, canonical_mime, digest


def run_deterministic_checks(
    db: DBConnection,
    *,
    candidate_email: str,
    company_name: str,
    role_title: str,
    ctc: float,
    fixed_pay: float,
    variable_pay: float,
    doc_sha256: str | None,
    exclude_offer_id: str | None = None,
) -> dict[str, Any]:
    """Run transparent rule-based checks. Never represented as generative AI."""
    flags: list[dict[str, str]] = []
    duplicate_of_id: str | None = None
    matched_official_id: str | None = None

    if abs((fixed_pay + variable_pay) - ctc) > 1.0:
        flags.append(
            {
                "code": "COMPENSATION_MISMATCH",
                "severity": "high",
                "source": "deterministic",
                "message": f"Fixed ({fixed_pay:,.0f}) + Variable ({variable_pay:,.0f}) does not equal CTC ({ctc:,.0f}).",
            }
        )

    # Check if an HR-issued official offer has the exact same document digest
    if doc_sha256:
        official = db.fetchone(
            """
            SELECT * FROM offers
            WHERE doc_sha256 = %s AND source_type = 'hr_issued' AND verification_status = 'Verified'
            LIMIT 1
            """,
            (doc_sha256,),
        )
        if official and verify_offer_signature(official):
            matched_official_id = official["id"]
            if abs(float(official["ctc"]) - ctc) > 1.0:
                flags.append(
                    {
                        "code": "OFFICIAL_CTC_DISCREPANCY",
                        "severity": "high",
                        "source": "deterministic",
                        "message": "Submitted CTC differs from official HR-issued offer record.",
                    }
                )
        else:
            dup_hash = db.fetchone(
                """
                SELECT id, offer_code FROM offers
                WHERE doc_sha256 = %s AND id != %s
                LIMIT 1
                """,
                (doc_sha256, exclude_offer_id or ""),
            )
            if dup_hash:
                duplicate_of_id = dup_hash["id"]
                flags.append(
                    {
                        "code": "DUPLICATE_DOCUMENT_HASH",
                        "severity": "high",
                        "source": "deterministic",
                        "message": f"Document SHA-256 matches existing offer {dup_hash['offer_code']}.",
                    }
                )

    # Check duplicate active offer for same candidate + company + role
    dup_active = db.fetchone(
        """
        SELECT id, offer_code FROM offers
        WHERE LOWER(candidate_email) = LOWER(%s)
          AND LOWER(company_name) = LOWER(%s)
          AND LOWER(role_title) = LOWER(%s)
          AND verification_status IN ('Verified', 'Pending Verification')
          AND id != %s
        LIMIT 1
        """,
        (candidate_email, company_name, role_title, exclude_offer_id or ""),
    )
    if dup_active:
        duplicate_of_id = duplicate_of_id or dup_active["id"]
        flags.append(
            {
                "code": "DUPLICATE_ACTIVE_OFFER",
                "severity": "medium",
                "source": "deterministic",
                "message": f"Active offer already exists for this company & role ({dup_active['offer_code']}).",
            }
        )

    org = db.fetchone(
        "SELECT verification_status FROM organizations WHERE LOWER(name) = LOWER(%s) LIMIT 1",
        (company_name.strip(),),
    )
    if org is None:
        flags.append(
            {
                "code": "UNREGISTERED_COMPANY",
                "severity": "medium",
                "source": "deterministic",
                "message": "Issuing company is not yet registered/verified on OfferTrust.",
            }
        )
    elif org["verification_status"] != "verified":
        flags.append(
            {
                "code": "UNVERIFIED_COMPANY",
                "severity": "medium",
                "source": "deterministic",
                "message": f"Company verification status is '{org['verification_status']}'.",
            }
        )

    return {
        "flags": flags,
        "duplicate_of_offer_id": duplicate_of_id,
        "matched_official_offer_id": matched_official_id,
    }
