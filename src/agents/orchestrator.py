"""
orchestrator.py — eComBot Orchestrator Agent (M6)

The Orchestrator:
1. Classifies the intent of every incoming message
2. Delegates to the correct sub-agent (Support or Sales)
3. Applies input guardrail BEFORE delegation
4. Applies output guardrail AFTER sub-agent response
5. Logs routing decisions for LangSmith tracing

Intent → Agent routing:
  "Where is my order?"       → support_agent
  "Cancel my order"          → support_agent
  "What phones do you have?" → sales_agent
  "Compare A vs B"           → sales_agent
  "What's the warranty?"     → support_agent (RAG/FAQ)
"""
import logging
import uuid
from typing import AsyncGenerator

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from src.config.settings import settings
from src.agents.support_agent import create_support_agent
from src.agents.sales_agent import create_sales_agent
from src.guardrails.input_guard import check_input
from src.guardrails.output_guard import check_output
from src.observability.langsmith_config import setup_tracing

logger = logging.getLogger("ecombot.orchestrator")

# Enable tracing at module load
setup_tracing()

ORCHESTRATOR_SYSTEM_PROMPT = """You are eComBot Orchestrator — the intelligent routing layer for an electronics e-commerce AI platform.

## Your Only Job
Classify the customer's intent and decide which specialist agent should handle it.

## Routing Rules

Route to **support_agent** when the message is about:
- Order status / tracking ("Where is my order?", "When will it arrive?")
- Order cancellation ("Cancel my order", "I want to cancel ORD-001")
- Invoice requests ("I need my invoice for ORD-003")
- Stock availability ("Is the Samsung in stock?")
- Returns and complaints ("I got a damaged product", "I want to return this")
- Warranty and FAQ ("What is the warranty?", "How do I return?")
- Payment queries ("What payment methods do you accept?")

Route to **sales_agent** when the message is about:
- Product discovery ("What phones do you have under ₹20,000?")
- Product comparisons ("Compare Galaxy A55 vs Redmi Note 13")
- Recommendations ("What should I buy for my budget?")
- Feature inquiries ("Which phone has the best camera?")
- Upsell opportunities ("Is there anything better than this?")

## Response Format
After routing, relay the specialist agent's full response to the customer.
Do NOT add your own commentary on top of the specialist agent's response.

## Guardrail Awareness
If a message has been blocked by the security layer, respond with the block reason only.
Do not process blocked messages further.
"""


class EComOrchestrator:
    """
    High-level orchestrator that wraps the ADK agent with guardrail logic
    and manual intent classification for routing visibility.
    """

    SUPPORT_KEYWORDS = [
        "order", "cancel", "cancellation", "track", "tracking", "invoice",
        "return", "refund", "damage", "complaint", "warranty", "delivery",
        "where is", "status", "arrived", "shipped", "payment", "method",
        "stock", "available", "in stock",
    ]

    SALES_KEYWORDS = [
        "buy", "recommend", "recommendation", "compare", "comparison",
        "best", "which phone", "what phone", "budget", "under ₹", "under rs",
        "vs", "versus", "camera", "battery", "display", "specs", "feature",
        "suggest", "looking for", "want to purchase",
    ]

    def __init__(self):
        self.agent = self._build_agent()
        self._session_costs: dict[str, dict] = {}

    def _build_agent(self) -> LlmAgent:
        # Create fresh sub-agent instances (ADK agents can only have one parent)
        _support = create_support_agent()
        _sales = create_sales_agent()
        return LlmAgent(
            name="orchestrator",
            model=LiteLlm(
                model=settings.model,
                api_key=settings.openrouter_api_key,
                fallbacks=[settings.backup_model],
            ),
            description="Routes customer queries to Support or Sales agents.",
            instruction=ORCHESTRATOR_SYSTEM_PROMPT,
            sub_agents=[_support, _sales],
        )

    def classify_intent(self, message: str) -> str:
        """Lightweight keyword-based pre-classifier for routing visibility."""
        msg_lower = message.lower()
        sales_score = sum(1 for kw in self.SALES_KEYWORDS if kw in msg_lower)
        support_score = sum(1 for kw in self.SUPPORT_KEYWORDS if kw in msg_lower)

        if sales_score > support_score:
            return "sales"
        elif support_score > 0:
            return "support"
        return "unknown"

    def process(self, user_message: str, session_id: str | None = None) -> dict:
        """
        Process a user message end-to-end:
        1. Input guardrail check
        2. Intent classification
        3. Agent delegation (via ADK sub-agent routing)
        4. Output guardrail
        5. Return structured response

        Returns:
            {
                "response": str,         # display-ready response
                "blocked": bool,         # True if input was blocked
                "block_reason": str,     # set if blocked
                "intent": str,           # "support" | "sales" | "unknown"
                "agent_used": str,       # which agent responded
                "sources": list[str],    # RAG sources if any
                "model_badge": str,      # model used
                "session_id": str,
            }
        """
        sid = session_id or str(uuid.uuid4())[:8]
        logger.info(f"[Orchestrator] session={sid} Processing: '{user_message[:80]}...'")

        # ── 1. Input guardrail ───────────────────────────────────────────────
        guard_result = check_input(user_message)
        if guard_result.blocked:
            logger.warning(
                f"[Orchestrator] session={sid} BLOCKED [{guard_result.attack_type}]: {user_message[:60]}"
            )
            return {
                "response": guard_result.reason,
                "blocked": True,
                "block_reason": guard_result.reason,
                "attack_type": guard_result.attack_type,
                "intent": "blocked",
                "agent_used": "guardrail",
                "sources": [],
                "model_badge": "N/A",
                "session_id": sid,
            }

        # ── 2. Intent classification ─────────────────────────────────────────
        intent = self.classify_intent(user_message)
        logger.info(f"[Orchestrator] session={sid} intent={intent}")

        # ── 3. Agent delegation (ADK handles sub-agent routing) ──────────────
        # In full ADK deployment this would use runner.run_async()
        # Here we return metadata; the ADK runner in ui/app.py executes the call
        agent_used = "support_agent" if intent in ("support", "unknown") else "sales_agent"
        model_badge = settings.model if intent != "sales" else settings.deep_model

        return {
            "response": None,       # filled by ADK runner in ui/app.py
            "blocked": False,
            "block_reason": None,
            "attack_type": None,
            "intent": intent,
            "agent_used": agent_used,
            "sources": [],
            "model_badge": model_badge,
            "session_id": sid,
        }

    def apply_output_guard(self, response: str) -> dict:
        """Apply output guardrail to agent response. Returns cleaned response dict."""
        result = check_output(response)
        return {
            "response": result.cleaned_response,
            "filtered": result.filtered,
            "filter_reasons": result.filter_reasons,
        }


# Module-level orchestrator instance
orchestrator = EComOrchestrator()

# ADK-compatible root agent (used by `adk web` and runner)
root_agent = orchestrator.agent
