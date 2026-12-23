import re

UPI_HANDLE_RE = re.compile(r"@[a-zA-Z0-9._-]+")
LONG_NUM_RE = re.compile(r"\b\d{6,}\b")
BANK_PREFIX_RE = re.compile(
    r"^(?:upi|imps|neft|rtgs|pos|atm|ach|nach|ecs|bil|ib|mmt|card|deb|crd|trf)[/\-:\s]+",
    re.IGNORECASE,
)
NOISE_TOKENS_RE = re.compile(
    r"\b(?:utr|ref|txn|rrn|p2m|p2a|p2p|dr|cr|inr|rs|india|pvt|ltd|limited|private|payments?|bank|branch)\b",
    re.IGNORECASE,
)
NON_ALNUM_RE = re.compile(r"[^a-zA-Z0-9\s]")
MULTISPACE_RE = re.compile(r"\s+")


def clean_description_for_ml(description: str) -> str:
    """Remove UPI ref IDs, handles, account numbers and boilerplate while keeping merchant keywords."""
    if not description:
        return ""
    text = description.strip()
    text = UPI_HANDLE_RE.sub(" ", text)
    text = LONG_NUM_RE.sub(" ", text)
    text = text.replace("/", " ").replace("-", " ").replace("_", " ").replace("*", " ")
    text = NOISE_TOKENS_RE.sub(" ", text)
    text = NON_ALNUM_RE.sub(" ", text)
    text = MULTISPACE_RE.sub(" ", text).strip().lower()
    return text


def extract_merchant_name(description: str) -> str:
    """Heuristically extract a clean merchant or counterparty name from Indian bank narratives."""
    if not description:
        return "Unknown"
    raw = description.strip()
    # Handle slash-delimited Indian UPI/IMPS narratives: e.g., UPI/412345678901/SWIGGY/swiggy@icici/Order
    if "/" in raw:
        parts = [p.strip() for p in raw.split("/") if p.strip()]
        candidates = []
        for p in parts:
            low = p.lower()
            if low in {"upi", "imps", "neft", "rtgs", "pos", "atm", "p2m", "p2a", "p2p", "dr", "cr"}:
                continue
            if re.fullmatch(r"\d{5,}", p):
                continue
            if "@" in p:
                handle_user = p.split("@")[0]
                if len(handle_user) >= 3 and not handle_user.isdigit():
                    candidates.append(handle_user)
                continue
            if re.search(r"[a-zA-Z]{2,}", p):
                candidates.append(p)
        if candidates:
            # Prefer alphabetic merchant token over generic remarks
            best = max(candidates[:2], key=lambda s: sum(c.isalpha() for c in s))
            cleaned = MULTISPACE_RE.sub(" ", re.sub(r"[^a-zA-Z0-9\s.&'-]", " ", best)).strip()
            if cleaned:
                return cleaned.title()[:60]

    cleaned = BANK_PREFIX_RE.sub("", raw)
    cleaned = UPI_HANDLE_RE.sub(" ", cleaned)
    cleaned = LONG_NUM_RE.sub(" ", cleaned)
    cleaned = NOISE_TOKENS_RE.sub(" ", cleaned)
    cleaned = re.sub(r"[^a-zA-Z0-9\s.&'-]", " ", cleaned)
    cleaned = MULTISPACE_RE.sub(" ", cleaned).strip()
    if not cleaned:
        return "Unknown"
    words = cleaned.split()[:4]
    return " ".join(words).title()[:60]


def amount_bucket_token(amount: float) -> str:
    if amount <= 200:
        return "AMT_TINY"
    if amount <= 1500:
        return "AMT_SMALL"
    if amount <= 8000:
        return "AMT_MEDIUM"
    if amount <= 35000:
        return "AMT_LARGE"
    return "AMT_HUGE"


def build_classifier_feature_text(
    description: str,
    merchant: str,
    amount: float,
    transaction_type: str,
) -> str:
    cleaned_desc = clean_description_for_ml(description)
    cleaned_merchant = clean_description_for_ml(merchant)
    tx_tok = f"TYPE_{transaction_type.upper()}"
    amt_tok = amount_bucket_token(amount)
    return f"{cleaned_desc} {cleaned_merchant} {tx_tok} {amt_tok}".strip()
