"use client";

import React, { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Sliders, AlertTriangle, ShieldCheck } from "lucide-react";
import { formatINR, runDeterministicAuditMirror } from "@/lib/api";

interface RoomRentSimulatorProps {
  sumInsured: number;
  roomRentCapPerDay: number | null;
  defaultActualRoomRent: number;
  defaultDays: number;
  defaultNonRoomBill: number;
  isFlatTariff: boolean;
  onFlatTariffChange: (value: boolean) => void;
}

export function RoomRentSimulator({
  sumInsured,
  roomRentCapPerDay,
  defaultActualRoomRent,
  defaultDays,
  defaultNonRoomBill,
  isFlatTariff,
  onFlatTariffChange,
}: RoomRentSimulatorProps) {
  const [actualRoomRent, setActualRoomRent] = useState<number>(
    defaultActualRoomRent
  );
  const [days, setDays] = useState<number>(defaultDays);
  const [nonRoomBill, setNonRoomBill] = useState<number>(defaultNonRoomBill);

  const sim = useMemo(() => {
    const roomTotal = actualRoomRent * days;
    // Matches canonical ₹3.65L breakdown ratio: 2,00,000 / 3,20,000 = 62.5% IRDAI exempt
    const exemptTotal = Math.round(nonRoomBill * 0.625);
    const ameTotal = Math.max(0, nonRoomBill - exemptTotal);

    return runDeterministicAuditMirror({
      insurer_name: "Simulation",
      plan_name: "Pre-Admission",
      sum_insured: sumInsured,
      room_rent_cap_per_day: roomRentCapPerDay,
      actual_room_rent_per_day: actualRoomRent,
      days_admitted: days,
      is_flat_tariff: isFlatTariff,
      copay_percent: 0,
      policy_tenure_months: 64,
      ped_waiting_months: 36,
      claim_rejected_for_non_disclosure: false,
      line_items: [
        {
          id: "sim-room",
          description: "Room Rent",
          category: "room_rent",
          billed_amount: roomTotal,
          tpa_deducted: null,
        },
        {
          id: "sim-ame",
          description: "Associate Medical Expenses",
          category: "surgeon_ot",
          billed_amount: ameTotal,
          tpa_deducted: null,
        },
        {
          id: "sim-exempt",
          description: "Implants, Drugs, Diagnostics & ICU",
          category: "implants",
          billed_amount: exemptTotal,
          tpa_deducted: null,
        },
      ],
    });
  }, [sumInsured, roomRentCapPerDay, actualRoomRent, days, nonRoomBill, isFlatTariff]);

  const s = sim.summary;
  const chartData = [
    { name: "Total Bill", amount: s.total_billed, fill: "#64748b" },
    { name: "Aggressive TPA", amount: s.tpa_approved_amount, fill: "#f43f5e" },
    { name: "IRDAI Fair Payout", amount: s.fair_approved_amount, fill: "#10b981" },
    { name: "Recoverable Cut", amount: s.recoverable_amount, fill: "#4f46e5" },
  ];

  const isExceedingCap =
    roomRentCapPerDay !== null && actualRoomRent > roomRentCapPerDay;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-indigo-600">
            <Sliders className="h-3.5 w-3.5" />
            Pre-Admission Room-Rent Simulator
          </div>
          <h3 className="mt-1 text-lg font-bold text-slate-900">
            See the proportionate deduction trap before admission
          </h3>
        </div>
        <label className="inline-flex cursor-pointer items-center gap-2.5 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-semibold text-slate-800">
          <input
            type="checkbox"
            checked={isFlatTariff}
            onChange={(e) => onFlatTariffChange(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
          />
          <span>Hospital uses Flat / Uniform Tariff</span>
        </label>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        {/* Controls */}
        <div className="space-y-5 lg:col-span-5">
          <div>
            <div className="flex items-center justify-between text-xs font-semibold">
              <span className="text-slate-700">Actual Room Tariff / Day</span>
              <span
                className={`tabular-nums ${
                  isExceedingCap ? "text-rose-600" : "text-emerald-700"
                }`}
              >
                {formatINR(actualRoomRent)}/day
              </span>
            </div>
            <input
              type="range"
              min={3000}
              max={18000}
              step={500}
              value={actualRoomRent}
              onChange={(e) => setActualRoomRent(Number(e.target.value))}
              className="mt-2 h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-indigo-600"
            />
            <div className="mt-1 flex justify-between text-[11px] text-slate-500 tabular-nums">
              <span>₹3,000</span>
              <span>
                Policy Cap:{" "}
                {roomRentCapPerDay ? formatINR(roomRentCapPerDay) : "No Cap"}
              </span>
              <span>₹18,000</span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-semibold text-slate-700">
                Stay Duration (Days)
              </label>
              <input
                type="number"
                min={1}
                max={30}
                value={days}
                onChange={(e) =>
                  setDays(Math.max(1, Math.min(30, Number(e.target.value) || 1)))
                }
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-900 tabular-nums focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">
                Non-Room Bill (₹)
              </label>
              <input
                type="number"
                min={50000}
                max={2000000}
                step={10000}
                value={nonRoomBill}
                onChange={(e) =>
                  setNonRoomBill(Math.max(0, Number(e.target.value) || 0))
                }
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-900 tabular-nums focus:border-indigo-500 focus:outline-none"
              />
            </div>
          </div>

          {/* Live Trap Summary */}
          <div
            className={`rounded-xl border p-4 text-xs ${
              isExceedingCap
                ? "border-rose-200 bg-rose-50 text-rose-900"
                : "border-emerald-200 bg-emerald-50 text-emerald-900"
            }`}
          >
            <div className="flex items-center gap-2 font-bold">
              {isExceedingCap ? (
                <>
                  <AlertTriangle className="h-4 w-4 text-rose-600" />
                  Proportionate Cut Triggered:{" "}
                  <span className="tabular-nums">
                    {s.proportionate_deduction_percent.toFixed(2)}%
                  </span>
                </>
              ) : (
                <>
                  <ShieldCheck className="h-4 w-4 text-emerald-600" />
                  Room Within Cap — Zero Proportionate Deduction
                </>
              )}
            </div>
            <div className="mt-2 grid grid-cols-2 gap-2 text-[11px]">
              <div>
                <div className="text-slate-600">Legitimate Out-of-Pocket</div>
                <div className="text-sm font-bold text-slate-900 tabular-nums">
                  {formatINR(s.total_permitted_deduction)}
                </div>
              </div>
              <div>
                <div className="text-slate-600">Illegal TPA Cut Protected</div>
                <div className="text-sm font-bold text-indigo-700 tabular-nums">
                  {formatINR(s.recoverable_amount)}
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Recharts Bar Visualization */}
        <div className="h-[250px] w-full rounded-xl border border-slate-100 bg-slate-50/70 p-3 lg:col-span-7">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={chartData}
              margin={{ top: 12, right: 12, left: 4, bottom: 4 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis
                dataKey="name"
                tick={{ fill: "#334155", fontSize: 11, fontWeight: 600 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                tickFormatter={(v) => `₹${Math.round(v / 1000)}k`}
                tick={{ fill: "#64748b", fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                formatter={(value: number) => [formatINR(value), "Amount"]}
                contentStyle={{
                  borderRadius: "10px",
                  border: "1px solid #e2e8f0",
                  fontSize: "12px",
                }}
              />
              <Bar dataKey="amount" radius={[8, 8, 0, 0]} maxBarSize={64}>
                {chartData.map((entry) => (
                  <Cell key={entry.name} fill={entry.fill} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
