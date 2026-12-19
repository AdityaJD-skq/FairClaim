"""Canonical Pydantic v2 schemas for Fair Claim API contracts.

Single source of truth shared between backend rule engine, AI extraction/drafting,
API endpoints, and contract fixtures in `contracts/api_examples.json`.
"""

from __future__ import annotations

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

BillCategory = Literal[
    "room_rent",
    "surgeon_ot",
    "doctor_consultation",
    "nursing_hospital_services",
    "implants",
    "medicines_consumables",
    "diagnostics",
    "icu",
    "non_payable",
]

RoomRentLimitType = Literal[
    "percent_of_si",
    "fixed_per_day",
    "single_private_room",
    "no_cap",
]

RiskSeverity = Literal["low", "medium", "high", "critical"]

DisputeLanguage = Literal["EN", "HI", "MR"]

LineItemStatus = Literal[
    "permitted_deduction",
    "illegal_exempt_deduction",
    "illegal_flat_tariff_deduction",
    "partial_over_deduction",
    "fully_approved",
    "non_payable_excluded",
]


class PIIRedactionSummary(BaseModel):
    model_config = ConfigDict(extra="ignore")

    total_redacted: int = Field(default=0, ge=0)
    counts_by_type: Dict[str, int] = Field(default_factory=dict)
    redacted_fields: List[str] = Field(default_factory=list)


class PolicyClauseRisk(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    title: str
    severity: RiskSeverity
    category: str
    summary: str
    financial_impact_hint: str
    irdai_citation: str
    recommendation: str


class MoratoriumStatus(BaseModel):
    model_config = ConfigDict(extra="ignore")

    is_protected: bool
    months_completed: int = Field(ge=0)
    months_remaining: int = Field(ge=0)
    citation: str
    summary: str


class PEDComplianceStatus(BaseModel):
    model_config = ConfigDict(extra="ignore")

    declared_months: int = Field(ge=0)
    irdai_max_months: int = Field(default=36, ge=0)
    is_violation: bool
    citation: str
    summary: str


class ExtractedPolicyTerms(BaseModel):
    """Structured policy terms extracted by Gemini after PII redaction.

    No rupee calculations are performed by the LLM; deterministic Python code
    computes caps, risk scores, moratorium status, and proportionate deductions.
    """

    model_config = ConfigDict(extra="ignore")

    insurer_name: str
    plan_name: str
    sum_insured: int = Field(gt=0)
    room_rent_limit_type: RoomRentLimitType
    room_rent_limit_percent: Optional[float] = Field(default=None, ge=0, le=100)
    room_rent_cap_per_day: Optional[int] = Field(default=None, ge=0)
    icu_limit_per_day: Optional[int] = Field(default=None, ge=0)
    copay_percent: float = Field(default=0.0, ge=0, le=100)
    ped_waiting_months: int = Field(default=36, ge=0, le=120)
    policy_tenure_months: int = Field(default=0, ge=0, le=600)
    consumables_covered: bool = False
    restoration_benefit: bool = False
    disease_sub_limits: List[str] = Field(default_factory=list)
    gro_email: Optional[str] = None


class RoomRentSimulatorDefaults(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sum_insured: int = Field(gt=0)
    room_rent_cap_per_day: Optional[int] = Field(default=None, ge=0)
    default_actual_room_rent: int = Field(gt=0)
    default_days: int = Field(ge=1, le=90)
    default_non_room_bill: int = Field(ge=0)


class PolicyAnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sample_policy_id: Optional[str] = None
    policy_text: Optional[str] = None


class PolicyAnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    policy_id: str
    content_hash: str
    cache_hit: bool = False
    model_used: str
    pii_redaction_summary: PIIRedactionSummary
    policy_terms: ExtractedPolicyTerms
    risk_score: int = Field(ge=0, le=100)
    risk_grade: str
    clause_risks: List[PolicyClauseRisk]
    moratorium_status: MoratoriumStatus
    ped_compliance: PEDComplianceStatus
    room_rent_simulator_defaults: RoomRentSimulatorDefaults


class BillLineItemInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    description: str
    category: BillCategory
    billed_amount: int = Field(ge=0)
    tpa_deducted: Optional[int] = Field(default=None, ge=0)
    notes: Optional[str] = None


class ClaimAuditRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    insurer_name: str = "Star Health and Allied Insurance"
    plan_name: str = "Star Health Gain"
    sum_insured: int = Field(default=500000, gt=0)
    room_rent_cap_per_day: Optional[int] = Field(default=5000, ge=0)
    actual_room_rent_per_day: int = Field(default=9000, ge=0)
    days_admitted: int = Field(default=5, ge=1)
    is_flat_tariff: bool = False
    copay_percent: float = Field(default=0.0, ge=0, le=100)
    policy_tenure_months: int = Field(default=64, ge=0)
    ped_waiting_months: int = Field(default=36, ge=0)
    claim_rejected_for_non_disclosure: bool = False
    line_items: List[BillLineItemInput] = Field(min_length=1)


class AuditedLineItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    description: str
    category: BillCategory
    billed_amount: int = Field(ge=0)
    tpa_deducted: int = Field(ge=0)
    permitted_deduction: int = Field(ge=0)
    recoverable_amount: int = Field(ge=0)
    is_irdai_exempt: bool
    is_flat_tariff_protected: bool
    exemption_reason: str
    irdai_citation: str
    status: LineItemStatus


class ClaimAuditSummary(BaseModel):
    model_config = ConfigDict(extra="ignore")

    total_billed: int = Field(ge=0)
    total_tpa_deducted: int = Field(ge=0)
    tpa_approved_amount: int = Field(ge=0)
    total_permitted_deduction: int = Field(ge=0)
    fair_approved_amount: int = Field(ge=0)
    recoverable_amount: int = Field(ge=0)
    exempt_category_recovery: int = Field(ge=0)
    flat_tariff_ame_recovery: int = Field(ge=0)
    room_rent_excess_deduction: int = Field(ge=0)
    copay_deduction: int = Field(ge=0)
    entitlement_ratio: float = Field(ge=0, le=1)
    proportionate_deduction_percent: float = Field(ge=0, le=100)
    is_flat_tariff: bool


class ClaimAuditResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    content_hash: str
    cache_hit: bool = False
    insurer_name: str
    plan_name: str
    summary: ClaimAuditSummary
    audited_items: List[AuditedLineItem]
    regulatory_flags: List[str]
    cited_circulars: List[str]


class IFSCBankDetails(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ifsc: str
    bank: str
    branch: str
    city: str
    state: str
    address: str


class DisputeDraftRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    language: DisputeLanguage = "EN"
    insurer_name: str
    plan_name: str
    hospital_name: str = "Network Multi-Specialty Hospital"
    claim_reference_masked: str = "CLM-XXXX-4892"
    audit_summary: ClaimAuditSummary
    audited_items: List[AuditedLineItem]
    cited_circulars: List[str] = Field(default_factory=list)
    ifsc_code: Optional[str] = None


class DisputeDraftResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    content_hash: str
    cache_hit: bool = False
    language: DisputeLanguage
    model_used: str
    subject_line: str
    gro_recipient_email: str
    plain_language_explanation: str
    formal_appeal_letter: str
    escalation_checklist: List[str]
    locked_financial_summary: Dict[str, int]
    math_integrity_verified: bool
    bank_details: Optional[IFSCBankDetails] = None
    mailto_url: str
