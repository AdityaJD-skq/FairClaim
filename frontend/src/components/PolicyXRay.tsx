"use client";

import React from "react";
import {
  AlertOctagon,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Database,
  Shield,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import {
  formatINR,
  PolicyAnalysisResponse,
  RiskSeverity,
} from "@/lib/api";

interface PolicyXRayProps {
  analysis: PolicyAnalysisResponse;
  onProceedToAudit: () => void;
}

const SEVERITY_MAP: Record<
  RiskSeverity,
  { bg: string; border: string; badge: string; icon: typeof AlertOctagon }
> = {
  critical: {
    bg: "bg-rose-50/70",
    border: "border-rose-200",
    badge: "bg-rose-100 text-rose-800",
    icon: AlertOctagon,
  },
  high: {
    bg: "bg-amber-50/70",
    border: "border-amber-200",
    badge: "bg-amber-100 text-amber-800",
    icon: AlertTriangle,
  },
  medium: {
    bg: "bg-indigo-50/50",
    border: "border-indigo-200",
    badge: "bg-indigo-100 text-indigo-800",
    icon: ShieldAlert,
  },
  low: {
    bg: "bg-emerald-50/60",
    border: "border-emerald-200",
    badge: "bg-emerald-100 text-emerald-800",
    icon: CheckCircle2,
  },
};

export function PolicyXRay({ analysis, onProceedToAudit }: PolicyXRayProps) {
  const { policy_terms: terms, moratorium_status, ped_compliance } = analysis;

  const gradeColor =
    analysis.risk_score >= 70
      ? "text-rose-700 bg-rose-50 border-rose-200"
      : analysis.risk_score >= 40
      ? "text-amber-700 bg-amber-50 border-amber-200"
      : "text-emerald-700 bg-emerald-50 border-emerald-200";

  return (
    <div className="space-y-6">
      {/* Top Policy Header & Risk Score */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
                {terms.insurer_name}
              </span>
              <span
                className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${gradeColor}`}
              >
                {analysis.risk_grade} ({analysis.risk_score}/100)
              </span>
              {analysis.cache_hit && (
                <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-700">
                  <Database className="h-3 w-3" />
                  SHA-256 Cache Hit
                </span>
              )}
              <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-800">
                <ShieldCheck className="h-3 w-3" />
                {analysis.pii_redaction_summary.total_redacted} PII Fields Redacted
              </span>
            </div>
            <h2 className="text-2xl font-bold text-slate-900">
              {terms.plan_name}
            </h2>
            <p className="text-xs text-slate-500">
              Extractor: <code className="rounded bg-slate-100 px-1.5 py-0.5">{analysis.model_used}</code>{" "}
              · Hash: <code className="rounded bg-slate-100 px-1.5 py-0.5">{analysis.content_hash.slice(0, 12)}</code>{" "}
              · Redacted:{" "}
              {analysis.pii_redaction_summary.redacted_fields.length > 0
                ? analysis.pii_redaction_summary.redacted_fields.join(", ")
                : "None detected"}
            </p>
          </div>

          <button
            type="button"
            onClick={onProceedToAudit}
            className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700"
          >
            Audit Hospital Bill
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>

        {/* KPI Cards */}
        <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-medium text-slate-500">Sum Insured</div>
            <div className="mt-1 text-xl font-bold text-slate-900 tabular-nums">
              {formatINR(terms.sum_insured)}
            </div>
            <div className="mt-1 text-[11px] text-slate-500">
              Restoration: {terms.restoration_benefit ? "Included" : "Not Included"}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-medium text-slate-500">
              Daily Room-Rent Cap
            </div>
            <div className="mt-1 text-xl font-bold text-slate-900 tabular-nums">
              {terms.room_rent_cap_per_day
                ? `${formatINR(terms.room_rent_cap_per_day)}/day`
                : "No Cap"}
            </div>
            <div className="mt-1 text-[11px] text-slate-500">
              {terms.room_rent_limit_type === "percent_of_si" &&
              terms.room_rent_limit_percent
                ? `${terms.room_rent_limit_percent}% of Sum Insured`
                : terms.room_rent_limit_type.replaceAll("_", " ")}
            </div>
          </div>

          <div
            className={`rounded-xl border p-4 ${
              moratorium_status.is_protected
                ? "border-emerald-200 bg-emerald-50/70"
                : "border-slate-200 bg-slate-50"
            }`}
          >
            <div className="flex items-center justify-between text-xs font-medium text-slate-600">
              <span>60m Moratorium</span>
              <Shield className="h-3.5 w-3.5 text-emerald-600" />
            </div>
            <div
              className={`mt-1 text-xl font-bold ${
                moratorium_status.is_protected
                  ? "text-emerald-800"
                  : "text-slate-900"
              }`}
            >
              {moratorium_status.is_protected ? "Active" : `${moratorium_status.months_remaining}m left`}
            </div>
            <div className="mt-1 text-[11px] text-slate-600">
              {moratorium_status.months_completed} / 60 months completed
            </div>
          </div>

          <div
            className={`rounded-xl border p-4 ${
              ped_compliance.is_violation
                ? "border-rose-200 bg-rose-50/70"
                : "border-emerald-200 bg-emerald-50/70"
            }`}
          >
            <div className="text-xs font-medium text-slate-600">
              PED Cap (May 2024)
            </div>
            <div
              className={`mt-1 text-xl font-bold tabular-nums ${
                ped_compliance.is_violation ? "text-rose-800" : "text-emerald-800"
              }`}
            >
              {ped_compliance.declared_months} months
            </div>
            <div
              className={`mt-1 text-[11px] font-medium ${
                ped_compliance.is_violation ? "text-rose-700" : "text-emerald-700"
              }`}
            >
              {ped_compliance.is_violation
                ? "Exceeds 36m IRDAI cap!"
                : "Compliant (≤36m cap)"}
            </div>
          </div>
        </div>
      </div>

      {/* Clause Risk Cards */}
      <div className="space-y-3">
        <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
          Clause Risk Breakdown ({analysis.clause_risks.length} Findings)
        </h3>
        <div className="grid gap-4 md:grid-cols-2">
          {analysis.clause_risks.map((risk) => {
            const style = SEVERITY_MAP[risk.severity];
            const Icon = style.icon;
            return (
              <div
                key={risk.id}
                className={`rounded-2xl border p-5 ${style.bg} ${style.border}`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-start gap-2.5">
                    <Icon className="mt-0.5 h-5 w-5 shrink-0 text-slate-800" />
                    <div>
                      <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-600">
                        {risk.category}
                      </div>
                      <h4 className="text-sm font-bold text-slate-900">
                        {risk.title}
                      </h4>
                    </div>
                  </div>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${style.badge}`}
                  >
                    {risk.severity}
                  </span>
                </div>
                <p className="mt-3 text-xs leading-relaxed text-slate-700">
                  {risk.summary}
                </p>
                <div className="mt-3 rounded-lg bg-white/80 p-2.5 text-[11px] text-slate-700">
                  <div>
                    <span className="font-semibold text-slate-900">Impact:</span>{" "}
                    {risk.financial_impact_hint}
                  </div>
                  <div className="mt-1">
                    <span className="font-semibold text-slate-900">Action:</span>{" "}
                    {risk.recommendation}
                  </div>
                </div>
                <div className="mt-2 text-[10px] font-mono text-slate-500">
                  Citation: {risk.irdai_citation}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
