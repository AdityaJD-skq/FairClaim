"use client";

import React, { useEffect, useState } from "react";
import {
  Building2,
  Check,
  CheckCircle2,
  Copy,
  Loader2,
  Mail,
  Printer,
  ShieldCheck,
  X,
} from "lucide-react";
import {
  ClaimAuditResponse,
  DisputeDraftResponse,
  DisputeLanguage,
  draftDispute,
  formatINR,
  lookupIfsc,
} from "@/lib/api";

interface DisputeKitModalProps {
  open: boolean;
  onClose: () => void;
  audit: ClaimAuditResponse;
  useMock: boolean;
}

const LANGUAGES: Array<{ code: DisputeLanguage; label: string }> = [
  { code: "EN", label: "English" },
  { code: "HI", label: "हिन्दी (HI)" },
  { code: "MR", label: "मराठी (MR)" },
];

export function DisputeKitModal({
  open,
  onClose,
  audit,
  useMock,
}: DisputeKitModalProps) {
  const [language, setLanguage] = useState<DisputeLanguage>("EN");
  const [ifsc, setIfsc] = useState<string>("");
  const [ifscError, setIfscError] = useState<string | null>(null);
  const [ifscLoading, setIfscLoading] = useState(false);
  const [verifiedIfsc, setVerifiedIfsc] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState<DisputeDraftResponse | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!open) return;
    let active = true;
    setLoading(true);
    setError(null);
    draftDispute(
      {
        language,
        insurer_name: audit.insurer_name,
        plan_name: audit.plan_name,
        hospital_name: "Network Multi-Specialty Hospital",
        claim_reference_masked: "CLM-XXXX-4892",
        audit_summary: audit.summary,
        audited_items: audit.audited_items,
        cited_circulars: audit.cited_circulars,
        ifsc_code: verifiedIfsc,
      },
      useMock
    )
      .then((res) => {
        if (active) setDraft(res);
      })
      .catch((err) => {
        if (active)
          setError(err instanceof Error ? err.message : "Failed to draft dispute.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [open, language, audit, useMock, verifiedIfsc]);

  if (!open) return null;

  const handleCopy = async () => {
    if (!draft) return;
    const text = `Subject: ${draft.subject_line}\nTo: ${draft.gro_recipient_email}\n\n${draft.formal_appeal_letter}`;
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Clipboard permission denied — please select and copy manually.");
    }
  };

  const handleVerifyIfsc = async () => {
    const cleaned = ifsc.trim().toUpperCase();
    if (!cleaned) return;
    setIfscLoading(true);
    setIfscError(null);
    try {
      await lookupIfsc(cleaned, useMock);
      setVerifiedIfsc(cleaned);
    } catch (err) {
      setIfscError(err instanceof Error ? err.message : "IFSC lookup failed.");
      setVerifiedIfsc(null);
    } finally {
      setIfscLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="dispute-modal-title"
    >
      <div className="flex max-h-[92vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl">
        {/* Header */}
        <div className="no-print flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <h2
              id="dispute-modal-title"
              className="text-lg font-bold text-slate-900"
            >
              Multilingual GRO Dispute Kit
            </h2>
            <p className="text-xs text-slate-500">
              IRDAI-cited appeal draft locked to deterministic audit math
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Language Switcher & IFSC Lookup */}
        <div className="no-print flex flex-col gap-3 border-b border-slate-200 bg-slate-50 px-6 py-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1">
            {LANGUAGES.map((l) => (
              <button
                key={l.code}
                type="button"
                onClick={() => setLanguage(l.code)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  language === l.code
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                {l.label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2">
            <div className="relative flex items-center">
              <Building2 className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={ifsc}
                onChange={(e) => setIfsc(e.target.value.toUpperCase())}
                placeholder="Optional IFSC (e.g. HDFC0000240)"
                maxLength={11}
                className="w-52 rounded-lg border border-slate-300 bg-white py-1.5 pl-8 pr-2.5 text-xs font-mono uppercase text-slate-800 focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <button
              type="button"
              onClick={handleVerifyIfsc}
              disabled={ifscLoading || ifsc.trim().length < 11}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
            >
              {ifscLoading ? "Checking…" : "Attach NEFT"}
            </button>
          </div>
        </div>

        {ifscError && (
          <div className="no-print bg-rose-50 px-6 py-2 text-xs text-rose-700">
            {ifscError}
          </div>
        )}

        {/* Body (printable area) */}
        <div
          id="dispute-print-area"
          className="flex-1 space-y-5 overflow-y-auto px-6 py-5"
        >
          {loading ? (
            <div className="flex flex-col items-center justify-center py-16 text-slate-500">
              <Loader2 className="h-8 w-8 animate-spin text-indigo-600" />
              <p className="mt-3 text-sm font-medium">
                Drafting {language} GRO appeal &amp; locking rupee totals…
              </p>
            </div>
          ) : error ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
              {error}
            </div>
          ) : draft ? (
            <>
              {/* Locked Math Strip */}
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50/70 p-4">
                <div className="space-y-0.5">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-emerald-900">
                    <ShieldCheck className="h-4 w-4 text-emerald-600" />
                    Math Integrity Verified — All Rupee Figures Locked
                  </div>
                  <div className="text-xs text-emerald-800 tabular-nums">
                    Billed: <strong>{formatINR(draft.locked_financial_summary.total_billed ?? 0)}</strong> ·{" "}
                    TPA Paid: <strong>{formatINR(draft.locked_financial_summary.tpa_approved_amount ?? 0)}</strong> ·{" "}
                    Fair Payout: <strong>{formatINR(draft.locked_financial_summary.fair_approved_amount ?? 0)}</strong> ·{" "}
                    Demand: <strong>{formatINR(draft.locked_financial_summary.recoverable_amount ?? 0)}</strong>
                  </div>
                </div>
                <span className="rounded-full bg-white px-2.5 py-1 text-[11px] font-mono font-semibold text-emerald-800 border border-emerald-200">
                  To: {draft.gro_recipient_email}
                </span>
              </div>

              {/* Plain-Language Summary */}
              <div className="rounded-xl border border-indigo-100 bg-indigo-50/60 p-4">
                <div className="text-[11px] font-bold uppercase tracking-wider text-indigo-700">
                  Plain-Language Explanation ({draft.language})
                </div>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-800">
                  {draft.plain_language_explanation}
                </p>
              </div>

              {/* Formal Letter */}
              <div className="space-y-2">
                <div className="text-xs font-bold text-slate-700">
                  Subject: {draft.subject_line}
                </div>
                <pre className="whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-4 font-sans text-xs leading-relaxed text-slate-900 sm:text-sm">
                  {draft.formal_appeal_letter}
                </pre>
              </div>

              {/* Escalation Checklist */}
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-600">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  GRO → Bima Bharosa → Ombudsman Checklist
                </div>
                <ol className="mt-2.5 space-y-1.5 pl-5 text-xs text-slate-700 list-decimal">
                  {draft.escalation_checklist.map((step, i) => (
                    <li key={i}>{step}</li>
                  ))}
                </ol>
              </div>
            </>
          ) : null}
        </div>

        {/* Action Footer */}
        <div className="no-print flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-slate-50 px-6 py-4">
          <div className="text-[11px] text-slate-500">
            Generator: <code className="rounded bg-white px-1.5 py-0.5 border border-slate-200">{draft?.model_used ?? "—"}</code>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={!draft}
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-100 disabled:opacity-50"
            >
              {copied ? (
                <>
                  <Check className="h-3.5 w-3.5 text-emerald-600" />
                  Copied!
                </>
              ) : (
                <>
                  <Copy className="h-3.5 w-3.5" />
                  Copy Letter
                </>
              )}
            </button>
            <a
              href={draft?.mailto_url || "#"}
              className={`inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 ${
                !draft ? "pointer-events-none opacity-50" : ""
              }`}
            >
              <Mail className="h-3.5 w-3.5" />
              Open in Mail (`mailto:`)
            </a>
            <button
              type="button"
              disabled={!draft}
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Printer className="h-3.5 w-3.5" />
              Print / Save PDF
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
