"""
COSMO Engine — implements the three founding layers of Amazon Rufus reasoning:
  Layer 1: Intent-to-Attribute Mapping
  Layer 2: Ground Truth Arbitration  (enforced via prompt design in persona)
  Layer 3: Common Sense Triple Generation
"""
import json
from modules.llm_client import generate

# ── Seeded intent → attribute map (expands with Gemini for unknown intents) ───
INTENT_MAP: dict[str, list[str]] = {
    # Demographics
    "elderly":   ["large grip", "high-contrast display", "lightweight <400g",
                  "simple 2-step operation", "large font", "hearing-aid compatible"],
    "seniors":   ["age-friendly", "easy-swallow capsule", "gentle on GI tract",
                  "low pill burden", "no kidney strain", "trusted brand"],
    "kids":      ["durable", "safe materials", "non-toxic", "colorful",
                  "easy to clean", "age-appropriate"],
    "toddlers":  ["choke-safe", "BPA-free", "washable", "rounded edges", "soft"],
    "pregnant":  ["pregnancy-safe ingredients", "third-party tested",
                  "no harmful additives", "OB recommended"],
    "athletes":  ["performance-focused", "fast-absorbing", "NSF certified",
                  "no banned substances", "electrolyte-balanced"],
    "men":       ["higher dosage range", "testosterone-friendly", "performance"],
    "women":     ["iron-inclusive", "folate", "hormone-supportive", "gentle"],

    # Use contexts
    "travel":    ["lightweight", "compact", "portable", "TSA-approved",
                  "long battery life", "universal voltage"],
    "commute":   ["noise-canceling", "≥8 hr battery", "compact",
                  "Bluetooth quick-pair", "durable"],
    "sleep":     ["non-stimulating", "no blue light", "calming",
                  "quiet <30dB", "darkness-promoting"],
    "gym":       ["sweat-resistant", "secure fit", "durable",
                  "compact", "quick-dry"],
    "office":    ["quiet operation", "professional appearance",
                  "ergonomic", "cable management"],
    "outdoor":   ["waterproof IP67+", "UV-resistant", "rugged",
                  "weather-sealed", "drop-proof"],

    # Health contexts
    "diabetes":       ["sugar-free", "low glycemic", "no artificial sweeteners",
                       "clinically tested"],
    "heart health":   ["no added sodium", "omega-3", "CoQ10",
                       "clinically studied", "cardiologist cited"],
    "immune support": ["vitamin C", "zinc", "elderberry",
                       "third-party tested", "standardized extract"],
    "joint pain":     ["glucosamine", "chondroitin", "MSM",
                       "anti-inflammatory", "fast-acting"],
    "anxiety":        ["calming", "non-habit forming", "no caffeine",
                       "clinically studied", "gentle onset"],
    "keto":           ["zero net carbs", "MCT oil", "electrolytes",
                       "no fillers", "keto-certified"],

    # Price intent
    "budget":      ["affordable", "value pack", "cost-per-serving",
                    "comparable performance"],
    "premium":     ["premium materials", "extended warranty",
                    "brand reputation", "professional grade"],
    "best value":  ["performance-to-price ratio", "long-lasting", "multipurpose"],
}


def map_intent_to_attributes(query: str) -> dict:
    """
    Layer 1: Map the query to physical/functional attributes.
    Uses the seeded map for known intents, then Gemini to expand and build
    a full intent profile for anything unmapped.
    """
    query_lower = query.lower()
    seeded_attrs: list[str] = []
    matched_intents: list[str] = []

    for intent, attrs in INTENT_MAP.items():
        if intent in query_lower:
            seeded_attrs.extend(attrs)
            matched_intents.append(intent)

    seeded_attrs = list(dict.fromkeys(seeded_attrs))

    prompt = f"""Analyze this Amazon product search query and build a buyer intent profile.

Query: "{query}"
Pre-mapped attributes (from seeded map): {seeded_attrs}
Matched intent keywords: {matched_intents}

Return a JSON object (no markdown, no explanation outside JSON):
{{
  "primary_intent": "<the core goal the buyer has>",
  "buyer_persona": "<1-sentence description of the likely buyer>",
  "physical_attributes": ["<attr1>", ...],
  "hidden_needs": ["<non-obvious need1>", ...],
  "red_flags": ["<product trait that would disqualify it for this buyer1>", ...]
}}

Merge the pre-mapped attributes into physical_attributes.
physical_attributes: 5-8 items. hidden_needs: 3-5 items. red_flags: 2-4 items."""

    raw = generate(prompt, max_tokens=600).strip()

    # Strip markdown fences if Gemini wraps in ```json
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        profile = json.loads(raw)
    except json.JSONDecodeError:
        profile = {
            "primary_intent": query,
            "buyer_persona": "general consumer",
            "physical_attributes": seeded_attrs or ["quality", "reliable", "good value"],
            "hidden_needs": [],
            "red_flags": [],
        }

    merged = list(dict.fromkeys(profile.get("physical_attributes", []) + seeded_attrs))
    profile["physical_attributes"] = merged
    return profile


def generate_common_sense_triples(query: str, intent_profile: dict) -> list[dict]:
    """
    Layer 3: Generate COSMO-style (Subject) → [Relation] → (Object) triples.
    """
    prompt = f"""Generate COSMO-style common sense knowledge triples for this Amazon search.

Query: "{query}"
Primary intent: {intent_profile.get("primary_intent", query)}
Buyer persona: {intent_profile.get("buyer_persona", "general consumer")}

Generate 6-8 triples. Use these relation types:
  usedFor | preferredBy | avoidedBy | pairedWith | contraindicated_with
  has_lower | has_higher | preferred_form | best_timing | replaces | requires

Example output for "magnesium for seniors":
[
  {{"subject": "Magnesium glycinate", "relation": "preferredBy", "object": "seniors with sensitive digestion", "relevance": "gentler on stomach than oxide or citrate"}},
  {{"subject": "Magnesium oxide", "relation": "has_lower", "object": "bioavailability (~4%)", "relevance": "cheapest form but least absorbed"}},
  {{"subject": "Magnesium", "relation": "pairedWith", "object": "Vitamin D3", "relevance": "D3 improves magnesium absorption significantly"}},
  {{"subject": "Magnesium supplements", "relation": "contraindicated_with", "object": "kidney disease", "relevance": "kidneys cannot excrete excess magnesium safely"}}
]

Return ONLY a valid JSON array. No markdown."""

    raw = generate(prompt, max_tokens=700).strip()

    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return []
