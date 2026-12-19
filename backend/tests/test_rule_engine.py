"""Comprehensive tests for Fair Claim deterministic IRDAI rule engine, PII redactor,
dispute math lock, and FastAPI endpoints.

Explicitly verifies the canonical ₹88,889 and ₹1,42,222 recovery scenarios.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ai.dispute_drafter import draft_dispute, verify_locked_amounts
from ai.pii_redactor import redact_pii
from firestore_client import cache_store
from irdai_rule_engine import (
    JUNE_2020_CIRCULAR,
    MAY_2024_CIRCULAR,
    audit_claim,
    evaluate_moratorium,
    evaluate_ped_compliance,
    format_inr,
    simulate_room_rent,
)
from main import app
from schemas import (
    BillLineItemInput,
    ClaimAuditRequest,
    DisputeDraftRequest,
)


def _base_365k_line_items() -> list[BillLineItemInput]:
    """Canonical ₹3,65,000 hospital bill with blanket 4/9 TPA deduction."""
    return [
        BillLineItemInput(
            id="li-room",
            description="Single AC Room Rent (5 days @ ₹9,000/day)",
            category="room_rent",
            billed_amount=45000,
        ),
        BillLineItemInput(
            id="li-surgeon",
            description="Interventional Cardiologist & Cath-Lab OT Charges",
            category="surgeon_ot",
            billed_amount=66000,
        ),
        BillLineItemInput(
            id="li-doctor",
            description="Anesthetist & Daily Specialist Consultations",
            category="doctor_consultation",
            billed_amount=36000,
        ),
        BillLineItemInput(
            id="li-nursing",
            description="Nursing Care & In-Patient Hospital Services",
            category="nursing_hospital_services",
            billed_amount=18000,
        ),
        BillLineItemInput(
            id="li-stent",
            description="Drug-Eluting Coronary Stent (MRP Implant Invoice)",
            category="implants",
            billed_amount=110000,
        ),
        BillLineItemInput(
            id="li-pharmacy",
            description="Pharmacy, Cardiac Drugs & Essential Medicines (MRP)",
            category="medicines_consumables",
            billed_amount=45000,
        ),
        BillLineItemInput(
            id="li-diag",
            description="Coronary Angiography Diagnostics, Echo & Pathology",
            category="diagnostics",
            billed_amount=27000,
        ),
        BillLineItemInput(
            id="li-icu",
            description="ICCU Monitoring Stay (1 day @ ₹18,000/day)",
            category="icu",
            billed_amount=18000,
        ),
    ]


@pytest.fixture(autouse=True)
def _reset_cache():
    cache_store.clear_memory()
    yield
    cache_store.clear_memory()


def test_differential_tariff_recovers_exact_88889():
    """Scenario A: ₹3.65L bill, ₹5k cap, ₹9k actual room, differential tariff => ₹88,889."""
    req = ClaimAuditRequest(
        insurer_name="Star Health and Allied Insurance",
        plan_name="Star Health Gain",
        sum_insured=500000,
        room_rent_cap_per_day=5000,
        actual_room_rent_per_day=9000,
        days_admitted=5,
        is_flat_tariff=False,
        policy_tenure_months=64,
        ped_waiting_months=48,
        line_items=_base_365k_line_items(),
    )
    res = audit_claim(req)
    s = res.summary

    assert s.total_billed == 365000
    assert s.total_tpa_deducted == 162222
    assert s.tpa_approved_amount == 202778
    assert s.room_rent_excess_deduction == 20000
    assert s.total_permitted_deduction == 73333
    assert s.fair_approved_amount == 291667
    assert s.exempt_category_recovery == 88889
    assert s.flat_tariff_ame_recovery == 0
    assert s.recoverable_amount == 88889
    assert s.proportionate_deduction_percent == pytest.approx(44.44, abs=0.01)
    assert JUNE_2020_CIRCULAR in res.cited_circulars
    assert MAY_2024_CIRCULAR in res.cited_circulars
    # Per-item sums must exactly match summary
    assert sum(i.recoverable_amount for i in res.audited_items) == 88889


def test_flat_tariff_recovers_exact_142222():
    """Scenario B: same ₹3.65L bill with is_flat_tariff=True => ₹1,42,222."""
    req = ClaimAuditRequest(
        insurer_name="Star Health and Allied Insurance",
        plan_name="Star Health Gain",
        sum_insured=500000,
        room_rent_cap_per_day=5000,
        actual_room_rent_per_day=9000,
        days_admitted=5,
        is_flat_tariff=True,
        policy_tenure_months=64,
        ped_waiting_months=36,
        line_items=_base_365k_line_items(),
    )
    res = audit_claim(req)
    s = res.summary

    assert s.total_billed == 365000
    assert s.total_tpa_deducted == 162222
    assert s.tpa_approved_amount == 202778
    assert s.room_rent_excess_deduction == 20000
    assert s.total_permitted_deduction == 20000
    assert s.fair_approved_amount == 345000
    assert s.exempt_category_recovery == 88889
    assert s.flat_tariff_ame_recovery == 53333
    assert s.recoverable_amount == 142222
    assert sum(i.recoverable_amount for i in res.audited_items) == 142222


@pytest.mark.parametrize(
    "category",
    ["implants", "medicines_consumables", "diagnostics", "icu"],
)
def test_irdai_june_2020_exempt_categories(category: str):
    """Every June 2020 exempt category must have permitted_deduction == 0."""
    req = ClaimAuditRequest(
        sum_insured=500000,
        room_rent_cap_per_day=5000,
        actual_room_rent_per_day=10000,
        days_admitted=2,
        is_flat_tariff=False,
        line_items=[
            BillLineItemInput(
                id="item-1",
                description=f"Test {category}",
                category=category,  # type: ignore[arg-type]
                billed_amount=50000,
                tpa_deducted=25000,
            )
        ],
    )
    res = audit_claim(req)
    item = res.audited_items[0]
    assert item.is_irdai_exempt is True
    assert item.permitted_deduction == 0
    assert item.recoverable_amount == 25000
    assert item.status == "illegal_exempt_deduction"


def test_may_2024_moratorium_and_ped_cap():
    """Verify 60-month moratorium and 36-month PED cap from May 29, 2024 Master Circular."""
    m_active = evaluate_moratorium(60)
    assert m_active.is_protected is True
    assert m_active.months_remaining == 0

    m_pending = evaluate_moratorium(42)
    assert m_pending.is_protected is False
    assert m_pending.months_remaining == 18

    ped_bad = evaluate_ped_compliance(48)
    assert ped_bad.is_violation is True

    ped_ok = evaluate_ped_compliance(36)
    assert ped_ok.is_violation is False

    # Flag triggered when insurer rejects claim for non-disclosure post-60 months
    res = audit_claim(
        ClaimAuditRequest(
            policy_tenure_months=64,
            ped_waiting_months=36,
            claim_rejected_for_non_disclosure=True,
            line_items=_base_365k_line_items(),
        )
    )
    assert any("MORATORIUM VIOLATION" in f for f in res.regulatory_flags)


def test_edge_cases_no_cap_and_under_cap_and_non_payable():
    # No room cap
    res_no_cap = audit_claim(
        ClaimAuditRequest(
            room_rent_cap_per_day=None,
            actual_room_rent_per_day=12000,
            line_items=[
                BillLineItemInput(
                    id="r",
                    description="Suite Room",
                    category="room_rent",
                    billed_amount=36000,
                    tpa_deducted=0,
                )
            ],
        )
    )
    assert res_no_cap.summary.proportionate_deduction_percent == 0.0
    assert res_no_cap.summary.recoverable_amount == 0

    # Room within cap
    res_under = audit_claim(
        ClaimAuditRequest(
            room_rent_cap_per_day=5000,
            actual_room_rent_per_day=4500,
            line_items=[
                BillLineItemInput(
                    id="r",
                    description="Twin Sharing",
                    category="room_rent",
                    billed_amount=18000,
                    tpa_deducted=0,
                )
            ],
        )
    )
    assert res_under.summary.entitlement_ratio == 1.0
    assert res_under.summary.recoverable_amount == 0

    # Non-payable List I item
    res_np = audit_claim(
        ClaimAuditRequest(
            room_rent_cap_per_day=5000,
            actual_room_rent_per_day=9000,
            line_items=[
                BillLineItemInput(
                    id="np",
                    description="Gloves & Admission Kit",
                    category="non_payable",
                    billed_amount=4000,
                    tpa_deducted=4000,
                )
            ],
        )
    )
    assert res_np.audited_items[0].permitted_deduction == 4000
    assert res_np.audited_items[0].recoverable_amount == 0
    assert res_np.audited_items[0].status == "non_payable_excluded"


def test_simulator_matches_audit_math():
    sim_diff = simulate_room_rent(
        sum_insured=500000,
        room_rent_cap_per_day=5000,
        actual_room_rent_per_day=9000,
        days_admitted=5,
        non_room_bill=320000,
        exempt_share_ratio=0.625,
        is_flat_tariff=False,
    )
    assert sim_diff["recoverable"] == 88889

    sim_flat = simulate_room_rent(
        sum_insured=500000,
        room_rent_cap_per_day=5000,
        actual_room_rent_per_day=9000,
        days_admitted=5,
        non_room_bill=320000,
        exempt_share_ratio=0.625,
        is_flat_tariff=True,
    )
    assert sim_flat["recoverable"] == 142222


def test_pii_redactor_strips_all_sensitive_fields_and_preserves_gro():
    sample = (
        "Policyholder Name: Rajesh Sharma\n"
        "Mobile: +91 98201 44512\n"
        "PAN: ABCDE1234F\n"
        "Aadhaar: 4512 8890 3312\n"
        "Policy No: P/161115/01/2021/004892\n"
        "Personal Email: rajesh.sharma@example.com\n"
        "GRO Email: gro@starhealth.in\n"
        "Attending Physician: Dr. Vikram Mehta\n"
    )
    redacted, summary = redact_pii(sample)

    assert "Rajesh Sharma" not in redacted
    assert "98201 44512" not in redacted
    assert "ABCDE1234F" not in redacted
    assert "4512 8890 3312" not in redacted
    assert "P/161115/01/2021/004892" not in redacted
    assert "rajesh.sharma@example.com" not in redacted
    assert "Vikram Mehta" not in redacted
    # Official GRO email must survive
    assert "gro@starhealth.in" in redacted
    assert summary.total_redacted >= 6
    assert "PAN" in summary.redacted_fields
    assert "AADHAAR" in summary.redacted_fields
    assert "PHONE" in summary.redacted_fields
    assert "POLICY_ID" in summary.redacted_fields
    assert "NAME" in summary.redacted_fields


def test_dispute_math_integrity_lock_multilingual():
    audit_res = audit_claim(
        ClaimAuditRequest(is_flat_tariff=True, line_items=_base_365k_line_items())
    )
    for lang in ("EN", "HI", "MR"):
        draft, _ = draft_dispute(
            DisputeDraftRequest(
                language=lang,  # type: ignore[arg-type]
                insurer_name="Star Health and Allied Insurance",
                plan_name="Star Health Gain",
                audit_summary=audit_res.summary,
                audited_items=audit_res.audited_items,
                cited_circulars=audit_res.cited_circulars,
            )
        )
        assert draft.math_integrity_verified is True
        assert draft.locked_financial_summary["recoverable_amount"] == 142222
        assert format_inr(142222) in draft.formal_appeal_letter
        assert "mailto:gro@starhealth.in" in draft.mailto_url

    # Mutated figure must fail lock verification
    assert (
        verify_locked_amounts(
            "Refund of ₹99,999 is demanded.",
            {"total_billed": 365000, "recoverable_amount": 142222},
        )
        is False
    )


def test_fastapi_endpoints_and_sha256_caching():
    client = TestClient(app)

    # Health
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    # Sample policy analyze + cache hit
    r1 = client.post(
        "/api/v1/policy/analyze", json={"sample_policy_id": "star_health_gain"}
    )
    assert r1.status_code == 200
    assert r1.json()["cache_hit"] is False
    assert r1.json()["policy_terms"]["room_rent_cap_per_day"] == 5000

    r2 = client.post(
        "/api/v1/policy/analyze", json={"sample_policy_id": "star_health_gain"}
    )
    assert r2.status_code == 200
    assert r2.json()["cache_hit"] is True

    # Raw text policy upload redacts PII
    txt_payload = (
        "Star Health Gain\nPolicyholder Name: Anita Desai\nPAN: ZYXWV9876K\n"
        "Aadhaar: 6214 5510 8821\nMobile: 9876543210\n"
        "Sum Insured: ₹5,00,000\nRoom Rent Cap: 1% of Sum Insured\n"
        "PED Waiting Period: 48 months\nContinuous Coverage: 64 months\n"
    )
    rt = client.post(
        "/api/v1/policy/analyze", json={"policy_text": txt_payload}
    )
    assert rt.status_code == 200
    assert rt.json()["pii_redaction_summary"]["total_redacted"] >= 4
    assert rt.json()["ped_compliance"]["is_violation"] is True
    assert rt.json()["moratorium_status"]["is_protected"] is True

    # Claim audit differential (₹88,889) and flat-tariff (₹1,42,222)
    examples_path = BACKEND_DIR.parent / "contracts" / "api_examples.json"
    with examples_path.open("r", encoding="utf-8") as fh:
        examples = json.load(fh)

    diff_req = examples["claim_audit_differential"]["request"]
    ad1 = client.post("/api/v1/claim/audit", json=diff_req)
    assert ad1.status_code == 200
    assert ad1.json()["summary"]["recoverable_amount"] == 88889
    assert ad1.json()["cache_hit"] is False

    ad1_cached = client.post("/api/v1/claim/audit", json=diff_req)
    assert ad1_cached.status_code == 200
    assert ad1_cached.json()["cache_hit"] is True

    flat_req = {**diff_req, "is_flat_tariff": True}
    ad2 = client.post("/api/v1/claim/audit", json=flat_req)
    assert ad2.status_code == 200
    assert ad2.json()["summary"]["recoverable_amount"] == 142222

    # Dispute draft endpoint in HI
    disp = client.post(
        "/api/v1/dispute/draft",
        json={
            "language": "HI",
            "insurer_name": ad2.json()["insurer_name"],
            "plan_name": ad2.json()["plan_name"],
            "audit_summary": ad2.json()["summary"],
            "audited_items": ad2.json()["audited_items"],
            "cited_circulars": ad2.json()["cited_circulars"],
        },
    )
    assert disp.status_code == 200
    assert disp.json()["language"] == "HI"
    assert disp.json()["math_integrity_verified"] is True
    assert "₹1,42,222" in disp.json()["formal_appeal_letter"]
