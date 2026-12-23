# VaultSense System Architecture

## 1. Overview
VaultSense is an AI-powered Personal Finance Analyzer built with a modular service-oriented backend (FastAPI + Python), a modern TypeScript/React frontend (Vite + Tailwind CSS + Framer Motion + Recharts + React Three Fiber), and MongoDB persistence.

## 2. High-Level Architecture

```
+-------------------------------------------------------------------+
|                        Frontend (React + TS)                      |
|  Landing (3D Vault) | Auth | Dashboard | Upload | Assistant | ... |
+---------------------------------+---------------------------------+
                                  | HTTPS / REST (JSON + HttpOnly Cookies + CSRF)
+---------------------------------v---------------------------------+
|                      FastAPI API Gateway                          |
|  Rate Limiter | CORS | Security Headers | Auth & CSRF Middleware  |
+----+--------+--------+--------+--------+--------+--------+--------+
     |        |        |        |        |        |        |
     v        v        v        v        v        v        v
+--------+ +------+ +-------+ +-----+ +-------+ +------+ +---------+
| Auth & | |Stmt  | |Trans- | |ML   | |Analyt-| |Budget| |Assistant|
| User   | |Parser| |action | |Cat &| |ics &  | |&     | |& Report |
| Service| |& OCR | |Service| |Anom | |Insight| |Pred  | |Service  |
+----+---+ +--+---+ +---+---+ +--+--+ +---+---+ +--+---+ +----+----+
     |        |         |        |        |        |          |
     +--------+---------+--------+--------+--------+----------+
                                 |
                     +-----------v-----------+
                     |       MongoDB         |
                     | 12 Isolated Colls     |
                     +-----------------------+
```

## 3. Architectural Decisions
1. **Authentication & Session Security**:
   - Passwords hashed with `Argon2id` (`argon2-cffi`).
   - Short-lived JWT Access Tokens (15 min) + rotated Refresh Tokens (7 days) stored in `HttpOnly`, `SameSite=Lax` cookies (with `Secure` configurable via `COOKIE_SECURE` for HTTPS deployments).
   - Double-submit CSRF token (`X-CSRF-Token` header matched against `vs_csrf_token` cookie) on state-changing requests.
   - Sliding-window in-memory / DB-backed rate limiting on `/api/auth/login`, `/api/auth/register`, and `/api/auth/forgot-password`.
2. **Decimal-Safe Currency Arithmetic**:
   - Monetary amounts are parsed and computed using Python `decimal.Decimal` (`ROUND_HALF_UP`), persisted in MongoDB as `Decimal128` (or quantized string/int paise in serialization), and serialized as strings/numbers safely without float drift.
3. **Database Access Layer**:
   - Uses PyMongo / Motor async driver with an explicit MongoDB repository & index bootstrapper. For unit/integration testing in environments without a live `mongod` daemon, `mongomock` / `mongomock-motor` can be injected via dependency override *only in test suites*, while production and dev servers connect to MongoDB via `MONGODB_URI`.
4. **Statement Processing Flow**:
   - Upload -> Validate extension, file size (<= 10 MB), and magic bytes -> Encrypt/store original file in user-isolated storage -> Extract via Pandas (CSV/XLSX) or PyMuPDF (`fitz`) with OCR fallback (PyMuPDF rasterization + Tesseract if installed) -> Normalize dates, amounts, debit/credit, mask account numbers -> Return preview -> User confirms -> Deduplicate via deterministic transaction hash -> Persist -> Run ML Categoriser -> Trigger Anomaly & Subscription checks.
5. **AI & ML Separation**:
   - Categorisation: Scikit-learn `Pipeline(TfidfVectorizer, LogisticRegression)` trained on a synthetic labelled Indian transaction dataset with strict train/evaluation split. Supports confidence tiers (High >= 0.75, Medium 0.45-0.75, Low < 0.45 -> Uncategorized) and controlled retraining from user-confirmed corrections.
   - Anomaly Detection: Scikit-learn `IsolationForest` combined with per-user category Z-score/IQR explainability.
   - Assistant: Deterministic intent routing + authenticated DB aggregation + optional OpenAI-compatible LLM explanation layer (never receives raw statements or account numbers, and falls back seamlessly to a deterministic rule-based response engine when no API key is configured).
