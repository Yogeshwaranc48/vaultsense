# VaultSense Machine Learning Methodology

## 1. Transaction Categorisation Engine
- **Target Categories (17)**:
  `Food & Dining`, `Shopping`, `Transportation`, `Housing & Rent`, `Utilities`, `Healthcare`, `Education`, `Entertainment`, `Travel`, `Groceries`, `Subscriptions`, `Insurance`, `Investments`, `ATM Withdrawals`, `Transfers`, `Income`, `Other`.
- **Input Features**:
  1. Cleaned transaction description (stripped of UPI reference IDs, numeric UTRs, timestamps, masked account numbers, and bank boilerplate).
  2. Extracted merchant token / keyword hints.
  3. Transaction type (`debit` vs `credit`) and log-scaled amount bucket token (`AMT_TINY`, `AMT_SMALL`, `AMT_MEDIUM`, `AMT_LARGE`, `AMT_HUGE`) appended as structured feature tokens.
- **Model Pipeline**:
  `sklearn.pipeline.Pipeline` with:
  - `TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=4000, sublinear_tf=True)`
  - `LogisticRegression(max_iter=1000, C=2.0, class_weight="balanced")`
- **Dataset & Leakage Prevention**:
  - A deterministic synthetic Indian bank transaction dataset generator produces **separate** training (`train_dataset`) and held-out evaluation (`eval_dataset`) splits using disjoint merchant templates, distinct UPI handle patterns, and randomized reference IDs/amounts so evaluation patterns are never memorized verbatim.
- **Evaluation Metrics**:
  - Computed honestly on the held-out evaluation dataset: Accuracy, Macro Precision, Macro Recall, Macro F1-score, per-class report, and Confusion Matrix, persisted in `model_metadata`.
- **Confidence Thresholds**:
  - `confidence >= 0.72` (`high`): automatically assigned predicted category.
  - `0.42 <= confidence < 0.72` (`medium`): assigned predicted category with `needs_verification = True`.
  - `confidence < 0.42` (`low`): assigned `"Uncategorized"` with `needs_verification = True`.
- **Controlled Retraining**:
  - User-confirmed category corrections (`user_confirmed_category = True`) are combined with the base training set (weighted appropriately) to retrain a new versioned pipeline, evaluated against the held-out evaluation set before updating active model metadata.

## 2. Anomaly Detection (Unusual Expenses)
- **Model**: `sklearn.ensemble.IsolationForest(contamination=0.08, random_state=42)` trained per user (when `>= 12` debit transactions exist) alongside deterministic statistical baselines (per-category median & MAD/Z-score, merchant novelty, high-frequency burst detection).
- **Features**:
  - `log1p(amount)`
  - Category median ratio (`amount / category_median`)
  - Day-of-week & weekend indicator
  - Merchant historical count
  - Same-day transaction count
- **Explainability**: Every anomaly alert records human-readable reasons (e.g., `"Amount is 3.4x your historical Food & Dining median of ₹420"`), never labels an alert as fraud, and lets users dismiss or mark it as expected.

## 3. Spending Behaviour Clustering
- **Model**: `KMeans` (with `n_clusters` selected dynamically up to 3-4 only when user has `>= 15` debit transactions and silhouette score > 0.20).
- **Features**: Normalized transaction amount, day-of-week, and category spend share.
- **Fallback**: When transaction count is too small for meaningful clustering, statistical segmentation (e.g., Essential vs Discretionary vs Micro-transactions) is displayed instead of forced ML clusters.

## 4. Savings & Expense Forecasting
- **Methodology**:
  - Uses monthly aggregated historical income and expenses.
  - Baseline: Weighted Moving Average (recent months weighted higher) + Ordinary Least Squares linear trend (Ridge-regularized) when `>= 3` months exist.
  - Outputs point estimate, ±1.28σ / ±1.5 MAD uncertainty interval, historical months count, and explicit model limitations (e.g., sparse history, seasonal variance).
