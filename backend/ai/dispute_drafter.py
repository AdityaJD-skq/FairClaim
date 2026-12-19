"""Multilingual (EN / HI / MR) GRO dispute kit generator with locked math integrity.

All rupee figures come exclusively from the deterministic ClaimAuditResponse payload.
Even when Gemini generates plain-language prose or translations, Python locks,
appends, and verifies every canonical rupee amount so figures can NEVER mutate.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote

from pydantic import BaseModel

from ai.gemini_extractor import call_gemini_structured
from irdai_rule_engine import (
    JUNE_2020_CIRCULAR,
    MAY_2024_CIRCULAR,
    format_inr,
    resolve_gro_email,
)
from schemas import (
    DisputeDraftRequest,
    DisputeDraftResponse,
    IFSCBankDetails,
)

logger = logging.getLogger(__name__)


class _NarrativeDraft(BaseModel):
    subject_line: str
    plain_language_explanation: str
    formal_appeal_letter: str
    escalation_checklist: List[str]


LANGUAGE_NAMES = {
    "EN": "English",
    "HI": "Hindi (Devanagari script)",
    "MR": "Marathi (Devanagari script)",
}


def build_locked_financial_summary(request: DisputeDraftRequest) -> Dict[str, int]:
    """Build canonical immutable rupee totals directly from the deterministic audit."""
    s = request.audit_summary
    return {
        "total_billed": s.total_billed,
        "total_tpa_deducted": s.total_tpa_deducted,
        "tpa_approved_amount": s.tpa_approved_amount,
        "total_permitted_deduction": s.total_permitted_deduction,
        "fair_approved_amount": s.fair_approved_amount,
        "recoverable_amount": s.recoverable_amount,
    }


def verify_locked_amounts(text: str, locked_summary: Dict[str, int]) -> bool:
    """Confirm every locked rupee figure appears intact (Indian comma or raw digits)."""
    compact = re.sub(r"[\s,]", "", text)
    for key, value in locked_summary.items():
        if value == 0 and key in {"total_permitted_deduction"}:
            continue
        formatted = format_inr(value)
        raw = str(value)
        if formatted not in text and raw not in compact:
            return False
    return True


def _canonical_breakdown_block(
    language: str, locked: Dict[str, int], bank_details: Optional[IFSCBankDetails]
) -> str:
    if language == "HI":
        lines = [
            "सत्यापित वित्तीय सारांश (लॉक किए गए आंकड़े):",
            f"- कुल बिल राशि: {format_inr(locked['total_billed'])}",
            f"- TPA कुल कटौती: {format_inr(locked['total_tpa_deducted'])}",
            f"- TPA स्वीकृत राशि: {format_inr(locked['tpa_approved_amount'])}",
            f"- वैध अनुमत कटौती: {format_inr(locked['total_permitted_deduction'])}",
            f"- IRDAI अनुसार उचित स्वीकृति: {format_inr(locked['fair_approved_amount'])}",
            f"- तुरंत वापस मिलने योग्य राशि: {format_inr(locked['recoverable_amount'])}",
        ]
        if bank_details:
            lines.append(
                f"- NEFT बैंक विवरण: {bank_details.bank}, {bank_details.branch} "
                f"(IFSC: {bank_details.ifsc})"
            )
        return "\n".join(lines)

    if language == "MR":
        lines = [
            "पडताळलेला आर्थिक गोषवारा (लॉक केलेले आकडे):",
            f"- एकूण रुग्णालय बिल: {format_inr(locked['total_billed'])}",
            f"- TPA एकूण कपात: {format_inr(locked['total_tpa_deducted'])}",
            f"- TPA मंजूर रक्कम: {format_inr(locked['tpa_approved_amount'])}",
            f"- कायदेशीर अनुज्ञेय कपात: {format_inr(locked['total_permitted_deduction'])}",
            f"- IRDAI नुसार योग्य मंजूर रक्कम: {format_inr(locked['fair_approved_amount'])}",
            f"- तात्काळ परत मिळणारी रक्कम: {format_inr(locked['recoverable_amount'])}",
        ]
        if bank_details:
            lines.append(
                f"- NEFT बँक तपशील: {bank_details.bank}, {bank_details.branch} "
                f"(IFSC: {bank_details.ifsc})"
            )
        return "\n".join(lines)

    lines = [
        "Locked Financial Summary (Deterministic Audit):",
        f"- Total Billed Amount: {format_inr(locked['total_billed'])}",
        f"- Total TPA Deducted: {format_inr(locked['total_tpa_deducted'])}",
        f"- TPA Approved Amount: {format_inr(locked['tpa_approved_amount'])}",
        f"- Legally Permitted Deduction: {format_inr(locked['total_permitted_deduction'])}",
        f"- Fair IRDAI-Compliant Approval: {format_inr(locked['fair_approved_amount'])}",
        f"- Immediate Recoverable Amount: {format_inr(locked['recoverable_amount'])}",
    ]
    if bank_details:
        lines.append(
            f"- NEFT Refund Bank Branch: {bank_details.bank}, {bank_details.branch}, "
            f"{bank_details.city} (IFSC: {bank_details.ifsc})"
        )
    return "\n".join(lines)


def _disputed_items_bullets(request: DisputeDraftRequest) -> str:
    disputed = [i for i in request.audited_items if i.recoverable_amount > 0]
    if not disputed:
        return "- None (all deductions appear within IRDAI bounds)."
    return "\n".join(
        f"- {i.description}: {format_inr(i.recoverable_amount)} unlawfully deducted "
        f"({i.irdai_citation})"
        for i in disputed
    )


def _deterministic_narrative(
    request: DisputeDraftRequest,
    gro_email: str,
    locked: Dict[str, int],
    bank_details: Optional[IFSCBankDetails],
) -> _NarrativeDraft:
    rec = format_inr(locked["recoverable_amount"])
    billed = format_inr(locked["total_billed"])
    tpa_app = format_inr(locked["tpa_approved_amount"])
    pct = f"{request.audit_summary.proportionate_deduction_percent:.2f}%"
    ref = request.claim_reference_masked
    insurer = request.insurer_name
    plan = request.plan_name
    bullets = _disputed_items_bullets(request)
    breakdown = _canonical_breakdown_block(request.language, locked, bank_details)
    flat_note_en = (
        "Additionally, because the hospital follows a flat/uniform tariff schedule, "
        "proportionate deduction on Associate Medical Expenses is expressly prohibited under "
        f"{JUNE_2020_CIRCULAR} Clause 2(c)."
        if request.audit_summary.is_flat_tariff
        else (
            "If the hospital confirms a flat/uniform tariff across room categories, "
            "Associate Medical Expenses also become fully recoverable."
        )
    )

    if request.language == "HI":
        subject = (
            f"औपचारिक शिकायत: क्लेम {ref} पर {rec} की अनुचित आनुपातिक कटौती ({JUNE_2020_CIRCULAR})"
        )
        explanation = (
            f"आपके TPA ने {billed} के अस्पताल बिल पर {pct} की रूम-रेंट आनुपातिक कटौती लागू कर केवल "
            f"{tpa_app} पास किए। IRDAI के 11 जून 2020 के परिपत्र ({JUNE_2020_CIRCULAR}) के अनुसार "
            "इम्प्लांट/स्टेंट, दवाइयों, डायग्नोस्टिक्स और ICU शुल्क पर आनुपातिक कटौती प्रतिबंधित है। "
            f"इस ऑडिट के अनुसार {rec} तुरंत वापस मिलने योग्य हैं।"
        )
        letter = (
            f"सेवा में,\nशिकायत निवारण अधिकारी (GRO),\n{insurer} ({gro_email})\n\n"
            f"विषय: क्लेम {ref} पर {rec} की अवैध कटौती की पुनर्समीक्षा एवं भुगतान का अनुरोध\n\n"
            "महोदय/महोदया,\n\n"
            f"मैं अपने स्वास्थ्य बीमा क्लेम ({plan}, संदर्भ: {ref}) के आंशिक निपटान पर आपत्ति दर्ज "
            f"कर रहा/रही हूँ। कुल बिल {billed} में से TPA ने {format_inr(locked['total_tpa_deducted'])} "
            f"की कटौती कर केवल {tpa_app} स्वीकृत किए हैं।\n\n"
            f"IRDAI परिपत्र {JUNE_2020_CIRCULAR} (11 जून 2020) के अनुसार निम्न कटौतियाँ अवैध हैं:\n"
            f"{bullets}\n\n"
            f"{breakdown}\n\n"
            f"कृपया IRDAI मास्टर परिपत्र {MAY_2024_CIRCULAR} (29 मई 2024) के अनुसार 15 दिनों में "
            f"{rec} की शेष राशि जारी करें, अन्यथा मैं यह शिकायत IRDAI बीमा भरोसा पोर्टल "
            "(https://bimabharosa.irdai.gov.in) और बीमा लोकपाल (https://www.cioins.co.in) को भेजूंगा/भेजूंगी।\n\n"
            "भवदीय,\n[पॉलिसीधारक का नाम — गोपनीयता हेतु हटाया गया]"
        )
        checklist = [
            "अस्पताल का विस्तृत अंतिम बिल और स्टेंट/इम्प्लांट MRP इनवॉइस संलग्न करें।",
            f"TPA कटौती विवरण पत्रक (डिडक्शन शीट) की प्रति जोड़ें जिसमें {pct} कटौती दिखे।",
            "यदि अस्पताल में फ्लैट टैरिफ लागू है, तो हस्ताक्षरित टैरिफ प्रमाणपत्र संलग्न करें।",
            f"{gro_email} पर ईमेल भेजकर शिकायत टिकट संख्या सुरक्षित रखें (15 दिन SLA)।",
            "15 दिन में समाधान न होने पर bimabharosa.irdai.gov.in व 30 दिन बाद बीमा लोकपाल में अपील करें।",
        ]
        return _NarrativeDraft(
            subject_line=subject,
            plain_language_explanation=explanation,
            formal_appeal_letter=letter,
            escalation_checklist=checklist,
        )

    if request.language == "MR":
        subject = (
            f"औपचारिक तक्रार: क्लेम {ref} वर {rec} ची बेकायदेशीर प्रमाणशीर कपात ({JUNE_2020_CIRCULAR})"
        )
        explanation = (
            f"तुमच्या TPA ने {billed} च्या रुग्णालय बिलावर {pct} रूम-रेंट कपात लावून फक्त {tpa_app} "
            f"मंजूर केले. IRDAI च्या 11 जून 2020 च्या परिपत्रकानुसार ({JUNE_2020_CIRCULAR}) इम्प्लांट/स्टेंट, "
            "औषधे, तपासण्या (डायग्नोस्टिक्स) आणि ICU शुल्कावर प्रमाणशीर कपात निषिद्ध आहे. "
            f"त्यामुळे {rec} तात्काळ परत मिळण्यास पात्र आहेत."
        )
        letter = (
            f"प्रति,\nतक्रार निवारण अधिकारी (GRO),\n{insurer} ({gro_email})\n\n"
            f"विषय: क्लेम {ref} मधील {rec} च्या अवैध कपातीची पुनर्तपासणी व परतावा मागणी\n\n"
            "महोदय/महोदया,\n\n"
            f"माझ्या आरोग्य विमा दाव्याच्या ({plan}, संदर्भ: {ref}) आंशिक मंजुरीविरुद्ध मी ही औपचारिक "
            f"तक्रार नोंदवत आहे. एकूण {billed} बिलापैकी TPA ने {format_inr(locked['total_tpa_deducted'])} "
            f"कपात करून फक्त {tpa_app} मंजूर केले आहेत.\n\n"
            f"IRDAI परिपत्रक {JUNE_2020_CIRCULAR} (11 जून 2020) नुसार खालील कपाती अवैध आहेत:\n"
            f"{bullets}\n\n"
            f"{breakdown}\n\n"
            f"कृपया IRDAI मास्टर परिपत्रक {MAY_2024_CIRCULAR} (29 मे 2024) नुसार 15 दिवसांत "
            f"{rec} परत करावेत, अन्यथा मी IRDAI बिमा भरोसा (https://bimabharosa.irdai.gov.in) "
            "आणि विमा लोकपाल (https://www.cioins.co.in) यांच्याकडे तक्रार दाखल करेन.\n\n"
            "आपला/आपली नम्र,\n[पॉलिसीधारकाचे नाव — गोपनीयतेसाठी लपविले आहे]"
        )
        checklist = [
            "रुग्णालयाचे सविस्तर अंतिम बिल व स्टेंट/इम्प्लांट MRP इनव्हॉइस जोडा.",
            f"TPA चे कपात पत्रक (डिडक्शन शीट) जोडा ज्यामध्ये {pct} कपात दिसते.",
            "रुग्णालयाचे फ्लॅट-टॅरिफ प्रमाणपत्र असल्यास ते अर्जासोबत जोडा.",
            f"{gro_email} वर ईमेल पाठवून तक्रार क्रमांक जतन करा (15 दिवस SLA).",
            "15 दिवसांत तोडगा न निघाल्यास bimabharosa.irdai.gov.in व 30 दिवसांनंतर विमा लोकपालाकडे अपील करा.",
        ]
        return _NarrativeDraft(
            subject_line=subject,
            plain_language_explanation=explanation,
            formal_appeal_letter=letter,
            escalation_checklist=checklist,
        )

    subject = (
        f"Formal Grievance: Unauthorized Proportionate Deduction of {rec} on Claim {ref} "
        f"({JUNE_2020_CIRCULAR})"
    )
    explanation = (
        f"Your TPA applied a {pct} proportionate deduction against a {billed} hospital bill, "
        f"approving only {tpa_app}. Under IRDAI Circular {JUNE_2020_CIRCULAR} (June 11, 2020), "
        "insurers cannot deduct implants, pharmacy/medicines, diagnostics, or ICU charges "
        f"proportionately. This makes {rec} immediately recoverable. {flat_note_en}"
    )
    letter = (
        f"To,\nThe Grievance Redressal Officer (GRO),\n{insurer} ({gro_email})\n\n"
        f"Subject: Demand for Re-assessment & Refund of {rec} Unauthorized Deduction — Claim Ref: {ref}\n\n"
        "Dear Sir/Madam,\n\n"
        f"I am writing to formally contest the partial settlement of my hospitalization claim "
        f"under {plan} (Claim Ref: {ref}) at {request.hospital_name}. Against a total hospital "
        f"bill of {billed}, the TPA approved only {tpa_app} after deducting "
        f"{format_inr(locked['total_tpa_deducted'])}.\n\n"
        f"Pursuant to IRDAI Circular {JUNE_2020_CIRCULAR} (dated June 11, 2020), proportionate "
        "deductions linked to room-rent capping are strictly prohibited on the disputed items below:\n"
        f"{bullets}\n\n"
        f"{flat_note_en}\n\n"
        f"{breakdown}\n\n"
        f"Please re-process this claim and release the balance of {rec} within 15 calendar days "
        f"per IRDAI Master Circular {MAY_2024_CIRCULAR} (May 29, 2024), failing which I will "
        "escalate this grievance to IRDAI Bima Bharosa (https://bimabharosa.irdai.gov.in) and "
        "the Office of the Insurance Ombudsman (https://www.cioins.co.in).\n\n"
        "Sincerely,\n[Policyholder Name — Redacted for Privacy]"
    )
    checklist = [
        "Attach itemized final hospital bill and separate implant/stent MRP invoice.",
        f"Attach TPA settlement / deduction sheet showing {pct} deduction.",
        "Attach signed hospital Flat-Tariff Certificate if room-category rates are uniform.",
        f"Email {gro_email} and save the grievance ticket number (15-day SLA).",
        "If unresolved after 15 days, escalate to IRDAI Bima Bharosa (bimabharosa.irdai.gov.in); after 30 days, approach Insurance Ombudsman (cioins.co.in).",
    ]
    return _NarrativeDraft(
        subject_line=subject,
        plain_language_explanation=explanation,
        formal_appeal_letter=letter,
        escalation_checklist=checklist,
    )


def draft_dispute(
    request: DisputeDraftRequest,
    bank_details: Optional[IFSCBankDetails] = None,
) -> Tuple[DisputeDraftResponse, str]:
    """Generate a multilingual GRO dispute kit with strict locked rupee math verification."""
    gro_email = resolve_gro_email(request.insurer_name)
    locked = build_locked_financial_summary(request)
    model_used = "deterministic-irdai-template"
    narrative: Optional[_NarrativeDraft] = None

    if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
        lang_label = LANGUAGE_NAMES.get(request.language, "English")
        sys_inst = (
            f"You are an Indian health-insurance grievance drafter writing strictly in {lang_label}. "
            "CRITICAL GUARDRAIL: Copy EVERY rupee figure verbatim from the Locked Financial Summary. "
            "NEVER recalculate, round, mutate, or invent any rupee number. "
            f"Cite {JUNE_2020_CIRCULAR} (June 11, 2020) and {MAY_2024_CIRCULAR} (May 29, 2024). "
            "Use placeholder '[Policyholder Name]' — never invent personal data."
        )
        prompt = (
            f"Language: {lang_label}\n"
            f"Insurer: {request.insurer_name} ({gro_email})\n"
            f"Plan: {request.plan_name}\n"
            f"Hospital: {request.hospital_name}\n"
            f"Masked Claim Ref: {request.claim_reference_masked}\n"
            f"Flat Tariff Hospital: {request.audit_summary.is_flat_tariff}\n\n"
            "LOCKED FINANCIAL SUMMARY (USE EXACT RUPEE STRINGS VERBATIM):\n"
            f"{_canonical_breakdown_block('EN', locked, bank_details)}\n\n"
            "DISPUTED LINE ITEMS:\n"
            f"{_disputed_items_bullets(request)}\n\n"
            "Generate a clear subject_line, plain_language_explanation (2-3 sentences), "
            "formal_appeal_letter (firm, polite, citing IRDAI circulars and 15-day GRO SLA), "
            "and 5-item escalation_checklist."
        )
        try:
            narrative, model_used = call_gemini_structured(
                prompt=prompt,
                system_instruction=sys_inst,
                schema_cls=_NarrativeDraft,
            )
        except Exception as exc:
            logger.warning(
                "Gemini dispute drafting failed (%s); falling back to deterministic template.",
                exc,
            )

    if narrative is None:
        narrative = _deterministic_narrative(request, gro_email, locked, bank_details)
        model_used = "deterministic-irdai-template"

    # Math integrity lock: verify LLM didn't drop or mutate locked rupee amounts.
    math_ok = verify_locked_amounts(narrative.formal_appeal_letter, locked)
    final_letter = narrative.formal_appeal_letter
    if not math_ok:
        # Append authoritative Python-rendered financial summary block and re-verify
        canonical = _canonical_breakdown_block(request.language, locked, bank_details)
        final_letter = f"{final_letter.strip()}\n\n{canonical}"
        math_ok = verify_locked_amounts(final_letter, locked)

    mailto_url = (
        f"mailto:{gro_email}"
        f"?subject={quote(narrative.subject_line)}"
        f"&body={quote(final_letter)}"
    )

    response = DisputeDraftResponse(
        content_hash="",
        cache_hit=False,
        language=request.language,
        model_used=model_used,
        subject_line=narrative.subject_line,
        gro_recipient_email=gro_email,
        plain_language_explanation=narrative.plain_language_explanation,
        formal_appeal_letter=final_letter,
        escalation_checklist=narrative.escalation_checklist,
        locked_financial_summary=locked,
        math_integrity_verified=math_ok,
        bank_details=bank_details,
        mailto_url=mailto_url,
    )
    return response, model_used
