"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  CheckCircle2,
  ClipboardCheck,
  FileSearch,
  Scale,
  ShieldCheck,
  Upload,
} from "lucide-react";
import {
  analyzePolicy,
  auditClaim,
  BillLineItemInput,
  ClaimAuditResponse,
  getDefault365kLineItems,
  PolicyAnalysisResponse,
  runDeterministicAuditMirror,
  shouldDefaultToMock,
} from "@/lib/api";
import { PolicyUpload } from "@/components/PolicyUpload";
import { PolicyXRay } from "@/components/PolicyXRay";
import { RoomRentSimulator } from "@/components/RoomRentSimulator";
import { BillAuditTable } from "@/components/BillAuditTable";
import { DisputeKitModal } from "@/components/DisputeKitModal";

type StepKey = "upload" | "xray" | "audit";

const STEPS: Array<{ key: StepKey; label: string; icon: typeof Upload }> = [
  { key: "upload", label: "Upload", icon: Upload },
  { key: "xray", label: "X-Ray", icon: FileSearch },
  { key: "audit", label: "Audit", icon: ClipboardCheck },
];

function FairClaimWorkbench() {
  const searchParams = useSearchParams();
  const mockParam = searchParams.get("mock");

  const [useMock, setUseMock] = useState<boolean>(mockParam === "true");
  const [step, setStep] = useState<StepKey>("upload");
  const [policyLoading, setPolicyLoading] = useState(false);
  const [policyError, setPolicyError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<PolicyAnalysisResponse | null>(null);

  // Claim audit workbench state initialized to canonical ₹3.65L cardiac bill fixture
  const [lineItems, setLineItems] = useState<BillLineItemInput[]>(() =>
    getDefault365kLineItems()
  );
  const [roomCap, setRoomCap] = useState<number | null>(5000);
  const [actualRoom, setActualRoom] = useState<number>(9000);
  const [isFlatTariff, setIsFlatTariff] = useState<boolean>(false);
  const [disputeOpen, setDisputeOpen] = useState<boolean>(false);

  const [audit, setAudit] = useState<ClaimAuditResponse>(() =>
    runDeterministicAuditMirror({
      insurer_name: "Star Health and Allied Insurance",
      plan_name: "Star Health Gain",
      sum_insured: 500000,
      room_rent_cap_per_day: 5000,
      actual_room_rent_per_day: 9000,
      days_admitted: 5,
      is_flat_tariff: false,
      copay_percent: 0,
      policy_tenure_months: 64,
      ped_waiting_months: 48,
      claim_rejected_for_non_disclosure: false,
      line_items: getDefault365kLineItems(),
    })
  );

  useEffect(() => {
    setUseMock(shouldDefaultToMock());
  }, [mockParam]);

  const recomputeAudit = useCallback(
    async (
      items: BillLineItemInput[],
      cap: number | null,
      actual: number,
      flat: boolean,
      pol: PolicyAnalysisResponse | null,
      mockFlag: boolean
    ) => {
      const payload = {
        insurer_name:
          pol?.policy_terms.insurer_name || "Star Health and Allied Insurance",
        plan_name: pol?.policy_terms.plan_name || "Star Health Gain",
        sum_insured: pol?.policy_terms.sum_insured || 500000,
        room_rent_cap_per_day: cap,
        actual_room_rent_per_day: actual,
        days_admitted: 5,
        is_flat_tariff: flat,
        copay_percent: pol?.policy_terms.copay_percent || 0,
        policy_tenure_months: pol?.policy_terms.policy_tenure_months || 64,
        ped_waiting_months: pol?.policy_terms.ped_waiting_months || 48,
        claim_rejected_for_non_disclosure: false,
        line_items: items,
      };

      // Instant deterministic mirror update keeps UI snappy with exact math
      setAudit(runDeterministicAuditMirror(payload));

      if (!mockFlag) {
        try {
          const backendRes = await auditClaim(payload, false);
          setAudit(backendRes);
        } catch {
          // Keep deterministic mirror result if backend is temporarily offline
        }
      }
    },
    []
  );

  useEffect(() => {
    recomputeAudit(lineItems, roomCap, actualRoom, isFlatTariff, analysis, useMock);
  }, [lineItems, roomCap, actualRoom, isFlatTariff, analysis, useMock, recomputeAudit]);

  const handleSelectSample = async (samplePolicyId: string) => {
    setPolicyLoading(true);
    setPolicyError(null);
    try {
      const res = await analyzePolicy({ samplePolicyId }, useMock);
      setAnalysis(res);
      setRoomCap(res.policy_terms.room_rent_cap_per_day);
      setActualRoom(res.room_rent_simulator_defaults.default_actual_room_rent);
      setStep("xray");
    } catch (err) {
      setPolicyError(
        err instanceof Error
          ? `${err.message}. Tip: toggle Demo Mock Mode (?mock=true) in the header if backend is not running.`
          : "Unable to analyze policy."
      );
    } finally {
      setPolicyLoading(false);
    }
  };

  const handleUploadFile = async (file: File) => {
    setPolicyLoading(true);
    setPolicyError(null);
    try {
      const res = await analyzePolicy({ file }, useMock);
      setAnalysis(res);
      setRoomCap(res.policy_terms.room_rent_cap_per_day);
      setActualRoom(res.room_rent_simulator_defaults.default_actual_room_rent);
      setStep("xray");
    } catch (err) {
      setPolicyError(
        err instanceof Error ? err.message : "Unable to process uploaded PDF."
      );
    } finally {
      setPolicyLoading(false);
    }
  };

  const handleUpdateItem = (id: string, patch: Partial<BillLineItemInput>) => {
    setLineItems((prev) =>
      prev.map((item) => (item.id === id ? { ...item, ...patch } : item))
    );
  };

  const handleAddItem = () => {
    const newId = `li-${Date.now()}`;
    setLineItems((prev) => [
      ...prev,
      {
        id: newId,
        description: "Additional Hospital Charge",
        category: "medicines_consumables",
        billed_amount: 10000,
        tpa_deducted: 4444,
      },
    ]);
  };

  const handleRemoveItem = (id: string) => {
    setLineItems((prev) => prev.filter((item) => item.id !== id));
  };

  const handleResetBill = () => {
    setLineItems(getDefault365kLineItems());
    setRoomCap(5000);
    setActualRoom(9000);
    setIsFlatTariff(false);
  };

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <button
            type="button"
            onClick={() => setStep("upload")}
            className="flex items-center gap-2.5 text-left"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
              <Scale className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-extrabold tracking-tight text-slate-900">
                Fair Claim
              </div>
              <div className="text-[11px] text-slate-500">
                IRDAI Health Insurance Audit Engine
              </div>
            </div>
          </button>

          {/* Stepper */}
          <nav className="flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 p-1">
            {STEPS.map((s, idx) => {
              const Icon = s.icon;
              const active = step === s.key;
              const disabled = s.key === "xray" && !analysis;
              return (
                <button
                  key={s.key}
                  type="button"
                  disabled={disabled}
                  onClick={() => setStep(s.key)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-40 ${
                    active
                      ? "bg-white text-indigo-700 shadow-sm"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-slate-200 text-[10px] font-bold text-slate-700">
                    {idx + 1}
                  </span>
                  <Icon className="h-3.5 w-3.5 hidden sm:inline" />
                  <span>{s.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Mock / Live Toggle */}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setUseMock((m) => !m)}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[11px] font-semibold transition ${
                useMock
                  ? "border-amber-300 bg-amber-50 text-amber-800"
                  : "border-emerald-300 bg-emerald-50 text-emerald-800"
              }`}
              title="Switch between Live Cloud Run backend and ?mock=true contract fixture fallback"
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  useMock ? "bg-amber-500" : "bg-emerald-500"
                }`}
              />
              {useMock ? "Demo Mock Mode" : "Live API Mode"}
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
        {step === "upload" && (
          <PolicyUpload
            onSelectSample={handleSelectSample}
            onUploadFile={handleUploadFile}
            loading={policyLoading}
            error={policyError}
          />
        )}

        {step === "xray" && analysis && (
          <div className="space-y-6">
            <PolicyXRay
              analysis={analysis}
              onProceedToAudit={() => setStep("audit")}
            />
            <RoomRentSimulator
              sumInsured={analysis.policy_terms.sum_insured}
              roomRentCapPerDay={roomCap}
              defaultActualRoomRent={
                analysis.room_rent_simulator_defaults.default_actual_room_rent
              }
              defaultDays={analysis.room_rent_simulator_defaults.default_days}
              defaultNonRoomBill={
                analysis.room_rent_simulator_defaults.default_non_room_bill
              }
              isFlatTariff={isFlatTariff}
              onFlatTariffChange={setIsFlatTariff}
            />
          </div>
        )}

        {step === "audit" && (
          <div className="space-y-6">
            <BillAuditTable
              lineItems={lineItems}
              audit={audit}
              roomRentCapPerDay={roomCap}
              actualRoomRentPerDay={actualRoom}
              isFlatTariff={isFlatTariff}
              onChangeRoomCap={setRoomCap}
              onChangeActualRoom={setActualRoom}
              onToggleFlatTariff={setIsFlatTariff}
              onUpdateItem={handleUpdateItem}
              onAddItem={handleAddItem}
              onRemoveItem={handleRemoveItem}
              onResetDemoBill={handleResetBill}
              onOpenDisputeKit={() => setDisputeOpen(true)}
            />
            <RoomRentSimulator
              sumInsured={analysis?.policy_terms.sum_insured ?? 500000}
              roomRentCapPerDay={roomCap}
              defaultActualRoomRent={actualRoom}
              defaultDays={5}
              defaultNonRoomBill={320000}
              isFlatTariff={isFlatTariff}
              onFlatTariffChange={setIsFlatTariff}
            />
          </div>
        )}
      </main>

      {/* Footer Guardrail Bar */}
      <footer className="mt-8 border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-4 text-xs text-slate-500 sm:px-6">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-emerald-600" />
            <span>
              Deterministic Python math engine · PII redacted pre-LLM · Zero medical advice
            </span>
          </div>
          <div className="flex items-center gap-1.5">
            <CheckCircle2 className="h-3.5 w-3.5 text-indigo-600" />
            <span>
              Grounded in IRDAI/HLT/REG/CIR/151/06/2020 &amp; IRDAI/HLT/CIR/PRO/84/5/2024
            </span>
          </div>
        </div>
      </footer>

      <DisputeKitModal
        open={disputeOpen}
        onClose={() => setDisputeOpen(false)}
        audit={audit}
        useMock={useMock}
      />
    </div>
  );
}

export default function Page() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
          Loading Fair Claim workbench…
        </div>
      }
    >
      <FairClaimWorkbench />
    </Suspense>
  );
}
