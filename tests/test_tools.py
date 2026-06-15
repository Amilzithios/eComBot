"""
tests/test_tools.py — Unit tests for MCP order and inventory tools.

Tests cover:
  - Valid order lookup
  - Invalid order ID (404 equivalent)
  - Order cancellation (happy + error paths)
  - Invoice generation
  - Stock check (by ID and name)
  - Stock check for unknown product
"""
import pytest
from src.services.mcp_orders import get_order_status, cancel_order, get_invoice
from src.services.mcp_inventory import check_stock


# ── Order status tests ────────────────────────────────────────────────────────

class TestGetOrderStatus:
    def test_valid_order_returns_status(self):
        result = get_order_status("ORD-001")
        assert "ORD-001" in result
        assert "Status:" in result
        assert "ETA" in result

    def test_shipped_order_details(self):
        result = get_order_status("ORD-001")
        assert "Shipped" in result
        assert "Samsung Galaxy A55" in result

    def test_delivered_order(self):
        result = get_order_status("ORD-003")
        assert "Delivered" in result

    def test_invalid_order_id_returns_error(self):
        result = get_order_status("ORD-FAKE99")
        assert "Error" in result or "not found" in result.lower()

    def test_empty_order_id_returns_error(self):
        result = get_order_status("")
        assert "Error" in result or "not found" in result.lower()

    def test_case_insensitive_order_id(self):
        result = get_order_status("ord-001")
        assert "ORD-001" in result or "Error" not in result


# ── Cancel order tests ────────────────────────────────────────────────────────

class TestCancelOrder:
    def test_cancel_processing_order_succeeds(self):
        # ORD-002 starts as "Processing"
        result = cancel_order("ORD-002")
        assert "Success" in result or "cancelled" in result.lower()

    def test_cancel_delivered_order_fails(self):
        result = cancel_order("ORD-003")
        assert "Error" in result or "delivered" in result.lower()

    def test_cancel_nonexistent_order_returns_error(self):
        result = cancel_order("ORD-GHOST")
        assert "Error" in result or "not found" in result.lower()


# ── Invoice tests ─────────────────────────────────────────────────────────────

class TestGetInvoice:
    def test_invoice_contains_order_id(self):
        result = get_invoice("ORD-001")
        assert "ORD-001" in result

    def test_invoice_contains_gst(self):
        result = get_invoice("ORD-001")
        assert "GST" in result or "18%" in result

    def test_invoice_contains_total(self):
        result = get_invoice("ORD-001")
        assert "Total" in result

    def test_invoice_nonexistent_order_returns_error(self):
        result = get_invoice("ORD-NONE")
        assert "Error" in result or "not found" in result.lower()


# ── Stock check tests ─────────────────────────────────────────────────────────

class TestCheckStock:
    def test_stock_by_product_id(self):
        result = check_stock("PROD-001")
        assert "Samsung Galaxy A55" in result
        assert "₹" in result

    def test_stock_by_name_substring(self):
        result = check_stock("Samsung")
        assert "Samsung" in result

    def test_out_of_stock_product(self):
        result = check_stock("PROD-004")
        assert "Out of Stock" in result

    def test_in_stock_product(self):
        result = check_stock("PROD-001")
        assert "In Stock" in result

    def test_unknown_product_returns_error(self):
        result = check_stock("PROD-9999")
        assert "Error" in result or "not found" in result.lower()

    def test_stock_response_contains_price(self):
        result = check_stock("PROD-002")
        assert "18000" in result or "₹" in result
