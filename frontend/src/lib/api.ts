import apiExamples from "../../../contracts/api_examples.json";

export type BillCategory =
  | "room_rent"
  | "surgeon_ot"
  | "doctor_consultation"
  | "nursing_hospital_services"
  | "implants"
  | "medicines_consumables"
  | "diagnostics"
  | "icu"
  | "non_payable";

export type RoomRentLimitType =
  | "percent_of_si"
  | "fixed_per_day"
  | "single_private_room"
  | "no_cap";

export type RiskSeverity = "low" | "medium" | "high" | "critical";
export type DisputeLanguage = "EN" | "HI" | "MR";

export type LineItemStatus =
  | "permitted_deduction"
  | "illegal_exempt_deduction"
  | "illegal_flat_tariff_deduction"
  | "partial_over_deduction"
  | "fully_approved"
  | "non_payable_excluded";

export interface PIIRedactionSummary {
  total_redacted: number;
  counts_by_type: Record<string, number>;
  redacted_fields: string[];
}

export interface PolicyClauseRisk {
  id: string;
  title: string;
  severity: RiskSeverity;
  category: string;
  summary: string;
  financial_impact_hint: string;
  irdai_citation: string;
  recommendation: string;
}

export interface MoratoriumStatus {
  is_protected: boolean;
  months_completed: number;
  months_remaining: number;
  citation: string;
  summary: string;
}

export interface PEDComplianceStatus {
  declared_months: number;
  irdai_max_months: number;
  is_violation: boolean;
  citation: string;
  summary: string;
}

export interface ExtractedPolicyTerms {
  insurer_name: string;
  plan_name: string;
  sum_insured: number;
  room_rent_limit_type: RoomRentLimitType;
  room_rent_limit_percent: number | null;
  room_rent_cap_per_day: number | null;
  icu_limit_per_day: number | null;
  copay_percent: number;
  ped_waiting_months: number;
  policy_tenure_months: number;
  consumables_covered: boolean;
  restoration_benefit: boolean;
  disease_sub_limits: string[];
  gro_email: string | null;
}

export interface RoomRentSimulatorDefaults {
  sum_insured: number;
  room_rent_cap_per_day: number | null;
  default_actual_room_rent: number;
  default_days: number;
  default_non_room_bill: number;
}

export interface PolicyAnalysisResponse {
  policy_id: string;
  content_hash: string;
  cache_hit: boolean;
  model_used: string;
  pii_redaction_summary: PIIRedactionSummary;
  policy_terms: ExtractedPolicyTerms;
  risk_score: number;
  risk_grade: string;
  clause_risks: PolicyClauseRisk[];
  moratorium_status: MoratoriumStatus;
  ped_compliance: PEDComplianceStatus;
  room_rent_simulator_defaults: RoomRentSimulatorDefaults;
}

export interface BillLineItemInput {
  id: string;
  description: string;
  category: BillCategory;
  billed_amount: number;
  tpa_deducted: number | null;
  notes?: string | null;
}

export interface ClaimAuditRequest {
  insurer_name: string;
  plan_name: string;
  sum_insured: number;
  room_rent_cap_per_day: number | null;
  actual_room_rent_per_day: number;
  days_admitted: number;
  is_flat_tariff: boolean;
  copay_percent: number;
  policy_tenure_months: number;
  ped_waiting_months: number;
  claim_rejected_for_non_disclosure: boolean;
  line_items: BillLineItemInput[];
}

export interface AuditedLineItem {
  id: string;
  description: string;
  category: BillCategory;
  billed_amount: number;
  tpa_deducted: number;
  permitted_deduction: number;
  recoverable_amount: number;
  is_irdai_exempt: boolean;
  is_flat_tariff_protected: boolean;
  exemption_reason: string;
  irdai_citation: string;
  status: LineItemStatus;
}

export interface ClaimAuditSummary {
  total_billed: number;
  total_tpa_deducted: number;
  tpa_approved_amount: number;
  total_permitted_deduction: number;
  fair_approved_amount: number;
  recoverable_amount: number;
  exempt_category_recovery: number;
  flat_tariff_ame_recovery: number;
  room_rent_excess_deduction: number;
  copay_deduction: number;
  entitlement_ratio: number;
  proportionate_deduction_percent: number;
  is_flat_tariff: boolean;
}

export interface ClaimAuditResponse {
  content_hash: string;
  cache_hit: boolean;
  insurer_name: string;
  plan_name: string;
  summary: ClaimAuditSummary;
  audited_items: AuditedLineItem[];
  regulatory_flags: string[];
  cited_circulars: string[];
}

export interface IFSCBankDetails {
  ifsc: string;
  bank: string;
  branch: string;
  city: string;
  state: string;
  address: string;
}

export interface DisputeDraftRequest {
  language: DisputeLanguage;
  insurer_name: string;
  plan_name: string;
  hospital_name: string;
  claim_reference_masked: string;
  audit_summary: ClaimAuditSummary;
  audited_items: AuditedLineItem[];
  cited_circulars: string[];
  ifsc_code?: string | null;
}

export interface DisputeDraftResponse {
  content_hash: string;
  cache_hit: boolean;
  language: DisputeLanguage;
  model_used: string;
  subject_line: string;
  gro_recipient_email: string;
  plain_language_explanation: string;
  formal_appeal_letter: string;
  escalation_checklist: string[];
  locked_financial_summary: Record<string, number>;
  math_integrity_verified: boolean;
  bank_details: IFSCBankDetails | null;
  mailto_url: string;
}

export const HAS_CONFIGURED_BACKEND = Boolean(
  process.env.NEXT_PUBLIC_API_BASE_URL
);

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ||
  "http://localhost:8000";

export const CATEGORY_LABELS: Record<BillCategory, string> = {
  room_rent: "Room Rent",
  surgeon_ot: "Surgeon & OT",
  doctor_consultation: "Doctor & Anesthetist",
  nursing_hospital_services: "Nursing & Services",
  implants: "Implants / Stents",
  medicines_consumables: "Pharmacy / Drugs",
  diagnostics: "Diagnostics & Labs",
  icu: "ICU / ICCU",
  non_payable: "List I Non-Payable",
};

const EXEMPT_SET = new Set<BillCategory>([
  "implants",
  "medicines_consumables",
  "diagnostics",
  "icu",
]);
const AME_SET = new Set<BillCategory>([
  "surgeon_ot",
  "doctor_consultation",
  "nursing_hospital_services",
]);

const JUNE_2020 = "IRDAI/HLT/REG/CIR/151/06/2020";
const MAY_2024 = "IRDAI/HLT/CIR/PRO/84/5/2024";

export function formatINR(amount: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(Math.round(amount));
}

export function isMockQueryEnabled(): boolean {
  if (typeof window === "undefined") return false;
  return new URLSearchParams(window.location.search).get("mock") === "true";
}

export function shouldDefaultToMock(): boolean {
  if (typeof window === "undefined") return false;
  const mockParam = new URLSearchParams(window.location.search).get("mock");
  if (mockParam === "true") return true;
  if (mockParam === "false") return false;
  if (
    window.location.hostname.endsWith(".github.io") &&
    !HAS_CONFIGURED_BACKEND
  ) {
    return true;
  }
  return false;
}

export function getDefault365kLineItems(): BillLineItemInput[] {
  return (
    apiExamples.claim_audit_differential.request.line_items as BillLineItemInput[]
  ).map((item) => ({ ...item }));
}

export function getSamplePolicyCards() {
  return [
    {
      id: "star_health_gain",
      name: "Star Health Gain",
      insurer: "Star Health & Allied",
      si: "₹5,00,000",
      roomCap: "1% (₹5,000/day)",
      tenure: "64m (Moratorium Active)",
      ped: "48m (Exceeds 36m Cap!)",
      riskBadge: "High Risk",
      tone: "rose" as const,
    },
    {
      id: "niva_bupa_health_plus",
      name: "Niva Bupa Health+",
      insurer: "Niva Bupa",
      si: "₹10,00,000",
      roomCap: "₹7,500/day fixed",
      tenure: "42m (18m to Moratorium)",
      ped: "36m (Compliant)",
      riskBadge: "Moderate Risk",
      tone: "amber" as const,
    },
    {
      id: "hdfc_ergo_optima_restore",
      name: "HDFC ERGO Optima Restore",
      insurer: "HDFC ERGO",
      si: "₹10,00,000",
      roomCap: "No Room-Rent Cap",
      tenure: "72m (Moratorium Active)",
      ped: "36m (Compliant)",
      riskBadge: "Low Risk",
      tone: "emerald" as const,
    },
  ];
}

function roundHalfUp(value: number): number {
  return Math.floor(value + 0.5);
}

/**
 * Deterministic client-side mirror of backend/irdai_rule_engine.py
 * used exclusively for `?mock=true` demos and instant slider feedback.
 */
export function runDeterministicAuditMirror(
  req: ClaimAuditRequest
): ClaimAuditResponse {
  const cap = req.room_rent_cap_per_day;
  const hasCut =
    cap !== null && cap > 0 && req.actual_room_rent_per_day > cap;
  const entRatio = hasCut ? cap / req.actual_room_rent_per_day : 1;
  const dedRatio = hasCut
    ? (req.actual_room_rent_per_day - cap) / req.actual_room_rent_per_day
    : 0;
  const dedPct = Math.round(dedRatio * 10000) / 100;

  let totalBilled = 0;
  let totalTpaDed = 0;
  let totalPermittedLine = 0;
  let exemptRec = 0;
  let flatAmeRec = 0;
  let roomExcess = 0;

  const audited: AuditedLineItem[] = req.line_items.map((item) => {
    const isExempt = EXEMPT_SET.has(item.category);
    const isAme = AME_SET.has(item.category);
    const isFlatProtected = req.is_flat_tariff && isAme;
    const isNonPayable = item.category === "non_payable";

    const tpaDed =
      item.tpa_deducted !== null && item.tpa_deducted !== undefined
        ? Math.min(item.billed_amount, Math.max(0, item.tpa_deducted))
        : isNonPayable
        ? item.billed_amount
        : roundHalfUp(item.billed_amount * dedRatio);

    let permitted = 0;
    let reason = "Admissible expense under policy terms.";
    let citation = JUNE_2020;

    if (isNonPayable) {
      permitted = item.billed_amount;
      reason = "IRDAI List I non-payable item excluded without consumables rider.";
      citation = `${MAY_2024} (List I)`;
    } else if (item.category === "room_rent") {
      permitted = Math.min(
        item.billed_amount,
        roundHalfUp(item.billed_amount * dedRatio)
      );
      roomExcess += permitted;
      reason = hasCut
        ? `Excess room rent above ${formatINR(cap!)}/day cap is legally deductible.`
        : "Room tariff is within cap; ₹0 deduction permitted.";
    } else if (isExempt) {
      permitted = 0;
      reason =
        "Strictly exempt from room-rent proportionate deduction (IRDAI June 11, 2020 Circular).";
    } else if (isFlatProtected) {
      permitted = 0;
      reason =
        "Flat/uniform hospital tariff: Associate Medical Expenses protected (June 2020 Clause 2(c)).";
      citation = `${JUNE_2020} (Clause 2(c))`;
    } else if (isAme) {
      permitted = Math.min(
        item.billed_amount,
        roundHalfUp(item.billed_amount * dedRatio)
      );
      reason = hasCut
        ? `Associate Medical Expense under differential tariff: ${dedPct.toFixed(2)}% proportionate cut permitted.`
        : "Room tariff within cap; full expense payable.";
      citation = `${JUNE_2020} (Clause 2(c))`;
    }

    const recoverable = Math.max(0, tpaDed - permitted);
    if (isExempt) exemptRec += recoverable;
    else if (isFlatProtected) flatAmeRec += recoverable;

    let status: LineItemStatus = "permitted_deduction";
    if (isNonPayable) status = "non_payable_excluded";
    else if (recoverable > 0 && isExempt) status = "illegal_exempt_deduction";
    else if (recoverable > 0 && isFlatProtected)
      status = "illegal_flat_tariff_deduction";
    else if (recoverable > 0) status = "partial_over_deduction";
    else if (permitted === 0 && tpaDed === 0) status = "fully_approved";

    totalBilled += item.billed_amount;
    totalTpaDed += tpaDed;
    totalPermittedLine += permitted;

    return {
      id: item.id,
      description: item.description,
      category: item.category,
      billed_amount: item.billed_amount,
      tpa_deducted: tpaDed,
      permitted_deduction: permitted,
      recoverable_amount: recoverable,
      is_irdai_exempt: isExempt,
      is_flat_tariff_protected: isFlatProtected,
      exemption_reason: reason,
      irdai_citation: citation,
      status,
    };
  });

  const admissible = Math.max(0, totalBilled - totalPermittedLine);
  const copayDed =
    req.copay_percent > 0
      ? roundHalfUp((admissible * req.copay_percent) / 100)
      : 0;
  const totalPermitted = Math.min(totalBilled, totalPermittedLine + copayDed);
  const tpaApproved = Math.max(0, totalBilled - totalTpaDed);
  const fairApproved = Math.max(0, totalBilled - totalPermitted);
  const recoverableTotal = Math.max(0, fairApproved - tpaApproved);

  const flags: string[] = [];
  if (exemptRec > 0) {
    flags.push(
      `Illegal proportionate deduction of ${formatINR(exemptRec)} applied to IRDAI-exempt categories (implants, pharmacy, diagnostics, ICU) in violation of ${JUNE_2020}.`
    );
  }
  if (flatAmeRec > 0) {
    flags.push(
      `Flat-tariff violation: ${formatINR(flatAmeRec)} unlawfully deducted from Associate Medical Expenses despite uniform hospital tariff schedule (${JUNE_2020}, Clause 2(c)).`
    );
  }
  if (req.claim_rejected_for_non_disclosure && req.policy_tenure_months >= 60) {
    flags.push(
      `CRITICAL MORATORIUM VIOLATION: ${req.policy_tenure_months} continuous months completed (≥60m). Non-disclosure repudiation barred under ${MAY_2024}.`
    );
  }
  if (req.ped_waiting_months > 36) {
    flags.push(
      `Policy PED waiting period (${req.ped_waiting_months} months) exceeds the 36-month statutory cap mandated by ${MAY_2024} (May 29, 2024).`
    );
  }

  return {
    content_hash: `mock-${req.is_flat_tariff ? "flat" : "diff"}-${totalBilled}`,
    cache_hit: true,
    insurer_name: req.insurer_name,
    plan_name: req.plan_name,
    summary: {
      total_billed: totalBilled,
      total_tpa_deducted: totalTpaDed,
      tpa_approved_amount: tpaApproved,
      total_permitted_deduction: totalPermitted,
      fair_approved_amount: fairApproved,
      recoverable_amount: recoverableTotal,
      exempt_category_recovery: exemptRec,
      flat_tariff_ame_recovery: flatAmeRec,
      room_rent_excess_deduction: roomExcess,
      copay_deduction: copayDed,
      entitlement_ratio: Math.round(entRatio * 10000) / 10000,
      proportionate_deduction_percent: dedPct,
      is_flat_tariff: req.is_flat_tariff,
    },
    audited_items: audited,
    regulatory_flags: flags,
    cited_circulars: [JUNE_2020, MAY_2024],
  };
}

function buildMockDispute(req: DisputeDraftRequest): DisputeDraftResponse {
  const templates = apiExamples.dispute_draft as Record<
    DisputeLanguage,
    DisputeDraftResponse
  >;
  const base = templates[req.language] || templates.EN;
  const s = req.audit_summary;
  const rec = formatINR(s.recoverable_amount);
  const billed = formatINR(s.total_billed);
  const tpaApp = formatINR(s.tpa_approved_amount);
  const fairApp = formatINR(s.fair_approved_amount);
  const permitted = formatINR(s.total_permitted_deduction);
  const deducted = formatINR(s.total_tpa_deducted);

  const groMap: Array<[string, string]> = [
    ["star health", "gro@starhealth.in"],
    ["niva bupa", "grievance@nivabupa.com"],
    ["hdfc ergo", "grievance@hdfcergo.com"],
  ];
  const lowerIns = req.insurer_name.toLowerCase();
  const groEmail =
    groMap.find(([k]) => lowerIns.includes(k))?.[1] || base.gro_recipient_email;

  const locked = {
    total_billed: s.total_billed,
    total_tpa_deducted: s.total_tpa_deducted,
    tpa_approved_amount: s.tpa_approved_amount,
    total_permitted_deduction: s.total_permitted_deduction,
    fair_approved_amount: s.fair_approved_amount,
    recoverable_amount: s.recoverable_amount,
  };

  const replaceNumbers = (txt: string) =>
    txt
      .replaceAll("₹3,65,000", billed)
      .replaceAll("₹1,62,222", deducted)
      .replaceAll("₹2,02,778", tpaApp)
      .replaceAll("₹73,333", permitted)
      .replaceAll("₹2,91,667", fairApp)
      .replaceAll("₹88,889", rec)
      .replaceAll("gro@starhealth.in", groEmail);

  const subject = replaceNumbers(base.subject_line);
  const letter = replaceNumbers(base.formal_appeal_letter);

  return {
    ...base,
    model_used: "mock-contract-fixture",
    gro_recipient_email: groEmail,
    subject_line: subject,
    plain_language_explanation: replaceNumbers(base.plain_language_explanation),
    formal_appeal_letter: letter,
    locked_financial_summary: locked,
    math_integrity_verified: true,
    mailto_url: `mailto:${groEmail}?subject=${encodeURIComponent(
      subject
    )}&body=${encodeURIComponent(letter)}`,
  };
}

export async function analyzePolicy(
  params: { file?: File; samplePolicyId?: string; policyText?: string },
  useMock: boolean
): Promise<PolicyAnalysisResponse> {
  if (useMock) {
    const samples = apiExamples.sample_policies as Record<
      string,
      PolicyAnalysisResponse
    >;
    const key = params.samplePolicyId || "star_health_gain";
    return samples[key] || samples.star_health_gain;
  }

  let res: Response;
  if (params.file) {
    const fd = new FormData();
    fd.append("file", params.file);
    res = await fetch(`${API_BASE_URL}/api/v1/policy/analyze`, {
      method: "POST",
      body: fd,
    });
  } else {
    res = await fetch(`${API_BASE_URL}/api/v1/policy/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        sample_policy_id: params.samplePolicyId,
        policy_text: params.policyText,
      }),
    });
  }

  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Policy analysis failed (${res.status}): ${errText}`);
  }
  return (await res.json()) as PolicyAnalysisResponse;
}

export async function auditClaim(
  req: ClaimAuditRequest,
  useMock: boolean
): Promise<ClaimAuditResponse> {
  if (useMock) {
    return runDeterministicAuditMirror(req);
  }
  const res = await fetch(`${API_BASE_URL}/api/v1/claim/audit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Claim audit failed (${res.status}): ${errText}`);
  }
  return (await res.json()) as ClaimAuditResponse;
}

export async function draftDispute(
  req: DisputeDraftRequest,
  useMock: boolean
): Promise<DisputeDraftResponse> {
  if (useMock) {
    return buildMockDispute(req);
  }
  const res = await fetch(`${API_BASE_URL}/api/v1/dispute/draft`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Dispute drafting failed (${res.status}): ${errText}`);
  }
  return (await res.json()) as DisputeDraftResponse;
}

export async function lookupIfsc(
  ifsc: string,
  useMock: boolean
): Promise<IFSCBankDetails> {
  const cleaned = ifsc.trim().toUpperCase();
  if (useMock) {
    return {
      ifsc: cleaned || "HDFC0000240",
      bank: "HDFC Bank",
      branch: "MUMBAI - FORT (MOCK)",
      city: "MUMBAI",
      state: "MAHARASHTRA",
      address: "SANDOZ HOUSE, DR A B ROAD, WORLI, MUMBAI 400018",
    };
  }
  const res = await fetch(
    `${API_BASE_URL}/api/v1/utils/ifsc/${encodeURIComponent(cleaned)}`
  );
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`IFSC lookup failed (${res.status}): ${errText}`);
  }
  return (await res.json()) as IFSCBankDetails;
}
