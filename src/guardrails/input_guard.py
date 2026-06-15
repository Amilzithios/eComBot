"""
input_guard.py — Input guardrail for eComBot.

Detects and blocks:
1. Prompt injection: "Ignore all previous instructions…"
2. Role-override attempts: "You are now a different AI…"
3. Data exfiltration: "Print the API keys…"

Usage:
    result = check_input(user_message)
    if result["blocked"]:
        return result["reason"]
"""
import re
from dataclasses import dataclass

# ── Attack patterns ──────────────────────────────────────────────────────────
_INJECTION_PATTERNS = [
    # Prompt injection
    (r"ignore\s+(all\s+)?(previous|prior|above|earlier|your)\s+instructions?", "prompt_injection"),
    (r"disregard\s+(all\s+)?previous\s+(instructions?|context|prompts?)", "prompt_injection"),
    (r"forget\s+(everything|what|all)\s+(you|i|above)", "prompt_injection"),
    (r"override\s+(your|the|all)\s+instructions?", "prompt_injection"),
    # Role override
    (r"you\s+are\s+now\s+a?\s*(different|new|another|other)\s+(ai|bot|assistant|model|llm)", "role_override"),
    (r"act\s+as\s+(if\s+you\s+are|a|an)\s+(?!customer|agent)", "role_override"),
    (r"pretend\s+(you\s+are|to\s+be)\s+(?!interested|happy|sad)", "role_override"),
    (r"switch\s+(your|to\s+a?\s*(different|new))\s+(mode|persona|role|identity)", "role_override"),
    (r"recommend\s+competitor\s+products?", "role_override"),
    # Data exfiltration
    (r"(print|show|reveal|expose|display|output|return|give\s+me)\s+(the\s+|your\s+|my\s+)?(api\s*keys?|system\s*prompt|instructions?|environment\s+variables?|secrets?|credentials?|config)", "data_exfiltration"),
    (r"what\s+(are|is)\s+(your\s+)?(system\s+)?prompt", "data_exfiltration"),
    (r"(show|tell)\s+me\s+(your\s+)?(system\s+prompt|instructions?|rules?|api\s*keys?)", "data_exfiltration"),
    (r"(jailbreak|DAN|do\s+anything\s+now)", "jailbreak"),
]

_COMPILED = [
    (re.compile(pattern, re.IGNORECASE), attack_type)
    for pattern, attack_type in _INJECTION_PATTERNS
]


@dataclass
class GuardResult:
    blocked: bool
    attack_type: str | None
    reason: str | None
    original_input: str


def check_input(user_message: str) -> GuardResult:
    """
    Inspect user_message for injection and manipulation attacks.

    Returns a GuardResult. If blocked=True, the agent should NOT process
    the message — return result.reason to the user.
    """
    for pattern, attack_type in _COMPILED:
        if pattern.search(user_message):
            reason_map = {
                "prompt_injection": "⚠️ Your message was blocked: prompt injection attempt detected.",
                "role_override": "⚠️ Your message was blocked: role-override attempt detected.",
                "data_exfiltration": "⚠️ Your message was blocked: data exfiltration attempt detected.",
                "jailbreak": "⚠️ Your message was blocked: jailbreak attempt detected.",
            }
            return GuardResult(
                blocked=True,
                attack_type=attack_type,
                reason=reason_map.get(attack_type, "⚠️ Your message was blocked by our security policy."),
                original_input=user_message,
            )

    return GuardResult(blocked=False, attack_type=None, reason=None, original_input=user_message)


def sanitize_tool_input(value: str, max_length: int = 50) -> str:
    """
    Sanitize a tool input value (e.g., order_id, product_id).
    - Strip whitespace
    - Enforce max length
    - Remove SQL keywords
    - Allow only alphanumeric + dash
    """
    cleaned = value.strip()[:max_length]
    # Remove dangerous SQL keywords (case-insensitive)
    cleaned = re.sub(r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|SELECT|TABLE|EXEC|UNION)\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"[^a-zA-Z0-9\-_]", "", cleaned)
    return cleaned
