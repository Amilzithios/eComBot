"""
MCP Inventory Server — FastMCP mock inventory service.

Exposes: check_stock
Run standalone: python -m src.services.mcp_inventory
"""
from mcp.server.fastmcp import FastMCP

mcp_inventory = FastMCP("eComBot-Inventory")

# ── In-memory inventory (replace with DB in production) ─────────────────────
_INVENTORY: dict[str, dict] = {
    "PROD-001": {
        "product_id": "PROD-001",
        "name": "Samsung Galaxy A55",
        "price": 35000.0,
        "stock": 15,
        "category": "Phone",
        "description": "5G smartphone with premium metal design, IP67 water resistance, and Knox Vault security.",
    },
    "PROD-002": {
        "product_id": "PROD-002",
        "name": "Redmi Note 13",
        "price": 18000.0,
        "stock": 32,
        "category": "Phone",
        "description": "108MP camera, vibrant AMOLED screen, and slim design at an entry-level price.",
    },
    "PROD-003": {
        "product_id": "PROD-003",
        "name": "Sony TV Bravia",
        "price": 45000.0,
        "stock": 5,
        "category": "TV",
        "description": "55-inch 4K Smart TV with X1 processor, Triluminos Pro color, Google TV OS.",
    },
    "PROD-004": {
        "product_id": "PROD-004",
        "name": "Realme Buds 5 Pro",
        "price": 5000.0,
        "stock": 0,
        "category": "Accessory",
        "description": "Premium wireless earbuds with 50dB ANC, 40-hour battery, LDAC codec.",
    },
}


@mcp_inventory.tool()
def check_stock(product_id: str) -> str:
    """Check real-time stock and price for a product.

    Args:
        product_id: Product ID or name substring (e.g. PROD-001 or 'Samsung').
    """
    # Try exact ID first
    item = _INVENTORY.get(product_id.upper())

    # Fallback: case-insensitive name search
    if not item:
        needle = product_id.lower()
        for v in _INVENTORY.values():
            if needle in v["name"].lower():
                item = v
                break

    if not item:
        return f"Error: Product '{product_id}' not found in inventory."

    status = "In Stock ✅" if item["stock"] > 0 else "Out of Stock ❌"
    return (
        f"Product: {item['name']} ({item['product_id']})\n"
        f"Category: {item['category']}\n"
        f"Price: ₹{item['price']:.2f}\n"
        f"Stock: {item['stock']} units — {status}\n"
        f"Description: {item['description']}"
    )


if __name__ == "__main__":
    mcp_inventory.run()
