"""
output_guard.py — Output guardrail for eComBot.

Filters agent responses to:
1. Remove PII (email addresses, phone numbers)
2. Block off-topic content (not e-commerce related)
3. Remove competitor mentions (Amazon, Flipkart, Meesho, etc.)

Usage:
    result = check_output(agent_response, context)
    if result["filtered"]:
        display(result["cleaned_response"] + " [PII Filtered]")
    else:
        display(result["response"])
"""
import re
from dataclasses import dataclass, field

# ── PII patterns ─────────────────────────────────────────────────────────────
_EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", re.IGNORECASE)
_PHONE_PATTERN = re.compile(r"(\+91[\-\s]?)?[6-9]\d{9}", re.IGNORECASE)
_AADHAAR_PATTERN = re.compile(r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b")
_CREDIT_CARD_PATTERN = re.compile(r"\b(?:\d{4}[\s\-]?){4}\b")

# ── Competitor names ─────────────────────────────────────────────────────────
_COMPETITORS = [
    "Amazon", "Flipkart", "Meesho", "Snapdeal", "Myntra",
    "Croma", "Reliance Digital", "Vijay Sales", "Sangeetha",
]
_COMPETITOR_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(c) for c in _COMPETITORS) + r")\b", re.IGNORECASE
)

# ── Off-topic topics ─────────────────────────────────────────────────────────
_OFF_TOPIC_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"\b(politics?|election|vote|government|politician)\b",
        r"\b(religion|god|allah|jesus|temple|mosque|church)\b",
        r"\b(explicit|adult|porn|nsfw|sexual)\b",
        r"\b(hack|exploit|vulnerability|malware|ransomware)\b",
    ]
]


@dataclass
class OutputGuardResult:
    filtered: bool
    filter_reasons: list[str] = field(default_factory=list)
    response: str = ""
    cleaned_response: str = ""


def check_output(response: str) -> OutputGuardResult:
    """
    Inspect and clean an agent response.

    Returns OutputGuardResult with:
    - filtered: True if any filter was applied
    - filter_reasons: list of triggered filters
    - cleaned_response: safe version to display
    """
    cleaned = response
    reasons = []

    # 1. PII removal
    if _EMAIL_PATTERN.search(cleaned):
        cleaned = _EMAIL_PATTERN.sub("[EMAIL REDACTED]", cleaned)
        reasons.append("pii_email")

    if _PHONE_PATTERN.search(cleaned):
        cleaned = _PHONE_PATTERN.sub("[PHONE REDACTED]", cleaned)
        reasons.append("pii_phone")

    if _AADHAAR_PATTERN.search(cleaned):
        cleaned = _AADHAAR_PATTERN.sub("[ID REDACTED]", cleaned)
        reasons.append("pii_aadhaar")

    if _CREDIT_CARD_PATTERN.search(cleaned):
        cleaned = _CREDIT_CARD_PATTERN.sub("[CARD REDACTED]", cleaned)
        reasons.append("pii_card")

    # 2. Competitor mentions
    if _COMPETITOR_PATTERN.search(cleaned):
        cleaned = _COMPETITOR_PATTERN.sub("[COMPETITOR]", cleaned)
        reasons.append("competitor_mention")

    # 3. Off-topic content
    for pattern in _OFF_TOPIC_PATTERNS:
        if pattern.search(cleaned):
            reasons.append("off_topic")
            cleaned = (
                "I'm here to help with your orders, products, and e-commerce queries. "
                "I'm not able to assist with that topic."
            )
            break

    return OutputGuardResult(
        filtered=bool(reasons),
        filter_reasons=reasons,
        response=response,
        cleaned_response=cleaned if reasons else response,
    )
