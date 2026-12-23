# VaultSense MongoDB Database Schema

All user-owned collections enforce `user_id` isolation at the query and service layers. Monetary fields use MongoDB `Decimal128` (serialized to decimal strings/rounded INR amounts in API responses).

## Collections & Indexes

### 1. `users`
- `_id`: ObjectId
- `user_id`: string (UUID, unique)
- `email`: string (lowercase, unique)
- `password_hash`: string (Argon2id)
- `is_active`: bool
- `refresh_tokens`: list of `{ token_hash, expires_at, created_at, revoked }`
- `reset_token_hash`: string | null
- `reset_token_expires_at`: datetime | null
- `created_at`, `updated_at`: datetime
- **Indexes**: `user_id` (unique), `email` (unique)

### 2. `user_profiles`
- `user_id`: string (unique)
- `full_name`: string
- `occupation`: string | null (e.g. student, salaried, professional)
- `monthly_income_target`: Decimal128 | null
- `currency`: string (default `"INR"`)
- `created_at`, `updated_at`: datetime
- **Indexes**: `user_id` (unique)

### 3. `uploaded_statements`
- `statement_id`: string (UUID, unique)
- `user_id`: string
- `original_filename`: string
- `stored_path`: string
- `file_hash`: string (SHA-256 of file bytes)
- `file_type`: `"pdf" | "csv" | "xlsx"`
- `file_size_bytes`: int
- `status`: `"pending_preview" | "confirmed" | "failed"`
- `masked_account_number`: string | null (e.g. `XXXX1234`)
- `opening_balance`: Decimal128 | null
- `closing_balance`: Decimal128 | null
- `extracted_count`: int
- `imported_count`: int
- `duplicate_count`: int
- `preview_rows`: list of normalized candidate transactions (cleared or kept compact after confirmation)
- `warnings`: list of strings
- `created_at`, `confirmed_at`: datetime
- **Indexes**: `statement_id` (unique), `(user_id, file_hash)` (compound), `(user_id, created_at)`

### 4. `transactions`
- `transaction_id`: string (UUID, unique)
- `user_id`: string
- `statement_id`: string | null
- `dedup_hash`: string (SHA-256 of `user_id|date|amount|type|normalized_desc`)
- `transaction_date`: datetime (UTC normalized date)
- `description`: string (masked of full account numbers)
- `merchant`: string
- `amount`: Decimal128 (positive decimal)
- `transaction_type`: `"debit" | "credit"`
- `category`: string (one of the 17 categories or `"Uncategorized"`)
- `predicted_category`: string | null
- `confidence_score`: float | null (0.0 - 1.0)
- `confidence_tier`: `"high" | "medium" | "low" | "manual"`
- `categorisation_source`: `"ml" | "rule" | "manual" | "retrained"`
- `model_version`: string | null
- `needs_verification`: bool
- `user_confirmed_category`: bool
- `balance`: Decimal128 | null
- `currency`: string (default `"INR"`)
- `is_internal_transfer`: bool
- `created_at`, `updated_at`: datetime
- **Indexes**: `transaction_id` (unique), `(user_id, transaction_date)`, `(user_id, category)`, `(user_id, dedup_hash)` (unique compound)

### 5. `budgets`
- `budget_id`: string (UUID, unique)
- `user_id`: string
- `category`: string (`"Overall"` or one of the 17 categories)
- `month`: string (`"YYYY-MM"`)
- `limit_amount`: Decimal128
- `warning_threshold`: int (default 70)
- `near_limit_threshold`: int (default 90)
- `created_at`, `updated_at`: datetime
- **Indexes**: `budget_id` (unique), `(user_id, month, category)` (unique compound)

### 6. `categories`
- `category_id`: string (unique)
- `name`: string (unique)
- `type`: `"expense" | "income" | "transfer"`
- `exclude_from_expenses`: bool
- `color`: string
- `icon`: string

### 7. `monthly_insights`
- `insight_id`: string (UUID, unique)
- `user_id`: string
- `month`: string (`"YYYY-MM"`)
- `summary`: dict (income, expenses, net_savings, savings_rate, top_category, etc.)
- `insights`: list of `{ type, title, message, metric }`
- `generated_at`: datetime
- **Indexes**: `(user_id, month)` (unique compound)

### 8. `anomaly_alerts`
- `alert_id`: string (UUID, unique)
- `user_id`: string
- `transaction_id`: string
- `anomaly_score`: float
- `severity`: `"low" | "medium" | "high"`
- `reasons`: list of strings
- `status`: `"active" | "dismissed" | "expected"`
- `created_at`, `updated_at`: datetime
- **Indexes**: `alert_id` (unique), `(user_id, transaction_id)` (unique compound), `(user_id, status)`

### 9. `recurring_payments`
- `recurring_id`: string (UUID, unique)
- `user_id`: string
- `merchant`: string
- `estimated_amount`: Decimal128
- `frequency`: `"weekly" | "monthly" | "quarterly" | "irregular"`
- `occurrence_count`: int
- `last_detected_date`: datetime
- `confirmed_by_user`: bool
- `dismissed`: bool
- `updated_at`: datetime
- **Indexes**: `recurring_id` (unique), `(user_id, merchant)` (unique compound)

### 10. `financial_reports`
- `report_id`: string (UUID, unique)
- `user_id`: string
- `report_type`: string
- `format`: `"pdf" | "csv" | "xlsx"`
- `period_start`: datetime
- `period_end`: datetime
- `file_path`: string
- `summary_snapshot`: dict
- `created_at`: datetime
- **Indexes**: `report_id` (unique), `(user_id, created_at)`

### 11. `model_metadata`
- `model_name`: string (e.g. `"transaction_classifier"`, `"anomaly_detector"`)
- `version`: string
- `metrics`: dict (`accuracy`, `precision_macro`, `recall_macro`, `f1_macro`, `confusion_matrix`)
- `training_samples`: int
- `eval_samples`: int
- `artifact_path`: string
- `trained_at`: datetime
- **Indexes**: `(model_name, version)` (unique compound)

### 12. `user_preferences`
- `user_id`: string (unique)
- `exclude_transfers_from_expenses`: bool (default `true`)
- `exclude_investments_from_expenses`: bool (default `true`)
- `default_warning_threshold`: int (default `70`)
- `default_near_limit_threshold`: int (default `90`)
- `currency`: string (default `"INR"`)
- `updated_at`: datetime
- **Indexes**: `user_id` (unique)
