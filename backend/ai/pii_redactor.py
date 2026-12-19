"""Deterministic PII redaction pipeline run BEFORE any text is sent to Gemini.

Strips names, Indian phone numbers, PAN numbers, Aadhaar numbers, policy/member/TPA
IDs, and personal email addresses while preserving official insurer GRO and IRDAI
regulatory email addresses.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

from schemas import PIIRedactionSummary

# Official domains whose grievance addresses we preserve intact
OFFICIAL_EMAIL_DOMAINS = (
    "starhealth.in",
    "nivabupa.com",
    "hdfcergo.com",
    "irdai.gov.in",
    "cioins.co.in",
)

# Order matters: apply more specific structured patterns before broader ones.
AADHAAR_PATTERN = re.compile(r"\b[2-9]\d{3}[\s-]?\d{4}[\s-]?\d{4}\b")
PAN_PATTERN = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
POLICY_SLASH_PATTERN = re.compile(
    r"\b[A-Z]{1,4}/\d{4,6}/\d{2}/\d{4}/\d{5,8}\b"
)
POLICY_LABELED_PATTERN = re.compile(
    r"(?i)(\b(?:policy|member|uhid|claim|tpa|certificate|health\s*card)\s*"
    r"(?:no\.?|number|id|#)\s*[:\-]?\s*)([A-Z0-9][A-Z0-9/\-]{5,24})"
)
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"
)
EMAIL_PATTERN = re.compile(
    r"\b([A-Za-z0-9._%+\-]+)@([A-Za-z0-9.\-]+\.[A-Za-z]{2,})\b"
)
NAME_LABELED_PATTERN = re.compile(
    r"(?i)(\b(?:policyholder|insured|proposer|patient|nominee|beneficiary|applicant)"
    r"(?:\s+name)?\s*[:\-]\s*)(?:Mr\.?|Mrs\.?|Ms\.?|Dr\.?|Shri|Smt\.?)?\s*"
    r"([A-Za-z][A-Za-z.\s]{1,40}?)(?=(?:\s{2,}|\n|,|\||;|$|\s+(?:Age|DOB|PAN|Aadhaar|Phone|Mobile|Policy|UHID|Gender|Sex|Email|Address)\b))"
)
NAME_TITLED_PATTERN = re.compile(
    r"\b((?:Mr\.?|Mrs\.?|Ms\.?|Dr\.?|Shri|Smt\.?)\s+)"
    r"([A-Z][a-z]{1,20}(?:\s+[A-Z][a-z]{1,20}){0,2})\b"
)


def redact_pii(text: str) -> Tuple[str, PIIRedactionSummary]:
    """Redact Indian health-insurance PII deterministically before LLM calls.

    Returns:
        (redacted_text, PIIRedactionSummary)
    """
    if not text:
        return "", PIIRedactionSummary(
            total_redacted=0, counts_by_type={}, redacted_fields=[]
        )

    counts: Dict[str, int] = {}

    def _bump(kind: str, n: int = 1) -> None:
        if n > 0:
            counts[kind] = counts.get(kind, 0) + n

    redacted = text

    # 1. Policy / Member / UHID / TPA slash codes
    redacted, n = POLICY_SLASH_PATTERN.subn("[REDACTED_POLICY_ID]", redacted)
    _bump("POLICY_ID", n)

    # 2. Labeled Policy / Member / UHID / Claim IDs
    def _replace_labeled_id(match: re.Match[str]) -> str:
        val = match.group(2)
        if "REDACTED_POLICY_ID" in val:
            return match.group(0)
        _bump("POLICY_ID", 1)
        return f"{match.group(1)}[REDACTED_POLICY_ID]"

    redacted = POLICY_LABELED_PATTERN.sub(_replace_labeled_id, redacted)

    # 3. PAN numbers (ABCDE1234F)
    redacted, n = PAN_PATTERN.subn("[REDACTED_PAN]", redacted)
    _bump("PAN", n)

    # 4. Aadhaar numbers (12 digits, optional spaces/hyphens)
    redacted, n = AADHAAR_PATTERN.subn("[REDACTED_AADHAAR]", redacted)
    _bump("AADHAAR", n)

    # 5. Indian phone numbers (+91 / 0 / 10-digit starting 6-9)
    redacted, n = PHONE_PATTERN.subn("[REDACTED_PHONE]", redacted)
    _bump("PHONE", n)

    # 6. Personal emails (preserving official insurer GRO / IRDAI addresses)
    def _replace_email(match: re.Match[str]) -> str:
        local = match.group(1).lower()
        domain = match.group(2).lower()
        if domain in OFFICIAL_EMAIL_DOMAINS and local in {
            "gro",
            "grievance",
            "complaints",
            "customercare",
            "care",
        }:
            return match.group(0)
        _bump("EMAIL", 1)
        return "[REDACTED_EMAIL]"

    redacted = EMAIL_PATTERN.sub(_replace_email, redacted)

    # 7. Labeled names (Policyholder / Patient / Insured / Nominee)
    def _replace_labeled_name(match: re.Match[str]) -> str:
        candidate = match.group(2).strip()
        if not candidate or "REDACTED" in candidate:
            return match.group(0)
        _bump("NAME", 1)
        return f"{match.group(1)}[REDACTED_NAME]"

    redacted = NAME_LABELED_PATTERN.sub(_replace_labeled_name, redacted)

    # 8. Titled personal names (Mr. / Mrs. / Ms. / Dr. / Shri / Smt.)
    def _replace_titled_name(match: re.Match[str]) -> str:
        name = match.group(2).strip()
        if not name or "REDACTED" in name:
            return match.group(0)
        _bump("NAME", 1)
        return f"{match.group(1)}[REDACTED_NAME]"

    redacted = NAME_TITLED_PATTERN.sub(_replace_titled_name, redacted)

    ordered_fields: List[str] = [
        k for k in ("NAME", "PHONE", "PAN", "AADHAAR", "POLICY_ID", "EMAIL") if counts.get(k, 0) > 0
    ]
    total = sum(counts.values())

    return redacted, PIIRedactionSummary(
        total_redacted=total,
        counts_by_type=counts,
        redacted_fields=ordered_fields,
    )
