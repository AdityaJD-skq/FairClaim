"""Gemini structured extraction using the Google GenAI Interactions API.

Guardrails:
- PII is ALWAYS stripped via `pii_redactor.redact_pii` before calling Gemini.
- Uses `google-genai >= 3.8.0` Interactions API (`client.interactions.create`)
  with `store=False` so healthcare documents are not retained server-side.
- Primary model: `gemini-4-hydrogen` (configurable via GEMINI_PRIMARY_MODEL).
- Automatic fallback model: `gemini-3.8-flash` (configurable via GEMINI_FALLBACK_MODEL)
  with exponential backoff on HTTP 429 / quota / transient errors.
- No financial math is delegated to the LLM; Python rule engine computes all rupees.
"""

from __future__ import annotations

import io
import logging
import os
import random
import re
import time
from typing import Optional, Tuple, Type, TypeVar

from pydantic import BaseModel
from pypdf import PdfReader

from ai.pii_redactor import redact_pii
from schemas import ExtractedPolicyTerms, PIIRedactionSummary

logger = logging.getLogger(__name__)

PRIMARY_MODEL = os.getenv("GEMINI_PRIMARY_MODEL", "gemini-4-hydrogen")
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.8-flash")

T = TypeVar("T", bound=BaseModel)

POLICY_EXTRACTION_SYSTEM_INSTRUCTION = (
    "You are a precision Indian health insurance policy document extractor. "
    "Extract ONLY factual policy clause fields matching the JSON schema. "
    "Do NOT calculate deductions, recovery amounts, or risk scores. "
    "If a field is absent, use sensible defaults (copay_percent=0, "
    "ped_waiting_months=36, policy_tenure_months=0, disease_sub_limits=[]). "
    "All personal identifiers have already been redacted."
)


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extract readable text locally from a PDF file using pure-Python pypdf."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages = []
    for page in reader.pages:
        txt = page.extract_text() or ""
        if txt.strip():
            pages.append(txt.strip())
    return "\n\n".join(pages)


def _is_retryable_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    markers = (
        "429",
        "resource_exhausted",
        "quota",
        "rate limit",
        "503",
        "unavailable",
        "deadline",
        "timeout",
        "500",
        "internal",
    )
    return any(m in msg for m in markers)


def call_gemini_structured(
    prompt: str,
    system_instruction: str,
    schema_cls: Type[T],
    max_retries_per_model: int = 2,
) -> Tuple[T, str]:
    """Call Gemini Interactions API with structured JSON output, backoff, and fallback.

    Returns:
        (validated_pydantic_model, model_name_used)
    """
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    from google import genai  # type: ignore

    client = genai.Client(api_key=api_key)
    models_to_try = [PRIMARY_MODEL]
    if FALLBACK_MODEL and FALLBACK_MODEL != PRIMARY_MODEL:
        models_to_try.append(FALLBACK_MODEL)

    last_exc: Optional[Exception] = None
    response_format = {
        "type": "text",
        "mime_type": "application/json",
        "schema": schema_cls.model_json_schema(),
    }

    for model_name in models_to_try:
        for attempt in range(max_retries_per_model + 1):
            try:
                interaction = client.interactions.create(
                    model=model_name,
                    store=False,
                    system_instruction=system_instruction,
                    input=prompt,
                    response_format=response_format,
                )
                output_text = getattr(interaction, "output_text", None)
                if not output_text:
                    raise ValueError(f"Empty output_text returned from {model_name}.")
                parsed = schema_cls.model_validate_json(output_text)
                return parsed, model_name
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "Gemini call failed (model=%s, attempt=%d): %s",
                    model_name,
                    attempt + 1,
                    exc,
                )
                if _is_retryable_error(exc) and attempt < max_retries_per_model:
                    delay = (2**attempt) + random.uniform(0.1, 0.4)
                    time.sleep(delay)
                    continue
                break

    raise RuntimeError(
        f"All Gemini models failed ({models_to_try}): {last_exc}"
    )


def _offline_policy_parse(redacted_text: str) -> ExtractedPolicyTerms:
    """Deterministic keyword/regex fallback when GEMINI_API_KEY is not set."""
    lower = redacted_text.lower()

    if "niva bupa" in lower or "max bupa" in lower:
        insurer = "Niva Bupa Health Insurance"
        plan = "Niva Bupa Health+"
    elif "hdfc ergo" in lower or "optima restore" in lower:
        insurer = "HDFC ERGO General Insurance"
        plan = "HDFC ERGO Optima Restore"
    elif "star health" in lower:
        insurer = "Star Health and Allied Insurance"
        plan = "Star Health Gain"
    else:
        insurer = "Indian Health Insurer"
        plan = "Uploaded Retail Health Policy"

    si_match = re.search(
        r"(?i)sum\s*insured\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([\d,]+)", redacted_text
    )
    sum_insured = int(si_match.group(1).replace(",", "")) if si_match else 500000
    if sum_insured < 50000:
        # Handle shorthand like "5" meaning 5 Lakhs
        if re.search(r"(?i)\blakh|\blac", redacted_text):
            sum_insured *= 100000
        else:
            sum_insured = 500000

    room_limit_type = "no_cap"
    room_pct: Optional[float] = None
    room_cap: Optional[int] = None

    pct_match = re.search(
        r"(?i)room\s*rent[^.\n]{0,40}?(\d+(?:\.\d+)?)\s*%\s*(?:of\s*sum\s*insured|of\s*si)?",
        redacted_text,
    )
    fixed_match = re.search(
        r"(?i)room\s*rent[^.\n]{0,40}?(?:rs\.?|inr|₹)\s*([\d,]+)\s*(?:/\s*day|per\s*day)?",
        redacted_text,
    )
    if "no room rent cap" in lower or "no cap" in lower or "all room categories" in lower:
        room_limit_type = "no_cap"
    elif pct_match:
        room_limit_type = "percent_of_si"
        room_pct = float(pct_match.group(1))
    elif fixed_match:
        room_limit_type = "fixed_per_day"
        room_cap = int(fixed_match.group(1).replace(",", ""))
    elif "single private" in lower:
        room_limit_type = "single_private_room"

    copay_match = re.search(
        r"(?i)co[\-\s]?pay(?:ment)?\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*%", redacted_text
    )
    copay = float(copay_match.group(1)) if copay_match else 0.0

    ped_match = re.search(
        r"(?i)(?:ped|pre[\-\s]?existing\s*disease)[^.\n]{0,50}?(\d+)\s*months?",
        redacted_text,
    )
    ped_months = int(ped_match.group(1)) if ped_match else 36

    tenure_match = re.search(
        r"(?i)(?:tenure|continuous\s*coverage|policy\s*age)[^.\n]{0,40}?(\d+)\s*months?",
        redacted_text,
    )
    tenure_months = int(tenure_match.group(1)) if tenure_match else 64

    consumables_covered = (
        "consumables covered" in lower
        or "consumable cover: yes" in lower
        or "safeguard" in lower
        or "optima secure" in lower
    )
    restoration = "restore" in lower or "restoration" in lower

    sub_limits = []
    if "cataract" in lower:
        sub_limits.append("Cataract sub-limit detected in policy wording")
    if "modern treatment" in lower:
        sub_limits.append("Modern treatment sub-limit applicable")
    if "joint replacement" in lower:
        sub_limits.append("Joint replacement waiting period / sub-limit")

    return ExtractedPolicyTerms(
        insurer_name=insurer,
        plan_name=plan,
        sum_insured=sum_insured,
        room_rent_limit_type=room_limit_type,  # type: ignore[arg-type]
        room_rent_limit_percent=room_pct,
        room_rent_cap_per_day=room_cap,
        icu_limit_per_day=room_cap * 2 if room_cap else None,
        copay_percent=copay,
        ped_waiting_months=ped_months,
        policy_tenure_months=tenure_months,
        consumables_covered=consumables_covered,
        restoration_benefit=restoration,
        disease_sub_limits=sub_limits,
    )


def extract_policy_terms(
    raw_text: str,
) -> Tuple[ExtractedPolicyTerms, PIIRedactionSummary, str]:
    """Redact PII FIRST, then extract structured policy terms via Gemini (or offline fallback)."""
    redacted_text, pii_summary = redact_pii(raw_text)

    if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
        prompt = (
            "Extract the health insurance policy terms from the PII-redacted text below.\n\n"
            "--- REDACTED POLICY TEXT ---\n"
            f"{redacted_text[:28000]}\n"
            "--- END TEXT ---"
        )
        try:
            terms, model_used = call_gemini_structured(
                prompt=prompt,
                system_instruction=POLICY_EXTRACTION_SYSTEM_INSTRUCTION,
                schema_cls=ExtractedPolicyTerms,
            )
            return terms, pii_summary, model_used
        except Exception as exc:
            logger.warning(
                "Gemini extraction unavailable (%s); falling back to deterministic parser.",
                exc,
            )

    return _offline_policy_parse(redacted_text), pii_summary, "deterministic-offline-parser"
