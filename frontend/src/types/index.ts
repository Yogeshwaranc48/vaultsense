export interface UserPreferences {
  exclude_transfers_from_expenses: boolean
  exclude_investments_from_expenses: boolean
  default_warning_threshold: number
  default_near_limit_threshold: number
  currency: string
}

export interface User {
  user_id: string
  email: string
  full_name: string
  avatar_url?: string | null
  occupation?: string | null
  monthly_income_target?: number | null
  currency: string
  preferences: UserPreferences
  created_at: string
}

export interface CandidateTransaction {
  row_index: number
  raw_text?: string | null
  transaction_date: string
  description: string
  merchant: string
  amount: number | null
  amount_str?: string | null
  transaction_type: 'debit' | 'credit' | 'unknown'
  balance?: number | null
  category?: string
  confidence_score?: number
  confidence_tier?: string
  extraction_confidence?: number
  review_status?: 'VALIDATED' | 'NEEDS_REVIEW' | 'REJECTED'
  review_reason?: string | null
  is_duplicate?: boolean
  warnings: string[]
}

export interface ExtractionReport {
  total_rows_detected: number
  valid_count: number
  needs_review_count: number
  rejected_count: number
  duplicate_count: number
  total_debit: number
  total_credit: number
  opening_balance?: number | null
  closing_balance?: number | null
  running_balance_verified?: boolean | null
}

export interface BankStatement {
  statement_id: string
  original_filename: string
  file_type: 'pdf' | 'csv' | 'xlsx'
  file_size_bytes: number
  status: 'pending_preview' | 'confirmed' | 'failed'
  masked_account_number?: string | null
  opening_balance?: number | null
  closing_balance?: number | null
  extracted_count: number
  imported_count: number
  duplicate_count: number
  extraction_report?: ExtractionReport | null
  warnings: string[]
  created_at: string
  confirmed_at?: string | null
  preview_rows?: CandidateTransaction[]
}

export interface Transaction {
  transaction_id: string
  statement_id?: string | null
  transaction_date: string
  description: string
  merchant: string
  amount: number
  transaction_type: 'debit' | 'credit'
  category: string
  predicted_category?: string | null
  confidence_score?: number | null
  confidence_tier: string
  categorisation_source: string
  model_version?: string | null
  needs_verification: boolean
  user_confirmed_category: boolean
  balance?: number | null
  currency: string
  is_internal_transfer: boolean
}

export interface OverviewResponse {
  summary: {
    total_income: number
    total_expenses: number
    net_savings: number
    savings_rate: number
    expense_ratio: number
    monthly_budget_usage: number | null
    budget_month: string
    transaction_count: number
    needs_verification_count: number
    excluded_transfers_investments: number
  }
  category_breakdown: Array<{
    category: string
    amount: number
    count: number
    percentage: number
  }>
  monthly_trends: Array<{
    month: string
    income: number
    expenses: number
    net_savings: number
    savings_rate: number
  }>
  daily_patterns: Array<{
    date: string
    expenses: number
  }>
  top_merchants: Array<{
    merchant: string
    amount: number
    count: number
    category: string
  }>
}

export interface Budget {
  budget_id: string
  category: string
  month: string
  limit_amount: number
  spent_amount: number
  remaining_amount: number
  utilisation_percent: number
  warning_threshold: number
  near_limit_threshold: number
  alert_level: 'normal' | 'warning' | 'near_limit' | 'exceeded'
}

export interface HealthScore {
  score: number
  grade: string
  disclaimer: string
  methodology: string
  dimensions: Array<{
    name: string
    score: number
    max_score: number
    detail: string
  }>
}

export interface AnomalyAlert {
  alert_id: string
  transaction_id: string
  anomaly_score: number
  severity: 'low' | 'medium' | 'high'
  reasons: string[]
  status: 'active' | 'dismissed' | 'expected'
  transaction: {
    transaction_date: string
    description: string
    merchant: string
    category: string
    amount: number
  }
  created_at: string
}

export interface SavingsPrediction {
  prediction_period: string
  has_sufficient_data: boolean
  months_analyzed: number
  predicted_income: number
  predicted_expenses: number
  predicted_savings: number
  expense_lower_bound: number
  expense_upper_bound: number
  savings_lower_bound: number
  savings_upper_bound: number
  method: string
  limitations: string[]
  historical_months: Array<{
    month: string
    income: number
    expenses: number
    net_savings: number
    savings_rate: number
  }>
  expected_category_expenditure: Array<{
    category: string
    expected_amount: number
    months_observed: number
  }>
  budget_risks: Array<{
    category: string
    budget_limit: number
    projected_spend: number
    projected_utilisation_percent: number
    risk_level: string
  }>
}

export interface FinancialReport {
  report_id: string
  report_type: string
  format: 'pdf' | 'csv' | 'xlsx'
  month?: string | null
  year?: number | null
  category?: string | null
  summary_snapshot: Record<string, number>
  created_at: string
}

export interface F2PriceChangeEvent {
  event_type: 'price_increase' | 'price_decrease' | 'pricing_anomaly'
  date: string
  month: string
  previous_price: number
  new_price: number
  absolute_change: number
  percent_change: number
  message: string
}

export interface F2MatchedTransaction {
  transaction_id: string
  date: string
  month: string
  amount: number
  description: string
}

export interface F2RecurringPayment {
  recurring_id: string
  merchant: string
  classification: 'confirmed_recurring' | 'possible_recurring' | 'irregular_repeated' | 'non_recurring'
  frequency: string
  billing_frequency?: string
  occurrence_count: number
  distinct_months_count: number
  intervals_days: number[]
  avg_interval_days: number
  confidence: number
  service_category?: string
  latest_amount: number
  monthly_cost: number
  annual_cost: number
  previous_annual_cost?: number | null
  annual_cost_increase: number
  historical_total: number
  first_payment_date?: string
  active_duration_days?: number
  active_duration_label?: string
  last_payment_date: string
  next_expected_date?: string | null
  price_trend: 'price_increase' | 'price_decrease' | 'stable' | 'pricing_anomaly'
  has_price_increase: boolean
  increase_count: number
  previous_price?: number | null
  current_price: number
  first_price: number
  absolute_increase: number
  percentage_increase: number
  price_change_events: F2PriceChangeEvent[]
  historical_progression: F2MatchedTransaction[]
  price_alerts: string[]
  requires_price_review: boolean
  is_potentially_forgotten: boolean
  forgotten_label?: string | null
  review_flag?: 'Review Needed' | 'Useful' | 'Reviewed' | 'Active'
  forgotten_reasons: string[]
  explanation: string
  matched_transactions: F2MatchedTransaction[]
  categories: string[]
  user_status: 'unreviewed' | 'reviewed' | 'useful' | 'potentially_unnecessary'
  notes: string
  confirmed_by_user: boolean
  dismissed: boolean
}

export interface F2DuplicateOverlapService {
  recurring_id: string
  merchant: string
  monthly_cost: number
  annual_cost?: number
  latest_amount?: number
  frequency?: 'weekly' | 'monthly' | 'yearly' | 'irregular' | 'one_time'
  billing_frequency?: 'weekly' | 'monthly' | 'yearly' | 'irregular' | 'one_time'
  last_payment_date: string
  review_flag?: string
}

export interface F2DuplicateOverlapGroup {
  service_category?: string
  category?: string
  flag: 'Possible Overlap' | string
  has_overlap?: boolean
  service_count: number
  combined_monthly_cost: number
  combined_annual_cost?: number
  message: string
  services: F2DuplicateOverlapService[]
}

export interface F2ServiceCategoryGroup {
  service_category?: string
  category?: string
  is_overlap?: boolean
  has_overlap?: boolean
  flag?: string | null
  service_count: number
  combined_monthly_cost: number
  combined_annual_cost?: number
  message?: string | null
  services: F2DuplicateOverlapService[]
}

export interface F2FuturePredictionItem {
  recurring_id: string
  payee: string
  service_category?: string
  expected_date: string
  days_until_due: number
  due_within_7_days: boolean
  estimated_amount: number
  frequency: 'weekly' | 'monthly' | 'yearly' | 'irregular' | 'one_time'
  last_charged_date?: string
  status?: string
}

export interface F2SubscriptionIntelligence {
  demo_mode: boolean
  summary: {
    total_monthly_commitments: number
    estimated_annual_cost: number
    lifetime_spending?: number
    recurring_count: number
    possible_count: number
    irregular_repeated_count: number
    price_increase_subscriptions: number
    price_increase_events_count: number
    potentially_forgotten_count: number
    overlap_group_count?: number
    predicted_next_30_days_total?: number
    due_within_7_days_count?: number
    has_sufficient_prediction_data?: boolean
    prediction_message?: string | null
    prediction_anchor_date?: string | null
    prediction_anchor_mode?: 'today' | 'latest_statement'
    highest_recurring_payment?: {
      merchant: string
      monthly_cost: number
      annual_cost: number
    } | null
    potential_monthly_savings: number
    potential_annual_savings: number
    salary_share_percent?: number | null
    transaction_count: number
  }
  recurring_payments: F2RecurringPayment[]
  duplicate_overlaps?: F2DuplicateOverlapGroup[]
  service_category_groups?: F2ServiceCategoryGroup[]
  future_predictions?: F2FuturePredictionItem[]
  possible_recurring: F2RecurringPayment[]
  irregular_repeated_spending: F2RecurringPayment[]
  price_increase_alerts: Array<{
    recurring_id: string
    merchant: string
    first_price: number
    previous_price?: number | null
    current_price: number
    absolute_increase: number
    percentage_increase: number
    increase_count: number
    previous_annual_cost?: number | null
    annual_cost: number
    annual_cost_increase: number
    events: F2PriceChangeEvent[]
  }>
  monthly_timeline: Array<{ month: string; subscription_spend: number }>
  uncertain_merchant_groups: Array<{
    primary_merchant: string
    similar_merchant: string
    similarity_score: number
    combined_transactions: number
    reason: string
  }>
  insights: Array<{ type: string; title: string; message: string }>
}

export interface F2SavingsEstimate {
  is_estimate: boolean
  selected_count: number
  selected_merchants: Array<{
    recurring_id: string
    merchant: string
    monthly_cost: number
    annual_cost: number
  }>
  potential_monthly_savings: number
  potential_annual_savings: number
  disclaimer: string
}

export interface F2DemoPreview {
  filename: string
  is_synthetic: boolean
  total_rows: number
  warnings: string[]
  csv_sample_lines: string[]
  preview_rows: CandidateTransaction[]
}
