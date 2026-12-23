import calendar
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from pymongo.database import Database

from app.core.config import get_settings
from app.core.database import VALID_CATEGORY_NAMES, to_decimal
from app.services.analytics_service import AnalyticsService
from app.services.anomaly_service import AnomalyService
from app.services.budget_service import BudgetService
from app.services.forecasting_service import ForecastingService
from app.services.insight_service import InsightService
from app.services.subscription_analytics_service import SubscriptionAnalyticsService

MONTH_NAME_MAP = {name.lower(): idx for idx, name in enumerate(calendar.month_name) if name}
MONTH_ABBR_MAP = {name.lower(): idx for idx, name in enumerate(calendar.month_abbr) if name}

# Natural English, Tamil script, and Tanglish keyword maps
CATEGORY_ALIASES: List[Tuple[str, Tuple[str, ...]]] = [
    ("Food & Dining", ("food & dining", "food", "dining", "restaurant", "restaurants", "lunch", "dinner", "breakfast", "coffee", "snack", "saapadu", "sapadu", "sappadu", "tiffin", "உணவு", "சாப்பாடு")),
    ("Groceries", ("groceries", "grocery", "supermarket", "vegetables", "milk", "maligai", "மளிகை", "காய்கறி")),
    ("Housing & Rent", ("housing & rent", "housing", "rent", "house rent", "lease", "maintenance", "vaadagai", "vadagai", "வாடகை")),
    ("Transportation", ("transportation", "transport", "commute", "cab", "auto", "metro", "bus", "petrol", "diesel", "fuel", "parking", "toll")),
    ("Travel", ("travel", "flight", "hotel", "train", "vacation", "trip", "payanam", "பயணம்")),
    ("Shopping", ("shopping", "clothes", "apparel", "electronics", "gadget", "gadgets", "purchase")),
    ("Utilities", ("utilities", "utility", "electricity", "water bill", "gas bill", "broadband", "internet", "wifi", "mobile bill", "recharge", "current bill", "eb bill", "மின்சாரம்")),
    ("Healthcare", ("healthcare", "health care", "medical", "medicine", "medicines", "pharmacy", "hospital", "doctor", "clinic", "maruthuvam", "மருத்துவம்")),
    ("Education", ("education", "tuition", "course", "courses", "books", "college", "school", "fees", "padippu", "படிப்பு", "கல்வி")),
    ("Entertainment", ("entertainment", "movie", "movies", "cinema", "concert", "games", "gaming")),
    ("Subscriptions", ("subscriptions", "subscription", "ott", "membership", "memberships", "plan")),
    ("Insurance", ("insurance", "policy", "premium", "lic", "term plan")),
    ("Investments", ("investments", "investment", "sip", "mutual fund", "stocks", "equity", "fd", "ppf", "nps", "mutal fund")),
    ("ATM Withdrawals", ("atm", "cash withdrawal", "withdrawals", "withdrawal")),
    ("Transfers", ("transfers", "transfer", "self transfer")),
    ("Income", ("income", "salary", "payroll", "stipend", "bonus", "dividend", "sambalam", "sampalam", "varumanam", "வருமானம்", "சம்பளம்")),
]

GREETING_TOKENS = {
    "hi", "hello", "hey", "helo", "hii", "greetings", "good morning", "good afternoon", "good evening",
    "vanakkam", "vanakam", "vannakam", "வணக்கம்", "namaste", "howdy", "sup", "yo",
}
HOW_ARE_YOU_PHRASES = ("how are you", "how r u", "epdi iruka", "eppadi iruka", "eppadi irukinga", "epdi irukinga", "எப்படி இருக்கீங்க", "நலமா")
THANKS_TOKENS = {"thanks", "thank you", "thankyou", "thx", "ty", "nandri", "நன்றி", "ok", "okay", "cool", "great", "awesome", "got it", "understood", "bye", "goodbye"}
HELP_PHRASES = (
    "what can you do", "how do you work", "help", "what can i ask", "capabilities", "features",
    "who are you", "what are you", "what is vaultsense", "enna panna mudiyum", "என்ன செய்ய முடியும்", "உதவி",
)

CONCEPT_EXPLANATIONS: List[Tuple[Tuple[str, ...], str, str]] = [
    (
        ("what is savings rate", "savings rate mean", "how is savings rate calculated", "savings rate formula"),
        "concept_explanation",
        "Savings Rate measures the percentage of your total income you keep after expenses:\nSavings Rate = ((Total Income - Total Expenses) / Total Income) × 100.\nYou can ask 'What is my savings rate this month?' anytime to see your live figure.",
    ),
    (
        ("what is expense ratio", "expense ratio mean", "expense ratio formula"),
        "concept_explanation",
        "Expense Ratio shows what percentage of your income goes toward ordinary expenses:\nExpense Ratio = (Total Expenses / Total Income) × 100 (excluding internal transfers/investments when configured in Settings).",
    ),
    (
        ("how does anomaly", "what is anomaly", "isolation forest", "fraud"),
        "concept_explanation",
        "VaultSense uses Isolation Forest combined with your personal spending baselines (transaction size, category norms, and merchant frequency) to flag unusual patterns for review. Flagged items are never automatically treated as fraud—you can mark them Expected or Dismiss them.",
    ),
    (
        ("what is health score", "financial health score", "how is health score"),
        "concept_explanation",
        "VaultSense's Financial Health Score is an explainable 0–100 index combining Savings Rate, Budget Adherence, Expense Stability, Spending Concentration, and Recurring Burden. It is a personal wellness indicator, not an official credit score.",
    ),
    (
        ("categorisation", "categorization", "tf-idf", "how does ml", "ml model"),
        "concept_explanation",
        "VaultSense classifies transactions across 17 categories using TF-IDF text vectorisation + Logistic Regression trained on cleaned transaction descriptions, amounts, and types. When you correct a category manually, you can retrain the model with your confirmed feedback.",
    ),
]

TAMIL_THIS_MONTH_RE = re.compile(r"\b(?:this month|current month|intha masam|indha maasam|indha masam|intha maasam)\b|இந்த\s*மாதம்", re.IGNORECASE)
TAMIL_LAST_MONTH_RE = re.compile(r"\b(?:last month|previous month|prev month|pona masam|poya masam|muntha masam|munna masam)\b|கடந்த\s*மாதம்", re.IGNORECASE)
TAMIL_NEXT_MONTH_RE = re.compile(r"\b(?:next month|upcoming month|adutha masam|aduththa maasam|future month)\b|அடுத்த\s*மாதம்", re.IGNORECASE)

FOLLOWUP_PRONOUN_RE = re.compile(
    r"\b(?:what about|how about|and for|and in|about that|compare it|compare that|that month|same for|instead|adhu|athu|adhuku)\b",
    re.IGNORECASE,
)
ELABORATE_RE = re.compile(
    r"^(?:why|how|explain|explain more|tell me more|more details|details|breakdown|elaborate|enna karanam|yen|ஏன்|விளக்கு)\??$",
    re.IGNORECASE,
)


def _contains_tamil_script(text: str) -> bool:
    return any("\u0B80" <= ch <= "\u0BFF" for ch in text)


def _is_tanglish(low: str) -> bool:
    tanglish_markers = (
        "vanakkam", "nandri", "selavu", "evlo", "masam", "maasam", "semippu",
        "sambalam", "varumanam", "saapadu", "sapadu", "vaadagai", "epdi",
        "eppadi", "adhigam", "kammi", "thaanducha", "yerucha", "micham", "intha", "pona", "adutha",
    )
    words = set(re.findall(r"[a-z]+", low))
    return bool(words & set(tanglish_markers))


def _extract_months_from_question(question: str, available_months: List[str]) -> List[str]:
    low = question.lower()
    matched: List[str] = []

    # Explicit YYYY-MM
    for ym in re.findall(r"\b(20\d{2}-\d{2})\b", low):
        if ym in available_months and ym not in matched:
            matched.append(ym)

    # Month names matched against available_months (most recent matching year)
    all_month_names = {**MONTH_NAME_MAP, **MONTH_ABBR_MAP}
    for word in re.findall(r"[a-z]+", low):
        if word in all_month_names:
            m_num = all_month_names[word]
            candidates = [ym for ym in sorted(available_months) if ym.endswith(f"-{m_num:02d}")]
            if candidates and candidates[-1] not in matched:
                matched.append(candidates[-1])

    # Relative months (English + Tamil + Tanglish)
    if available_months:
        if TAMIL_THIS_MONTH_RE.search(low):
            lm = available_months[-1]
            if lm not in matched:
                matched.append(lm)
        if TAMIL_LAST_MONTH_RE.search(low) and len(available_months) >= 2:
            pm = available_months[-2]
            if pm not in matched:
                matched.append(pm)

    return matched


def _extract_category_from_text(low: str) -> Optional[str]:
    # Check full canonical category names first
    for cat in VALID_CATEGORY_NAMES:
        if cat.lower() in low:
            return cat
    for cat, keywords in CATEGORY_ALIASES:
        for kw in keywords:
            if re.search(rf"(?:^|\b|\s){re.escape(kw)}(?:\b|\s|$)", low):
                return cat
    return None


def _extract_merchant_from_text(low: str, known_merchants: List[str]) -> Optional[str]:
    # Sort longest first so "Amazon Prime" matches before "Amazon"
    for merch in sorted(known_merchants, key=len, reverse=True):
        m_low = merch.lower().strip()
        if len(m_low) < 3 or m_low in {"unknown", "other", "income", "food"}:
            continue
        if re.search(rf"(?:^|\b){re.escape(m_low)}(?:\b|$)", low):
            return merch
    return None


class AssistantService:
    """
    Context-aware deterministic financial assistant:
    Question + Conversation History -> Multilingual Intent & Entity Identification ->
    Authenticated DB Retrieval -> Deterministic Calculation -> Optional LLM Phrasing ->
    Clear, Accurate, Non-Fabricated Response (with clarification on ambiguity).
    """

    def __init__(self, db: Database) -> None:
        self.db = db

    def answer_question(
        self,
        user_id: str,
        question: str,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        clean_q = question.strip()
        low = clean_q.lower()
        hist = history or []
        tamil_or_tanglish = _contains_tamil_script(clean_q) or _is_tanglish(low)

        analytics = AnalyticsService(self.db)
        overview = analytics.get_overview(user_id)
        trends = overview["monthly_trends"]
        available_months = [t["month"] for t in trends]
        latest_month = available_months[-1] if available_months else None
        tx_count = overview["summary"]["transaction_count"]

        # 0. Pre-data conversational intents (greetings, thanks, help, financial concepts)
        pre_result = self._handle_conversational_or_conceptual(low, clean_q, tx_count, tamil_or_tanglish)
        if pre_result is not None:
            intent, facts, deterministic_answer = pre_result
            return self._finalize_response(clean_q, intent, facts, deterministic_answer, hist, allow_llm=False)

        if tx_count == 0:
            return {
                "intent": "no_data",
                "answer": (
                    "You do not have any confirmed transactions in VaultSense yet. "
                    "Please upload and confirm a bank statement (PDF, CSV, or XLSX) or add manual transactions first so I can calculate verified answers from your records."
                ),
                "supporting_facts": {},
                "used_llm": False,
            }

        # Collect known merchants for this authenticated user only
        raw_merchants = self.db.transactions.distinct("merchant", {"user_id": user_id})
        known_merchants = [str(m) for m in raw_merchants if m and str(m) != "Unknown"]

        context = self._extract_context_from_history(hist, available_months, known_merchants)
        mentioned_months = _extract_months_from_question(clean_q, available_months)
        mentioned_category = _extract_category_from_text(low)
        mentioned_merchant = _extract_merchant_from_text(low, known_merchants)

        intent, facts, deterministic_answer = self._resolve_intent_and_compute(
            user_id=user_id,
            clean_question=clean_q,
            low_question=low,
            overview=overview,
            available_months=available_months,
            latest_month=latest_month,
            mentioned_months=mentioned_months,
            mentioned_category=mentioned_category,
            mentioned_merchant=mentioned_merchant,
            context=context,
            analytics=analytics,
            tamil_or_tanglish=tamil_or_tanglish,
        )

        # Keep clarification_needed and concise factual replies safe; allow optional LLM phrasing when configured
        allow_llm = intent not in {"clarification_needed", "out_of_scope", "greeting", "acknowledgment"}
        return self._finalize_response(clean_q, intent, facts, deterministic_answer, hist, allow_llm=allow_llm)

    def _finalize_response(
        self,
        question: str,
        intent: str,
        facts: Dict[str, Any],
        deterministic_answer: str,
        history: List[Dict[str, Any]],
        allow_llm: bool,
    ) -> Dict[str, Any]:
        final_answer = deterministic_answer
        used_llm = False
        settings = get_settings()
        if allow_llm and settings.LLM_API_KEY.strip():
            llm_reply = self._try_llm_explanation(question, intent, facts, deterministic_answer, history)
            if llm_reply:
                final_answer = llm_reply
                used_llm = True

        return {
            "intent": intent,
            "answer": final_answer,
            "supporting_facts": facts,
            "used_llm": used_llm,
        }

    def _handle_conversational_or_conceptual(
        self,
        low: str,
        clean_q: str,
        tx_count: int,
        tamil_or_tanglish: bool,
    ) -> Optional[Tuple[str, Dict[str, Any], str]]:
        stripped_words = re.findall(r"[a-z\u0B80-\u0BFF]+", low)
        word_join = " ".join(stripped_words)

        # Conceptual VaultSense / finance Q&A (works even with 0 transactions, unless user asks for "my" live numbers)
        asks_personal_metric = any(p in low for p in (" my ", "i ", "in 20", "this month", "last month", "intha masam", "pona masam"))
        if not asks_personal_metric:
            if any(p in low for p in HELP_PHRASES):
                return (
                    "help_capabilities",
                    {"supported_topics": ["spending", "income", "categories", "merchants", "comparisons", "budgets", "subscriptions", "anomalies", "forecasts", "health_score"]},
                    "I answer questions deterministically from your verified VaultSense records in English, simple English, and Tamil/Tanglish:\n"
                    "• Monthly or category spending (e.g. 'How much did I spend on Food this month?' or 'Intha masam selavu evlo?')\n"
                    "• Income & savings rate (e.g. 'How much did I save in November?')\n"
                    "• Month comparisons (e.g. 'Compare October and November' or 'October vs November')\n"
                    "• Budgets, recurring subscriptions & price increases, anomaly alerts, and savings predictions.",
                )

            for triggers, intent_name, explanation in CONCEPT_EXPLANATIONS:
                if any(t in low for t in triggers):
                    return intent_name, {}, explanation

        # Pure greetings & acknowledgments (without embedded finance questions)
        has_finance_keyword = any(
            k in low
            for k in (
                "spend", "spent", "expense", "save", "saving", "budget", "income", "salary",
                "transaction", "category", "highest", "compare", "anomal", "predict", "forecast",
                "subscription", "price", "health score", "selavu", "semippu", "sambalam", "varumanam",
                "evlo", "செலவு", "சேமிப்பு", "சம்பளம்", "வருமானம்",
            )
        )

        if not has_finance_keyword:
            if any(p in word_join for p in HOW_ARE_YOU_PHRASES):
                prefix = "Vanakkam! " if tamil_or_tanglish else ""
                reply = (
                    f"{prefix}I'm doing great and ready to analyse your finances. "
                    + (
                        f"You currently have {tx_count} verified transactions in your vault. What would you like to check?"
                        if tx_count > 0
                        else "Upload a bank statement whenever you're ready, or ask me any financial question."
                    )
                )
                return "greeting", {"transaction_count": tx_count}, reply

            if word_join in GREETING_TOKENS or (len(stripped_words) <= 3 and any(w in GREETING_TOKENS for w in stripped_words)):
                prefix = "Vanakkam! " if tamil_or_tanglish else "Hello! "
                reply = (
                    f"{prefix}I'm the VaultSense AI Financial Assistant. Ask me about your monthly spending, "
                    "top categories, merchant totals, budgets, recurring subscriptions, price hikes, anomalies, or savings forecasts."
                )
                return "greeting", {"transaction_count": tx_count}, reply

            if word_join in THANKS_TOKENS or (len(stripped_words) <= 3 and any(w in THANKS_TOKENS for w in stripped_words)):
                prefix = "Mikka nandri! " if tamil_or_tanglish else "You're welcome! "
                return "acknowledgment", {}, f"{prefix}Let me know anytime if you'd like to check another month, category, budget, or forecast."

        return None

    def _extract_context_from_history(
        self,
        history: List[Dict[str, Any]],
        available_months: List[str],
        known_merchants: List[str],
    ) -> Dict[str, Any]:
        last_intent: Optional[str] = None
        last_months: List[str] = []
        last_category: Optional[str] = None
        last_merchant: Optional[str] = None

        for msg in reversed(history[-8:]):
            text = str(msg.get("text") or "")
            low = text.lower()
            if msg.get("role") == "assistant" and not last_intent and msg.get("intent"):
                last_intent = str(msg["intent"])
            if not last_months:
                ms = _extract_months_from_question(text, available_months)
                if ms:
                    last_months = ms
            if not last_category:
                cat = _extract_category_from_text(low)
                if cat:
                    last_category = cat
            if not last_merchant:
                merch = _extract_merchant_from_text(low, known_merchants)
                if merch:
                    last_merchant = merch

        return {
            "last_intent": last_intent,
            "last_months": last_months,
            "last_category": last_category,
            "last_merchant": last_merchant,
        }

    def _resolve_intent_and_compute(
        self,
        user_id: str,
        clean_question: str,
        low_question: str,
        overview: Dict[str, Any],
        available_months: List[str],
        latest_month: Optional[str],
        mentioned_months: List[str],
        mentioned_category: Optional[str],
        mentioned_merchant: Optional[str],
        context: Dict[str, Any],
        analytics: AnalyticsService,
        tamil_or_tanglish: bool,
    ) -> Tuple[str, Dict[str, Any], str]:
        is_followup = bool(FOLLOWUP_PRONOUN_RE.search(low_question))
        is_elaborate = bool(ELABORATE_RE.match(clean_question))
        last_intent = context.get("last_intent")

        # Handle "Why?" / "Explain more" / "Details" follow-ups using prior intent
        if is_elaborate and last_intent:
            return self._handle_followup_elaboration(
                user_id=user_id,
                last_intent=last_intent,
                context=context,
                overview=overview,
                latest_month=latest_month,
                analytics=analytics,
            )

        # 1. Compare two months (supports "compare", "vs", "versus", "difference", or follow-up month comparison)
        compare_signals = any(k in low_question for k in ("compare", " vs ", "versus", "difference", "vithyasam", "ஒப்பிடு"))
        if compare_signals:
            months_for_cmp = list(mentioned_months)
            if len(months_for_cmp) == 1 and context["last_months"]:
                prev_m = context["last_months"][0]
                if prev_m != months_for_cmp[0]:
                    months_for_cmp.insert(0, prev_m)
            elif len(months_for_cmp) == 0 and len(available_months) >= 2 and (
                "previous" in low_question or "last month" in low_question or "pona masam" in low_question or "months" in low_question
            ):
                months_for_cmp = [available_months[-2], available_months[-1]]

            if len(months_for_cmp) >= 2:
                m1, m2 = months_for_cmp[0], months_for_cmp[1]
                cat_scope = mentioned_category or (context["last_category"] if is_followup else None)
                ov1 = analytics.get_overview(user_id, month=m1, category=cat_scope)["summary"]
                ov2 = analytics.get_overview(user_id, month=m2, category=cat_scope)["summary"]
                diff = round(ov2["total_expenses"] - ov1["total_expenses"], 2)
                direction = "more" if diff > 0 else ("less" if diff < 0 else "the same")
                scope_lbl = f" ({cat_scope})" if cat_scope else ""
                facts = {
                    "month_1": m1,
                    "month_1_summary": ov1,
                    "month_2": m2,
                    "month_2_summary": ov2,
                    "category": cat_scope,
                    "expense_difference": diff,
                }
                if diff == 0:
                    delta_phrase = f"identical spending in {m1} and {m2}"
                else:
                    delta_phrase = f"₹{abs(diff):,.2f} {direction} in {m2}"
                ans = (
                    f"Comparing {m1} and {m2}{scope_lbl}: You spent ₹{ov1['total_expenses']:,.2f} in {m1} and "
                    f"₹{ov2['total_expenses']:,.2f} in {m2} ({delta_phrase})."
                )
                if not cat_scope:
                    ans += (
                        f" Net savings moved from ₹{ov1['net_savings']:,.2f} ({ov1['savings_rate']:.1f}%) to "
                        f"₹{ov2['net_savings']:,.2f} ({ov2['savings_rate']:.1f}%)."
                    )
                return "compare_months", facts, ans

            if len(available_months) >= 2:
                return (
                    "clarification_needed",
                    {"available_months": available_months},
                    f"Which two months would you like me to compare? Your uploaded history covers: {', '.join(available_months)}.",
                )
            return (
                "compare_months",
                {"available_months": available_months},
                f"You currently have transactions only in {available_months[0] if available_months else 'one month'}. Upload another month's statement to compare.",
            )

        # 2. Top / largest transactions
        if any(k in low_question for k in ("top ", "largest", "biggest", "most expensive", "periya selavu")) and any(
            k in low_question for k in ("transaction", "transactions", "spend", "spends", "expense", "expenses", "purchase", "purchases", "selavu", "5", "five", "3", "three", "10", "ten")
        ):
            top_n = 5
            num_match = re.search(r"\b(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\b", low_question)
            word_num_map = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
            if num_match:
                tok = num_match.group(1)
                parsed_n = int(tok) if tok.isdigit() else word_num_map.get(tok, 5)
                top_n = max(1, min(10, parsed_n))

            target_m = mentioned_months[0] if mentioned_months else (context["last_months"][0] if is_followup and context["last_months"] else None)
            target_cat = mentioned_category or (context["last_category"] if is_followup and last_intent == "top_transactions" else None)

            tx_filter: Dict[str, Any] = {"user_id": user_id, "transaction_type": "debit"}
            if target_cat:
                tx_filter["category"] = target_cat
            txs = list(self.db.transactions.find(tx_filter))
            if target_m:
                txs = [t for t in txs if t["transaction_date"].strftime("%Y-%m") == target_m]
            txs.sort(key=lambda t: float(to_decimal(t["amount"])), reverse=True)
            top_items = [
                {
                    "date": t["transaction_date"].strftime("%Y-%m-%d"),
                    "merchant": t.get("merchant", "Unknown"),
                    "category": t.get("category", "Other"),
                    "amount": float(to_decimal(t["amount"])),
                }
                for t in txs[:top_n]
            ]
            if not top_items:
                return "top_transactions", {"top_transactions": []}, "No matching debit transactions found for that filter."
            lines = [f"{i+1}. {x['merchant']} ({x['category']}) on {x['date']}: ₹{x['amount']:,.2f}" for i, x in enumerate(top_items)]
            scope_note = f" in {target_m}" if target_m else ""
            cat_note = f" for {target_cat}" if target_cat else ""
            return "top_transactions", {"top_transactions": top_items, "month": target_m, "category": target_cat}, (
                f"Here are your top {len(top_items)} debit transaction(s){cat_note}{scope_note}:\n" + "\n".join(lines)
            )

        # 3. Recurring Subscriptions & Price Increase Intelligence
        if any(
            k in low_question
            for k in (
                "subscription", "subscriptions", "recurring", "autopay", "price increase",
                "price hike", "price rise", "rate increase", "forgotten", "where did my salary go",
                "vela yer", "rate yer",
            )
        ):
            intel = SubscriptionAnalyticsService(self.db, demo=False).sync_and_get_intelligence(user_id)
            s = intel["summary"]
            if s["recurring_count"] == 0:
                return (
                    "subscription_intelligence",
                    s,
                    "No confirmed 3+ month recurring subscriptions are detected in your vault records yet. You can check Spending Behaviour & Subscriptions or load a 3+ month statement.",
                )
            lines = [
                f"• {r['merchant']}: ₹{r['monthly_cost']:,.2f}/mo (est. ₹{r['annual_cost']:,.2f}/yr, {r['occurrence_count']} charges)"
                + (f" — Price increased +{r['percentage_increase']:.1f}%" if r["has_price_increase"] else "")
                for r in intel["recurring_payments"][:5]
            ]
            return (
                "subscription_intelligence",
                {"summary": s, "price_increase_alerts": intel["price_increase_alerts"]},
                f"You have {s['recurring_count']} confirmed recurring commitment(s) totalling ₹{s['total_monthly_commitments']:,.2f}/month "
                f"(estimated ₹{s['estimated_annual_cost']:,.2f}/year), with {s['price_increase_events_count']} price hike alert(s):\n"
                + "\n".join(lines),
            )

        # 4. Anomaly / Unusual Expense Alerts
        if any(k in low_question for k in ("anomal", "unusual", "suspicious", "flagged", "weird", "unexpected", "pudusa", "spike alert")):
            alerts = AnomalyService(self.db).list_anomalies(user_id)
            active = [a for a in alerts if a.get("status") == "active"]
            target_alerts = active if active else alerts
            if not target_alerts:
                return "anomaly_alerts", {"alerts": []}, "No unusual expenses are currently flagged in your vault."
            lines = [
                f"• {a['transaction']['merchant']} ({a['transaction']['transaction_date']}): ₹{a['transaction']['amount']:,.2f} [{a['severity']}] — {a['reasons'][0] if a.get('reasons') else 'Unusual deviation'}"
                for a in target_alerts[:5]
            ]
            return (
                "anomaly_alerts",
                {"active_count": len(active), "total_alerts": len(alerts), "alerts": target_alerts[:5]},
                f"You have {len(active)} active unusual expense alert(s) ({len(alerts)} total):\n" + "\n".join(lines),
            )

        # 5. Savings / Expense Prediction
        if any(k in low_question for k in ("predict", "prediction", "forecast", "projected", "next month", "future", "expected expense", "expected saving")) or TAMIL_NEXT_MONTH_RE.search(low_question):
            pred = ForecastingService(self.db).predict_savings(user_id)
            if not pred["has_sufficient_data"]:
                return (
                    "savings_prediction",
                    pred,
                    "There is not enough historical monthly data yet to generate a reliable savings forecast.",
                )
            return (
                "savings_prediction",
                pred,
                f"Forecast for {pred['prediction_period']} ({pred['method']} across {pred['months_analyzed']} month(s)):\n"
                f"• Estimated Income: ₹{pred['predicted_income']:,.2f}\n"
                f"• Estimated Expenses: ₹{pred['predicted_expenses']:,.2f} (range ₹{pred['expense_lower_bound']:,.0f}–₹{pred['expense_upper_bound']:,.0f})\n"
                f"• Estimated Potential Savings: ₹{pred['predicted_savings']:,.2f} (range ₹{pred['savings_lower_bound']:,.0f}–₹{pred['savings_upper_bound']:,.0f})\n"
                "Note: These are statistical estimates based on historical patterns, not guaranteed outcomes.",
            )

        # 6. Financial Health Score
        if any(k in low_question for k in ("health score", "financial health", "health index", "my score", "grade")):
            hs = analytics.compute_financial_health_score(user_id)
            dims = [f"• {d['name']}: {d['score']}/{d['max_score']} — {d['detail']}" for d in hs["dimensions"]]
            return (
                "health_score",
                hs,
                f"Your VaultSense Financial Health Score is {hs['score']}/100 ({hs['grade']}):\n" + "\n".join(dims) + f"\n({hs['disclaimer']})",
            )

        # 7. Budget query
        if any(k in low_question for k in ("budget", "exceed", "exceeding", "limit", "thaanducha")):
            target_m = mentioned_months[0] if mentioned_months else latest_month
            budgets = BudgetService(self.db).list_budgets(user_id, month=target_m)
            if not budgets:
                return (
                    "budget_status",
                    {"month": target_m, "budgets": []},
                    f"No budgets are configured for {target_m} yet. You can create category or overall budgets in Budget Manager.",
                )
            cat_filter = mentioned_category
            matched_b = (
                [b for b in budgets if b["category"].lower() == cat_filter.lower()]
                if cat_filter
                else [b for b in budgets if b["category"].lower() in low_question or b["category"].split(" ")[0].lower() in low_question]
            )
            target_list = matched_b if matched_b else budgets
            lines = [
                f"• {b['category']} ({b['month']}): spent ₹{b['spent_amount']:,.2f} of ₹{b['limit_amount']:,.2f} ({b['utilisation_percent']:.1f}% — {b['alert_level'].replace('_', ' ')})"
                for b in target_list
            ]
            return "budget_status", {"month": target_m, "budgets": target_list}, "\n".join(lines)

        # 8. Improve savings / recommendations
        if any(k in low_question for k in ("improve", "save more", "way to save", "ways to save", "recommend", "reduce", "tips", "advice", "cut down", "epdi save")):
            insights = InsightService(self.db).get_monthly_insights(user_id, month=latest_month)
            opps = insights["savings_opportunities"]
            if not opps:
                s = overview["summary"]
                return "savings_recommendations", {"summary": s}, (
                    f"Your current overall savings rate is {s['savings_rate']:.1f}% (₹{s['net_savings']:,.2f}). "
                    "Set category budgets and review recurring subscriptions in Spending Behaviour to uncover targeted savings."
                )
            lines = [f"{i+1}. {o['message']}" for i, o in enumerate(opps[:3])]
            return (
                "savings_recommendations",
                {"opportunities": opps[:3]},
                "Based on your verified spending patterns, here are estimated opportunities (not guaranteed):\n" + "\n".join(lines),
            )

        # 9. Expense increases / decreases (MoM)
        if any(k in low_question for k in ("increase", "increased", "rose", "higher", "spike", "went up", "adhigam", "decreased", "reduced", "went down", "kammi")):
            target_m = mentioned_months[0] if mentioned_months else latest_month
            insights = InsightService(self.db).get_monthly_insights(user_id, month=target_m)
            wants_decreases = any(k in low_question for k in ("decrease", "decreased", "reduced", "went down", "kammi", "lower"))
            if not insights["previous_month"]:
                return (
                    "expense_increases",
                    {"month": target_m},
                    f"There is not enough previous-month history before {target_m} to compare category changes yet.",
                )
            changes = [c for c in insights["category_changes"] if (c["delta"] < 0 if wants_decreases else c["delta"] > 0)]
            if not changes:
                kind = "decreases" if wants_decreases else "increases"
                return "expense_increases", {"month": target_m, "changes": []}, f"No category {kind} were recorded in {target_m} compared with {insights['previous_month']}."
            lines = [
                f"• {c['category']}: {'+' if c['delta'] > 0 else '-'}₹{abs(c['delta']):,.2f} ({c['percent_change']:+.1f}% vs {insights['previous_month']})"
                for c in changes[:5]
            ]
            label = "decreased" if wants_decreases else "increased"
            return (
                "expense_increases",
                {"month": target_m, "previous_month": insights["previous_month"], "changes": changes[:5]},
                f"Categories that {label} in {target_m} compared with {insights['previous_month']}:\n" + "\n".join(lines),
            )

        # 10. Specific Merchant spend (e.g. "How much did I spend on Swiggy?", "Netflix total?")
        active_merchant = mentioned_merchant or (context["last_merchant"] if is_followup and not mentioned_category else None)
        if active_merchant and (
            mentioned_merchant
            or last_intent == "merchant_spend"
        ):
            target_m = mentioned_months[0] if mentioned_months else None
            txs = list(self.db.transactions.find({"user_id": user_id, "merchant": active_merchant, "transaction_type": "debit"}))
            if target_m:
                txs = [t for t in txs if t["transaction_date"].strftime("%Y-%m") == target_m]
            total_amt = sum(float(to_decimal(t["amount"])) for t in txs)
            scope = f"in {target_m}" if target_m else "across your recorded history"
            if not txs:
                return "merchant_spend", {"merchant": active_merchant, "month": target_m, "count": 0, "total": 0.0}, (
                    f"No debit transactions were found for {active_merchant} {scope}."
                )
            txs.sort(key=lambda t: t["transaction_date"], reverse=True)
            recent = [f"{t['transaction_date'].strftime('%Y-%m-%d')}: ₹{float(to_decimal(t['amount'])):,.2f}" for t in txs[:3]]
            return (
                "merchant_spend",
                {"merchant": active_merchant, "month": target_m, "count": len(txs), "total": round(total_amt, 2), "recent": recent},
                f"You spent ₹{total_amt:,.2f} at {active_merchant} across {len(txs)} transaction(s) {scope}. "
                f"Latest: {', '.join(recent)}.",
            )

        # 11. Income / Salary summary (when specifically asking about income/salary, not category share or "where did my salary go")
        if (
            any(k in low_question for k in ("income", "salary", "earned", "credited", "inflow", "sambalam", "sampalam", "varumanam", "வருமானம்", "சம்பளம்"))
            and not any(ex in low_question for ex in ("where", "highest", "most", "category", "consume", "consumes", "spent", "spend", "budget"))
        ):
            target_m = mentioned_months[0] if mentioned_months else None
            target_ov = analytics.get_overview(user_id, month=target_m) if target_m else overview
            s = target_ov["summary"]
            scope = f"in {target_m}" if target_m else "across your recorded history"
            return (
                "income_summary",
                {"scope": scope, "month": target_m, "total_income": s["total_income"], "net_savings": s["net_savings"]},
                f"Your verified total income {scope} is ₹{s['total_income']:,.2f} (against ₹{s['total_expenses']:,.2f} in expenses, leaving ₹{s['net_savings']:,.2f} net savings).",
            )

        # 12. Specific Category spend (direct or follow-up shift like "What about Food?" or "November?")
        effective_cat = mentioned_category or (
            context["last_category"]
            if last_intent == "category_spend" and (is_followup or mentioned_months)
            else None
        )
        if effective_cat and effective_cat != "Income":
            target_m = mentioned_months[0] if mentioned_months else (
                context["last_months"][0] if (is_followup and not mentioned_months and context["last_months"]) else None
            )
            target_ov = analytics.get_overview(user_id, month=target_m, category=effective_cat) if (target_m or effective_cat) else overview
            s = target_ov["summary"]
            # Get share from unfiltered month/overall breakdown
            base_ov = analytics.get_overview(user_id, month=target_m) if target_m else overview
            cat_entry = next((c for c in base_ov["category_breakdown"] if c["category"] == effective_cat), None)
            amt = cat_entry["amount"] if cat_entry else s["total_expenses"]
            cnt = cat_entry["count"] if cat_entry else s["transaction_count"]
            pct = cat_entry["percentage"] if cat_entry else 0.0
            scope = f"in {target_m}" if target_m else "across your recorded history"
            return (
                "category_spend",
                {"category": effective_cat, "month": target_m, "amount": amt, "count": cnt, "percentage": pct},
                f"Your spending on {effective_cat} {scope} is ₹{amt:,.2f} across {cnt} transaction(s)"
                + (f" ({pct:.1f}% of expenses in that scope)." if amt > 0 else "."),
            )

        # 13. Highest expense category / Where is my money going
        if any(k in low_question for k in ("highest", "most", "top category", "where is my money", "where did my money", "biggest category", "edhula adhigam")):
            target_m = mentioned_months[0] if mentioned_months else None
            target_ov = analytics.get_overview(user_id, month=target_m) if target_m else overview
            cats = target_ov["category_breakdown"]
            if not cats:
                return "highest_category", {}, "No expense categories recorded in the selected period."
            top3 = cats[:3]
            lines = [f"{i+1}. {c['category']}: ₹{c['amount']:,.2f} ({c['percentage']:.1f}%)" for i, c in enumerate(top3)]
            scope = f"in {target_m}" if target_m else "overall"
            return (
                "highest_category",
                {"scope": scope, "top_categories": top3},
                f"Your highest expense category {scope} is {top3[0]['category']} at ₹{top3[0]['amount']:,.2f} ({top3[0]['percentage']:.1f}% of expenses). Top categories:\n" + "\n".join(lines),
            )

        # 14. How much did I save / savings rate
        if any(k in low_question for k in ("save", "saved", "saving", "savings", "savings rate", "semippu", "micham", "சேமிப்பு")):
            target_m = mentioned_months[0] if mentioned_months else None
            target_ov = analytics.get_overview(user_id, month=target_m) if target_m else overview
            s = target_ov["summary"]
            scope = f"in {target_m}" if target_m else "overall across your recorded history"
            return (
                "savings_summary",
                {"scope": scope, "month": target_m, "summary": s},
                f"Your net savings {scope} is ₹{s['net_savings']:,.2f} "
                f"(Income ₹{s['total_income']:,.2f} minus Expenses ₹{s['total_expenses']:,.2f}), "
                f"a savings rate of {s['savings_rate']:.1f}%.",
            )

        # 15. Spending summary (ONLY when user actually asks about spending, expenses, or shifts month on a spending follow-up)
        asks_spending = any(
            k in low_question
            for k in (
                "spend", "spent", "spending", "expense", "expenses", "cost", "total",
                "summary", "overview", "selavu", "kharchu", "செலவு", "எவ்வளவு",
                "how much", "evlo", "transactions", "transaction", "money",
            )
        )
        month_followup = bool(mentioned_months) and (is_followup or last_intent in {"spending_summary", "savings_summary", "highest_category", "income_summary"})
        if asks_spending or month_followup:
            target_m = mentioned_months[0] if mentioned_months else None
            # Preserve savings intent if user followed up with a month after asking about savings
            if month_followup and last_intent == "savings_summary" and not any(k in low_question for k in ("spend", "spent", "expense", "selavu")):
                target_ov = analytics.get_overview(user_id, month=target_m)
                s = target_ov["summary"]
                return (
                    "savings_summary",
                    {"scope": f"in {target_m}", "month": target_m, "summary": s},
                    f"Your net savings in {target_m} is ₹{s['net_savings']:,.2f} (Income ₹{s['total_income']:,.2f} minus Expenses ₹{s['total_expenses']:,.2f}), a savings rate of {s['savings_rate']:.1f}%.",
                )
            target_ov = analytics.get_overview(user_id, month=target_m) if target_m else overview
            s = target_ov["summary"]
            scope = f"in {target_m}" if target_m else "across all recorded transactions"
            top_cat = target_ov["category_breakdown"][0]["category"] if target_ov["category_breakdown"] else "N/A"
            prefix = "Unga verified kanakku padi, " if tamil_or_tanglish else ""
            return (
                "spending_summary",
                {"scope": scope, "month": target_m, "summary": s, "top_category": top_cat},
                f"{prefix}Your total expenses {scope} are ₹{s['total_expenses']:,.2f} across {s['transaction_count']} transactions, "
                f"with total income of ₹{s['total_income']:,.2f} and net savings of ₹{s['net_savings']:,.2f} ({s['savings_rate']:.1f}%). "
                f"Your top expense category is {top_cat}.",
            )

        # 16. Out-of-scope or genuinely unclear input -> ask relevant clarification instead of guessing!
        return (
            "clarification_needed",
            {"available_months": available_months, "last_intent": last_intent},
            f"I want to make sure I answer what you mean accurately—could you clarify what you'd like to check for \"{clean_question}\"?\n"
            f"For example, you can ask about:\n"
            f"• Monthly or category spending (available months: {', '.join(available_months)})\n"
            "• A specific merchant (e.g. Swiggy, Netflix), budget usage, recurring subscriptions, unusual expense alerts, or next month's savings prediction.",
        )

    def _handle_followup_elaboration(
        self,
        user_id: str,
        last_intent: str,
        context: Dict[str, Any],
        overview: Dict[str, Any],
        latest_month: Optional[str],
        analytics: AnalyticsService,
    ) -> Tuple[str, Dict[str, Any], str]:
        target_m = context["last_months"][0] if context["last_months"] else latest_month
        if last_intent in {"highest_category", "spending_summary"}:
            ov = analytics.get_overview(user_id, month=target_m) if target_m else overview
            cats = ov["category_breakdown"][:5]
            lines = [f"{i+1}. {c['category']}: ₹{c['amount']:,.2f} ({c['percentage']:.1f}%, {c['count']} txns)" for i, c in enumerate(cats)]
            return last_intent, {"month": target_m, "breakdown": cats}, (
                f"Here is the full category breakdown {f'for {target_m}' if target_m else 'overall'}:\n" + "\n".join(lines)
            )
        if last_intent == "expense_increases":
            ins = InsightService(self.db).get_monthly_insights(user_id, month=target_m)
            txs = ins.get("largest_transactions", [])[:5]
            lines = [f"• {t['merchant']} ({t['category']}, {t['transaction_date']}): ₹{t['amount']:,.2f}" for t in txs]
            return "expense_increases", {"month": target_m, "largest_transactions": txs}, (
                f"Largest expenses driving {target_m} spending:\n" + ("\n".join(lines) if lines else "No large debit entries found.")
            )
        if last_intent == "subscription_intelligence":
            intel = SubscriptionAnalyticsService(self.db, demo=False).sync_and_get_intelligence(user_id)
            if intel["price_increase_alerts"]:
                msgs = [ev["message"] for a in intel["price_increase_alerts"] for ev in a["events"]]
                return "subscription_intelligence", {"events": msgs}, "Subscription price increase details:\n• " + "\n• ".join(msgs)
            return "subscription_intelligence", intel["summary"], "All detected recurring subscriptions currently have stable charges."
        if last_intent == "anomaly_alerts":
            alerts = AnomalyService(self.db).list_anomalies(user_id)
            if alerts:
                lines = [f"• {a['transaction']['merchant']} (₹{a['transaction']['amount']:,.2f}): " + "; ".join(a.get("reasons", [])) for a in alerts[:5]]
                return "anomaly_alerts", {"alerts": alerts[:5]}, "Detailed reasons for flagged anomalies:\n" + "\n".join(lines)
        return (
            "clarification_needed",
            {"last_intent": last_intent},
            "Could you specify which detail you'd like me to expand on (category breakdown, specific merchant, budget limits, or comparison with another month)?",
        )

    def _try_llm_explanation(
        self,
        question: str,
        intent: str,
        facts: Dict[str, Any],
        fallback_answer: str,
        history: List[Dict[str, Any]],
    ) -> Optional[str]:
        """
        Optional LLM phrasing using ONLY pre-aggregated deterministic numbers and sanitized
        prior assistant/user turns. Never sends raw bank statements, account numbers, or raw descriptions.
        """
        settings = get_settings()
        system_prompt = (
            "You are VaultSense's intelligent personal finance assistant. "
            "Understand English, simple English, and Tamil/Tanglish naturally, and maintain conversation context. "
            "Answer ONLY what the user actually asked. Never output unrelated spending summaries. "
            "Use ONLY the verified aggregated JSON figures provided—NEVER invent numbers, dates, balances, or transactions. "
            "Format INR currency clearly with ₹."
        )
        messages_payload: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
        for turn in history[-6:]:
            role = turn.get("role")
            text = str(turn.get("text") or "").strip()[:500]
            if role in {"user", "assistant"} and text:
                messages_payload.append({"role": role, "content": text})
        messages_payload.append(
            {
                "role": "user",
                "content": (
                    f"Current user message: {question}\n"
                    f"Resolved intent: {intent}\n"
                    f"Verified aggregated facts: {facts}\n"
                    f"Verified baseline answer: {fallback_answer}"
                ),
            }
        )
        payload = {
            "model": settings.LLM_MODEL,
            "temperature": 0.2,
            "messages": messages_payload,
        }
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(
                    f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"},
                    json=payload,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    content = data["choices"][0]["message"]["content"].strip()
                    if content:
                        return content
        except Exception:
            pass
        return None
