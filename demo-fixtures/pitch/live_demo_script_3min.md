# Fair Claim — 3-Minute Live Demo Script

> **Backup Safety Net**: Keep a second browser tab ready at `http://localhost:3000/?mock=true`. It uses the exact same `contracts/api_examples.json` schemas and deterministic math engine offline.

## 0:00 – 0:30 | Hook & Upload (PII Redaction First)
1. Start on the **Upload** step (`http://localhost:3000`).
2. Say: *"Indian health insurance policies hide landmines inside fine print — and TPAs exploit them at discharge. Fair Claim turns any policy and bill into an IRDAI-grounded audit in 30 seconds."*
3. Point to the **PII-Redaction-First Guardrail** banner (names, phones, PAN, Aadhaar, policy IDs stripped locally before Gemini).
4. Click the **Star Health Gain** sample card *(or drag-and-drop `demo-fixtures/policies/star_health_gain_sample.pdf`)*.

## 0:30 – 1:10 | Policy X-Ray & Pre-Admission Room-Rent Simulator
1. Highlight the **5 PII Fields Redacted** badge, **SHA-256 Cache Hit** badge, and **High Risk (82/100)** score.
2. Point out the two May 29, 2024 Master Circular findings:
   - **60m Moratorium: Active** (64/60 months completed — non-disclosure rejections barred).
   - **PED Waiting Period: 48 months** (**Violates 36-month IRDAI statutory cap**).
3. Scroll to the **Pre-Admission Room-Rent Simulator** and drag the room-rent slider from `₹5,000` → `₹9,000`.
4. Watch the Recharts bar chart show the **44.44% proportionate cut** appearing instantly while **IRDAI Fair Payout** shields exempt items.

## 1:10 – 2:15 | ₹3.65L Bill Audit: ₹88,889 → ₹1,42,222
1. Click **Audit Hospital Bill** to open Step 3.
2. Walk through the anonymized ₹3,65,000 cardiac angioplasty bill:
   - TPA deducted **₹1,62,222** blanket across the entire bill, approving only **₹2,02,778**.
   - Show the green **`IRDAI Exempt`** badges on Stent/Implant (`₹48,889`), Pharmacy (`₹20,000`), Diagnostics (`₹12,000`), and ICU (`₹8,000`).
   - Hero recovery card reads **₹88,889** (`Fair Payout: ₹2,91,667`).
3. Flip the **Flat-Tariff Hospital (Clause 2(c))** toggle from **OFF → ON**.
4. Show Surgeon/OT, Doctor, and Nursing rows instantly light up with **`Flat-Tariff Protected`** badges — and the hero recovery card jumps to **₹1,42,222** (`Fair Payout: ₹3,45,000`).

## 2:15 – 3:00 | Multilingual GRO Dispute Kit (EN / HI / MR)
1. Click **Generate GRO Dispute Kit**.
2. Point out the **Math Integrity Verified** badge locking every rupee figure to Python's deterministic output (`₹3,65,000` / `₹2,02,778` / `₹3,45,000` / `₹1,42,222`).
3. Switch languages live: **English → हिन्दी (HI) → मराठी (MR)** so judges see native Devanagari appeal drafts citing `IRDAI/HLT/REG/CIR/151/06/2020` and `IRDAI/HLT/CIR/PRO/84/5/2024`.
4. Optionally enter `HDFC0000240` in the **IFSC** input for live bank-branch NEFT attachment, and close by pointing to **Copy**, **`mailto:`**, and **Print / Save PDF**.
