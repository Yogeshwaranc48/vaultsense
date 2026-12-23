# VaultSense REST API Documentation

Interactive Swagger UI is available at `/docs` and OpenAPI JSON at `/openapi.json` when running the FastAPI backend.

## Authentication & Security Headers
- Cookies: `vs_access_token` (HttpOnly), `vs_refresh_token` (HttpOnly), `vs_csrf_token` (readable by JS).
- State-changing requests (`POST`, `PATCH`, `PUT`, `DELETE`) require header `X-CSRF-Token` matching `vs_csrf_token` cookie (except `/api/auth/login`, `/api/auth/register`, `/api/auth/forgot-password`, `/api/auth/reset-password`).
- Bearer token in `Authorization: Bearer <token>` is also supported for API testing.

## Endpoints

### Authentication (`/api/auth`)
- `POST /api/auth/register` — Create user, profile, preferences; set session cookies.
- `POST /api/auth/login` — Rate-limited login; sets access, refresh & CSRF cookies.
- `POST /api/auth/logout` — Revokes refresh token and clears cookies.
- `POST /api/auth/refresh` — Rotates refresh token and issues new access token.
- `POST /api/auth/forgot-password` — Generates short-lived password reset token (logged securely / returned in dev mode when email SMTP is unconfigured).
- `POST /api/auth/reset-password` — Validates reset token and updates password hash.

### Users & Profile (`/api/users`)
- `GET /api/users/me` — Fetch authenticated user, profile, and preferences.
- `PATCH /api/users/me` — Update profile fields and preferences.
- `POST /api/users/change-password` — Verify current password and update password.
- `GET /api/users/export` — Export all user financial data as JSON.
- `DELETE /api/users/me` — Permanently delete user account and all isolated records.

### Statements (`/api/statements`)
- `POST /api/statements/upload` — Upload PDF/CSV/XLSX (optional `pdf_password`), extract & normalize preview.
- `GET /api/statements` — List uploaded statements.
- `GET /api/statements/{statement_id}` — Get statement details & preview rows.
- `POST /api/statements/{statement_id}/confirm` — Confirm/edit preview rows, persist non-duplicate transactions, trigger ML categorisation & anomaly detection.
- `DELETE /api/statements/{statement_id}` — Delete statement record (optionally keep or delete linked transactions).

### Transactions (`/api/transactions`)
- `GET /api/transactions` — Paginated, searchable, filterable (date range, category, type, statement_id) and sortable list.
- `POST /api/transactions` — Create manual transaction (runs ML categoriser if category omitted).
- `GET /api/transactions/{transaction_id}` — Get single transaction.
- `PATCH /api/transactions/{transaction_id}` — Update category/description/merchant/amount; records user-confirmed correction for controlled ML retraining.
- `DELETE /api/transactions/{transaction_id}` — Delete transaction and refresh analytics.
- `GET /api/transactions/export` — Export filtered transactions as CSV.

### Analytics & Categories (`/api/analytics`)
- `GET /api/analytics/overview` — KPIs (income, expenses, net savings, savings rate, expense ratio, budget usage, transaction count), top merchants, category breakdown, daily/monthly trends.
- `GET /api/analytics/monthly` — Monthly breakdown table and comparison series.
- `GET /api/analytics/categories` — Category totals, counts, percentages, and uncategorized/needs-verification counts.
- `GET /api/analytics/trends` — Income vs expense and savings trends over time.
- `GET /api/analytics/health-score` — Explainable 0-100 Financial Health Score with dimension breakdown.
- `POST /api/analytics/ml/retrain` — Trigger controlled classifier retraining incorporating user-confirmed corrections and return fresh evaluation metrics.
- `GET /api/analytics/ml/metrics` — Return latest classifier and anomaly model evaluation metadata.

### Budgets (`/api/budgets`)
- `GET /api/budgets` — List budgets with real-time spent, remaining, utilisation %, and alert status.
- `POST /api/budgets` — Create overall or category budget for a month.
- `PATCH /api/budgets/{budget_id}` — Edit limit or alert thresholds.
- `DELETE /api/budgets/{budget_id}` — Delete budget.

### Insights & Behaviour (`/api/insights`)
- `GET /api/insights/monthly` — Positive/negative insights, warnings, savings opportunities, and MoM deltas.
- `GET /api/insights/behaviour` — Frequent categories, repeated merchants, weekend vs weekday split, spending concentration, K-Means spending clusters (when sufficient data), and recurring subscription intelligence.
- `POST /api/insights/subscriptions/{recurring_id}/confirm` — Confirm or dismiss detected recurring subscription.

### AI Financial Assistant (`/api/assistant`)
- `POST /api/assistant/chat` — Answers financial questions using intent detection + authenticated DB queries + deterministic math + optional LLM narrative (with strict rule-based fallback).

### Anomaly Detection (`/api/anomalies`)
- `GET /api/anomalies` — List detected anomalies with explanations and severity.
- `POST /api/anomalies/scan` — Run Isolation Forest + statistical anomaly scan on user transactions.
- `POST /api/anomalies/{alert_id}/dismiss` — Mark alert as `"dismissed"` or `"expected"`.

### Predictions (`/api/predictions`)
- `GET /api/predictions/savings` — Statistical baseline + trend forecast for next month's income, expenses, savings, uncertainty band, category projections, and budget risk.

### Reports (`/api/reports`)
- `POST /api/reports/generate` — Generate PDF, CSV, or XLSX financial report from live user transactions.
- `GET /api/reports` — List generated reports.
- `GET /api/reports/{report_id}/download` — Download generated report file.
