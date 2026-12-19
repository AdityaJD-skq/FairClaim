"use client";

import React from "react";
import {
  AlertTriangle,
  Database,
  FileCheck2,
  Plus,
  RotateCcw,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import {
  BillCategory,
  BillLineItemInput,
  CATEGORY_LABELS,
  ClaimAuditResponse,
  formatINR,
} from "@/lib/api";

interface BillAuditTableProps {
  lineItems: BillLineItemInput[];
  audit: ClaimAuditResponse;
  roomRentCapPerDay: number | null;
  actualRoomRentPerDay: number;
  isFlatTariff: boolean;
  onChangeRoomCap: (cap: number | null) => void;
  onChangeActualRoom: (rent: number) => void;
  onToggleFlatTariff: (val: boolean) => void;
  onUpdateItem: (id: string, patch: Partial<BillLineItemInput>) => void;
  onAddItem: () => void;
  onRemoveItem: (id: string) => void;
  onResetDemoBill: () => void;
  onOpenDisputeKit: () => void;
}

const CATEGORIES = Object.keys(CATEGORY_LABELS) as BillCategory[];

export function BillAuditTable({
  lineItems,
  audit,
  roomRentCapPerDay,
  actualRoomRentPerDay,
  isFlatTariff,
  onChangeRoomCap,
  onChangeActualRoom,
  onToggleFlatTariff,
  onUpdateItem,
  onAddItem,
  onRemoveItem,
  onResetDemoBill,
  onOpenDisputeKit,
}: BillAuditTableProps) {
  const s = audit.summary;
  const auditedMap = new Map(audit.audited_items.map((a) => [a.id, a]));

  return (
    <div className="space-y-6">
      {/* Hero Recovery KPI Strip */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-medium text-slate-500">Total Hospital Bill</div>
          <div className="mt-1 text-2xl font-bold text-slate-900 tabular-nums">
            {formatINR(s.total_billed)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            Deduction Ratio: {s.proportionate_deduction_percent.toFixed(2)}%
          </div>
        </div>

        <div className="rounded-2xl border border-rose-200 bg-rose-50/60 p-5 shadow-sm">
          <div className="text-xs font-medium text-rose-700">TPA Approved Payout</div>
          <div className="mt-1 text-2xl font-bold text-rose-900 tabular-nums">
            {formatINR(s.tpa_approved_amount)}
          </div>
          <div className="mt-1 text-[11px] text-rose-700 tabular-nums">
            Deducted: {formatINR(s.total_tpa_deducted)}
          </div>
        </div>

        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/60 p-5 shadow-sm">
          <div className="text-xs font-medium text-emerald-700">
            IRDAI Fair Payout
          </div>
          <div className="mt-1 text-2xl font-bold text-emerald-900 tabular-nums">
            {formatINR(s.fair_approved_amount)}
          </div>
          <div className="mt-1 text-[11px] text-emerald-700 tabular-nums">
            Permitted Cut: {formatINR(s.total_permitted_deduction)}
          </div>
        </div>

        <div className="rounded-2xl border-2 border-indigo-500 bg-indigo-600 p-5 text-white shadow-md">
          <div className="flex items-center justify-between text-xs font-semibold text-indigo-100">
            <span>Recoverable Over-Deduction</span>
            {audit.cache_hit && <Database className="h-3.5 w-3.5 opacity-80" />}
          </div>
          <div className="mt-1 text-2xl font-extrabold tabular-nums">
            {formatINR(s.recoverable_amount)}
          </div>
          <div className="mt-1 text-[11px] text-indigo-100 tabular-nums">
            Exempt: {formatINR(s.exempt_category_recovery)}
            {s.flat_tariff_ame_recovery > 0
              ? ` + Flat AME: ${formatINR(s.flat_tariff_ame_recovery)}`
              : ""}
          </div>
        </div>
      </div>

      {/* Main Audit Card */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
        {/* Toolbar */}
        <div className="flex flex-col gap-4 border-b border-slate-200 p-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-1">
            <h3 className="text-lg font-bold text-slate-900">
              Line-Item Claim &amp; Bill Audit Engine
            </h3>
            <p className="text-xs text-slate-500">
              Edit billed amounts, categories, or TPA deductions below. All math runs deterministically with IRDAI June 2020 &amp; May 29, 2024 rules.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onResetDemoBill}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset ₹3.65L Fixture
            </button>
            <button
              type="button"
              onClick={onAddItem}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Row
            </button>
            <button
              type="button"
              onClick={onOpenDisputeKit}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700"
            >
              <FileCheck2 className="h-4 w-4" />
              Generate GRO Dispute Kit
            </button>
          </div>
        </div>

        {/* Tariff Parameters & Prominent Flat-Tariff Toggle */}
        <div className="flex flex-col gap-4 border-b border-slate-200 bg-slate-50/70 px-5 py-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-4 text-xs">
            <label className="flex items-center gap-2">
              <span className="font-semibold text-slate-600">Room Cap (₹/day):</span>
              <input
                type="number"
                value={roomRentCapPerDay ?? ""}
                placeholder="No cap"
                onChange={(e) => {
                  const val = e.target.value.trim();
                  onChangeRoomCap(val === "" ? null : Math.max(0, Number(val)));
                }}
                className="w-24 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-900 tabular-nums"
              />
            </label>
            <label className="flex items-center gap-2">
              <span className="font-semibold text-slate-600">Actual Room (₹/day):</span>
              <input
                type="number"
                value={actualRoomRentPerDay}
                onChange={(e) =>
                  onChangeActualRoom(Math.max(0, Number(e.target.value) || 0))
                }
                className="w-24 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-900 tabular-nums"
              />
            </label>
          </div>

          <button
            type="button"
            onClick={() => onToggleFlatTariff(!isFlatTariff)}
            className={`inline-flex items-center justify-between gap-3 rounded-xl border px-4 py-2 text-xs font-semibold transition ${
              isFlatTariff
                ? "border-indigo-500 bg-indigo-50 text-indigo-900 shadow-sm"
                : "border-slate-300 bg-white text-slate-700 hover:border-indigo-300"
            }`}
          >
            <span className="flex items-center gap-2">
              <ShieldCheck
                className={`h-4 w-4 ${
                  isFlatTariff ? "text-indigo-600" : "text-slate-400"
                }`}
              />
              Flat-Tariff Hospital (Clause 2(c))
            </span>
            <span
              className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                isFlatTariff
                  ? "bg-indigo-600 text-white"
                  : "bg-slate-200 text-slate-600"
              }`}
            >
              {isFlatTariff ? "ON" : "OFF"}
            </span>
          </button>
        </div>

        {/* Editable Line-Item Table */}
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th className="px-4 py-3">Line Item Description</th>
                <th className="px-3 py-3">Category</th>
                <th className="px-3 py-3 text-right">Billed (₹)</th>
                <th className="px-3 py-3 text-right">TPA Cut (₹)</th>
                <th className="px-3 py-3 text-right">Permitted (₹)</th>
                <th className="px-3 py-3 text-right">Recoverable (₹)</th>
                <th className="px-3 py-3">IRDAI Protection</th>
                <th className="px-3 py-3 text-center">Del</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {lineItems.map((item) => {
                const aud = auditedMap.get(item.id);
                const recoverable = aud?.recoverable_amount ?? 0;
                return (
                  <tr
                    key={item.id}
                    className={`transition hover:bg-slate-50/80 ${
                      recoverable > 0 ? "bg-emerald-50/20" : ""
                    }`}
                  >
                    <td className="px-4 py-2.5">
                      <input
                        type="text"
                        value={item.description}
                        onChange={(e) =>
                          onUpdateItem(item.id, { description: e.target.value })
                        }
                        className="w-full rounded border border-transparent bg-transparent px-1.5 py-1 text-xs font-medium text-slate-900 focus:border-indigo-300 focus:bg-white focus:outline-none"
                      />
                    </td>
                    <td className="px-3 py-2.5">
                      <select
                        value={item.category}
                        onChange={(e) =>
                          onUpdateItem(item.id, {
                            category: e.target.value as BillCategory,
                          })
                        }
                        className="rounded-md border border-slate-200 bg-white px-2 py-1 text-xs text-slate-800 focus:border-indigo-400 focus:outline-none"
                      >
                        {CATEGORIES.map((cat) => (
                          <option key={cat} value={cat}>
                            {CATEGORY_LABELS[cat]}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <input
                        type="number"
                        min={0}
                        value={item.billed_amount}
                        onChange={(e) =>
                          onUpdateItem(item.id, {
                            billed_amount: Math.max(0, Number(e.target.value) || 0),
                          })
                        }
                        className="w-24 rounded-md border border-slate-200 bg-white px-2 py-1 text-right font-semibold text-slate-900 tabular-nums focus:border-indigo-400 focus:outline-none"
                      />
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <input
                        type="number"
                        min={0}
                        value={item.tpa_deducted ?? aud?.tpa_deducted ?? 0}
                        onChange={(e) =>
                          onUpdateItem(item.id, {
                            tpa_deducted: Math.max(0, Number(e.target.value) || 0),
                          })
                        }
                        className="w-24 rounded-md border border-slate-200 bg-white px-2 py-1 text-right font-semibold text-rose-700 tabular-nums focus:border-indigo-400 focus:outline-none"
                      />
                    </td>
                    <td className="px-3 py-2.5 text-right font-medium text-slate-600 tabular-nums">
                      {formatINR(aud?.permitted_deduction ?? 0)}
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <span
                        className={`font-bold tabular-nums ${
                          recoverable > 0 ? "text-emerald-700" : "text-slate-400"
                        }`}
                      >
                        {formatINR(recoverable)}
                      </span>
                    </td>
                    <td className="px-3 py-2.5">
                      {aud?.is_irdai_exempt ? (
                        <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[10px] font-bold text-emerald-800 whitespace-nowrap">
                          <ShieldCheck className="h-3 w-3" />
                          IRDAI Exempt
                        </span>
                      ) : aud?.is_flat_tariff_protected ? (
                        <span className="inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-[10px] font-bold text-indigo-800 whitespace-nowrap">
                          <ShieldCheck className="h-3 w-3" />
                          Flat-Tariff Protected
                        </span>
                      ) : item.category === "non_payable" ? (
                        <span className="inline-flex rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-semibold text-slate-600 whitespace-nowrap">
                          List I Excluded
                        </span>
                      ) : (
                        <span className="text-[11px] text-slate-500">
                          Proportionate Allowed
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2.5 text-center">
                      <button
                        type="button"
                        onClick={() => onRemoveItem(item.id)}
                        disabled={lineItems.length <= 1}
                        className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-30"
                        title="Remove line item"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Regulatory Flags */}
        {audit.regulatory_flags.length > 0 && (
          <div className="space-y-2 border-t border-slate-200 bg-amber-50/60 p-4">
            <div className="flex items-center gap-1.5 text-xs font-bold text-amber-900">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              Regulatory Flags Detected
            </div>
            <ul className="space-y-1 pl-5 text-xs text-amber-900 list-disc">
              {audit.regulatory_flags.map((flag, idx) => (
                <li key={idx}>{flag}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
