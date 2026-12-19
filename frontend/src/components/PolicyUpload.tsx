"use client";

import React, { useRef, useState } from "react";
import {
  FileText,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  AlertTriangle,
  CheckCircle2,
  ArrowRight,
  Loader2,
} from "lucide-react";
import { getSamplePolicyCards } from "@/lib/api";

interface PolicyUploadProps {
  onSelectSample: (sampleId: string) => void;
  onUploadFile: (file: File) => void;
  loading: boolean;
  error: string | null;
}

const TONE_STYLES = {
  rose: {
    badge: "bg-rose-50 text-rose-700 border-rose-200",
    ring: "hover:border-rose-300",
    icon: AlertTriangle,
    iconColor: "text-rose-600",
  },
  amber: {
    badge: "bg-amber-50 text-amber-700 border-amber-200",
    ring: "hover:border-amber-300",
    icon: FileText,
    iconColor: "text-amber-600",
  },
  emerald: {
    badge: "bg-emerald-50 text-emerald-700 border-emerald-200",
    ring: "hover:border-emerald-300",
    icon: CheckCircle2,
    iconColor: "text-emerald-600",
  },
};

export function PolicyUpload({
  onSelectSample,
  onUploadFile,
  loading,
  error,
}: PolicyUploadProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const samples = getSamplePolicyCards();

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) onUploadFile(file);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) onUploadFile(file);
  };

  return (
    <div className="space-y-8">
      {/* Hero Banner */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl space-y-3">
            <div className="inline-flex items-center gap-2 rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
              <Sparkles className="h-3.5 w-3.5" />
              Zero-Login IRDAI Policy X-Ray & Claim Auditor
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              Stop losing lakhs to hidden room-rent traps & illegal TPA cuts.
            </h1>
            <p className="text-sm leading-relaxed text-slate-600 sm:text-base">
              Upload your Indian health insurance policy schedule or test one of
              three real-world sample plans. We strip all personal PII before
              AI extraction, compute every rupee deterministically in Python,
              and cite exact IRDAI June 2020 &amp; May 29, 2024 rules.
            </p>
          </div>
          <div className="flex shrink-0 flex-col gap-2 rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 text-xs text-emerald-900">
            <div className="flex items-center gap-2 font-semibold">
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
              PII-Redaction-First Guardrail
            </div>
            <p className="max-w-[230px] leading-relaxed text-emerald-800">
              Names, phone numbers, PAN, Aadhaar, and policy IDs are stripped
              locally via regex before any text reaches Gemini.
            </p>
          </div>
        </div>

        {/* Drag-and-drop PDF dropzone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") inputRef.current?.click();
          }}
          className={`mt-6 flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 text-center transition ${
            dragging
              ? "border-indigo-500 bg-indigo-50/70"
              : "border-slate-300 bg-slate-50/70 hover:border-indigo-400 hover:bg-indigo-50/30"
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.txt"
            className="hidden"
            onChange={handleFileChange}
            disabled={loading}
          />
          {loading ? (
            <>
              <Loader2 className="h-10 w-10 animate-spin text-indigo-600" />
              <p className="mt-3 text-sm font-semibold text-slate-800">
                Redacting PII &amp; analyzing policy clauses…
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Evaluating room-rent caps, 60m moratorium, and 36m PED rules
              </p>
            </>
          ) : (
            <>
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-indigo-100 text-indigo-600">
                <UploadCloud className="h-6 w-6" />
              </div>
              <p className="mt-3 text-sm font-semibold text-slate-900">
                Drop your health insurance policy PDF here, or click to browse
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Supports selectable PDF schedules &amp; TXT fixtures (max 15 MB) — cached by SHA-256
              </p>
            </>
          )}
        </div>

        {error && (
          <div className="mt-4 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
            <span>{error}</span>
          </div>
        )}
      </div>

      {/* 3 One-Click Sample Policy Cards */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
            Or try a one-click sample Indian health policy
          </h2>
          <span className="text-xs text-slate-500">Instant X-Ray &amp; Audit</span>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          {samples.map((card) => {
            const tone = TONE_STYLES[card.tone];
            const Icon = tone.icon;
            return (
              <button
                key={card.id}
                type="button"
                disabled={loading}
                onClick={() => onSelectSample(card.id)}
                className={`group flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:-translate-y-0.5 hover:shadow-md disabled:opacity-60 ${tone.ring}`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Icon className={`h-5 w-5 ${tone.iconColor}`} />
                      <span className="text-xs font-medium text-slate-500">
                        {card.insurer}
                      </span>
                    </div>
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${tone.badge}`}
                    >
                      {card.riskBadge}
                    </span>
                  </div>
                  <h3 className="mt-3 text-lg font-bold text-slate-900">
                    {card.name}
                  </h3>
                  <dl className="mt-4 space-y-2 text-xs">
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-500">Sum Insured</dt>
                      <dd className="font-semibold text-slate-800 tabular-nums">
                        {card.si}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-500">Room-Rent Cap</dt>
                      <dd className="font-semibold text-slate-800">{card.roomCap}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-500">Tenure / Moratorium</dt>
                      <dd className="font-medium text-slate-700">{card.tenure}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-500">PED Wait</dt>
                      <dd className="font-medium text-slate-700">{card.ped}</dd>
                    </div>
                  </dl>
                </div>

                <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-3 text-xs font-semibold text-indigo-600">
                  <span>Run Policy X-Ray</span>
                  <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
