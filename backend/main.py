"""Fair Claim FastAPI backend service.

Endpoints:
- GET  /health
- POST /api/v1/policy/analyze   (multipart PDF upload OR JSON sample/text)
- POST /api/v1/claim/audit      (100% deterministic IRDAI rule engine)
- POST /api/v1/dispute/draft    (EN / HI / MR GRO dispute kit with locked math)
- GET  /api/v1/utils/ifsc/{ifsc} (cached Razorpay IFSC bank lookup)
"""

from __future__ import annotations

import json
import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from ai.dispute_drafter import draft_dispute
from ai.gemini_extractor import (
    FALLBACK_MODEL,
    PRIMARY_MODEL,
    extract_policy_terms,
    extract_text_from_pdf,
)
from firestore_client import cache_store, compute_sha256, lookup_ifsc
from irdai_rule_engine import (
    audit_claim,
    build_simulator_defaults,
    evaluate_policy_risks,
)
from schemas import (
    ClaimAuditRequest,
    ClaimAuditResponse,
    DisputeDraftRequest,
    DisputeDraftResponse,
    ExtractedPolicyTerms,
    IFSCBankDetails,
    PIIRedactionSummary,
    PolicyAnalysisResponse,
    PolicyAnalyzeRequest,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("fair-claim")

app = FastAPI(
    title="Fair Claim API",
    description=(
        "Indian health insurance policy X-ray, pre-admission room-rent simulator, "
        "deterministic IRDAI claim audit engine, and multilingual GRO dispute kit."
    ),
    version="1.0.0",
)

# Configure CORS for local Next.js dev and Cloud Run / hosted frontend origins
_extra_origins = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if o.strip()
]
ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    *_extra_origins,
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@lru_cache(maxsize=1)
def _load_sample_policies() -> Dict[str, dict]:
    candidates = [
        Path(__file__).resolve().parent.parent / "contracts" / "api_examples.json",
        Path("/app/contracts/api_examples.json"),
    ]
    for path in candidates:
        if path.exists():
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
                return data.get("sample_policies", {})
    return {}


@app.get("/health")
async def health_check() -> dict:
    return {
        "status": "ok",
        "service": "fair-claim-backend",
        "firestore_enabled": cache_store.firestore_enabled,
        "gemini_configured": bool(
            os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        ),
        "primary_model": PRIMARY_MODEL,
        "fallback_model": FALLBACK_MODEL,
    }


def _analyze_sample_policy(sample_policy_id: str) -> PolicyAnalysisResponse:
    samples = _load_sample_policies()
    if sample_policy_id not in samples:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Unknown sample_policy_id '{sample_policy_id}'. "
                f"Available: {list(samples.keys())}"
            ),
        )
    content_hash = compute_sha256({"sample_policy_id": sample_policy_id})
    cached = cache_store.get("policy_analyze", content_hash)
    if cached:
        resp = PolicyAnalysisResponse.model_validate(cached)
        resp.cache_hit = True
        return resp

    raw_sample = samples[sample_policy_id]
    terms = ExtractedPolicyTerms.model_validate(raw_sample["policy_terms"])
    risk_score, risk_grade, clause_risks, moratorium, ped_status = evaluate_policy_risks(
        terms
    )
    pii_summary = PIIRedactionSummary.model_validate(
        raw_sample.get("pii_redaction_summary", {})
    )
    response = PolicyAnalysisResponse(
        policy_id=sample_policy_id,
        content_hash=content_hash,
        cache_hit=False,
        model_used="sample-fixture-deterministic",
        pii_redaction_summary=pii_summary,
        policy_terms=terms,
        risk_score=risk_score,
        risk_grade=risk_grade,
        clause_risks=clause_risks,
        moratorium_status=moratorium,
        ped_compliance=ped_status,
        room_rent_simulator_defaults=build_simulator_defaults(terms),
    )
    cache_store.set("policy_analyze", content_hash, response.model_dump())
    return response


@app.post("/api/v1/policy/analyze", response_model=PolicyAnalysisResponse)
async def analyze_policy_endpoint(request: Request) -> PolicyAnalysisResponse:
    """Analyze an uploaded PDF policy, raw policy text, or one-click sample policy."""
    content_type = (request.headers.get("content-type") or "").lower()
    sample_policy_id: Optional[str] = None
    policy_text: Optional[str] = None
    pdf_bytes: Optional[bytes] = None
    filename = "uploaded-policy"

    if "multipart/form-data" in content_type:
        form = await request.form()
        sample_val = form.get("sample_policy_id")
        text_val = form.get("policy_text")
        upload_val = form.get("file")

        if isinstance(sample_val, str) and sample_val.strip():
            sample_policy_id = sample_val.strip()
        if isinstance(text_val, str) and text_val.strip():
            policy_text = text_val.strip()
        if upload_val is not None and hasattr(upload_val, "read"):
            pdf_bytes = await upload_val.read()
            filename = getattr(upload_val, "filename", "uploaded.pdf") or "uploaded.pdf"
    else:
        try:
            body = await request.json()
            parsed_req = PolicyAnalyzeRequest.model_validate(body)
            sample_policy_id = parsed_req.sample_policy_id
            policy_text = parsed_req.policy_text
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid request payload: {exc}",
            ) from exc

    if sample_policy_id:
        return _analyze_sample_policy(sample_policy_id)

    if pdf_bytes:
        if len(pdf_bytes) > 15 * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail="PDF exceeds maximum supported size of 15 MB.",
            )
        content_hash = compute_sha256(pdf_bytes)
        cached = cache_store.get("policy_analyze", content_hash)
        if cached:
            resp = PolicyAnalysisResponse.model_validate(cached)
            resp.cache_hit = True
            return resp

        if filename.lower().endswith(".txt"):
            extracted_text = pdf_bytes.decode("utf-8", errors="replace")
        else:
            try:
                extracted_text = extract_text_from_pdf(pdf_bytes)
            except Exception as exc:
                raise HTTPException(
                    status_code=422,
                    detail=f"Could not parse PDF locally for PII redaction: {exc}",
                ) from exc

        if not extracted_text.strip():
            raise HTTPException(
                status_code=422,
                detail=(
                    "No selectable text found in uploaded PDF. To uphold the PII-redaction-first "
                    "guardrail, scanned image PDFs require OCR before Gemini processing."
                ),
            )
        policy_text = extracted_text
    elif policy_text:
        content_hash = compute_sha256(policy_text)
        cached = cache_store.get("policy_analyze", content_hash)
        if cached:
            resp = PolicyAnalysisResponse.model_validate(cached)
            resp.cache_hit = True
            return resp
    else:
        raise HTTPException(
            status_code=400,
            detail="Provide a PDF file, policy_text, or sample_policy_id.",
        )

    terms, pii_summary, model_used = extract_policy_terms(policy_text)
    risk_score, risk_grade, clause_risks, moratorium, ped_status = evaluate_policy_risks(
        terms
    )

    response = PolicyAnalysisResponse(
        policy_id=f"pol-{content_hash[:10]}",
        content_hash=content_hash,
        cache_hit=False,
        model_used=model_used,
        pii_redaction_summary=pii_summary,
        policy_terms=terms,
        risk_score=risk_score,
        risk_grade=risk_grade,
        clause_risks=clause_risks,
        moratorium_status=moratorium,
        ped_compliance=ped_status,
        room_rent_simulator_defaults=build_simulator_defaults(terms),
    )
    cache_store.set("policy_analyze", content_hash, response.model_dump())
    return response


@app.post("/api/v1/claim/audit", response_model=ClaimAuditResponse)
async def audit_claim_endpoint(payload: ClaimAuditRequest) -> ClaimAuditResponse:
    """Audit a hospital bill deterministically against IRDAI June 2020 & May 29, 2024 rules."""
    content_hash = compute_sha256(payload.model_dump())
    cached = cache_store.get("claim_audit", content_hash)
    if cached:
        resp = ClaimAuditResponse.model_validate(cached)
        resp.cache_hit = True
        return resp

    result = audit_claim(payload)
    result.content_hash = content_hash
    cache_store.set("claim_audit", content_hash, result.model_dump())
    return result


@app.post("/api/v1/dispute/draft", response_model=DisputeDraftResponse)
async def draft_dispute_endpoint(payload: DisputeDraftRequest) -> DisputeDraftResponse:
    """Generate a multilingual (EN / HI / MR) GRO appeal kit with locked rupee figures."""
    bank_details: Optional[IFSCBankDetails] = None
    if payload.ifsc_code and payload.ifsc_code.strip():
        try:
            bank_details = await lookup_ifsc(payload.ifsc_code)
        except Exception as exc:
            logger.warning("Optional IFSC lookup skipped (%s)", exc)

    cache_key = compute_sha256(
        {
            "request": payload.model_dump(),
            "bank": bank_details.model_dump() if bank_details else None,
        }
    )
    cached = cache_store.get("dispute_draft", cache_key)
    if cached:
        resp = DisputeDraftResponse.model_validate(cached)
        resp.cache_hit = True
        return resp

    response, _ = draft_dispute(payload, bank_details=bank_details)
    response.content_hash = cache_key
    cache_store.set("dispute_draft", cache_key, response.model_dump())
    return response


@app.get("/api/v1/utils/ifsc/{ifsc}", response_model=IFSCBankDetails)
async def ifsc_lookup_endpoint(ifsc: str) -> IFSCBankDetails:
    """Cached Razorpay IFSC bank-branch lookup."""
    try:
        return await lookup_ifsc(ifsc)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
