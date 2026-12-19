# FairClaim

**Decode Indian health insurance fine print, catch illegal TPA deductions with deterministic IRDAI math, and generate multilingual GRO dispute letters in under a minute.**

![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js 16](https://img.shields.io/badge/Frontend-Next.js%2016-000000?logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/Language-TypeScript-3178C6?logo=typescript&logoColor=white)
![Google Gemini](https://img.shields.io/badge/AI-Google%20Gemini-4285F4?logo=googlegemini&logoColor=white)
![IRDAI Compliant](https://img.shields.io/badge/Rules-IRDAI%202020%20%26%202024-10B981)
![Pytest](https://img.shields.io/badge/Tests-12%2F12%20Passing-22C55E?logo=pytest&logoColor=white)

> **Quick Answers:**
> 1. **What is FairClaim?** A zero-login web workbench that audits Indian health insurance policies and hospital bills against IRDAI rules and drafts Grievance Redressal Officer (GRO) appeal letters in English, Hindi, and Marathi.
> 2. **How does it work?** Personal details (names, phones, PAN, Aadhaar, policy IDs) are stripped locally before Gemini AI extracts policy clauses. All rupee math runs strictly in deterministic Python code (`Decimal` with `ROUND_HALF_UP`) — the LLM never calculates or alters rupee amounts.
> 3. **How do I run it?** Jump straight to the [step-by-step Installation Guide](#7-installation-guide).

---

## Table of Contents

- [1. Project Introduction](#1-project-introduction)
- [2. Website Overview](#2-website-overview)
- [3. Screenshots and Demo](#3-screenshots-and-demo)
- [4. Technology Stack](#4-technology-stack)
- [5. System Architecture](#5-system-architecture)
- [6. Project Folder Structure](#6-project-folder-structure)
- [7. Installation Guide](#7-installation-guide)
- [8. Docker Installation](#8-docker-installation)
- [9. API Documentation](#9-api-documentation)
- [10. Environment Variables and Security](#10-environment-variables-and-security)
- [11. Deployment Guide](#11-deployment-guide)
- [12. Troubleshooting](#12-troubleshooting)
- [13. Contribution Guide](#13-contribution-guide)
- [14. Roadmap](#14-roadmap)
- [15. License and Credits](#15-license-and-credits)

---

## 1. Project Introduction

### What problem does FairClaim solve?
Millions of Indian families discover a painful surprise at the hospital discharge desk: **proportionate room-rent deductions**. If a health insurance policy caps room rent at `₹5,000/day` and the patient stays in a `₹9,000/day` room, Third-Party Administrators (TPAs) frequently slash the **entire hospital bill** by `44.44%`.

On a real-world `₹3,65,000` cardiac angioplasty bill:
- The TPA deducts **`₹1,62,222`** across every line item and approves only **`₹2,02,778`**.
- Under **IRDAI Circular `IRDAI/HLT/REG/CIR/151/06/2020` (June 11, 2020)**, proportionate deductions are **prohibited** on implants/stents, pharmacy/medicines, diagnostics, and ICU charges — making **`₹88,889`** immediately recoverable.
- If the hospital charges a **flat/uniform tariff** across room categories (Clause 2(c)), Associate Medical Expenses (surgeon, OT, doctor, nursing) are also protected — raising recovery to **`₹1,42,222`**.

### Who is FairClaim for?
- **Policyholders and families** checking hidden clauses before admission or disputing unfair claim settlements after discharge.
- **Hospital billing desks** helping patients understand IRDAI-exempt categories and flat-tariff protections.
- **Insurance advisors, hackathon judges, and developers** looking for a transparent, rule-grounded InsurTech architecture.

### How AI improves the process — safely
- **What Gemini AI does:** Extracts structured policy terms from PII-redacted policy documents and drafts clear, polite, IRDAI-cited appeal prose in **English (`EN`)**, **Hindi (`HI`)**, and **Marathi (`MR`)**.
- **What Gemini AI never does:** It **never** computes, rounds, or invents rupee amounts, deduction ratios, or recovery totals. Every calculation is locked inside deterministic Python code (`backend/irdai_rule_engine.py`) and cross-verified inside every generated appeal letter (`math_integrity_verified`).

### What makes FairClaim different?
- **PII Redaction First:** Names, Indian mobile numbers, PAN, Aadhaar, policy/member/TPA IDs, and personal emails are stripped locally via regex **before** any text leaves the server for Gemini.
- **Contract Lock:** `contracts/irdai_rules.json`, `contracts/api_examples.json`, and `backend/schemas.py` act as the single source of truth shared across backend, AI, and frontend.
- **Rate-Limit & Demo Resilience:** Results are cached by SHA-256 hash (Firestore or in-memory fallback), Gemini calls use exponential backoff with automatic model fallback (`gemini-4-hydrogen` → `gemini-3.8-flash`), and the frontend supports `?mock=true` offline demos.
- **Zero-Login Privacy:** No account creation, no passwords, and no server-side interaction storage (`store=False` on Gemini calls).

---

## 2. Website Overview

FairClaim is a **zero-login, single-page 3-step workbench** (`Upload → X-Ray → Audit`) built in Next.js App Router (`frontend/src/app/page.tsx`). User registration, login, and admin dashboards are intentionally **not** implemented.

### Top Navigation Bar
- **Step Switcher:** Navigate between **1. Upload**, **2. X-Ray** (enabled after analyzing a policy), and **3. Audit**.
- **Live API / Demo Mock Mode Toggle:** Switch between the live FastAPI backend (`http://localhost:8000` or your configured Cloud Run URL) and deterministic Demo Mode (`?mock=true`, auto-enabled on `*.github.io` when no backend URL is set).

### Step 1 — Policy Upload & Sample Cards (`PolicyUpload.tsx`)
- **Drag-and-Drop Upload:** Accepts selectable `.pdf` or `.txt` policy schedules up to **15 MB**, displays a PII-redaction assurance banner, and sends files to `POST /api/v1/policy/analyze`.
- **One-Click Sample Policies:** Test instantly without uploading a file using three realistic Indian plans:
  1. **Star Health Gain** — `₹5,00,000` SI, `1%` (`₹5,000/day`) room cap, `64m` tenure (moratorium active), `48m` PED wait (exceeds `36m` IRDAI cap — **High Risk**).
  2. **Niva Bupa Health+** — `₹10,00,000` SI, `₹7,500/day` fixed room cap, `10%` co-pay, `42m` tenure, `36m` PED wait (**Moderate Risk**).
  3. **HDFC ERGO Optima Restore** — `₹10,00,000` SI, no room-rent cap, `72m` tenure (moratorium active), consumables covered (**Low Risk**).

### Step 2 — Policy X-Ray & Pre-Admission Simulator (`PolicyXRay.tsx`, `RoomRentSimulator.tsx`)
- **Risk Summary Header:** Displays insurer name, deterministic risk score (`0–100`) and grade, `SHA-256 Cache Hit` badge, `PII Fields Redacted` count, extractor model name, and truncated content hash.
- **4 KPI Cards:** Sum Insured, Daily Room-Rent Cap, **60-Month Moratorium Status** (May 29, 2024 Master Circular), and **36-Month PED Compliance Status**.
- **Clause Risk Cards:** Severity-coded cards (`critical`, `high`, `medium`, `low`) explaining impact, recommended action, and exact IRDAI circular citation.
- **Pre-Admission Room-Rent Simulator:** Interactive slider (`₹3,000`–`₹18,000/day`), stay duration input, non-room bill input, flat-tariff toggle, and a live **Recharts bar chart** comparing *Total Bill*, *Aggressive TPA Payout*, *IRDAI Fair Payout*, and *Recoverable Cut*.

### Step 3 — Claim & Bill Audit Workbench (`BillAuditTable.tsx`)
- **Hero Recovery KPIs:** Total Hospital Bill, TPA Approved Payout, IRDAI Fair Payout, and highlighted **Recoverable Over-Deduction**.
- **Pre-Loaded Anonymized `₹3,65,000` Cardiac Bill:** Ready to audit immediately (with a **Reset `₹3.65L` Fixture** button).
- **Editable Line-Item Table:** Edit descriptions, billed amounts, TPA deductions, and categories (`Room Rent`, `Surgeon & OT`, `Doctor & Anesthetist`, `Nursing & Services`, `Implants / Stents`, `Pharmacy / Drugs`, `Diagnostics & Labs`, `ICU / ICCU`, `List I Non-Payable`). Add or delete rows live.
- **Inline Protection Badges:** Displays **`IRDAI Exempt`** (emerald) on implants, pharmacy, diagnostics, and ICU; **`Flat-Tariff Protected`** (indigo) on Associate Medical Expenses when Flat-Tariff mode is on; and **`List I Excluded`** on non-payable items.
- **Flat-Tariff Hospital Toggle (Clause 2(c)):** Flipping **OFF → ON** on the default `₹3,65,000` bill instantly updates recovery from **`₹88,889` (`₹2,91,667` fair payout)** to **`₹1,42,222` (`₹3,45,000` fair payout)**.
- **Regulatory Flags Panel:** Lists illegal exempt deductions, flat-tariff violations, moratorium violations, and PED cap violations.

### Multilingual GRO Dispute Kit Modal (`DisputeKitModal.tsx`)
- **Language Switcher:** Live generation in **English (`EN`)**, **Hindi (`HI` / हिन्दी)**, and **Marathi (`MR` / मराठी)** with native Devanagari text.
- **Optional Razorpay IFSC Bank Lookup:** Enter an 11-character IFSC (e.g., `HDFC0000240`) to verify and embed NEFT refund bank branch details in the appeal letter.
- **Locked Math Integrity Strip:** Shows **`Math Integrity Verified`** along with immutable totals copied verbatim from the deterministic audit.
- **Plain-Language Summary, Formal Appeal Letter & Escalation Checklist:** Covers Level 1 (Insurer GRO, 15-day SLA) → Level 2 (IRDAI Bima Bharosa) → Level 3 (Insurance Ombudsman).
- **Export Actions:** **Copy Letter**, **Open in Mail (`mailto:`)** pre-addressed to the insurer's GRO email, and **Print / Save PDF** using clean print CSS (`@media print`).

---

## 3. Screenshots and Demo

### Deployment Status
- **GitHub Pages Workflow:** Configured in [`.github/workflows/deploy-pages.yml`](.github/workflows/deploy-pages.yml).
- **Planned Live URL:** `https://adityajd-skq.github.io/FairClaim/` *(becomes active after enabling **Settings → Pages → Build and deployment → Source: GitHub Actions** in the GitHub repository).*
- **Live Demo Script & Pitch Outline:** Available in [`demo-fixtures/pitch/live_demo_script_3min.md`](demo-fixtures/pitch/live_demo_script_3min.md) and [`demo-fixtures/pitch/pitch_deck_3_slides.md`](demo-fixtures/pitch/pitch_deck_3_slides.md).

### Screenshots (Pending Capture)
No screenshot image files are currently committed to the repository. Capture real screenshots while running locally and place them inside `docs/screenshots/`:

| Slot | Suggested File Path | What to Capture |
|---|---|---|
| 1. Policy Upload | `docs/screenshots/01-policy-upload.png` | Drag-and-drop PDF dropzone, PII banner, and 3 sample policy cards |
| 2. Policy X-Ray & Simulator | `docs/screenshots/02-policy-xray-simulator.png` | Star Health Gain risk score (`82/100`), moratorium/PED KPIs, and Recharts bar chart |
| 3. Bill Audit Table (`₹88,889` / `₹1,42,222`) | `docs/screenshots/03-bill-audit-table.png` | Editable `₹3,65,000` bill with `IRDAI Exempt` badges and Flat-Tariff toggle |
| 4. Multilingual GRO Dispute Kit | `docs/screenshots/04-dispute-kit-modal.png` | Modal open showing `Math Integrity Verified`, `EN`/`HI`/`MR` switcher, and appeal letter |

---

## 4. Technology Stack

Only technologies verified directly in the repository are listed below.

| Category | Technology | Purpose |
|---|---|---|
| **Frontend Framework** | Next.js `^16.5.3` (App Router) | Renders the zero-login web workbench and builds the static export for GitHub Pages. |
| **UI Library** | React `^19.0.0` | Powers interactive client components, state handoffs, and modal workflows. |
| **Programming Languages** | TypeScript `^5.7.3`, Python `3.12+` | Provides strict typing for the frontend and deterministic math/API logic for the backend. |
| **UI & Styling** | Tailwind CSS `^3.4.17`, PostCSS, Autoprefixer | Styles responsive cards, tables, badges, and print-ready dispute letter layouts. |
| **Data Visualization** | Recharts `^2.15.0` | Renders the interactive pre-admission room-rent comparison bar chart. |
| **Icons** | Lucide React `^0.475.0` | Supplies clean vector icons across navigation, badges, and action buttons. |
| **Backend Framework** | FastAPI `>=0.115.0`, Uvicorn `>=0.32.0` | Serves REST endpoints, automatic OpenAPI/Swagger docs, and CORS handling. |
| **Data Validation** | Pydantic v2 `>=2.10.0` | Enforces locked request/response schemas and Gemini structured JSON output contracts. |
| **File Uploads & PDF** | `python-multipart >=0.0.12`, `pypdf >=5.1.0` | Parses multipart PDF uploads and extracts selectable text locally in pure Python. |
| **Database / Cache** | Google Cloud Firestore `>=2.19.0` (+ in-memory fallback) | Caches policy analyses, claim audits, dispute drafts, and IFSC lookups by SHA-256 hash. |
| **Authentication** | Zero-login (no auth system) | Allows instant access with privacy handled via local regex PII redaction before AI calls. |
| **AI / LLM Integration** | `google-genai >=3.8.0` Interactions API | Extracts policy clauses and drafts `EN`/`HI`/`MR` appeals via `gemini-4-hydrogen` with `gemini-3.8-flash` fallback (`store=False`). |
| **External HTTP & APIs** | `httpx >=0.28.0`, Razorpay IFSC API | Performs cached bank-branch lookups with exponential backoff for NEFT refund instructions. |
| **Containerization** | Docker (`python:3.12-slim`) | Packages the FastAPI backend and `contracts/` directory for Google Cloud Run as a non-root user. |
| **CI/CD & Hosting** | GitHub Actions, GitHub Pages, Google Cloud Run (manual) | Automates `pytest` and static frontend deployment; Cloud Run config is ready for backend hosting. |
| **Testing & Dev Tools** | `pytest >=8.3.0`, `@next/swc-wasm-nodejs` | Verifies rule-engine math and endpoints; provides a WASM SWC fallback for restricted Windows environments. |

---

## 5. System Architecture

### How Components Work Together
1. **Contract Lock:** Three files stay tightly aligned: [`contracts/irdai_rules.json`](contracts/irdai_rules.json) (regulatory rulebook), [`contracts/api_examples.json`](contracts/api_examples.json) (fixtures and `?mock=true` fallback), and [`backend/schemas.py`](backend/schemas.py) (Pydantic v2 contract).
2. **PII-Redaction-First Extraction:** Uploaded PDFs are parsed locally with `pypdf`, stripped of personal identifiers by `backend/ai/pii_redactor.py`, hashed with SHA-256, and sent to Gemini Interactions API with `store=False`. If `GEMINI_API_KEY` is absent, a deterministic keyword parser runs seamlessly.
3. **100% Deterministic Finance Math:** `POST /api/v1/claim/audit` never invokes an LLM. `backend/irdai_rule_engine.py` uses Python's `decimal.Decimal` (`ROUND_HALF_UP`) so per-item totals always match summary totals to the exact rupee (`₹88,889` and `₹1,42,222`).
4. **Locked Multilingual Drafting:** `POST /api/v1/dispute/draft` passes immutable audit totals to Gemini (or native deterministic `EN`/`HI`/`MR` templates if offline), then verifies every locked rupee figure in the final letter before generating the `mailto:` URL.
5. **Dual-Mode Frontend:** In Live API Mode, the Next.js UI calls FastAPI (with an instant client-side deterministic mirror during slider drags/edits). On `*.github.io` without `NEXT_PUBLIC_API_BASE_URL` (or with `?mock=true`), it runs entirely against `contracts/api_examples.json` and the deterministic mirror.

```mermaid
flowchart TB
  User["Policyholder / Team Browser"]

  subgraph Frontend["Frontend (Next.js 16 + React 19 + Recharts)"]
    UI["3-Step Workbench: Upload, X-Ray, Audit & Dispute Modal"]
    Client["src/lib/api.ts (Live Fetch or ?mock=true Mirror)"]
    UI --> Client
  end

  subgraph Contracts["Shared Contracts (Single Source of Truth)"]
    Rules["contracts/irdai_rules.json"]
    Examples["contracts/api_examples.json"]
  end

  subgraph Backend["Backend (FastAPI — Local or Cloud Run)"]
    API["backend/main.py (/health, /api/v1/*)"]
    Schemas["backend/schemas.py (Pydantic v2)"]
    PII["ai/pii_redactor.py (Local Regex Redaction)"]
    Engine["irdai_rule_engine.py (Decimal Math Engine)"]
    Extractor["ai/gemini_extractor.py (Backoff + Fallback)"]
    Drafter["ai/dispute_drafter.py (EN/HI/MR + Math Lock)"]
    Cache["firestore_client.py (SHA-256 Cache + IFSC)"]

    API --> Schemas
    API --> Cache
    API --> PII
    PII --> Extractor
    API --> Engine
    API --> Drafter
    Drafter --> Engine
  end

  subgraph External["External Services"]
    Gemini["Google Gemini API (gemini-4-hydrogen / gemini-3.8-flash)"]
    Firestore["Google Cloud Firestore (Optional Native Mode)"]
    IFSC["Razorpay IFSC API (ifsc.razorpay.com)"]
  end

  User --> UI
  Client -->|"HTTPS JSON / Multipart"| API
  Client -.->|"Offline / Demo Mode"| Examples
  Engine --> Rules
  Extractor -->|"Redacted Text (store=False)"| Gemini
  Drafter -->|"Locked Figures (store=False)"| Gemini
  Cache -->|"FIRESTORE_ENABLED=true"| Firestore
  Cache -->|"HTTPS GET"| IFSC
```

---

## 6. Project Folder Structure

Generated/ignored directories (`node_modules/`, `.next/`, `out/`, `.venv/`, `.git/`, `__pycache__/`, `.pytest_cache/`) are omitted for readability.

```text
FairClaim/
├── .github/
│   └── workflows/
│       └── deploy-pages.yml          # CI: pytest + Next.js static export to GitHub Pages
├── contracts/
│   ├── irdai_rules.json              # Static IRDAI June 2020 & May 29, 2024 rules + GRO emails
│   └── api_examples.json             # Canonical request/response fixtures & ?mock=true data
├── backend/
│   ├── ai/
│   │   ├── __init__.py
│   │   ├── pii_redactor.py           # Local regex stripping for Name, Phone, PAN, Aadhaar, IDs
│   │   ├── gemini_extractor.py       # pypdf extraction + Gemini Interactions API + offline parser
│   │   └── dispute_drafter.py        # EN/HI/MR GRO appeal generator + rupee math lock
│   ├── tests/
│   │   └── test_rule_engine.py       # 12 pytest checks (₹88,889, ₹1,42,222, PII, API, cache)
│   ├── main.py                       # FastAPI app, CORS, and all 5 HTTP routes
│   ├── schemas.py                    # Canonical Pydantic v2 models
│   ├── irdai_rule_engine.py          # Pure Decimal IRDAI rule engine
│   ├── firestore_client.py           # SHA-256 Firestore/in-memory cache + Razorpay IFSC lookup
│   ├── Dockerfile                    # Cloud Run container (python:3.12-slim, port 8080)
│   └── requirements.txt              # Python backend dependencies
├── frontend/
│   ├── scripts/
│   │   └── run-next.mjs              # Launches Next.js (auto-enables WASM SWC on Windows)
│   ├── src/
│   │   ├── app/
│   │   │   ├── globals.css           # Tailwind base + tabular-nums + @media print rules
│   │   │   ├── layout.tsx            # Root HTML layout and SEO metadata
│   │   │   └── page.tsx              # Zero-login 3-step workbench + Live/Mock state
│   │   ├── components/
│   │   │   ├── PolicyUpload.tsx      # Drag-and-drop PDF uploader + 3 sample policy cards
│   │   │   ├── PolicyXRay.tsx        # Risk score, KPI cards, and clause risk breakdown
│   │   │   ├── RoomRentSimulator.tsx # Interactive room-rent slider + Recharts bar chart
│   │   │   ├── BillAuditTable.tsx    # Editable bill table + IRDAI Exempt & Flat-Tariff toggle
│   │   │   └── DisputeKitModal.tsx   # EN/HI/MR modal with IFSC, Copy, mailto:, Print/PDF
│   │   └── lib/
│   │       └── api.ts                # TypeScript interfaces, API client, deterministic mirror
│   ├── next.config.mjs               # Conditional GitHub Pages static export config
│   ├── package.json                  # Frontend scripts & dependencies
│   ├── package-lock.json             # Locked npm dependency graph
│   ├── postcss.config.mjs
│   ├── tailwind.config.ts
│   └── tsconfig.json
├── demo-fixtures/
│   ├── policies/                     # 3 JSON policy specs + 3 selectable PDFs with synthetic PII
│   ├── bills/                        # Anonymized ₹3.65L cardiac bill (JSON/PDF) + scenarios
│   └── pitch/                        # 3-slide pitch outline + 3-minute live demo script
├── .env.example                      # Safe placeholder environment variables template
├── .dockerignore                     # Excludes frontend, venvs, and secrets from Docker builds
├── .gitignore                        # Excludes .env, keys, venvs, node_modules, build outputs
└── README.md                         # Project documentation (this file)
```

---

## 7. Installation Guide

Follow these steps to run **FairClaim** on your own computer. No paid accounts or API keys are required to try the full app locally.

### Prerequisites
| Tool | Recommended Version | Required? | Purpose |
|---|---|---|---|
| **Git** | Any recent version | Yes | Clone the repository |
| **Python** | `3.12+` | Yes (for backend) | Runs FastAPI, deterministic rule engine, and `pytest` |
| **Node.js** | `20+` or `22+` LTS | Yes (for frontend) | Runs Next.js 16 dev server and builds |
| **npm** | Included with Node.js | Yes | Installs frontend packages |
| **Docker Desktop** | Latest | Optional | Only needed to build/run the backend container |
| **Google Cloud CLI (`gcloud`)** | Latest | Optional | Only needed for Cloud Run deployment or Firestore ADC |

Check your installed versions:
```bash
git --version
python --version   # or python3 --version on macOS/Linux
node --version
npm --version      # use npm.cmd on Windows PowerShell if scripts are blocked
```

### Step 1: Clone the Repository
```bash
git clone https://github.com/AdityaJD-skq/FairClaim.git
```

### Step 2: Enter the Project Directory
```bash
cd FairClaim
```

### Step 3: Install Dependencies

#### A. Backend (Python virtual environment)

**Windows (PowerShell):**
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```
> **Note for Windows users:** Using `python.exe -m pip` avoids Windows Application Control policies that sometimes block `pip.exe`.

**macOS / Linux:**
```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt
```

#### B. Frontend (Next.js)

**Windows (PowerShell):**
```powershell
cd frontend
npm.cmd install
cd ..
```
*(Use `npm install` on macOS/Linux or Command Prompt.)*

### Step 4: Configure Environment Variables
Copy the safe template file to create your local env files:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

If you want to override the frontend backend URL, create `frontend/.env.local` containing:
```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

| Variable | Purpose | Required? | Where to Obtain / Default |
|---|---|---|---|
| `GEMINI_API_KEY` | Authenticates live Gemini Interactions API calls | Optional locally | [Google AI Studio API Keys](https://aistudio.google.com/apikey) |
| `GOOGLE_API_KEY` | Alternate key name checked if `GEMINI_API_KEY` is unset | Optional | Same as above |
| `GEMINI_PRIMARY_MODEL` | Primary structured-output Gemini model | No | Default: `gemini-4-hydrogen` |
| `GEMINI_FALLBACK_MODEL` | Automatic fallback model on HTTP 429 / quota errors | No | Default: `gemini-3.8-flash` |
| `FIRESTORE_ENABLED` | Set `true` to persist SHA-256 cache in Firestore | No | Default: `false` (in-memory cache) |
| `GCP_PROJECT_ID` | Google Cloud project ID for Firestore | Only if `FIRESTORE_ENABLED=true` | Google Cloud Console dashboard |
| `FIRESTORE_DATABASE` | Firestore database name | No | Default: `(default)` |
| `IRDAI_RULES_PATH` | Override path to `contracts/irdai_rules.json` | No | Auto-detected from repo layout |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins for frontend | No | Default: `http://localhost:3000,http://127.0.0.1:3000` |
| `PORT` | HTTP port for backend container | No | Default: `8080` (Cloud Run) |
| `NEXT_PUBLIC_API_BASE_URL` | Public backend URL called by Next.js | No | Default: `http://localhost:8000` |
| `GITHUB_PAGES` | Enables static export (`output: "export"`) | No | Set automatically in CI |
| `NEXT_PUBLIC_BASE_PATH` | Subpath prefix for static export | No | Default: `/FairClaim` when `GITHUB_PAGES=true` |
| `NEXT_DISABLE_SWC_WASM` | Set `1` to disable Windows WASM SWC loader | No | Unset (auto-handled on Windows) |

### Step 5: Configure Google Gemini API (Optional for Local Testing)
FairClaim works out of the box **without** a Gemini API key using built-in deterministic offline extraction and `EN`/`HI`/`MR` legal templates. To enable live Gemini AI:
1. Open [Google AI Studio — Get API Key](https://aistudio.google.com/apikey) and sign in with your Google account.
2. Click **Create API key** and copy the generated key.
3. Paste it into your local `.env` (or export it in your terminal — **never** commit it):
   ```powershell
   # Windows PowerShell (current session)
   $env:GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
   ```
   ```bash
   # macOS / Linux (current session)
   export GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
   ```
4. Reference documentation: [Gemini API Docs](https://ai.google.dev/gemini-api/docs) and [Interactions API Guide](https://aistudio.google.com/docs/interactions-overview.md).

### Step 6: Configure the Database (Optional Firestore)
- **Local default (zero setup):** With `FIRESTORE_ENABLED=false`, `backend/firestore_client.py` uses a thread-safe **in-memory SHA-256 cache**. No database installation is required.
- **Google Cloud Firestore (optional):**
  1. Create a Google Cloud project and enable **Firestore Native Mode** (`(default)` database).
  2. Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) and authenticate locally:
     ```bash
     gcloud auth application-default login
     ```
  3. Set `FIRESTORE_ENABLED=true` and `GCP_PROJECT_ID=<your-project-id>`.

### Step 7: Run the Application Locally
Open **two terminal windows** in the `FairClaim/` folder.

**Terminal 1 — Backend (FastAPI on port `8000`):**
```powershell
# Windows PowerShell
backend\.venv\Scripts\python.exe -m uvicorn main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```
```bash
# macOS / Linux (with backend/.venv activated)
uvicorn main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — Frontend (Next.js on port `3000`):**
```powershell
# Windows PowerShell
cd frontend
npm.cmd run dev
```
```bash
# macOS / Linux
cd frontend
npm run dev
```

Open these URLs in your browser:
- **Main App (Live API Mode):** [http://localhost:3000](http://localhost:3000)
- **Main App (Offline Demo Mode):** [http://localhost:3000/?mock=true](http://localhost:3000/?mock=true)
- **Interactive Swagger API Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Backend Health Check:** [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

### Step 8: Verify Installation
1. **Run automated backend tests:**
   ```powershell
   # Windows PowerShell
   backend\.venv\Scripts\python.exe -m pytest -v backend\tests\test_rule_engine.py
   ```
   Expected result:
   ```text
   12 passed in ~1.6s
   ```
2. **Check the backend health endpoint:**
   ```bash
   curl http://127.0.0.1:8000/health
   ```
   Expected JSON:
   ```json
   {
     "status": "ok",
     "service": "fair-claim-backend",
     "firestore_enabled": false,
     "gemini_configured": false,
     "primary_model": "gemini-4-hydrogen",
     "fallback_model": "gemini-3.8-flash"
   }
   ```
   *(If you exported `GEMINI_API_KEY`, `"gemini_configured"` will be `true`.)*
3. **Walk through the UI flow:**
   - Click **Star Health Gain** (or drag-and-drop `demo-fixtures/policies/star_health_gain_sample.pdf`) → confirm **Policy X-Ray** shows `₹5,000/day` cap, `60m Moratorium Active`, and `48m` PED violation.
   - Click **Audit Hospital Bill** → confirm **Recoverable Over-Deduction** equals **`₹88,889`**.
   - Toggle **Flat-Tariff Hospital (Clause 2(c))** to **ON** → confirm recovery jumps to **`₹1,42,222`**.
   - Click **Generate GRO Dispute Kit** → switch **English → हिन्दी → मराठी** and confirm **Math Integrity Verified**.

---

## 8. Docker Installation

A production-ready container definition is provided for the backend at [`backend/Dockerfile`](backend/Dockerfile). Docker Compose (`docker-compose.yml`) is not configured in this repository.

> **Important:** Always run `docker build` from the **repository root** (`FairClaim/`), because the Dockerfile copies both `contracts/` and `backend/`.

1. **Start Docker Desktop** and wait until the Docker engine reports *Running*.
2. **Build the backend image:**
   ```bash
   docker build -f backend/Dockerfile -t fair-claim-backend .
   ```
3. **Run the container** (offline fallback mode, no API key needed):
   ```bash
   docker run --name fair-claim-api -p 8080:8080 fair-claim-backend
   ```
   Or with a Gemini API key and custom CORS origin:
   ```bash
   docker run --name fair-claim-api -p 8080:8080 \
     -e GEMINI_API_KEY="YOUR_GEMINI_API_KEY" \
     -e ALLOWED_ORIGINS="http://localhost:3000" \
     fair-claim-backend
   ```
4. **Verify:** Visit `http://localhost:8080/health` or `http://localhost:8080/docs`.
5. **Stop and remove the container:**
   ```bash
   docker ps
   docker stop fair-claim-api
   docker rm fair-claim-api
   ```
6. **Common Docker errors:**
   - *`Cannot connect to the Docker daemon`:* Open Docker Desktop and wait for startup.
   - *`COPY failed: contracts/`:* Make sure your terminal is in the repository root (`FairClaim/`) and not inside `backend/`.
   - *`port is already allocated`:* Run with `-p 8081:8080` or stop the conflicting process.

---

## 9. API Documentation

All backend routes are defined in [`backend/main.py`](backend/main.py) with Pydantic v2 schemas in [`backend/schemas.py`](backend/schemas.py). **Authentication is not required** (`None`).

| Method | Endpoint | Description | Required Input | Auth |
|---|---|---|---|---|
| `GET` | `/health` | Service status, cache mode, Gemini config & model names | None | None |
| `POST` | `/api/v1/policy/analyze` | Redacts PII, extracts policy terms, scores clause risks, checks 60m moratorium & 36m PED | One of: `file` (PDF/TXT multipart, max 15 MB), `policy_text`, or `sample_policy_id` | None |
| `POST` | `/api/v1/claim/audit` | Runs 100% deterministic IRDAI June 2020 & May 29, 2024 hospital bill audit | JSON body with `line_items` (min 1 item) | None |
| `POST` | `/api/v1/dispute/draft` | Drafts `EN` / `HI` / `MR` GRO appeal kit with locked rupee verification & `mailto:` URI | JSON body with `language`, `insurer_name`, `plan_name`, `audit_summary`, `audited_items` | None |
| `GET` | `/api/v1/utils/ifsc/{ifsc}` | Cached Razorpay IFSC bank-branch lookup | Path param `ifsc` (11 chars, e.g. `HDFC0000240`) | None |

<details>
<summary><strong>Example: <code>POST /api/v1/policy/analyze</code></strong></summary>

Request (`application/json`):
```json
{
  "sample_policy_id": "star_health_gain"
}
```
Response (`200 OK`, abbreviated — full fixture in [`contracts/api_examples.json`](contracts/api_examples.json)):
```json
{
  "policy_id": "star_health_gain",
  "content_hash": "<sha256>",
  "cache_hit": false,
  "model_used": "sample-fixture-deterministic",
  "pii_redaction_summary": {
    "total_redacted": 5,
    "counts_by_type": { "NAME": 1, "PHONE": 1, "PAN": 1, "AADHAAR": 1, "POLICY_ID": 1 },
    "redacted_fields": ["NAME", "PHONE", "PAN", "AADHAAR", "POLICY_ID"]
  },
  "policy_terms": {
    "insurer_name": "Star Health and Allied Insurance",
    "plan_name": "Star Health Gain",
    "sum_insured": 500000,
    "room_rent_limit_type": "percent_of_si",
    "room_rent_limit_percent": 1.0,
    "room_rent_cap_per_day": 5000,
    "ped_waiting_months": 48,
    "policy_tenure_months": 64,
    "gro_email": "gro@starhealth.in"
  },
  "risk_score": 82,
  "risk_grade": "High Risk",
  "moratorium_status": { "is_protected": true, "months_completed": 64, "months_remaining": 0 },
  "ped_compliance": { "declared_months": 48, "irdai_max_months": 36, "is_violation": true }
}
```
</details>

<details>
<summary><strong>Example: <code>POST /api/v1/claim/audit</code> (₹88,889 Differential / ₹1,42,222 Flat-Tariff)</strong></summary>

Request (`application/json`):
```json
{
  "insurer_name": "Star Health and Allied Insurance",
  "plan_name": "Star Health Gain",
  "sum_insured": 500000,
  "room_rent_cap_per_day": 5000,
  "actual_room_rent_per_day": 9000,
  "days_admitted": 5,
  "is_flat_tariff": false,
  "copay_percent": 0.0,
  "policy_tenure_months": 64,
  "ped_waiting_months": 48,
  "claim_rejected_for_non_disclosure": false,
  "line_items": [
    { "id": "li-room", "description": "Single AC Room Rent (5 days @ ₹9,000/day)", "category": "room_rent", "billed_amount": 45000, "tpa_deducted": 20000 },
    { "id": "li-surgeon", "description": "Interventional Cardiologist & Cath-Lab OT Charges", "category": "surgeon_ot", "billed_amount": 66000, "tpa_deducted": 29333 },
    { "id": "li-doctor", "description": "Anesthetist & Daily Specialist Consultations", "category": "doctor_consultation", "billed_amount": 36000, "tpa_deducted": 16000 },
    { "id": "li-nursing", "description": "Nursing Care & In-Patient Hospital Services", "category": "nursing_hospital_services", "billed_amount": 18000, "tpa_deducted": 8000 },
    { "id": "li-stent", "description": "Drug-Eluting Coronary Stent (MRP Implant Invoice)", "category": "implants", "billed_amount": 110000, "tpa_deducted": 48889 },
    { "id": "li-pharmacy", "description": "Pharmacy, Cardiac Drugs & Essential Medicines (MRP)", "category": "medicines_consumables", "billed_amount": 45000, "tpa_deducted": 20000 },
    { "id": "li-diag", "description": "Coronary Angiography Diagnostics, Echo & Pathology", "category": "diagnostics", "billed_amount": 27000, "tpa_deducted": 12000 },
    { "id": "li-icu", "description": "ICCU Monitoring Stay (1 day @ ₹18,000/day)", "category": "icu", "billed_amount": 18000, "tpa_deducted": 8000 }
  ]
}
```
Response summary (`is_flat_tariff: false`):
```json
{
  "total_billed": 365000,
  "total_tpa_deducted": 162222,
  "tpa_approved_amount": 202778,
  "total_permitted_deduction": 73333,
  "fair_approved_amount": 291667,
  "recoverable_amount": 88889,
  "exempt_category_recovery": 88889,
  "flat_tariff_ame_recovery": 0,
  "room_rent_excess_deduction": 20000,
  "copay_deduction": 0,
  "entitlement_ratio": 0.5556,
  "proportionate_deduction_percent": 44.44,
  "is_flat_tariff": false
}
```
Setting `"is_flat_tariff": true` returns `"total_permitted_deduction": 20000`, `"fair_approved_amount": 345000`, `"flat_tariff_ame_recovery": 53333`, and `"recoverable_amount": 142222`.
</details>

<details>
<summary><strong>Example: <code>POST /api/v1/dispute/draft</code> &amp; <code>GET /api/v1/utils/ifsc/{ifsc}</code></strong></summary>

`POST /api/v1/dispute/draft` accepts:
```json
{
  "language": "EN",
  "insurer_name": "Star Health and Allied Insurance",
  "plan_name": "Star Health Gain",
  "hospital_name": "Network Multi-Specialty Hospital",
  "claim_reference_masked": "CLM-XXXX-4892",
  "audit_summary": { "...": "copy summary object from /api/v1/claim/audit" },
  "audited_items": [ "...copy audited_items array from /api/v1/claim/audit..." ],
  "cited_circulars": ["IRDAI/HLT/REG/CIR/151/06/2020", "IRDAI/HLT/CIR/PRO/84/5/2024"],
  "ifsc_code": "HDFC0000240"
}
```
Returns `subject_line`, `gro_recipient_email`, `plain_language_explanation`, `formal_appeal_letter`, `escalation_checklist`, `locked_financial_summary`, `math_integrity_verified`, optional `bank_details`, and `mailto_url`.

`GET /api/v1/utils/ifsc/HDFC0000240` returns:
```json
{
  "ifsc": "HDFC0000240",
  "bank": "HDFC Bank",
  "branch": "SANDOZ HOUSE - WORLI",
  "city": "MUMBAI",
  "state": "MAHARASHTRA",
  "address": "..."
}
```
</details>

---

## 10. Environment Variables and Security

### Public vs. Secret Classification
| Visibility | Variables | Notes |
|---|---|---|
| **Secret (Never expose or commit)** | `GEMINI_API_KEY`, `GOOGLE_API_KEY`, GCP service account JSON keys | Store only in local `.env` or Google Cloud Secret Manager |
| **Server-side config (non-secret)** | `GEMINI_PRIMARY_MODEL`, `GEMINI_FALLBACK_MODEL`, `FIRESTORE_ENABLED`, `GCP_PROJECT_ID`, `FIRESTORE_DATABASE`, `IRDAI_RULES_PATH`, `ALLOWED_ORIGINS`, `PORT` | Safe in Cloud Run environment variables |
| **Public (browser-visible)** | `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_BASE_PATH` | Embedded into frontend JavaScript at build time; never put secrets in `NEXT_PUBLIC_*` |

### Security Hygiene Guardrails
- **Never commit `.env` files:** `.gitignore` and `.dockerignore` explicitly block `.env`, `.env.*`, `*.pem`, `*.key`, `*service-account*.json`, and `*credentials*.json`.
- **PII Redaction First:** Uploaded PDFs are never sent raw to Gemini. Only selectable text processed through `backend/ai/pii_redactor.py` reaches the model, with `store=False` enabled on every Gemini Interactions API call.
- **No Unredacted Scanned PDFs:** Image-only PDFs with no selectable text are rejected with HTTP `422` rather than bypassing local PII redaction.
- **If a secret is accidentally exposed:**
  1. **Gemini API Key:** Revoke/delete it immediately in [Google AI Studio](https://aistudio.google.com/apikey), generate a new key, and update your local `.env` / Secret Manager secret.
  2. **GCP Service Account Key:** Disable and delete the compromised key in *IAM & Admin → Service Accounts → Keys* and rotate it.
  3. Remove it from Git history (e.g., `git filter-repo` or BFG) and force-push only if coordinated with collaborators.

---

## 11. Deployment Guide

### Frontend — GitHub Pages (Configured)
Automated by [`.github/workflows/deploy-pages.yml`](.github/workflows/deploy-pages.yml) on every push to `main`:
1. Runs `pytest -v backend/tests/test_rule_engine.py` on Python `3.12`.
2. Builds `frontend/out` with `GITHUB_PAGES=true` and `NEXT_PUBLIC_BASE_PATH=/FairClaim` on Node.js `22`.
3. Publishes `frontend/out` (with `.nojekyll`) to GitHub Pages.

**One-time setup required in GitHub:**
1. Open **Settings → Pages** in the repository.
2. Under **Build and deployment → Source**, choose **GitHub Actions**.
3. Wait for the **Actions** tab workflow to turn green. Your team can then open **`https://adityajd-skq.github.io/FairClaim/`** (runs in deterministic Demo Mode automatically until a backend URL is connected).

### Backend — Google Cloud Run (Pending Manual GCP Setup)
Cloud Run deployment is containerized via [`backend/Dockerfile`](backend/Dockerfile), but has not yet been deployed to a live GCP project.

1. **Create a GCP project & enable billing** in the [Google Cloud Console](https://console.cloud.google.com/).
2. **Enable required APIs:**
   ```bash
   gcloud services enable \
     run.googleapis.com \
     artifactregistry.googleapis.com \
     cloudbuild.googleapis.com \
     firestore.googleapis.com \
     secretmanager.googleapis.com
   ```
3. **Enable Firestore Native Mode** (`(default)` database) in `asia-south1` (Mumbai) or your preferred region.
4. **Store your Gemini API key in Secret Manager:**
   ```bash
   printf "%s" "YOUR_GEMINI_API_KEY" | gcloud secrets create gemini-api-key --data-file=-
   ```
5. **Build and push the Docker image from the repository root:**
   ```bash
   gcloud builds submit --tag gcr.io/<PROJECT_ID>/fair-claim-backend .
   ```
6. **Deploy to Cloud Run:**
   ```bash
   gcloud run deploy fair-claim-backend \
     --image gcr.io/<PROJECT_ID>/fair-claim-backend \
     --region asia-south1 \
     --allow-unauthenticated \
     --set-env-vars "FIRESTORE_ENABLED=true,GCP_PROJECT_ID=<PROJECT_ID>,ALLOWED_ORIGINS=https://adityajd-skq.github.io" \
     --set-secrets "GEMINI_API_KEY=gemini-api-key:latest"
   ```
7. **Connect Cloud Run to GitHub Pages:**
   - Copy the deployed Cloud Run URL (e.g., `https://fair-claim-backend-xxxx.a.run.app`).
   - On GitHub, go to **Settings → Secrets and variables → Actions → Variables** and add `NEXT_PUBLIC_API_BASE_URL` with that URL.
   - Re-run the **Deploy Fair Claim to GitHub Pages** workflow in the **Actions** tab.

---

## 12. Troubleshooting

| Issue | Fix |
|---|---|
| **`npm.ps1 cannot be loaded` (Windows PowerShell)** | Run `npm.cmd` and `npx.cmd` instead of `npm` and `npx`. |
| **`pip.exe` blocked by Windows Application Control** | Run `backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt`. |
| **`Failed to load SWC binary` on Windows (`next-swc.win32-x64-msvc.node` blocked)** | Already solved! Always start the frontend with `npm.cmd run dev` (which invokes `frontend/scripts/run-next.mjs` and the installed `@next/swc-wasm-nodejs` fallback). |
| **`npm install` errors or corrupt cache** | Verify Node.js `20+` (`node --version`), delete `frontend/node_modules`, and run `npm ci` inside `frontend/`. |
| **Port `3000` or `8000` already in use** | Windows: `netstat -ano | findstr :8000` then `taskkill /PID <pid> /F`. macOS/Linux: `lsof -ti :8000 | xargs kill -9`. |
| **Missing environment variables** | Confirm `.env` exists (copied from `.env.example`) and `GEMINI_API_KEY` is exported in the terminal running `uvicorn`. Remember: without a key, offline fallback stays active. |
| **Gemini API `401`/`403`/`429` errors** | Check key validity at AI Studio (`401`/`403`). On `429`, FairClaim automatically applies exponential backoff and falls back from `gemini-4-hydrogen` to `gemini-3.8-flash`; repeated failures degrade gracefully to deterministic templates. |
| **Firestore connection / ADC errors** | Run `gcloud auth application-default login` and verify `GCP_PROJECT_ID` matches a project with Firestore Native Mode enabled, or set `FIRESTORE_ENABLED=false` locally. |
| **CORS errors in browser console** | Add your frontend origin (e.g., `http://localhost:3000` or `https://adityajd-skq.github.io`) to `ALLOWED_ORIGINS` (comma-separated, no trailing slash) and restart the backend. |
| **Docker daemon not running / build fails** | Open Docker Desktop and run `docker build -f backend/Dockerfile -t fair-claim-backend .` from the repo root (`FairClaim/`). |
| **`gcloud` auth or Cloud Run deploy errors** | Run `gcloud auth login`, verify `gcloud config set project <PROJECT_ID>`, confirm billing is enabled, and check Cloud Run logs via `gcloud run services logs read fair-claim-backend --region asia-south1`. |

---

## 13. Contribution Guide

Contributions, bug fixes, and additional anonymized IRDAI test fixtures are welcome.

1. **Fork the repository** on GitHub.
2. **Clone your fork:**
   ```bash
   git clone https://github.com/<your-username>/FairClaim.git
   cd FairClaim
   ```
3. **Create a feature branch:**
   ```bash
   git checkout -b feat/short-description
   ```
4. **Make your changes** while preserving the core guardrails:
   - Never move rupee math from Python into an LLM prompt.
   - Never send unredacted PII to external APIs.
   - Keep `contracts/irdai_rules.json`, `contracts/api_examples.json`, and `backend/schemas.py` in sync.
5. **Run tests and builds before committing:**
   ```bash
   backend/.venv/bin/pytest -v backend/tests/test_rule_engine.py   # or Windows path
   cd frontend && npm run build
   ```
6. **Commit and push your branch:**
   ```bash
   git add .
   git commit -m "feat: concise summary of change"
   git push origin feat/short-description
   ```
7. **Open a Pull Request** against `main` describing what changed and how you verified it.

---

## 14. Roadmap

### Completed
- [x] Static IRDAI June 11, 2020 & May 29, 2024 ruleset (`contracts/irdai_rules.json`) and canonical Pydantic v2 schemas (`backend/schemas.py`).
- [x] Deterministic `Decimal` rule engine verified on exact **`₹88,889`** (differential) and **`₹1,42,222`** (flat-tariff) recovery scenarios.
- [x] Local regex PII redaction pipeline (`NAME`, `PHONE`, `PAN`, `AADHAAR`, `POLICY_ID`, personal `EMAIL`).
- [x] Gemini Interactions API integration (`store=False`, `gemini-4-hydrogen` → `gemini-3.8-flash` fallback, exponential backoff) plus offline deterministic fallback.
- [x] Multilingual (`EN` / `HI` / `MR`) GRO dispute kit with locked math verification, optional Razorpay IFSC lookup, `mailto:`, Copy, and Print/PDF export.
- [x] SHA-256 caching via Firestore (with automatic in-memory fallback locally).
- [x] Zero-login Next.js 16 + Tailwind + Recharts 3-step workbench with `?mock=true` mode.
- [x] Selectable PDF and JSON demo fixtures, 3-slide pitch outline, and 3-minute live demo script.
- [x] Pytest test suite (`12/12` passing), production `backend/Dockerfile`, and GitHub Pages CI/CD workflow.

### In Progress / Pending Configuration
- [ ] Enable **Settings → Pages → Source: GitHub Actions** on GitHub to publish the live team URL.
- [ ] Deploy `backend/` to Google Cloud Run with Secret Manager (`GEMINI_API_KEY`) and Firestore Native Mode.
- [ ] Capture and commit real UI screenshots under `docs/screenshots/`.

### Planned
- [ ] Local OCR pipeline for scanned image-only policy PDFs (preserving PII-redaction-first guardrail).
- [ ] Automated itemized hospital bill PDF parser feeding directly into editable `BillAuditTable` rows.
- [ ] Expanded insurer GRO directory and additional regional Indian languages (e.g., Tamil, Telugu, Kannada, Bengali).
- [ ] Optional `docker-compose.yml` for one-command local backend + frontend startup.
- [ ] Repository `LICENSE` file selection.

---

## 15. License and Credits

### License
No `LICENSE` file is currently present in this repository. Licensing terms have not yet been specified by the repository owner.

### Credits & Regulatory References
- **IRDAI Circular `IRDAI/HLT/REG/CIR/151/06/2020` (June 11, 2020):** Guidelines on Standardization in Health Insurance — Proportionate Deduction & Associate Medical Expenses (Clause 2(c)).
- **IRDAI Master Circular `IRDAI/HLT/CIR/PRO/84/5/2024` (May 29, 2024):** 60-month moratorium, 36-month maximum PED waiting period, cashless SLAs, and standardized List I exclusions.
- **IRDAI Bima Bharosa Portal:** [https://bimabharosa.irdai.gov.in](https://bimabharosa.irdai.gov.in)
- **Office of the Insurance Ombudsman (CIOINS):** [https://www.cioins.co.in](https://www.cioins.co.in)
- **Open-Source & API Ecosystems:** FastAPI, Next.js, React, Tailwind CSS, Recharts, Lucide, Pydantic, Google Gemini API (`google-genai`), and Razorpay IFSC API.

> **Disclaimer:** FairClaim provides deterministic rule-based calculations and grievance drafting assistance grounded in public IRDAI circulars. It does **not** constitute legal or medical advice. Always verify policy endorsements and hospital tariff certificates before filing a formal claim dispute.
