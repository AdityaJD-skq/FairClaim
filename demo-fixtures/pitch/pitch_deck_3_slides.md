# Fair Claim — 3-Slide Pitch Outline

## Slide 1: The Hidden ₹1.42 Lakh Hospital Bill Trap
- **Problem**: Over 30 crore Indians hold retail/group health insurance, yet millions face sudden 35%–45% claim cuts at hospital discharge because of **room-rent proportionate deductions**.
- **Concrete Example**: On a ₹3,65,000 cardiac angioplasty bill with a ₹5,000/day room cap and a ₹9,000/day single room, TPAs routinely slash **₹1,62,222** across the entire bill — paying only **₹2,02,778**.
- **Regulatory Gap**: IRDAI's June 11, 2020 Circular (`IRDAI/HLT/REG/CIR/151/06/2020`) strictly bans proportionate deductions on **implants, pharmacy/drugs, diagnostics, and ICU** (and bans AME deductions at flat-tariff hospitals). IRDAI's May 29, 2024 Master Circular (`IRDAI/HLT/CIR/PRO/84/5/2024`) lowers the moratorium to **60 months** and caps PED waiting at **36 months**. Families shouldn't need a lawyer at the discharge desk.

## Slide 2: Architecture — AI Extraction, Deterministic Math, Zero PII Leakage
- **Guardrail 1 — PII Redaction First**: Pure regex strips names, phones, PAN, Aadhaar, and policy IDs locally before any document reaches Gemini.
- **Guardrail 2 — Deterministic Python Finance Math**: LLMs **never** calculate rupee amounts. Every proportionate ratio, rounding step (`Decimal` + `ROUND_HALF_UP`), exemption, moratorium, and flat-tariff recalculation runs deterministically in Python.
- **Guardrail 3 — Production Reliability**: `google-genai` Interactions API (`gemini-4-hydrogen` with automatic fallback to `gemini-3.8-flash`), SHA-256 Firestore caching for Free Tier RPM protection, and `?mock=true` contract-locked fallback.
- **Action Layer**: Multilingual GRO dispute kit in **English (`EN`)**, **Hindi (`HI`)**, and **Marathi (`MR`)** with locked financial verification, Razorpay IFSC bank lookup, `mailto:`, and print/PDF export.

## Slide 3: Impact, Go-To-Market & Demo Proof
- **Live Proof**:
  - Differential-tariff audit recovers **₹88,889** immediately (`₹2,02,778 → ₹2,91,667`).
  - One-click **Flat-Tariff Toggle** unlocks **₹1,42,222** (`₹2,02,778 → ₹3,45,000`).
  - Flags non-compliant **48-month PED** clauses and **60-month moratorium** protection in seconds.
- **Zero-Login Funnel**: Policyholders use Policy X-Ray pre-admission (free wedge) → Bill Audit at discharge → One-click GRO / Bima Bharosa / Ombudsman escalation kit.
- **Scale Path**: B2C freemium + hospital billing-desk SaaS + employer HR benefits integration across Tier 1/2/3 India in regional languages.
