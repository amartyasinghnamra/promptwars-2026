"""Vercel Private Blob adapter with isolated in-memory test backend."""

from __future__ import annotations

import threading

from fastapi import HTTPException
from vercel import blob as vercel_blob

from app.config import get_settings

_mem_lock = threading.Lock()
_mem_blobs: dict[str, tuple[bytes, str]] = {}


def reset_test_blobs() -> None:
    with _mem_lock:
        _mem_blobs.clear()


def is_blob_configured() -> bool:
    settings = get_settings()
    if settings.is_vercel:
        return bool(settings.blob_read_write_token)
    return bool(settings.blob_read_write_token or settings.allow_memory_blob_test)


def put_private_document(pathname: str, data: bytes, content_type: str) -> str:
    settings = get_settings()
    if settings.allow_memory_blob_test and not settings.blob_read_write_token:
        with _mem_lock:
            _mem_blobs[pathname] = (data, content_type)
        return pathname

    if not settings.blob_read_write_token:
        raise HTTPException(
            status_code=503,
            detail="Vercel Private Blob storage is not configured (missing BLOB_READ_WRITE_TOKEN).",
        )

    result = vercel_blob.put_blob(
        pathname,
        data,
        access="private",
        content_type=content_type,
        add_random_suffix=False,
    )
    return result.pathname


def get_private_document(pathname: str) -> tuple[bytes, str]:
    settings = get_settings()
    if settings.allow_memory_blob_test and not settings.blob_read_write_token:
        with _mem_lock:
            entry = _mem_blobs.get(pathname)
        if entry is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        return entry

    if not settings.blob_read_write_token:
        raise HTTPException(
            status_code=503,
            detail="Vercel Private Blob storage is not configured.",
        )

    result = vercel_blob.get_blob(pathname, access="private")
    return result.content, (result.blob.content_type or "application/octet-stream")
