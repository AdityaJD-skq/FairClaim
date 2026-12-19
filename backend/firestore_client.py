"""Firestore SHA-256 caching layer + Razorpay IFSC lookup utility.

Caches policy extractions, claim audits, dispute drafts, and IFSC lookups by
deterministic SHA-256 hash to protect Gemini Free Tier RPM and external APIs.
Falls back cleanly to a thread-safe in-memory store when FIRESTORE_ENABLED is
false or GCP credentials are unavailable locally.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import threading
import time
from typing import Any, Dict, Optional

import httpx

from schemas import IFSCBankDetails

logger = logging.getLogger(__name__)

IFSC_REGEX = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
RAZORPAY_IFSC_URL = "https://ifsc.razorpay.com/{ifsc}"


def compute_sha256(payload: bytes | str | Dict[str, Any]) -> str:
    """Compute canonical SHA-256 hex digest for bytes, text, or JSON dict."""
    if isinstance(payload, bytes):
        data = payload
    elif isinstance(payload, str):
        data = payload.encode("utf-8")
    else:
        data = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


class CacheStore:
    """SHA-256 keyed cache backed by Google Cloud Firestore with in-memory fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._memory: Dict[str, Dict[str, Any]] = {}
        self._firestore_client: Any = None
        self.firestore_enabled = False
        self._init_firestore()

    def _init_firestore(self) -> None:
        flag = os.getenv("FIRESTORE_ENABLED", "false").strip().lower()
        if flag not in {"1", "true", "yes"}:
            return
        try:
            from google.cloud import firestore  # type: ignore

            project_id = os.getenv("GCP_PROJECT_ID") or None
            database = os.getenv("FIRESTORE_DATABASE", "(default)")
            self._firestore_client = firestore.Client(
                project=project_id, database=database
            )
            self.firestore_enabled = True
            logger.info("Firestore cache enabled (project=%s)", project_id or "ADC")
        except Exception as exc:  # pragma: no cover - environment dependent
            logger.warning(
                "Firestore unavailable (%s); falling back to in-memory SHA-256 cache.",
                exc,
            )
            self._firestore_client = None
            self.firestore_enabled = False

    def _collection_name(self, namespace: str) -> str:
        safe_ns = re.sub(r"[^a-zA-Z0-9_]", "_", namespace)
        return f"fair_claim_{safe_ns}"

    def get(self, namespace: str, key: str) -> Optional[Dict[str, Any]]:
        if self.firestore_enabled and self._firestore_client is not None:
            try:
                doc = (
                    self._firestore_client.collection(self._collection_name(namespace))
                    .document(key)
                    .get()
                )
                if doc.exists:
                    data = doc.to_dict() or {}
                    payload = data.get("payload")
                    if isinstance(payload, dict):
                        return payload
            except Exception as exc:  # pragma: no cover
                logger.warning("Firestore get failed (%s); checking memory cache.", exc)

        with self._lock:
            item = self._memory.get(f"{namespace}:{key}")
            if item is not None:
                return json.loads(json.dumps(item))
        return None

    def set(self, namespace: str, key: str, value: Dict[str, Any]) -> None:
        serialized = json.loads(json.dumps(value))
        if self.firestore_enabled and self._firestore_client is not None:
            try:
                (
                    self._firestore_client.collection(self._collection_name(namespace))
                    .document(key)
                    .set(
                        {
                            "payload": serialized,
                            "updated_at": time.time(),
                        }
                    )
                )
            except Exception as exc:  # pragma: no cover
                logger.warning("Firestore set failed (%s); storing in memory cache.", exc)

        with self._lock:
            self._memory[f"{namespace}:{key}"] = serialized

    def clear_memory(self) -> None:
        """Clear in-memory cache (useful for deterministic unit tests)."""
        with self._lock:
            self._memory.clear()


cache_store = CacheStore()


async def lookup_ifsc(ifsc_code: str) -> IFSCBankDetails:
    """Resolve Indian bank branch details via Razorpay IFSC API with caching and backoff."""
    cleaned = (ifsc_code or "").strip().upper()
    if not IFSC_REGEX.match(cleaned):
        raise ValueError(
            f"Invalid IFSC format '{cleaned}'. Expected 11 characters like HDFC0000240."
        )

    cached = cache_store.get("ifsc", cleaned)
    if cached:
        return IFSCBankDetails.model_validate(cached)

    url = RAZORPAY_IFSC_URL.format(ifsc=cleaned)
    last_error: Optional[Exception] = None

    async with httpx.AsyncClient(timeout=5.0) as client:
        for attempt in range(3):
            try:
                resp = await client.get(url)
                if resp.status_code == 404:
                    raise LookupError(f"IFSC code '{cleaned}' was not found.")
                if resp.status_code == 429 or resp.status_code >= 500:
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                resp.raise_for_status()
                raw = resp.json()
                details = IFSCBankDetails(
                    ifsc=raw.get("IFSC", cleaned),
                    bank=raw.get("BANK", ""),
                    branch=raw.get("BRANCH", ""),
                    city=raw.get("CITY", ""),
                    state=raw.get("STATE", ""),
                    address=raw.get("ADDRESS", ""),
                )
                cache_store.set("ifsc", cleaned, details.model_dump())
                return details
            except LookupError:
                raise
            except Exception as exc:
                last_error = exc
                if attempt < 2:
                    await asyncio.sleep(0.5 * (2**attempt))

    raise RuntimeError(f"IFSC lookup failed for '{cleaned}': {last_error}")
