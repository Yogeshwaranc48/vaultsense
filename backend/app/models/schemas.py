from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


# --- Auth & Users ---
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=100)
    occupation: Optional[str] = Field(default="Working Professional", max_length=80)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must include at least one letter and one digit.")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must include at least one letter and one digit.")
        return v


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must include at least one letter and one digit.")
        return v


class UserPreferencesUpdate(BaseModel):
    exclude_transfers_from_expenses: Optional[bool] = None
    exclude_investments_from_expenses: Optional[bool] = None
    default_warning_threshold: Optional[int] = Field(default=None, ge=10, le=95)
    default_near_limit_threshold: Optional[int] = Field(default=None, ge=20, le=99)
    currency: Optional[str] = Field(default=None, max_length=8)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    occupation: Optional[str] = Field(default=None, max_length=80)
    monthly_income_target: Optional[float] = Field(default=None, ge=0)
    preferences: Optional[UserPreferencesUpdate] = None


class UserResponse(BaseModel):
    user_id: str
    email: str
    full_name: str
    occupation: Optional[str] = None
    monthly_income_target: Optional[float] = None
    currency: str = "INR"
    preferences: Dict[str, Any]
    created_at: datetime


# --- Statements ---
class CandidateTransaction(BaseModel):
    row_index: int
    transaction_date: str
    description: str
    merchant: str
    amount: float = Field(..., gt=0)
    transaction_type: Literal["debit", "credit"]
    balance: Optional[float] = None
    category: Optional[str] = None
    review_status: Optional[Literal["VALIDATED", "NEEDS_REVIEW", "REJECTED"]] = None
    raw_text: Optional[str] = None
    review_reason: Optional[str] = None
    extraction_confidence: Optional[float] = None
    is_refund_or_reversal: Optional[bool] = False
    warnings: List[str] = Field(default_factory=list)


class StatementConfirmRequest(BaseModel):
    transactions: List[CandidateTransaction]


# --- Transactions ---
class TransactionCreateRequest(BaseModel):
    transaction_date: str
    description: str = Field(..., min_length=2, max_length=300)
    merchant: Optional[str] = Field(default=None, max_length=120)
    amount: float = Field(..., gt=0)
    transaction_type: Literal["debit", "credit"]
    category: Optional[str] = None
    balance: Optional[float] = None


class TransactionUpdateRequest(BaseModel):
    transaction_date: Optional[str] = None
    description: Optional[str] = Field(default=None, min_length=2, max_length=300)
    merchant: Optional[str] = Field(default=None, max_length=120)
    amount: Optional[float] = Field(default=None, gt=0)
    transaction_type: Optional[Literal["debit", "credit"]] = None
    category: Optional[str] = None


# --- Budgets ---
class BudgetCreateRequest(BaseModel):
    category: str = Field(..., min_length=2, max_length=60)
    month: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    limit_amount: float = Field(..., gt=0)
    warning_threshold: int = Field(default=70, ge=10, le=95)
    near_limit_threshold: int = Field(default=90, ge=20, le=99)


class BudgetUpdateRequest(BaseModel):
    limit_amount: Optional[float] = Field(default=None, gt=0)
    warning_threshold: Optional[int] = Field(default=None, ge=10, le=95)
    near_limit_threshold: Optional[int] = Field(default=None, ge=20, le=99)


# --- Anomalies & Subscriptions ---
class AnomalyActionRequest(BaseModel):
    status: Literal["dismissed", "expected", "active"]


class SubscriptionConfirmRequest(BaseModel):
    confirmed_by_user: bool
    dismissed: bool = False


class SubscriptionReviewRequest(BaseModel):
    user_status: Literal["unreviewed", "reviewed", "useful", "potentially_unnecessary"]
    notes: Optional[str] = Field(default=None, max_length=500)


class MerchantMergeRequest(BaseModel):
    source_merchant: str = Field(..., min_length=1, max_length=120)
    target_merchant: str = Field(..., min_length=1, max_length=120)


class SavingsEstimateRequest(BaseModel):
    recurring_ids: List[str] = Field(default_factory=list)


# --- Assistant ---
class AssistantHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(..., min_length=1, max_length=2000)
    intent: Optional[str] = None


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    history: List[AssistantHistoryMessage] = Field(default_factory=list)


# --- Reports ---
class ReportGenerateRequest(BaseModel):
    report_type: Literal[
        "monthly",
        "quarterly",
        "yearly",
        "category_wise",
        "income_expense",
        "budget_performance",
        "savings",
    ]
    format: Literal["pdf", "csv", "xlsx"] = "pdf"
    month: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    year: Optional[int] = Field(default=None, ge=2000, le=2100)
    category: Optional[str] = None
