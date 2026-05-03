"""
Data fetching with a three-tier fallback chain:
  Tier 1 — SerpAPI  (real Amazon data, requires SERPAPI_KEY)
  Tier 2 — (reserved for PAAPI if added later)
  Tier 3 — Claude knowledge-simulation (always available, zero cost)
"""
import os
import re
import requests
from typing import Optional


# ── Helpers ───────────────────────────────────────────────────────────────────

def _active_tier() -> str:
    if os.getenv("SERPAPI_KEY"):
        return "serpapi"
    return "claude"


def extract_asin(raw: str) -> Optional[str]:
    """Extract a 10-character ASIN from a URL or return it directly."""
    raw = raw.strip()
    if re.match(r"^[A-Z0-9]{10}$", raw):
        return raw
    for pattern in [r"/dp/([A-Z0-9]{10})", r"/gp/product/([A-Z0-9]{10})",
                    r"asin=([A-Z0-9]{10})"]:
        m = re.search(pattern, raw)
        if m:
            return m.group(1)
    return None


# ── SerpAPI calls ─────────────────────────────────────────────────────────────

def _serpapi_get(params: dict) -> Optional[dict]:
    key = os.getenv("SERPAPI_KEY")
    if not key:
        return None
    params["api_key"] = key
    try:
        r = requests.get("https://serpapi.com/search.json", params=params, timeout=20)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


def serpapi_search(query: str, num: int = 5) -> dict:
    data = _serpapi_get({"engine": "amazon", "q": query, "amazon_domain": "amazon.com"})
    if not data:
        return {"products": [], "tier": "serpapi_failed"}

    products = []
    for item in data.get("organic_results", [])[:num]:
        price = item.get("price")
        if isinstance(price, dict):
            price = price.get("value", "N/A")
        products.append(
            {
                "asin":          item.get("asin", ""),
                "title":         item.get("title", ""),
                "rating":        item.get("rating", 0),
                "reviews_count": item.get("ratings_total", 0),
                "price":         price or "N/A",
                "snippet":       item.get("snippet", ""),
                "thumbnail":     item.get("thumbnail", ""),
            }
        )
    return {"products": products, "tier": "serpapi", "query": query}


def serpapi_product(asin: str) -> dict:
    data = _serpapi_get(
        {"engine": "amazon_product", "asin": asin, "amazon_domain": "amazon.com"}
    )
    if not data:
        return {"error": "SerpAPI product fetch failed", "asin": asin}

    p = data.get("product_results", {})
    return {
        "asin":            asin,
        "title":           p.get("title", ""),
        "description":     p.get("description", ""),
        "feature_bullets": p.get("feature_bullets", []),
        "rating":          p.get("rating", 0),
        "reviews_count":   p.get("ratings_total", 0),
        "brand":           p.get("brand", ""),
        "tier":            "serpapi",
    }


def serpapi_reviews(asin: str, num: int = 20) -> list[dict]:
    data = _serpapi_get(
        {"engine": "amazon_reviews", "asin": asin, "amazon_domain": "amazon.com"}
    )
    if not data:
        return []

    reviews = []
    for r in data.get("reviews", [])[:num]:
        reviews.append(
            {
                "title":    r.get("title", ""),
                "body":     r.get("body", ""),
                "rating":   r.get("rating", 0),
                "date":     r.get("date", ""),
                "verified": r.get("verified_purchase", False),
            }
        )
    return reviews


# ── Public entry points ───────────────────────────────────────────────────────

def fetch_shopper_data(query: str) -> dict:
    """
    Returns product data for a natural-language shopper query.
    Falls back to Claude simulation if SerpAPI is unavailable.
    """
    tier = _active_tier()

    if tier == "serpapi":
        result = serpapi_search(query)
        if result.get("products"):
            return result

    return {"products": [], "tier": "claude", "query": query}


def fetch_seller_data(url_or_asin: str) -> dict:
    """
    Returns product + review data for a seller URL/ASIN.
    Falls back to a manual-input signal if SerpAPI is unavailable.
    """
    asin = extract_asin(url_or_asin)
    if not asin:
        return {"error": "Could not parse ASIN from input. Please enter a valid Amazon URL or 10-character ASIN.", "tier": "error"}

    tier = _active_tier()

    if tier == "serpapi":
        product = serpapi_product(asin)
        if "error" not in product:
            product["reviews"] = serpapi_reviews(asin)
            return product

    # No live data available — caller should switch to manual input mode
    return {"asin": asin, "tier": "claude", "products": []}
