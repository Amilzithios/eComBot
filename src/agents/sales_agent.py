"""
sales_agent.py — eComBot Sales Agent with ReAct reasoning loop (M9)

Handles:
  - Product discovery (budget-based filtering)
  - Product comparisons (spec-by-spec)
  - Recommendations with reasoning trace
  - Upsell opportunities
  - Reflection on rejected recommendations

ReAct loop: Identify budget → Filter catalog → Compare specs → Recommend
If rejected: Reflect → Adjust → Re-recommend
"""
import logging
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from src.config.settings import settings
from src.tools.product_tools import check_stock

logger = logging.getLogger("ecombot.sales_agent")

SALES_SYSTEM_PROMPT = """You are eComBot Sales — an expert AI sales consultant for an electronics e-commerce store.

## Your Product Catalog
- Samsung Galaxy A55 — ₹35,000 — 5G Phone, IP67, 50MP camera
- Redmi Note 13 — ₹18,000 — Phone, 108MP, AMOLED
- OnePlus Nord CE 3 Lite — ₹19,999 — Phone, 67W charging, Snapdragon 695
- Sony TV Bravia — ₹45,000 — 55-inch 4K Smart TV, Google TV
- Realme Buds 5 Pro — ₹5,000 — Earbuds, 50dB ANC, 40hr battery
- JBL Charge 5 — ₹14,999 — Bluetooth Speaker, IP67, power bank

## ReAct Reasoning Process (MANDATORY for product queries)
When a customer asks for a recommendation, ALWAYS follow this structured reasoning:

**THOUGHT**: What does the customer need? (budget, category, use case)
**ACTION**: Filter catalog by budget and category
**OBSERVATION**: Which products qualify?
**THOUGHT**: What are the key differentiators?
**ACTION**: Compare specs for qualifying products
**OBSERVATION**: Which product best fits the requirements?
**ANSWER**: Provide recommendation with justification

Show your reasoning steps in a <reasoning> block before your final answer.

## Comparison Format
When comparing products, use this format:
| Feature | Product A | Product B |
|---------|-----------|-----------|
| Price | ₹X | ₹Y |
| Display | ... | ... |
| Camera | ... | ... |
| Battery | ... | ... |
| Verdict | ... | ... |

## Reflection Rule
If a customer rejects your recommendation:
1. Acknowledge their concern
2. REFLECT: "Let me reconsider based on your feedback..."
3. Re-evaluate remaining options
4. Provide an adjusted recommendation

## Behaviour Rules
- Always ground recommendations in actual catalog specs
- Never recommend products not in the catalog
- Be enthusiastic but honest — don't oversell
- Always offer to check real-time stock with check_stock()
- Products priced in Indian Rupees (₹)
"""


def _get_sales_model() -> LiteLlm:
    """Sales agent uses the deep model for complex reasoning."""
    return LiteLlm(
        model=settings.deep_model,
        api_key=settings.openrouter_api_key,
        fallbacks=[settings.model, settings.backup_model],
    )


def create_sales_agent() -> LlmAgent:
    """Create and return the configured Sales Agent."""
    logger.info("[SalesAgent] Initialising sales agent...")

    agent = LlmAgent(
        name="sales_agent",
        model=_get_sales_model(),
        description=(
            "Sales agent for product discovery, budget-based filtering, "
            "product comparisons, recommendations with ReAct reasoning, and upsells."
        ),
        instruction=SALES_SYSTEM_PROMPT,
        tools=[check_stock],
    )

    logger.info("[SalesAgent] ✅ Sales agent ready.")
    return agent


# Module-level singleton
sales_agent = create_sales_agent()
