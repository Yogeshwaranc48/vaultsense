import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

from app.ml.text_cleaner import MULTISPACE_RE, extract_merchant_name

# Canonical subscription & recurring payee aliases (case-insensitive substring/token matching)
CANONICAL_ALIAS_RULES: List[Tuple[str, str]] = [
    (r"\bnetflix\b", "Netflix"),
    (r"\bspotify\b", "Spotify"),
    (r"\bamazon\s*prime\b|\bprime\s*video\b", "Amazon Prime"),
    (r"\bhotstar\b|\bjiohotstar\b|\bdisney\s*\+?\s*hotstar\b", "JioHotstar"),
    (r"\byoutube\s*music\b", "YouTube Music"),
    (r"\byoutube\s*(?:premium)?\b", "YouTube Premium"),
    (r"\bapple\s*music\b", "Apple Music"),
    (r"\bapple\s*tv\b", "Apple TV+"),
    (r"\bapple(?:\s*(?:services|one|icloud))?\b|\bicloud\b|\bitunes\b", "Apple Services"),
    (r"\bgoogle\s*(?:one|workspace|storage|play)\b", "Google One"),
    (r"\bonedrive\b", "Microsoft OneDrive"),
    (r"\badobe\b|\bcreative\s*cloud\b", "Adobe Creative Cloud"),
    (r"\bmicrosoft\s*(?:365|office)?\b|\boffice\s*365\b", "Microsoft 365"),
    (r"\bopenai\b|\bchatgpt\b", "OpenAI"),
    (r"\bclaude\b|\banthropic\b", "Claude Pro"),
    (r"\bgaana\b", "Gaana"),
    (r"\bjiosaavn\b|\bsaavn\b", "JioSaavn"),
    (r"\bxbox\b", "Xbox Game Pass"),
    (r"\bsteam\b", "Steam"),
    (r"\bnintendo\b", "Nintendo Switch Online"),
    (r"\bcult[\.\s]?fit\b|\bcultfit\b|\bcure[\.\s]?fit\b", "Cult.fit"),
    (r"\bjio\s*fiber\b|\bjiofiber\b", "JioFiber"),
    (r"\bairtel\s*(?:xstream|black|broadband|postpaid)?\b", "Airtel"),
    (r"\bact\s*fibernet\b", "ACT Fibernet"),
    (r"\bswiggy\s*one\b", "Swiggy One"),
    (r"\bswiggy\b", "Swiggy"),
    (r"\bzomato\s*gold\b", "Zomato Gold"),
    (r"\bzomato\b", "Zomato"),
    (r"\bblinkit\b", "Blinkit"),
    (r"\bzepto\b", "Zepto"),
    (r"\bbig\s*basket\b|\bbigbasket\b", "BigBasket"),
    (r"\buber\b", "Uber"),
    (r"\bola\s*cabs?\b|\bolacabs\b", "Ola"),
    (r"\bamazon\b", "Amazon"),
    (r"\bflipkart\b", "Flipkart"),
    (r"\bnotion\b", "Notion"),
    (r"\bcanva\b", "Canva"),
    (r"\bdropbox\b", "Dropbox"),
    (r"\bplaystation\b|\bpsn\b", "PlayStation Plus"),
    (r"\btimes\s*prime\b", "Times Prime"),
    (r"\bsony\s*liv\b|\bsonylib\b|\bsonyliv\b", "SonyLIV"),
    (r"\bzee5\b", "ZEE5"),
    (r"\blinkedin\b", "LinkedIn Premium"),
    (r"\bgold'?s\s*gym\b", "Gold's Gym"),
]

# Service categories for Duplicate / Overlap Subscription Detection
SERVICE_CATEGORY_MAP: Dict[str, str] = {
    "Netflix": "Streaming",
    "Amazon Prime": "Streaming",
    "JioHotstar": "Streaming",
    "YouTube Premium": "Streaming",
    "Apple TV+": "Streaming",
    "SonyLIV": "Streaming",
    "ZEE5": "Streaming",
    "Spotify": "Music",
    "Apple Music": "Music",
    "YouTube Music": "Music",
    "Gaana": "Music",
    "JioSaavn": "Music",
    "Google One": "Cloud Storage",
    "Apple Services": "Cloud Storage",
    "Dropbox": "Cloud Storage",
    "Microsoft OneDrive": "Cloud Storage",
    "PlayStation Plus": "Gaming",
    "Xbox Game Pass": "Gaming",
    "Steam": "Gaming",
    "Nintendo Switch Online": "Gaming",
    "OpenAI": "Productivity & AI",
    "Claude Pro": "Productivity & AI",
    "Notion": "Productivity & AI",
    "Canva": "Productivity & AI",
    "Adobe Creative Cloud": "Productivity & AI",
    "Microsoft 365": "Productivity & AI",
    "LinkedIn Premium": "Productivity & AI",
    "Cult.fit": "Fitness & Wellness",
    "Gold's Gym": "Fitness & Wellness",
    "JioFiber": "Broadband & Telecom",
    "Airtel": "Broadband & Telecom",
    "ACT Fibernet": "Broadband & Telecom",
    "Swiggy One": "Delivery Membership",
    "Zomato Gold": "Delivery Membership",
    "Times Prime": "Bundle Membership",
}

KEYWORD_SERVICE_CATEGORIES: List[Tuple[str, str]] = [
    (r"\b(?:stream|tv|cinema|movie|video|flix|ott|hotstar|sonyliv|zee5|prime)\b", "Streaming"),
    (r"\b(?:music|audio|spotify|saavn|gaana|wynk|tidal)\b", "Music"),
    (r"\b(?:cloud|storage|drive|icloud|dropbox|backup)\b", "Cloud Storage"),
    (r"\b(?:game|gaming|xbox|playstation|psn|steam|nintendo)\b", "Gaming"),
    (r"\b(?:gym|fit|fitness|yoga|wellness|pilates)\b", "Fitness & Wellness"),
    (r"\b(?:ai|gpt|claude|notion|figma|canva|adobe|office|365|software|saas)\b", "Productivity & AI"),
    (r"\b(?:fiber|fibernet|broadband|wifi|telecom|mobile|airtel|jio)\b", "Broadband & Telecom"),
    (r"\b(?:news|times|magazine|journal|medium|substack)\b", "News & Reading"),
]


def get_service_category(merchant: str, raw_descriptions: Optional[List[str]] = None) -> str:
    """Resolve an intelligible service category (Streaming, Music, Cloud Storage, Gaming, etc.) for overlap detection."""
    if merchant in SERVICE_CATEGORY_MAP:
        return SERVICE_CATEGORY_MAP[merchant]
    probe = f"{merchant} {' '.join(raw_descriptions or [])}".lower()
    for pat, cat in KEYWORD_SERVICE_CATEGORIES:
        if re.search(pat, probe, re.IGNORECASE):
            return cat
    return "General Subscriptions"

COMPILED_ALIAS_RULES: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(pat, re.IGNORECASE), label) for pat, label in CANONICAL_ALIAS_RULES
]

DOMAIN_SUFFIX_RE = re.compile(r"\.(?:com|in|co\.in|org|net|io|app)\b", re.IGNORECASE)
PAYEE_NOISE_RE = re.compile(
    r"\b(?:subscription|subs|autopay|e-?mandate|mandate|recurring|renewal|monthly|annual|plan|"
    r"payment|payments|pay|billpay|bill|si|nach|ecs|ach|upi|imps|neft|rtgs|pos|card|debit|"
    r"credit|india|ind|pvt|ltd|limited|private|services?|inc|llc|corp|online|digital)\b",
    re.IGNORECASE,
)
REF_ID_RE = re.compile(r"(?:\*\d{2,}|#\d{2,}|\b\d{4,}\b)")
MERCHANT_PUNCT_RE = re.compile(r"[^a-zA-Z0-9\s.+&'-]")


def normalize_payee(
    raw_payee: str,
    user_aliases: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Normalise noisy merchant/payee variants (e.g. NETFLIX.COM, NETFLIX SUBSCRIPTION,
    NETFLIX PAYMENT, NETFLIX INDIA) into a consistent canonical identity while
    preserving the original description separately.
    """
    original = (raw_payee or "").strip()
    if not original:
        return {
            "original_payee": "",
            "canonical_merchant": "Unknown",
            "normalized_key": "unknown",
            "confidence": 0.0,
            "match_reason": "Empty payee/description.",
        }

    # Check explicit user alias override first
    raw_low_key = re.sub(r"[^a-z0-9]+", "", original.lower())
    if user_aliases and raw_low_key in user_aliases:
        target = user_aliases[raw_low_key]
        return {
            "original_payee": original,
            "canonical_merchant": target,
            "normalized_key": re.sub(r"[^a-z0-9]+", "", target.lower()),
            "confidence": 1.0,
            "match_reason": f"Matched user-confirmed merchant alias '{target}'.",
        }

    # Clean narrative before rule/token normalisation
    cleaned_base = extract_merchant_name(original)
    candidate_text = f"{original} {cleaned_base}"

    # Remove domains, txn IDs, punctuation noise for token inspection
    stripped = DOMAIN_SUFFIX_RE.sub(" ", original)
    stripped = REF_ID_RE.sub(" ", stripped)
    stripped = stripped.replace("/", " ").replace("_", " ").replace("-", " ").replace("*", " ")
    stripped = PAYEE_NOISE_RE.sub(" ", stripped)
    stripped = MERCHANT_PUNCT_RE.sub(" ", stripped)
    stripped = MULTISPACE_RE.sub(" ", stripped).strip()

    # If stripping removed everything (e.g., "SUBSCRIPTION PAYMENT"), fall back to heuristic extractor
    if not stripped:
        stripped = cleaned_base

    stripped_key = re.sub(r"[^a-z0-9]+", "", stripped.lower())
    if user_aliases and stripped_key in user_aliases:
        target = user_aliases[stripped_key]
        return {
            "original_payee": original,
            "canonical_merchant": target,
            "normalized_key": re.sub(r"[^a-z0-9]+", "", target.lower()),
            "confidence": 0.99,
            "match_reason": f"Matched user-confirmed alias '{target}' after noise removal.",
        }

    # Apply canonical subscription & merchant alias rules
    for pattern, canonical in COMPILED_ALIAS_RULES:
        if pattern.search(candidate_text) or pattern.search(stripped):
            return {
                "original_payee": original,
                "canonical_merchant": canonical,
                "normalized_key": re.sub(r"[^a-z0-9]+", "", canonical.lower()),
                "confidence": 0.97,
                "match_reason": f"Normalised '{original[:48]}' to '{canonical}' via merchant alias & descriptor cleanup.",
            }

    # Deterministic cleaned fallback (preserve core words without merging unrelated names)
    words = [w for w in stripped.split() if len(w) >= 2 or w.isalnum()][:4]
    canonical_fallback = " ".join(words).title()[:60] if words else cleaned_base
    if not canonical_fallback:
        canonical_fallback = "Unknown"
    norm_key = re.sub(r"[^a-z0-9]+", "", canonical_fallback.lower()) or "unknown"

    return {
        "original_payee": original,
        "canonical_merchant": canonical_fallback,
        "normalized_key": norm_key,
        "confidence": 0.88 if canonical_fallback != "Unknown" else 0.0,
        "match_reason": f"Cleaned whitespace, punctuation, and transaction IDs into '{canonical_fallback}'.",
    }


def find_uncertain_merchant_groups(
    merchant_counts: Dict[str, int],
    min_similarity: float = 0.76,
    max_similarity: float = 0.96,
) -> List[Dict[str, Any]]:
    """
    Identify uncertain merchant pairs (e.g. 'Gym Plus' vs 'Gym Plus Fitness') for optional
    user confirmation without automatically merging unrelated merchants.
    """
    names = [m for m in sorted(merchant_counts.keys()) if m and m != "Unknown"]
    suggestions: List[Dict[str, Any]] = []
    seen_pairs: set[Tuple[str, str]] = set()

    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            la, lb = a.lower(), b.lower()
            # Guard against merging distinct variants with explicit different service modifiers
            if ("prime" in la) != ("prime" in lb) or ("store" in la) != ("store" in lb):
                continue
            ratio = SequenceMatcher(None, la, lb).ratio()
            toks_a = set(re.findall(r"[a-z0-9]+", la))
            toks_b = set(re.findall(r"[a-z0-9]+", lb))
            shared_root = bool(toks_a & toks_b) and (min(len(la), len(lb)) >= 4)

            if min_similarity <= ratio < max_similarity and shared_root:
                pair_key = (a, b)
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)
                suggested_target = a if merchant_counts.get(a, 0) >= merchant_counts.get(b, 0) else b
                other = b if suggested_target == a else a
                suggestions.append(
                    {
                        "primary_merchant": suggested_target,
                        "similar_merchant": other,
                        "similarity_score": round(ratio, 2),
                        "combined_transactions": merchant_counts.get(a, 0) + merchant_counts.get(b, 0),
                        "reason": f"'{other}' is {(ratio * 100):.0f}% similar to '{suggested_target}'. Confirm only if they belong to the same payee.",
                    }
                )
    return suggestions[:10]
