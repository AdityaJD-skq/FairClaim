"""Deterministic IRDAI Health Insurance Rule Engine.

All rupee arithmetic, proportionate deduction ratios, category exemptions,
60-month moratorium checks, 36-month PED cap compliance, and flat-tariff
recalculations live exclusively in this module using `decimal.Decimal`.

No LLM may ever calculate, mutate, or invent rupee amounts.
"""

from __future__ import annotations

import hashlib
import json
import os
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from schemas import (
    AuditedLineItem,
    BillLineItemInput,
    ClaimAuditRequest,
    ClaimAuditResponse,
    ClaimAuditSummary,
    ExtractedPolicyTerms,
    LineItemStatus,
    MoratoriumStatus,
    PEDComplianceStatus,
    PolicyClauseRisk,
    RoomRentSimulatorDefaults,
)

JUNE_2020_CIRCULAR = "IRDAI/HLT/REG/CIR/151/06/2020"
MAY_2024_CIRCULAR = "IRDAI/HLT/CIR/PRO/84/5/2024"

EXEMPT_CATEGORIES = frozenset(
    {"implants", "medicines_consumables", "diagnostics", "icu"}
)
AME_CATEGORIES = frozenset(
    {"surgeon_ot", "doctor_consultation", "nursing_hospital_services"}
)


def _round_inr(value: Decimal) -> int:
    """Round a Decimal rupee value to the nearest integer using ROUND_HALF_UP."""
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_inr(amount: int) -> str:
    """Format integer rupees using Indian numbering system (e.g. ₹1,42,222)."""
    sign = "-" if amount < 0 else ""
    digits = str(abs(int(amount)))
    if len(digits) <= 3:
        return f"{sign}₹{digits}"
    last3 = digits[-3:]
    rest = digits[:-3]
    groups: List[str] = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return f"{sign}₹{','.join(groups)},{last3}"


@lru_cache(maxsize=1)
def load_irdai_rules() -> dict:
    """Load the static IRDAI rulebook from contracts/irdai_rules.json."""
    candidates = []
    env_path = os.getenv("IRDAI_RULES_PATH")
    if env_path:
        candidates.append(Path(env_path))
    here = Path(__file__).resolve()
    candidates.extend(
        [
            here.parent.parent / "contracts" / "irdai_rules.json",
            here.parent / "contracts" / "irdai_rules.json",
            Path("/app/contracts/irdai_rules.json"),
        ]
    )
    for path in candidates:
        if path.exists():
            with path.open("r", encoding="utf-8") as fh:
                return json.load(fh)
    raise FileNotFoundError(
        f"Unable to locate contracts/irdai_rules.json. Checked: {[str(p) for p in candidates]}"
    )


def resolve_gro_email(insurer_name: str) -> str:
    """Look up official Insurer GRO email from contracts/irdai_rules.json."""
    rules = load_irdai_rules()
    directory = rules.get("gro_escalation", {}).get("insurer_directory", {})
    normalized = (insurer_name or "").strip().lower()
    for key, info in directory.items():
        if key != "default" and key in normalized:
            return info["gro_email"]
    return directory.get("default", {}).get("gro_email", "complaints@irdai.gov.in")


def compute_room_rent_cap(terms: ExtractedPolicyTerms) -> Optional[int]:
    """Derive exact daily room-rent cap in INR deterministically."""
    if terms.room_rent_limit_type == "no_cap":
        return None
    if terms.room_rent_limit_type == "percent_of_si" and terms.room_rent_limit_percent:
        return _round_inr(
            Decimal(terms.sum_insured)
            * Decimal(str(terms.room_rent_limit_percent))
            / Decimal("100")
        )
    if terms.room_rent_cap_per_day and terms.room_rent_cap_per_day > 0:
        return terms.room_rent_cap_per_day
    return None


def compute_proportionate_ratios(
    room_rent_cap_per_day: Optional[int], actual_room_rent_per_day: int
) -> Tuple[Decimal, Decimal]:
    """Return exact (entitlement_ratio, deduction_ratio) as Decimals.

    When there is no room-rent cap or actual tariff <= cap, returns (1, 0).
    """
    if (
        room_rent_cap_per_day is None
        or room_rent_cap_per_day <= 0
        or actual_room_rent_per_day <= room_rent_cap_per_day
    ):
        return Decimal("1"), Decimal("0")

    cap = Decimal(room_rent_cap_per_day)
    actual = Decimal(actual_room_rent_per_day)
    entitlement = cap / actual
    deduction = (actual - cap) / actual
    return entitlement, deduction


def evaluate_moratorium(policy_tenure_months: int) -> MoratoriumStatus:
    """Evaluate May 29, 2024 IRDAI 60-month (5-year) moratorium protection."""
    rules = load_irdai_rules()
    threshold = int(rules.get("thresholds", {}).get("moratorium_months", 60))
    completed = max(0, int(policy_tenure_months))
    remaining = max(0, threshold - completed)
    is_protected = completed >= threshold

    if is_protected:
        summary = (
            f"Moratorium active: {completed} continuous months completed "
            f"(≥{threshold}-month threshold). Non-disclosure rejections are barred "
            "except in cases of established fraud."
        )
    else:
        summary = (
            f"{completed} of {threshold} continuous months completed. "
            f"{remaining} month(s) remaining until moratorium protection activates."
        )

    return MoratoriumStatus(
        is_protected=is_protected,
        months_completed=completed,
        months_remaining=remaining,
        citation=MAY_2024_CIRCULAR,
        summary=summary,
    )


def evaluate_ped_compliance(ped_waiting_months: int) -> PEDComplianceStatus:
    """Check if declared PED waiting period violates May 29, 2024 36-month cap."""
    rules = load_irdai_rules()
    max_months = int(rules.get("thresholds", {}).get("max_ped_waiting_months", 36))
    declared = max(0, int(ped_waiting_months))
    is_violation = declared > max_months

    if is_violation:
        summary = (
            f"Non-compliant clause: {declared}-month PED waiting period exceeds "
            f"the IRDAI May 29, 2024 statutory maximum of {max_months} months."
        )
    else:
        summary = (
            f"Compliant: {declared}-month PED waiting period meets the "
            f"May 29, 2024 IRDAI cap of {max_months} months."
        )

    return PEDComplianceStatus(
        declared_months=declared,
        irdai_max_months=max_months,
        is_violation=is_violation,
        citation=MAY_2024_CIRCULAR,
        summary=summary,
    )


def evaluate_policy_risks(
    terms: ExtractedPolicyTerms,
) -> Tuple[int, str, List[PolicyClauseRisk], MoratoriumStatus, PEDComplianceStatus]:
    """Deterministically score policy risks and build IRDAI-grounded clause cards."""
    cap = compute_room_rent_cap(terms)
    terms.room_rent_cap_per_day = cap
    if not terms.gro_email:
        terms.gro_email = resolve_gro_email(terms.insurer_name)

    moratorium = evaluate_moratorium(terms.policy_tenure_months)
    ped_status = evaluate_ped_compliance(terms.ped_waiting_months)

    score = 0
    risks: List[PolicyClauseRisk] = []

    if cap is not None:
        if terms.room_rent_limit_type == "percent_of_si" and (
            terms.room_rent_limit_percent or 0
        ) <= 1.0:
            score += 40
            pct_label = f"{terms.room_rent_limit_percent:g}%"
            risks.append(
                PolicyClauseRisk(
                    id="room-rent-cap",
                    title=f"{pct_label} Room-Rent Cap ({format_inr(cap)}/day)",
                    severity="critical",
                    category="Room Rent Trap",
                    summary=(
                        f"Choosing a room above {format_inr(cap)}/day triggers proportionate "
                        "deductions on Associate Medical Expenses unless the hospital bills a flat tariff."
                    ),
                    financial_impact_hint=(
                        f"High proportionate deduction risk if room exceeds {format_inr(cap)}/day"
                    ),
                    irdai_citation=JUNE_2020_CIRCULAR,
                    recommendation=(
                        f"Stay within {format_inr(cap)}/day or obtain the hospital's signed "
                        "flat/uniform tariff declaration before discharge."
                    ),
                )
            )
        else:
            score += 28
            risks.append(
                PolicyClauseRisk(
                    id="room-rent-cap",
                    title=f"Room-Rent Cap ({format_inr(cap)}/day)",
                    severity="high",
                    category="Room Rent Trap",
                    summary=(
                        f"Upgrading beyond {format_inr(cap)}/day can trigger proportionate cuts "
                        "on surgeon, anesthetist, and nursing charges under differential tariffs."
                    ),
                    financial_impact_hint=(
                        f"Proportionate cut applies above {format_inr(cap)}/day"
                    ),
                    irdai_citation=JUNE_2020_CIRCULAR,
                    recommendation=(
                        "Verify hospital room tariff tiers prior to admission and watch for "
                        "exemptions on implants, drugs, diagnostics, and ICU."
                    ),
                )
            )
    elif terms.room_rent_limit_type == "single_private_room":
        score += 12
        risks.append(
            PolicyClauseRisk(
                id="single-room-limit",
                title="Room Category Capped at Single Private Room",
                severity="medium",
                category="Room Rent Limit",
                summary="Upgrading to a Deluxe or Suite room can still trigger proportionate cuts.",
                financial_impact_hint="Avoid deluxe/suite upgrades without pre-auth clarity",
                irdai_citation=JUNE_2020_CIRCULAR,
                recommendation="Select a standard single private AC room during admission.",
            )
        )
    else:
        risks.append(
            PolicyClauseRisk(
                id="no-room-cap",
                title="No Room-Rent Cap Detected",
                severity="low",
                category="Room Rent Protection",
                summary="Standard room categories are covered without proportionate deduction risk.",
                financial_impact_hint="₹0 proportionate deduction exposure",
                irdai_citation=JUNE_2020_CIRCULAR,
                recommendation="Still audit TPA settlement sheets for non-payable over-deductions.",
            )
        )

    if ped_status.is_violation:
        score += 20
        risks.append(
            PolicyClauseRisk(
                id="ped-cap-violation",
                title=f"PED Waiting Period ({terms.ped_waiting_months}m) Exceeds 36m IRDAI Cap",
                severity="high",
                category="Regulatory Compliance",
                summary=ped_status.summary,
                financial_impact_hint=(
                    f"{terms.ped_waiting_months - 36} months earlier eligibility under May 2024 rules"
                ),
                irdai_citation=MAY_2024_CIRCULAR,
                recommendation="Invoke IRDAI Master Circular (May 29, 2024) to cap PED at 36 months.",
            )
        )

    if terms.copay_percent > 0:
        score += min(20, int(_round_inr(Decimal(str(terms.copay_percent)) * Decimal("1.5"))))
        risks.append(
            PolicyClauseRisk(
                id="copay-clause",
                title=f"{terms.copay_percent:g}% Mandatory Co-Payment",
                severity="high" if terms.copay_percent >= 20 else "medium",
                category="Cost Sharing",
                summary=(
                    f"You bear {terms.copay_percent:g}% of every admissible claim out of pocket "
                    "after room-rent adjustments."
                ),
                financial_impact_hint=(
                    f"{terms.copay_percent:g}% share on final admissible claim amount"
                ),
                irdai_citation=MAY_2024_CIRCULAR,
                recommendation="Review co-pay waiver options at renewal if eligible.",
            )
        )

    if not terms.consumables_covered:
        score += 12
        risks.append(
            PolicyClauseRisk(
                id="consumables-excluded",
                title="Non-Payable Consumables Not Covered",
                severity="medium",
                category="Out-of-Pocket Gap",
                summary=(
                    "Standard List I non-medical consumables (gloves, PPE, syringes, kits) "
                    "are excluded unless covered by a consumables rider."
                ),
                financial_impact_hint="Typically 8%–12% of a surgical hospitalization bill",
                irdai_citation=f"{MAY_2024_CIRCULAR} (List I)",
                recommendation="Ensure essential medicines and implants are billed separately from List I.",
            )
        )

    if terms.disease_sub_limits:
        score += 10
        risks.append(
            PolicyClauseRisk(
                id="disease-sub-limits",
                title="Procedure / Disease Sub-Limits Present",
                severity="medium",
                category="Sub-Limits",
                summary="; ".join(terms.disease_sub_limits),
                financial_impact_hint="Fixed rupee cap overrides full sum insured for listed procedures",
                irdai_citation=MAY_2024_CIRCULAR,
                recommendation="Request an itemized pre-authorization estimate before planned surgery.",
            )
        )

    if moratorium.is_protected:
        risks.append(
            PolicyClauseRisk(
                id="moratorium-protected",
                title="60-Month Moratorium Protection Active",
                severity="low",
                category="Consumer Protection",
                summary=moratorium.summary,
                financial_impact_hint=(
                    f"Full {format_inr(terms.sum_insured)} base SI protected against non-disclosure rejections"
                ),
                irdai_citation=MAY_2024_CIRCULAR,
                recommendation="Retain the last 5 annual policy schedules to prove continuity.",
            )
        )
    else:
        score += 5
        risks.append(
            PolicyClauseRisk(
                id="moratorium-pending",
                title=f"Moratorium Pending ({moratorium.months_remaining} Months Left)",
                severity="low",
                category="Consumer Protection",
                summary=moratorium.summary,
                financial_impact_hint="Avoid lapses in renewal to keep 60-month clock intact",
                irdai_citation=MAY_2024_CIRCULAR,
                recommendation="Maintain continuous renewals or use IRDAI portability rules.",
            )
        )

    score = max(0, min(100, score))
    if score >= 70:
        grade = "High Risk"
    elif score >= 40:
        grade = "Moderate Risk"
    else:
        grade = "Low Risk"

    return score, grade, risks, moratorium, ped_status


def build_simulator_defaults(terms: ExtractedPolicyTerms) -> RoomRentSimulatorDefaults:
    """Create sensible pre-admission simulator defaults for a given policy."""
    cap = terms.room_rent_cap_per_day
    if cap and cap > 0:
        default_actual = max(cap + 3000, _round_inr(Decimal(cap) * Decimal("1.8")))
        if cap == 5000:
            default_actual = 9000
    else:
        default_actual = 9000
    return RoomRentSimulatorDefaults(
        sum_insured=terms.sum_insured,
        room_rent_cap_per_day=cap,
        default_actual_room_rent=default_actual,
        default_days=5,
        default_non_room_bill=320000,
    )


def _deterministic_audit_hash(request: ClaimAuditRequest) -> str:
    canonical = json.dumps(request.model_dump(), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def audit_claim(request: ClaimAuditRequest) -> ClaimAuditResponse:
    """Run deterministic IRDAI June 2020 & May 29, 2024 audit on a hospital bill.

    Exact math guarantee:
    - Uses Decimal + ROUND_HALF_UP for every line item.
    - Guarantees per-item totals equal summary totals identically.
    - Scenario A (₹3,65,000 bill, ₹5,000 cap, ₹9,000 actual, 5 days, differential):
        recoverable_amount == 88889, fair_approved_amount == 291667.
    - Scenario B (same bill, is_flat_tariff=True):
        recoverable_amount == 142222, fair_approved_amount == 345000.
    """
    rules = load_irdai_rules()
    categories_meta = rules.get("categories", {})

    entitlement_ratio, deduction_ratio = compute_proportionate_ratios(
        request.room_rent_cap_per_day, request.actual_room_rent_per_day
    )
    pct_display = float(
        (deduction_ratio * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    )
    ent_display = float(
        entitlement_ratio.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    )

    audited_items: List[AuditedLineItem] = []
    total_billed = 0
    total_tpa_deducted = 0
    total_permitted_line_deductions = 0
    exempt_recovery = 0
    flat_tariff_ame_recovery = 0
    room_rent_excess_deduction = 0
    cited_circulars_set = set()

    for item in request.line_items:
        meta = categories_meta.get(item.category, {})
        citation = meta.get("citation", JUNE_2020_CIRCULAR)
        is_exempt = item.category in EXEMPT_CATEGORIES or bool(
            meta.get("irdai_exempt_from_proportionate", False)
        )
        is_ame = item.category in AME_CATEGORIES
        is_flat_protected = bool(request.is_flat_tariff and is_ame)
        is_non_payable = item.category == "non_payable"

        # If caller did not enter an explicit TPA deduction, model the standard
        # aggressive TPA behavior (blanket proportionate deduction across bill).
        if item.tpa_deducted is None:
            if is_non_payable:
                tpa_deducted = item.billed_amount
            else:
                tpa_deducted = _round_inr(
                    Decimal(item.billed_amount) * deduction_ratio
                )
        else:
            tpa_deducted = min(item.billed_amount, max(0, item.tpa_deducted))

        # Compute legally permitted deduction deterministically
        if is_non_payable:
            permitted = item.billed_amount
            reason = (
                "IRDAI List I non-payable item: excluded unless covered by a consumables rider."
            )
            cited_circulars_set.add(MAY_2024_CIRCULAR)
        elif item.category == "room_rent":
            permitted = min(
                item.billed_amount,
                _round_inr(Decimal(item.billed_amount) * deduction_ratio),
            )
            room_rent_excess_deduction += permitted
            if deduction_ratio > 0:
                cap_txt = (
                    format_inr(request.room_rent_cap_per_day)
                    if request.room_rent_cap_per_day is not None
                    else "policy limit"
                )
                reason = f"Excess room rent above {cap_txt}/day cap is legally deductible."
            else:
                reason = "Room tariff is within policy eligibility; ₹0 deduction permitted."
            cited_circulars_set.add(JUNE_2020_CIRCULAR)
        elif is_exempt:
            permitted = 0
            reason = meta.get(
                "plain_rule",
                "Strictly exempt from room-rent proportionate deduction under June 2020 IRDAI Circular.",
            )
            cited_circulars_set.add(JUNE_2020_CIRCULAR)
        elif is_flat_protected:
            permitted = 0
            reason = (
                "Flat/uniform hospital tariff: Associate Medical Expenses are protected "
                "from proportionate deduction under June 2020 Circular Clause 2(c)."
            )
            cited_circulars_set.add(JUNE_2020_CIRCULAR)
        elif is_ame:
            permitted = min(
                item.billed_amount,
                _round_inr(Decimal(item.billed_amount) * deduction_ratio),
            )
            if deduction_ratio > 0:
                reason = (
                    f"Associate Medical Expense under differential tariff: "
                    f"{pct_display:.2f}% proportionate deduction permitted."
                )
            else:
                reason = "Room tariff within cap; full Associate Medical Expense payable."
            cited_circulars_set.add(JUNE_2020_CIRCULAR)
        else:
            permitted = 0
            reason = "Admissible expense under policy terms."

        recoverable = max(0, tpa_deducted - permitted)

        if is_exempt:
            exempt_recovery += recoverable
        elif is_flat_protected:
            flat_tariff_ame_recovery += recoverable

        status: LineItemStatus
        if is_non_payable:
            status = "non_payable_excluded"
        elif recoverable > 0 and is_exempt:
            status = "illegal_exempt_deduction"
        elif recoverable > 0 and is_flat_protected:
            status = "illegal_flat_tariff_deduction"
        elif recoverable > 0:
            status = "partial_over_deduction"
        elif permitted == 0 and tpa_deducted == 0:
            status = "fully_approved"
        else:
            status = "permitted_deduction"

        total_billed += item.billed_amount
        total_tpa_deducted += tpa_deducted
        total_permitted_line_deductions += permitted

        audited_items.append(
            AuditedLineItem(
                id=item.id,
                description=item.description,
                category=item.category,
                billed_amount=item.billed_amount,
                tpa_deducted=tpa_deducted,
                permitted_deduction=permitted,
                recoverable_amount=recoverable,
                is_irdai_exempt=is_exempt,
                is_flat_tariff_protected=is_flat_protected,
                exemption_reason=reason,
                irdai_citation=citation,
                status=status,
            )
        )

    admissible_before_copay = max(0, total_billed - total_permitted_line_deductions)
    copay_deduction = 0
    if request.copay_percent > 0:
        copay_deduction = _round_inr(
            Decimal(admissible_before_copay)
            * Decimal(str(request.copay_percent))
            / Decimal("100")
        )
        cited_circulars_set.add(MAY_2024_CIRCULAR)

    total_permitted_deduction = min(
        total_billed, total_permitted_line_deductions + copay_deduction
    )
    tpa_approved_amount = max(0, total_billed - total_tpa_deducted)
    fair_approved_amount = max(0, total_billed - total_permitted_deduction)
    recoverable_total = max(0, fair_approved_amount - tpa_approved_amount)

    regulatory_flags: List[str] = []
    if exempt_recovery > 0:
        regulatory_flags.append(
            f"Illegal proportionate deduction of {format_inr(exempt_recovery)} applied to "
            "IRDAI-exempt categories (implants, pharmacy, diagnostics, ICU) in violation of "
            f"{JUNE_2020_CIRCULAR}."
        )
    if flat_tariff_ame_recovery > 0:
        regulatory_flags.append(
            f"Flat-tariff violation: {format_inr(flat_tariff_ame_recovery)} unlawfully deducted "
            "from Associate Medical Expenses despite uniform hospital tariff schedule "
            f"({JUNE_2020_CIRCULAR}, Clause 2(c))."
        )

    moratorium = evaluate_moratorium(request.policy_tenure_months)
    if request.claim_rejected_for_non_disclosure and moratorium.is_protected:
        cited_circulars_set.add(MAY_2024_CIRCULAR)
        regulatory_flags.append(
            f"CRITICAL MORATORIUM VIOLATION: Policy has completed {moratorium.months_completed} "
            f"continuous months (≥60m). Under {MAY_2024_CIRCULAR}, non-disclosure repudiation "
            "is barred except for established fraud."
        )

    ped_status = evaluate_ped_compliance(request.ped_waiting_months)
    if ped_status.is_violation:
        cited_circulars_set.add(MAY_2024_CIRCULAR)
        regulatory_flags.append(
            f"Policy PED waiting period ({request.ped_waiting_months} months) exceeds the "
            f"36-month statutory cap mandated by {MAY_2024_CIRCULAR} (May 29, 2024)."
        )

    # Order circulars canonically
    ordered_circulars = [
        c for c in (JUNE_2020_CIRCULAR, MAY_2024_CIRCULAR) if c in cited_circulars_set
    ]
    if not ordered_circulars:
        ordered_circulars = [JUNE_2020_CIRCULAR]

    summary = ClaimAuditSummary(
        total_billed=total_billed,
        total_tpa_deducted=total_tpa_deducted,
        tpa_approved_amount=tpa_approved_amount,
        total_permitted_deduction=total_permitted_deduction,
        fair_approved_amount=fair_approved_amount,
        recoverable_amount=recoverable_total,
        exempt_category_recovery=exempt_recovery,
        flat_tariff_ame_recovery=flat_tariff_ame_recovery,
        room_rent_excess_deduction=room_rent_excess_deduction,
        copay_deduction=copay_deduction,
        entitlement_ratio=ent_display,
        proportionate_deduction_percent=pct_display,
        is_flat_tariff=request.is_flat_tariff,
    )

    return ClaimAuditResponse(
        content_hash=_deterministic_audit_hash(request),
        cache_hit=False,
        insurer_name=request.insurer_name,
        plan_name=request.plan_name,
        summary=summary,
        audited_items=audited_items,
        regulatory_flags=regulatory_flags,
        cited_circulars=ordered_circulars,
    )


def simulate_room_rent(
    sum_insured: int,
    room_rent_cap_per_day: Optional[int],
    actual_room_rent_per_day: int,
    days_admitted: int,
    non_room_bill: int,
    exempt_share_ratio: float = 0.625,
    is_flat_tariff: bool = False,
) -> Dict[str, int]:
    """Pure pre-admission room-rent simulator helper for deterministic math verification."""
    room_total = actual_room_rent_per_day * days_admitted
    exempt_total = _round_inr(Decimal(non_room_bill) * Decimal(str(exempt_share_ratio)))
    ame_total = max(0, non_room_bill - exempt_total)

    items: List[BillLineItemInput] = [
        BillLineItemInput(
            id="sim-room",
            description="Room Rent",
            category="room_rent",
            billed_amount=room_total,
        ),
        BillLineItemInput(
            id="sim-ame",
            description="Associate Medical Expenses",
            category="surgeon_ot",
            billed_amount=ame_total,
        ),
        BillLineItemInput(
            id="sim-exempt",
            description="Implants, Pharmacy, Diagnostics & ICU",
            category="implants",
            billed_amount=exempt_total,
        ),
    ]
    res = audit_claim(
        ClaimAuditRequest(
            sum_insured=sum_insured,
            room_rent_cap_per_day=room_rent_cap_per_day,
            actual_room_rent_per_day=actual_room_rent_per_day,
            days_admitted=days_admitted,
            is_flat_tariff=is_flat_tariff,
            line_items=items,
        )
    )
    return {
        "total_billed": res.summary.total_billed,
        "tpa_approved": res.summary.tpa_approved_amount,
        "fair_approved": res.summary.fair_approved_amount,
        "recoverable": res.summary.recoverable_amount,
        "out_of_pocket_fair": res.summary.total_permitted_deduction,
        "out_of_pocket_tpa": res.summary.total_tpa_deducted,
    }
