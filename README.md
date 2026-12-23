# VaultSense — AI-Powered Personal Finance Analyzer

VaultSense is a production-oriented personal finance intelligence platform built for **INR (₹)** transactions. It transforms user-uploaded PDF, CSV, and Excel bank statements into categorized transactions, interactive analytics, monthly insights, budget guardrails, anomaly alerts, savings forecasts, and branded financial reports.

> **Bank Connectivity Disclosure:** VaultSense operates exclusively on user-uploaded bank statements (PDF, CSV, XLSX) and manual entries. It does not claim direct bank API connectivity.

---

## Tech Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Recharts, React Three Fiber + Drei, Lucide React, React Router, Axios, Zustand
- **Backend:** Python, FastAPI, Pydantic, PyMongo, Argon2id (`argon2-cffi`), PyJWT
- **Database:** MongoDB (12 user-isolated collections with unique & compound indexes, Decimal128 financial amounts)
- **AI / ML:** Pandas, NumPy, Scikit-learn (TF-IDF + Logistic Regression classifier, Isolation Forest anomaly detection, K-Means spending pattern segmentation, Ridge-regularized savings forecasting)
- **Statement Processing:** PyMuPDF (`fitz`) for PDF + encrypted PDF + table extraction, Pandas + OpenPyXL for CSV/XLSX, Tesseract OCR fallback (`pytesseract` + Pillow) for scanned PDFs
- **Reports:** ReportLab (PDF), OpenPyXL (XLSX), CSV

---

## Project Structure

```
├── backend/
│   ├── app/
│   │   ├── core/         # Config, MongoDB manager, Argon2id/JWT/CSRF/RateLimit security, exceptions
│   │   ├── ml/           # Text cleaner, disjoint synthetic train/eval generator, classifier, anomaly, forecast
│   │   ├── models/       # Pydantic request/response schemas
│   │   ├── routers/      # FastAPI REST endpoints
│   │   └── services/     # Auth, User, Statement, Transaction, Categorisation, Analytics, Budget, Insights, Assistant, Anomaly, Forecast, Report
│   ├── tests/            # Pytest suite (auth, security, statements, ML, calculations, reports)
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/          # Axios client with CSRF & refresh token rotation
│   │   ├── components/   # Design system, 3D Vault Three.js scene, AppLayout
│   │   ├── pages/        # Landing, Auth, Overview, Upload, Transactions, Categories, Insights, Budgets, Behaviour, Assistant, Anomalies, Predictions, Reports, Settings
│   │   ├── store/        # Zustand auth & toast stores
│   │   ├── types/
│   │   └── utils/
│   ├── tests/            # Vitest unit/component tests
│   └── Dockerfile
├── docs/
│   ├── ARCHITECTURE.md
│   ├── API_DOCUMENTATION.md
│   ├── DATABASE_SCHEMA.md
│   ├── ML_METHODOLOGY.md
│   └── DEVELOPMENT_CHECKLIST.md
├── .env.example
└── docker-compose.yml
```

---

## Local Setup Instructions

### 1. Environment Configuration
Copy `.env.example` to `backend/.env` (and configure `MONGODB_URI`, `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, and optionally `LLM_API_KEY`).

```bash
cp .env.example backend/.env
```

> **Note on MongoDB:** VaultSense expects a running MongoDB instance at `MONGODB_URI` (default `mongodb://localhost:27017`). If you do not have MongoDB installed locally, start MongoDB via Docker (`docker compose up -d mongodb`) or set `MONGODB_URI=mongomock://localhost` for ephemeral local evaluation.
>
> **Note on OCR & LLM:** Scanned PDF OCR fallback uses `pytesseract` + system `tesseract-ocr` binary; if Tesseract is absent on the host, VaultSense reports this limitation clearly rather than silently failing. If `LLM_API_KEY` is omitted, the AI Financial Assistant uses its built-in deterministic rule-based engine.

### 2. Backend Setup & Run
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python app/ml/train_cli.py
uvicorn app.main:app --reload --port 8000
```
API Swagger docs: `http://localhost:8000/docs`

### 3. Frontend Setup & Run
```bash
cd frontend
npm install
npm run dev
```
App URL: `http://localhost:5173`

### 4. Docker Compose (Full Stack)
```bash
docker compose up --build
```

---

## Running Tests

### Backend (Pytest)
```bash
cd backend
.venv\Scripts\pytest.exe -v
```

### Frontend (Vitest + TypeScript Build)
```bash
cd frontend
npm test
npm run build
```

---

## Documentation
- [System Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [REST API Documentation](docs/API_DOCUMENTATION.md)
- [ML Methodology](docs/ML_METHODOLOGY.md)
- [Development Checklist](docs/DEVELOPMENT_CHECKLIST.md)
