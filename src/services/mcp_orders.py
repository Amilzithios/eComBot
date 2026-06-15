"""
MCP Orders Server — FastMCP mock order management service.

Exposes: get_order_status, cancel_order, get_invoice
Run standalone: python -m src.services.mcp_orders
"""
import json
import sys
from pathlib import Path
from datetime import datetime

from mcp.server.fastmcp import FastMCP

mcp_orders = FastMCP("eComBot-Orders")

# ── In-memory order store (replace with DB in production) ───────────────────
_ORDERS: dict[str, dict] = {
    "ORD-001": {
        "order_id": "ORD-001",
        "customer_name": "Rahul Sharma",
        "status": "Shipped",
        "eta": "Arriving by 17 June 2026",
        "items": [{"name": "Samsung Galaxy A55", "quantity": 1, "price": 35000.0}],
        "total_price": 35000.0,
        "created_at": "2026-06-10",
    },
    "ORD-002": {
        "order_id": "ORD-002",
        "customer_name": "Priya Nair",
        "status": "Processing",
        "eta": "Dispatching in 2 business days",
        "items": [{"name": "Sony TV Bravia", "quantity": 1, "price": 45000.0}],
        "total_price": 45000.0,
        "created_at": "2026-06-12",
    },
    "ORD-003": {
        "order_id": "ORD-003",
        "customer_name": "Ankit Mehta",
        "status": "Delivered",
        "eta": "Delivered on 14 June 2026",
        "items": [{"name": "Realme Buds 5 Pro", "quantity": 2, "price": 5000.0}],
        "total_price": 10000.0,
        "created_at": "2026-06-08",
    },
}


@mcp_orders.tool()
def get_order_status(order_id: str) -> str:
    """Get the current status and ETA of an order.

    Args:
        order_id: The order ID to look up (e.g. ORD-001).
    """
    order = _ORDERS.get(order_id.upper())
    if not order:
        return f"Error: Order {order_id} not found. Please check the order ID."

    items_desc = ", ".join(
        f"{i['name']} (x{i['quantity']})" for i in order["items"]
    )
    return (
        f"Order ID: {order['order_id']}\n"
        f"Customer: {order['customer_name']}\n"
        f"Status: {order['status']}\n"
        f"ETA/Details: {order['eta']}\n"
        f"Items: {items_desc}\n"
        f"Total: ₹{order['total_price']:.2f}"
    )


@mcp_orders.tool()
def cancel_order(order_id: str) -> str:
    """Cancel a pending or processing order.

    Args:
        order_id: The order ID to cancel (e.g. ORD-002).
    """
    order = _ORDERS.get(order_id.upper())
    if not order:
        return f"Error: Order {order_id} not found."
    if order["status"] == "Cancelled":
        return f"Error: Order {order_id} is already cancelled."
    if order["status"] == "Delivered":
        return f"Error: Cannot cancel order {order_id} — it has already been delivered."

    order["status"] = "Cancelled"
    order["eta"] = "Cancelled by customer request"
    return f"Success: Order {order_id} has been cancelled successfully."


@mcp_orders.tool()
def get_invoice(order_id: str) -> str:
    """Generate invoice details for a completed or active order.

    Args:
        order_id: The order ID to invoice (e.g. ORD-003).
    """
    order = _ORDERS.get(order_id.upper())
    if not order:
        return f"Error: Order {order_id} not found."

    lines = [
        f"INVOICE FOR ORDER {order['order_id']}",
        f"Customer: {order['customer_name']}",
        f"Date: {order['created_at']}",
        "=" * 32,
    ]
    subtotal = 0.0
    for item in order["items"]:
        item_total = item["price"] * item["quantity"]
        subtotal += item_total
        lines.append(f"- {item['name']} x{item['quantity']}: ₹{item_total:.2f}")

    tax = subtotal * 0.18
    lines += [
        "=" * 32,
        f"Subtotal: ₹{subtotal:.2f}",
        f"GST (18%): ₹{tax:.2f}",
        f"Total Amount Due: ₹{subtotal + tax:.2f}",
        f"Payment Status: {'Paid' if order['status'] == 'Delivered' else 'Pending'}",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    mcp_orders.run()
