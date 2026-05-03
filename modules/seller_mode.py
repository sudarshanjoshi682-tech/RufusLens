import re
import json
from modules.cosmo_engine import map_intent_to_attributes, generate_common_sense_triples
from modules.llm_client import generate
from prompts.rufus_persona import RUFUS_SYSTEM_PROMPT, SELLER_AUDIT_PROMPT


def _build_product_text(product_data: dict) -> str:
    bullets = product_data.get("feature_bullets", [])
    reviews = product_data.get("reviews", [])
    description = product_data.get("description", "")

    bullet_block = (
        "\n".join(f"  • {b}" for b in bullets) if bullets else "  Not provided"
    )
    review_block = (
        "\n".join(
            f"  [{r.get('rating', '?')}★] {r.get('title', '')}: {r.get('body', '')[:200]}"
            for r in reviews[:12]
        )
        if reviews
        else "  Not available (manual/simulation mode)"
    )

    return f"""ASIN:        {product_data.get('asin', 'N/A')}
Title:       {product_data.get('title', 'Not provided')}
Brand:       {product_data.get('brand', 'Not provided')}
Rating:      {product_data.get('rating', 'N/A')} ({product_data.get('reviews_count', 0)} reviews)

FEATURE BULLETS:
{bullet_block}

DESCRIPTION:
{description[:1000] if description else '  Not provided'}

TOP CUSTOMER REVIEWS ({len(reviews)} analyzed):
{review_block}"""


def _parse_audit_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if m:
        try:
            return json.loads(m.group())
        except json.JSONDecodeError:
            pass
    return {}


_FALLBACK_AUDIT = {
    "aeo_alignment":        12,
    "sentiment_gap":        10,
    "contextual_authority": 10,
    "listing_quality":       9,
    "total_score":          41,
    "key_gaps":             ["Analysis could not be fully parsed"],
    "review_contradictions": [],
    "top_intents_missed":   [],
    "optimized_bullets":    [],
    "analysis_summary":     "Partial analysis only — JSON parsing failed.",
}


def run_seller_audit(product_data: dict) -> dict:
    """
    Full seller pipeline:
      1. Build structured product text
      2. Generate category COSMO context
      3. Call Gemini with the AEO diagnostic prompt
      4. Parse and return the scored audit dict
    """
    product_text = _build_product_text(product_data)

    title_for_context = product_data.get("title") or product_data.get("asin", "product")
    intent_profile = map_intent_to_attributes(title_for_context)
    category_triples = generate_common_sense_triples(title_for_context, intent_profile)
    category_text = "\n".join(
        f"({t['subject']}) → [{t['relation']}] → ({t['object']})"
        for t in category_triples
    )

    user_prompt = SELLER_AUDIT_PROMPT.format(
        product_data=product_text,
        category_context=category_text,
    )

    raw = generate(user_prompt, system=RUFUS_SYSTEM_PROMPT, max_tokens=2000)
    audit = _parse_audit_json(raw)

    if not audit:
        audit = _FALLBACK_AUDIT.copy()

    audit["total_score"] = (
        audit.get("aeo_alignment", 0)
        + audit.get("sentiment_gap", 0)
        + audit.get("contextual_authority", 0)
        + audit.get("listing_quality", 0)
    )
    audit["product_title"] = product_data.get("title", "Unknown Product")
    audit["asin"] = product_data.get("asin", "")

    return audit
