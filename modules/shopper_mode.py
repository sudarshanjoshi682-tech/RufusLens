import json
import re
from modules.cosmo_engine import map_intent_to_attributes, generate_common_sense_triples
from modules.llm_client import generate
from prompts.rufus_persona import (
    RUFUS_SYSTEM_PROMPT,
    SHOPPER_ANALYSIS_PROMPT,
    SIMULATION_PROMPT,
    FOLLOWUP_PROMPT,
)


def _parse_response_json(raw: str) -> dict:
    """Extract JSON object from Groq response, stripping markdown fences if present."""
    text = re.sub(r"```(?:json)?\s*", "", raw).strip().rstrip("`").strip()
    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > start:
        text = text[start:end]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"message": raw, "products": []}


def run_shopper_analysis(query: str, product_data: dict) -> dict:
    """
    First-message pipeline:
      1. Layer 1 — intent mapping
      2. Layer 3 — common sense triples
      3. Call Groq with Rufus-style JSON response
    Returns result dict including parsed message, products, and raw prompt for history.
    """
    intent_profile = map_intent_to_attributes(query)
    triples = generate_common_sense_triples(query, intent_profile)
    triples_text = "\n".join(
        f"({t['subject']}) → [{t['relation']}] → ({t['object']})"
        for t in triples
    )

    tier = product_data.get("tier", "groq")
    has_live_data = bool(product_data.get("products"))

    if has_live_data and tier == "serpapi":
        user_prompt = SHOPPER_ANALYSIS_PROMPT.format(
            query=query,
            intent_profile=json.dumps(intent_profile, indent=2),
            common_sense_triples=triples_text,
            product_data=json.dumps(product_data["products"], indent=2),
        )
        data_tier_label = "serpapi"
    else:
        user_prompt = SIMULATION_PROMPT.format(
            query=query,
            intent_profile=json.dumps(intent_profile, indent=2),
            common_sense_triples=triples_text,
        )
        data_tier_label = "groq"

    response_text = generate(user_prompt, system=RUFUS_SYSTEM_PROMPT, max_tokens=800)
    parsed = _parse_response_json(response_text)

    return {
        "response":             response_text,       # raw JSON — stored in groq_history
        "message":              parsed.get("message", response_text),
        "products":             parsed.get("products", []),
        "intent_profile":       intent_profile,
        "common_sense_triples": triples,
        "data_tier":            data_tier_label,
        "groq_user_prompt":     user_prompt,
    }


def run_followup(query: str, groq_history: list[dict]) -> dict:
    """
    Continue a multi-turn conversation.
    Returns dict with 'message', 'products', 'raw', and 'user_prompt' keys.
    """
    followup_user_prompt = FOLLOWUP_PROMPT.format(query=query)

    messages = (
        [{"role": "system", "content": RUFUS_SYSTEM_PROMPT}]
        + groq_history
        + [{"role": "user", "content": followup_user_prompt}]
    )
    raw = generate(messages=messages, max_tokens=800)
    parsed = _parse_response_json(raw)

    return {
        "raw":         raw,
        "message":     parsed.get("message", raw),
        "products":    parsed.get("products", []),
        "user_prompt": followup_user_prompt,
    }
