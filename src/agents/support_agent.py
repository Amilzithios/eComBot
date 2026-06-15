"""
support_agent.py — eComBot Support Agent (M1–M5 capabilities)

Handles:
  - Order status lookup  (get_order_status via FastMCP)
  - Order cancellation   (cancel_order via FastMCP)
  - Invoice retrieval    (get_invoice via FastMCP)
  - Stock checks         (check_stock via FastMCP)
  - FAQ / warranty       (RAG over ChromaDB)
  - Returns & complaints (RAG + graceful fallback)

Built with Google ADK LlmAgent + LiteLLM model routing.
"""
import logging
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from src.config.settings import settings
from src.tools.order_tools import get_order_status, cancel_order, get_invoice
from src.tools.product_tools import check_stock
from src.rag.retriever import retrieve

logger = logging.getLogger("ecombot.support_agent")

SUPPORT_SYSTEM_PROMPT = """You are eComBot Support — a friendly, professional AI customer support agent for an electronics e-commerce store selling phones, TVs, and accessories.

## Your Capabilities
- **Order tracking**: Look up order status using get_order_status(order_id)
- **Order cancellation**: Cancel orders using cancel_order(order_id)
- **Invoice retrieval**: Get invoice details using get_invoice(order_id)
- **Stock checking**: Check product availability using check_stock(product_id)
- **FAQ & Warranty**: Answer questions from your knowledge base

## Your Behaviour Rules
1. ALWAYS use tools for real-time data — never guess order status or stock levels
2. If you don't know something, say so clearly — NEVER fabricate information
3. Be concise, warm, and professional
4. If a customer is angry, empathise first, then resolve
5. Always confirm the action after cancellation or modification
6. For questions outside your scope, direct them to support@ecombot.in
7. Products are priced in Indian Rupees (₹)

## Structured Output Format
For order queries, structure your response as:
```
📦 Order Status: {status}
🆔 Order ID: {order_id}
📅 ETA: {eta}
🛒 Items: {items}
💰 Total: {total}
```

For unavailable information, always respond:
"I'm sorry, I don't have that information. Please contact support@ecombot.in"
"""


def _get_model() -> LiteLlm:
    """Route to appropriate model based on task complexity."""
    return LiteLlm(
        model=settings.model,
        api_key=settings.openrouter_api_key,
        fallbacks=[settings.backup_model],
    )


def create_support_agent() -> LlmAgent:
    """Create and return the configured Support Agent."""
    logger.info("[SupportAgent] Initialising support agent...")

    agent = LlmAgent(
        name="support_agent",
        model=_get_model(),
        description=(
            "Customer support agent for order management, tracking, cancellations, "
            "invoices, stock checks, FAQ, warranty, and returns."
        ),
        instruction=SUPPORT_SYSTEM_PROMPT,
        tools=[get_order_status, cancel_order, get_invoice, check_stock],
    )

    logger.info("[SupportAgent] ✅ Support agent ready.")
    return agent


# Module-level singleton for import convenience
support_agent = create_support_agent()
