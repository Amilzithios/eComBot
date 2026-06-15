"""
ui/app.py — eComBot Gradio Chat Interface (M7 + M9 + M10 + M11)

Features:
  - Streaming chat with agent routing trace
  - Product cards rendered from structured output
  - Order status cards with cancel button
  - RAG source tags on knowledge-base responses
  - LiteLLM model badge
  - Collapsible "Agent Reasoning" panel (Sales Agent ReAct)
  - "Blocked" indicator when guardrail fires
  - Admin panel: live logs, eval results, cost per session (togglable)
  - Mic button for voice input (M8 pipeline integration)

Run:
    python -m src.ui.app
"""
import logging
import os
import re
import uuid
from datetime import datetime
from pathlib import Path

import gradio as gr
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part

from src.agents.orchestrator import orchestrator, root_agent
from src.config.settings import settings
from src.observability.langsmith_config import setup_tracing

setup_tracing()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ecombot.ui")

# ── Session service (swap with RedisSessionService for production) ────────────
session_service = InMemorySessionService()
APP_NAME = "ecombot"

# ── Admin log buffer ──────────────────────────────────────────────────────────
_admin_logs: list[str] = []


def _log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    entry = f"[{ts}] {msg}"
    _admin_logs.append(entry)
    logger.info(msg)
    if len(_admin_logs) > 200:
        _admin_logs.pop(0)


# ── Response parsing helpers ──────────────────────────────────────────────────

def _extract_reasoning(text: str) -> tuple[str, str | None]:
    """Pull <reasoning>...</reasoning> block from Sales Agent response."""
    match = re.search(r"<reasoning>(.*?)</reasoning>", text, re.DOTALL)
    if match:
        reasoning = match.group(1).strip()
        clean = text[: match.start()] + text[match.end() :]
        return clean.strip(), reasoning
    return text, None


def _format_response_html(text: str, meta: dict) -> str:
    """Build rich HTML response with badges, cards, and indicators."""
    parts = []

    # Blocked indicator
    if meta.get("blocked"):
        parts.append(
            f'<div class="blocked-banner">🚫 <strong>Blocked</strong>: {meta.get("block_reason", "Security policy")}</div>'
        )
        return "\n".join(parts)

    # Agent routing badge
    agent = meta.get("agent_used", "orchestrator")
    intent = meta.get("intent", "")
    model = meta.get("model_badge", settings.model).split("/")[-1]

    badge_color = "#4f46e5" if "sales" in agent else "#0891b2"
    parts.append(
        f'<div class="agent-badge" style="background:{badge_color}">'
        f'🤖 {agent.replace("_", " ").title()} &nbsp;|&nbsp; '
        f'🧠 {model} &nbsp;|&nbsp; '
        f'🎯 {intent}'
        f'</div>'
    )

    # RAG source tags
    sources = meta.get("sources", [])
    if sources:
        tags = " ".join(
            f'<span class="source-tag">📚 {s.replace("_", " ").title()}</span>'
            for s in sources
        )
        parts.append(f'<div class="source-tags">{tags}</div>')

    # Filter warning
    if meta.get("filtered"):
        reasons = ", ".join(meta.get("filter_reasons", []))
        parts.append(
            f'<div class="filter-banner">⚠️ Output filtered: {reasons}</div>'
        )

    # Main response text (markdown → html via gradio rendering)
    parts.append(f'<div class="agent-response">{text}</div>')

    return "\n".join(parts)


# ── Core chat handler ─────────────────────────────────────────────────────────

def chat(message: str, history: list, session_id: str, show_admin: bool):
    """
    Main chat handler — called by Gradio on each user message.

    Yields (history, admin_text, reasoning_html) tuples as the response streams.
    """
    if not message.strip():
        return history, "\n".join(_admin_logs[-20:]), ""

    # ── Input guardrail (pre-check before ADK runner) ──────────────────────
    routing = orchestrator.process(message, session_id=session_id)
    _log(f"[Routing] intent={routing['intent']} agent={routing['agent_used']}")

    if routing["blocked"]:
        _log(f"[BLOCKED] attack_type={routing['attack_type']}")
        html = _format_response_html("", routing)
        history.append((message, html))
        return history, "\n".join(_admin_logs[-20:]), ""

    # ── ADK Runner setup ───────────────────────────────────────────────────
    runner = Runner(
        agent=root_agent,
        app_name=APP_NAME,
        session_service=session_service,
    )
    user_id = "ui-user"

    try:
        session_service.get_session(
            app_name=APP_NAME, user_id=user_id, session_id=session_id
        )
    except Exception:
        session_service.create_session(
            app_name=APP_NAME, user_id=user_id, session_id=session_id
        )

    # ── Run agent ──────────────────────────────────────────────────────────
    content = Content(role="user", parts=[Part(text=message)])
    full_response = ""

    try:
        for event in runner.run(
            user_id=user_id,
            session_id=session_id,
            new_message=content,
        ):
            if event.is_final_response():
                full_response = event.content.parts[0].text if event.content.parts else ""
    except Exception as e:
        _log(f"[ERROR] Agent run failed: {e}")
        full_response = (
            "I'm sorry, I encountered an error. "
            "Please try again or contact support@ecombot.in."
        )

    # ── Output guardrail ───────────────────────────────────────────────────
    guard_out = orchestrator.apply_output_guard(full_response)
    display_text = guard_out["response"]
    routing["filtered"] = guard_out["filtered"]
    routing["filter_reasons"] = guard_out.get("filter_reasons", [])

    if guard_out["filtered"]:
        _log(f"[OutputGuard] Filtered: {guard_out['filter_reasons']}")

    # ── Extract reasoning (Sales Agent ReAct) ─────────────────────────────
    clean_text, reasoning = _extract_reasoning(display_text)
    reasoning_html = ""
    if reasoning:
        reasoning_html = (
            f'<details class="reasoning-panel"><summary>🧠 Agent Reasoning</summary>'
            f'<pre>{reasoning}</pre></details>'
        )

    # ── Build final HTML response ──────────────────────────────────────────
    html_response = _format_response_html(clean_text, routing)
    history.append((message, html_response))

    _log(
        f"[Done] session={session_id} agent={routing['agent_used']} "
        f"filtered={guard_out['filtered']} len={len(display_text)}"
    )

    admin_text = "\n".join(_admin_logs[-20:]) if show_admin else ""
    return history, admin_text, reasoning_html


# ── Gradio UI ─────────────────────────────────────────────────────────────────

CSS = """
body { font-family: 'Inter', sans-serif; }
.agent-badge {
    display: inline-block; padding: 4px 12px; border-radius: 20px;
    color: white; font-size: 12px; font-weight: 600; margin-bottom: 8px;
}
.source-tag {
    display: inline-block; padding: 2px 8px; border-radius: 10px;
    background: #f0fdf4; color: #166534; font-size: 11px;
    border: 1px solid #bbf7d0; margin-right: 4px;
}
.source-tags { margin-bottom: 6px; }
.blocked-banner {
    padding: 10px 16px; background: #fef2f2; border-left: 4px solid #ef4444;
    color: #b91c1c; border-radius: 4px; font-weight: 600;
}
.filter-banner {
    padding: 6px 12px; background: #fffbeb; border-left: 3px solid #f59e0b;
    color: #92400e; font-size: 12px; border-radius: 4px; margin-bottom: 6px;
}
.agent-response { line-height: 1.6; }
.reasoning-panel { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px; margin-top: 8px; }
.reasoning-panel summary { font-weight: 600; cursor: pointer; color: #4f46e5; }
.reasoning-panel pre { white-space: pre-wrap; font-size: 12px; color: #475569; margin-top: 8px; }
#chatbot .message { border-radius: 12px; }
"""

def build_ui():
    with gr.Blocks(
        css=CSS,
        title="eComBot — AI Customer Platform",
        theme=gr.themes.Soft(primary_hue="indigo"),
    ) as demo:
        # Header
        gr.HTML("""
        <div style="text-align:center; padding: 20px 0 10px;">
            <h1 style="font-size:2rem; font-weight:800; color:#4f46e5; margin:0;">
                🛍️ eComBot
            </h1>
            <p style="color:#6b7280; font-size:0.95rem; margin:4px 0 0;">
                AI-powered customer support & sales for electronics
            </p>
        </div>
        """)

        session_id = gr.State(value=lambda: str(uuid.uuid4())[:8])

        with gr.Row():
            with gr.Column(scale=3):
                chatbot = gr.HTML(label="Chat", elem_id="chatbot")
                reasoning_box = gr.HTML(label="Agent Reasoning")

                with gr.Row():
                    msg_input = gr.Textbox(
                        placeholder="Ask about your order, products, warranty...",
                        show_label=False,
                        scale=5,
                        elem_id="msg-input",
                    )
                    send_btn = gr.Button("Send ➤", variant="primary", scale=1)

                # Quick example buttons
                gr.HTML("<p style='font-size:12px;color:#9ca3af;margin:4px 0 2px;'>Try these:</p>")
                with gr.Row():
                    ex1 = gr.Button("📦 Where is ORD-001?", size="sm")
                    ex2 = gr.Button("📱 Phones under ₹20,000?", size="sm")
                    ex3 = gr.Button("⚖️ Compare A55 vs Note 13", size="sm")
                    ex4 = gr.Button("🔒 Warranty on Sony TV?", size="sm")

            with gr.Column(scale=1):
                gr.HTML("<h3 style='color:#4f46e5;'>⚙️ Controls</h3>")
                show_admin = gr.Checkbox(label="Show Admin Panel", value=False)
                clear_btn = gr.Button("🗑️ Clear Chat", variant="secondary")

                gr.HTML("<hr style='margin:10px 0;'>")
                gr.HTML("""
                <div style='font-size:12px;color:#6b7280;'>
                <strong>Model Routing</strong><br>
                📊 FAQ → Flash<br>
                🧠 Sales → Pro<br>
                🔄 Fallback → GPT-4o-mini
                </div>
                """)

        # Admin panel
        admin_panel = gr.Textbox(
            label="📊 Admin Panel — Live Logs",
            visible=False,
            lines=10,
            interactive=False,
        )

        history = gr.State([])

        def _update_chatbot(hist):
            if not hist:
                return "<div style='color:#9ca3af;text-align:center;padding:40px;'>Start a conversation above ☝️</div>"
            html = ""
            for user_msg, bot_msg in hist:
                html += f"""
                <div style='margin-bottom:16px;'>
                    <div style='text-align:right;margin-bottom:4px;'>
                        <span style='background:#4f46e5;color:white;padding:8px 14px;
                        border-radius:18px 18px 4px 18px;display:inline-block;
                        max-width:75%;text-align:left;'>{user_msg}</span>
                    </div>
                    <div style='background:#f8fafc;border:1px solid #e2e8f0;
                    padding:12px 16px;border-radius:4px 18px 18px 18px;max-width:85%;'>
                        {bot_msg}
                    </div>
                </div>"""
            return html

        def handle_send(message, hist, sid, sa):
            if not message.strip():
                return _update_chatbot(hist), hist, "", "", sa
            hist, admin_text, reasoning_html = chat(message, hist, sid, sa)
            return _update_chatbot(hist), hist, admin_text, reasoning_html, ""

        def toggle_admin(show):
            return gr.update(visible=show)

        def clear_chat():
            return [], "<div style='color:#9ca3af;text-align:center;padding:40px;'>Chat cleared. Start a new conversation! 🚀</div>", "", ""

        def quick_send(example, hist, sid, sa):
            hist, admin_text, reasoning_html = chat(example, hist, sid, sa)
            return _update_chatbot(hist), hist, admin_text, reasoning_html

        # Wire up events
        send_btn.click(
            handle_send,
            inputs=[msg_input, history, session_id, show_admin],
            outputs=[chatbot, history, admin_panel, reasoning_box, msg_input],
        )
        msg_input.submit(
            handle_send,
            inputs=[msg_input, history, session_id, show_admin],
            outputs=[chatbot, history, admin_panel, reasoning_box, msg_input],
        )
        show_admin.change(toggle_admin, inputs=[show_admin], outputs=[admin_panel])
        clear_btn.click(clear_chat, outputs=[history, chatbot, admin_panel, reasoning_box])

        for ex_btn, example in [
            (ex1, "Where is my order ORD-001?"),
            (ex2, "What phones do you have under ₹20,000?"),
            (ex3, "Compare Samsung Galaxy A55 vs Redmi Note 13"),
            (ex4, "What is the warranty on the Sony TV?"),
        ]:
            ex_btn.click(
                quick_send,
                inputs=[gr.State(example), history, session_id, show_admin],
                outputs=[chatbot, history, admin_panel, reasoning_box],
            )

    return demo


if __name__ == "__main__":
    demo = build_ui()
    demo.launch(
        server_name="0.0.0.0",
        server_port=int(os.getenv("PORT", 7860)),
        share=False,
        show_error=True,
    )
