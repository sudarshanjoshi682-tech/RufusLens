import os
import streamlit as st
import plotly.graph_objects as go
from dotenv import load_dotenv

from modules.database import (
    init_db,
    save_shopper_query,
    save_seller_audit,
    get_recent_shopper_queries,
    get_recent_seller_audits,
)
from modules.scraper import fetch_shopper_data, fetch_seller_data
from modules.shopper_mode import run_shopper_analysis, run_followup
from modules.seller_mode import run_seller_audit

load_dotenv()

# ── Page config (must be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="RufusLens",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Initialize DB (silent fail if no DATABASE_URL) ────────────────────────────
init_db()

# ── Session state defaults ────────────────────────────────────────────────────
for key, default in [("mode", None), ("result", None), ("seller_result", None)]:
    if key not in st.session_state:
        st.session_state[key] = default

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    /* ── Global ── */
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    .stApp { background: #0e1117; }

    /* ── Landing cards ── */
    .rl-card {
        background: #1a1d24;
        border-radius: 18px;
        padding: 36px 32px;
        border: 1px solid #2a2d34;
        min-height: 320px;
        transition: border-color .25s, box-shadow .25s;
    }
    .rl-card:hover {
        border-color: #FF6B35;
        box-shadow: 0 0 40px rgba(255,107,53,.12);
    }
    .rl-card-shopper { border-top: 4px solid #3498db; }
    .rl-card-seller  { border-top: 4px solid #2ecc71; }
    .rl-card h2      { margin-top: 12px; font-size: 1.5rem; }
    .rl-card p       { color: #aaa; font-size: .95rem; line-height: 1.6; }
    .rl-card ul      { color: #ccc; font-size: .9rem; padding-left: 18px; }
    .rl-card li      { margin-bottom: 6px; }
    .rl-icon         { font-size: 2.8rem; }

    /* ── Section headers ── */
    .rl-section-header {
        font-size: 1.1rem;
        font-weight: 700;
        color: #FF6B35;
        letter-spacing: .04em;
        text-transform: uppercase;
        margin-bottom: 4px;
    }

    /* ── Tier badge ── */
    .rl-badge {
        display: inline-block;
        font-size: .78rem;
        font-weight: 600;
        padding: 3px 10px;
        border-radius: 20px;
        margin-bottom: 14px;
    }
    .badge-serpapi { background: #1a3a2a; color: #2ecc71; border: 1px solid #2ecc71; }
    .badge-claude  { background: #2a1a3a; color: #9b59b6; border: 1px solid #9b59b6; }

    /* ── Sidebar ── */
    section[data-testid="stSidebar"] { background: #13151c !important; }
    section[data-testid="stSidebar"] .block-container { padding-top: 1.5rem; }

    /* ── Metric cards ── */
    [data-testid="stMetric"] {
        background: #1a1d24;
        border: 1px solid #2a2d34;
        border-radius: 10px;
        padding: 14px;
    }

    /* ── Triple row ── */
    .triple-row {
        background: #1a1d24;
        border-left: 3px solid #FF6B35;
        border-radius: 0 8px 8px 0;
        padding: 10px 14px;
        margin-bottom: 8px;
        font-size: .9rem;
    }
    .triple-relevance { color: #888; font-size: .82rem; margin-top: 3px; }

    /* ── Optimized bullet ── */
    .opt-bullet {
        background: #1a2a1a;
        border: 1px solid #2ecc71;
        border-radius: 8px;
        padding: 12px 16px;
        margin-bottom: 8px;
        font-size: .9rem;
        line-height: 1.5;
    }

    /* ── Divider ── */
    hr { border-color: #2a2d34 !important; }

    /* ── Product cards ── */
    .rl-product-card {
        background: #1a1d24;
        border: 1px solid #2a2d34;
        border-radius: 12px;
        padding: 14px;
        display: flex;
        flex-direction: column;
        gap: 8px;
        height: 100%;
        transition: border-color .2s;
    }
    .rl-product-card:hover { border-color: #FF6B35; }
    .rl-product-card-img {
        width: 100%;
        height: 110px;
        object-fit: contain;
        border-radius: 8px;
        background: #f5f5f5;
    }
    .rl-product-card-emoji {
        font-size: 2.2rem;
        text-align: center;
        padding: 14px 0 6px 0;
    }
    .rl-product-card-title {
        font-weight: 600;
        font-size: .86rem;
        line-height: 1.4;
        color: #eee;
    }
    .rl-product-card-meta {
        color: #888;
        font-size: .80rem;
    }
    .rl-product-card-price {
        color: #FF6B35;
        font-weight: 700;
        font-size: .88rem;
    }
    .rl-product-card-reason {
        color: #aaa;
        font-size: .80rem;
        flex: 1;
        line-height: 1.4;
    }
    .rl-product-card-link {
        display: block;
        text-align: center;
        background: #111318;
        color: #FF6B35;
        border: 1px solid #FF6B35;
        border-radius: 6px;
        padding: 7px;
        font-size: .80rem;
        font-weight: 600;
        text-decoration: none;
        margin-top: auto;
    }
    .rl-product-card-link:hover { background: #FF6B35; color: white; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _check_api_key() -> bool:
    if not os.getenv("GROQ_API_KEY"):
        st.error("⚠️ `GROQ_API_KEY` not found. Add it to your `.env` file and restart.")
        return False
    return True


def _tier_badge(tier: str) -> str:
    if tier == "serpapi":
        return '<span class="rl-badge badge-serpapi">🌐 Live Amazon Data via SerpAPI</span>'
    return '<span class="rl-badge badge-claude">🧠 Knowledge-Simulation Mode (Groq · Llama 3.3)</span>'


def _render_product_cards(products: list, tier: str = "groq"):
    if not products:
        return

    count = min(len(products), 4)
    cols = st.columns(count)
    for i, product in enumerate(products[:count]):
        with cols[i]:
            thumbnail = product.get("thumbnail", "")
            emoji     = product.get("category_emoji", "🛍️")
            title     = product.get("title", "Product")
            reason    = product.get("reason", "")
            url       = product.get("url", "#")
            rating    = product.get("rating", "")
            reviews   = product.get("reviews_count", 0)
            price     = product.get("price", "")
            has_asin  = bool(product.get("asin"))

            # Image or emoji block
            if thumbnail:
                media = (
                    f'<img class="rl-product-card-img" src="{thumbnail}" '
                    f'alt="{title}" />'
                )
            else:
                media = f'<div class="rl-product-card-emoji">{emoji}</div>'

            # Star + review count line
            meta_parts = []
            if rating:
                try:
                    stars = "⭐" * int(float(rating)) + f" {rating}"
                    meta_parts.append(stars)
                except (ValueError, TypeError):
                    meta_parts.append(str(rating))
            if reviews:
                meta_parts.append(
                    f"({reviews:,})" if isinstance(reviews, int) else f"({reviews})"
                )
            meta_html = (
                f'<div class="rl-product-card-meta">{" ".join(meta_parts)}</div>'
                if meta_parts else ""
            )

            price_html = (
                f'<div class="rl-product-card-price">{price}</div>'
                if price and str(price) not in ("N/A", "0", "") else ""
            )

            link_label = "View on Amazon →" if has_asin else "Search on Amazon →"

            st.markdown(
                f"""
                <div class="rl-product-card">
                    {media}
                    <div class="rl-product-card-title">{title}</div>
                    {meta_html}
                    {price_html}
                    <div class="rl-product-card-reason">{reason}</div>
                    <a class="rl-product-card-link" href="{url}" target="_blank">
                        {link_label}
                    </a>
                </div>
                """,
                unsafe_allow_html=True,
            )


# ── Sidebar ───────────────────────────────────────────────────────────────────

def render_sidebar():
    with st.sidebar:
        st.markdown("## 🔍 RufusLens")
        st.caption("Amazon AI Engine — Reverse Engineered")

        if st.button("⬅ Back to Home", use_container_width=True):
            st.session_state.mode = None
            st.session_state.result = None
            st.session_state.seller_result = None
            st.rerun()

        st.divider()

        # API status
        g_ok = bool(os.getenv("GROQ_API_KEY"))
        s_ok = bool(os.getenv("SERPAPI_KEY"))
        d_ok = bool(os.getenv("DATABASE_URL"))

        st.markdown("**System Status**")
        st.markdown(
            f"{'✅' if g_ok else '❌'} Groq API  \n"
            f"{'✅' if s_ok else '⚠️'} SerpAPI (Tier 1)  \n"
            f"{'✅' if d_ok else '⚠️'} Neon Database"
        )
        if not s_ok:
            st.caption("No SerpAPI key → Groq simulation mode active")

        st.divider()

        # Shopper history
        st.markdown("**Recent Shopper Queries**")
        queries = get_recent_shopper_queries()
        if queries:
            for q in queries:
                icon = "🌐" if q["data_tier"] == "serpapi" else "🧠"
                label = q["query"]
                label = label[:38] + "…" if len(label) > 40 else label
                st.markdown(f"{icon} {label}")
        else:
            st.caption("No history yet")

        st.divider()

        # Seller history
        st.markdown("**Recent Seller Audits**")
        audits = get_recent_seller_audits()
        if audits:
            for a in audits:
                score = float(a.get("total_score") or 0)
                dot = "🟢" if score >= 70 else "🟡" if score >= 40 else "🔴"
                title = (a.get("product_title") or "Unknown")[:28]
                st.markdown(f"{dot} {title}… — **{int(score)}/100**")
        else:
            st.caption("No history yet")


# ── Landing page ──────────────────────────────────────────────────────────────

def render_landing():
    st.markdown(
        """
        <div style="text-align:center; padding:56px 0 44px 0;">
            <div style="font-size:3.2rem; font-weight:900; letter-spacing:-.02em;">
                🔍 RufusLens
            </div>
            <div style="font-size:1.15rem; color:#888; margin-top:10px;">
                The Dual-Sided Amazon AI Engine &mdash; Reverse Engineered
            </div>
            <div style="font-size:.9rem; color:#555; margin-top:6px;">
                Powered by COSMO Logic &nbsp;·&nbsp; Claude Sonnet 4.6 &nbsp;·&nbsp; Intent-first RAG
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, spacer, col2 = st.columns([1, 0.08, 1])

    with col1:
        st.markdown(
            """
            <div class="rl-card rl-card-shopper">
                <div class="rl-icon">🛒</div>
                <h2>I am a Shopper</h2>
                <p>Ask natural language questions like
                <em>"best magnesium for seniors"</em> and get a Rufus-style
                response — intent-decoded, review-verified, and grounded in
                common sense reasoning.</p>
                <ul>
                    <li>Intent-to-Attribute mapping (COSMO Layer 1)</li>
                    <li>Ground Truth Arbitration (reviews beat listings)</li>
                    <li>Common Sense Triple generation (COSMO Layer 3)</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Enter Shopper Mode →", key="btn_shopper",
                     use_container_width=True, type="primary"):
            st.session_state.mode = "shopper"
            st.rerun()

    with col2:
        st.markdown(
            """
            <div class="rl-card rl-card-seller">
                <div class="rl-icon">📊</div>
                <h2>I am a Seller</h2>
                <p>Paste your Amazon URL / ASIN — or type your listing manually.
                Get a full AEO diagnostic: your <strong>Rufus Readiness Score</strong>
                (0–100), a gap analysis, and AI-rewritten bullets optimised
                for Rufus visibility.</p>
                <ul>
                    <li>AEO Alignment · Sentiment Gap · Contextual Authority</li>
                    <li>Rufus Readiness Score with Gauge Chart</li>
                    <li>Optimized listing generator (5 rewritten bullets)</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Enter Seller Mode →", key="btn_seller",
                     use_container_width=True, type="primary"):
            st.session_state.mode = "seller"
            st.rerun()


# ── Shopper mode ──────────────────────────────────────────────────────────────

def render_shopper():
    render_sidebar()

    # ── Session state for chat ────────────────────────────────────────────────
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []   # display messages
    if "groq_history" not in st.session_state:
        st.session_state.groq_history = []    # Groq API message history
    if "chat_tier" not in st.session_state:
        st.session_state.chat_tier = "groq"

    # ── Header ────────────────────────────────────────────────────────────────
    header_col, clear_col = st.columns([5, 1])
    with header_col:
        st.markdown("## 🛒 Shopper Mode")
        st.caption("Your AI shopping assistant — a twin of Amazon Rufus. Powered by COSMO reasoning.")
    with clear_col:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.session_state.chat_messages:
            if st.button("🗑 Clear", use_container_width=True):
                st.session_state.chat_messages = []
                st.session_state.groq_history = []
                st.session_state.chat_tier = "groq"
                st.rerun()

    # ── Welcome message when chat is empty ───────────────────────────────────
    if not st.session_state.chat_messages:
        with st.chat_message("assistant", avatar="🔍"):
            st.markdown(
                "👋 Hi! I'm **RufusLens**, your AI shopping assistant.\n\n"
                "Ask me anything — I'll give you a short answer, ask a couple of clarifying "
                "questions, and suggest products with Amazon links.\n\n"
                "**Try:** *gardening tools for my grandfather* · "
                "*best magnesium for seniors* · "
                "*noise canceling headphones for commute*"
            )

    # ── Render conversation history ───────────────────────────────────────────
    for msg in st.session_state.chat_messages:
        avatar = "🔍" if msg["role"] == "assistant" else "👤"
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("products"):
                _render_product_cards(msg["products"], msg.get("tier", "groq"))

    # ── Persistent chat input ─────────────────────────────────────────────────
    if query := st.chat_input("Ask anything... e.g. 'gardening tools for my grandfather'"):
        if not _check_api_key():
            return

        # Show user message immediately
        with st.chat_message("user", avatar="👤"):
            st.markdown(query)
        st.session_state.chat_messages.append({"role": "user", "content": query})

        is_followup = len(st.session_state.groq_history) > 0

        with st.chat_message("assistant", avatar="🔍"):
            with st.spinner("Thinking…"):
                if not is_followup:
                    # First message — run full COSMO pipeline
                    product_data = fetch_shopper_data(query)
                    result = run_shopper_analysis(query, product_data)
                    message  = result["message"]
                    products = result["products"]

                    # Seed Groq history with COSMO-enriched first exchange
                    st.session_state.groq_history = [
                        {"role": "user",      "content": result["groq_user_prompt"]},
                        {"role": "assistant", "content": result["response"]},
                    ]
                    st.session_state.chat_tier = result["data_tier"]

                    save_shopper_query(
                        query,
                        result["intent_profile"],
                        result["common_sense_triples"],
                        message,
                        result["data_tier"],
                    )
                else:
                    # Follow-up — continue conversation with full context
                    followup = run_followup(query, st.session_state.groq_history)
                    message  = followup["message"]
                    products = followup["products"]
                    st.session_state.groq_history.append(
                        {"role": "user",      "content": followup["user_prompt"]}
                    )
                    st.session_state.groq_history.append(
                        {"role": "assistant", "content": followup["raw"]}
                    )

            st.markdown(message)
            if products:
                _render_product_cards(products, st.session_state.chat_tier)

        st.session_state.chat_messages.append({
            "role":     "assistant",
            "content":  message,
            "products": products,
            "tier":     st.session_state.chat_tier,
        })

        # Tier badge after first response only
        if not is_followup:
            st.markdown(
                _tier_badge(st.session_state.chat_tier),
                unsafe_allow_html=True,
            )


# ── Seller mode ───────────────────────────────────────────────────────────────

def _render_gauge(score: float):
    color = "#2ecc71" if score >= 70 else "#f39c12" if score >= 40 else "#e74c3c"
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=score,
            domain={"x": [0, 1], "y": [0, 1]},
            title={"text": "Rufus Readiness Score", "font": {"size": 20, "color": "#ccc"}},
            number={"font": {"size": 52, "color": color}, "suffix": "/100"},
            gauge={
                "axis": {
                    "range": [0, 100],
                    "tickwidth": 1,
                    "tickcolor": "#555",
                    "tickfont": {"color": "#888"},
                },
                "bar": {"color": color, "thickness": 0.28},
                "bgcolor": "rgba(0,0,0,0)",
                "borderwidth": 0,
                "steps": [
                    {"range": [0, 40],  "color": "rgba(231,76,60,.15)"},
                    {"range": [40, 70], "color": "rgba(243,156,18,.15)"},
                    {"range": [70, 100],"color": "rgba(46,204,113,.15)"},
                ],
                "threshold": {
                    "line": {"color": "white", "width": 3},
                    "thickness": 0.75,
                    "value": 70,
                },
            },
        )
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "white"},
        height=320,
        margin={"t": 40, "b": 10, "l": 20, "r": 20},
    )
    st.plotly_chart(fig, use_container_width=True)


def render_seller():
    render_sidebar()

    st.markdown("## 📊 Seller Mode")
    st.caption("Get your Rufus Readiness Score and a full AEO diagnostic in seconds.")

    serpapi_available = bool(os.getenv("SERPAPI_KEY"))

    # Default to manual tab when SerpAPI is off so users land on what works
    default_tab = 0 if serpapi_available else 1
    tab_auto, tab_manual = st.tabs(["🔗 Auto (URL / ASIN)", "✏️ Manual (Paste Listing)"])

    # ── Tab 1: Auto ───────────────────────────────────────────────────────────
    with tab_auto:
        if not serpapi_available:
            st.error(
                "**Auto-fetch is disabled** — `SERPAPI_KEY` is not set in your `.env`.  \n\n"
                "⚠️ Without SerpAPI, the app has **no product data to analyse**. "
                "Running an audit without data produces meaningless 0-scores — that is NOT a "
                "reflection of your product quality.  \n\n"
                "👉 **Switch to the Manual tab** and paste your listing details for an accurate audit."
            )
        else:
            with st.form("seller_auto_form"):
                url_input = st.text_input(
                    "Amazon Product URL or ASIN",
                    placeholder="https://www.amazon.com/dp/B0XXXXXXXX  or  B0XXXXXXXX",
                )
                auto_submitted = st.form_submit_button(
                    "Run AEO Diagnostic →",
                    type="primary",
                    use_container_width=True,
                )

            if auto_submitted and url_input.strip():
                if not _check_api_key():
                    return

                with st.spinner("🔬 Fetching product data · Running COSMO audit…"):
                    raw_data = fetch_seller_data(url_input.strip())

                    if "error" in raw_data:
                        st.error(raw_data["error"])
                        return

                    if raw_data.get("tier") != "serpapi":
                        st.error(
                            "Could not fetch product data from Amazon. "
                            "Please use the **Manual** tab to paste your listing."
                        )
                        return

                    audit = run_seller_audit(raw_data)

                save_seller_audit(url_input.strip(), audit, raw_data.get("tier", "serpapi"))
                st.session_state.seller_result = audit

    # ── Tab 2: Manual ─────────────────────────────────────────────────────────
    with tab_manual:
        st.caption(
            "Paste your listing details below — title, bullets, and optionally a description. "
            "The more you provide, the more accurate the audit."
        )
        with st.form("seller_manual_form"):
            m_title = st.text_input(
                "Product Title *",
                placeholder="Magnesium Glycinate 400mg — Sleep & Muscle Support, 120 Capsules",
            )
            m_bullets = st.text_area(
                "Feature Bullets (one per line) *",
                placeholder="GENTLE ON STOMACH: Magnesium glycinate is chelated for superior absorption...\nSLEEP SUPPORT: Promotes relaxation without drowsiness...",
                height=160,
            )
            m_description = st.text_area(
                "Product Description (optional)",
                height=100,
            )
            m_asin = st.text_input("ASIN (optional)", placeholder="B0XXXXXXXX")
            manual_submitted = st.form_submit_button(
                "Run AEO Diagnostic →", type="primary", use_container_width=True
            )

        if manual_submitted:
            if not m_title.strip() or not m_bullets.strip():
                st.warning("Product Title and at least one Feature Bullet are required.")
                return

            if not _check_api_key():
                return

            manual_data = {
                "asin":            m_asin.strip() or "MANUAL",
                "title":           m_title.strip(),
                "feature_bullets": [b.strip() for b in m_bullets.strip().splitlines() if b.strip()],
                "description":     m_description.strip(),
                "brand":           "",
                "rating":          "N/A",
                "reviews_count":   0,
                "reviews":         [],
                "tier":            "manual",
            }

            with st.spinner("🔬 Running COSMO audit on your listing…"):
                audit = run_seller_audit(manual_data)

            save_seller_audit(m_asin.strip() or "MANUAL", audit, "manual")
            st.session_state.seller_result = audit

    # ── Results (shared across both tabs) ─────────────────────────────────────
    if st.session_state.seller_result:
        audit = st.session_state.seller_result
        total = float(audit.get("total_score", 0))

        st.divider()

        # Gauge
        score_col, info_col = st.columns([1, 1.2])
        with score_col:
            _render_gauge(total)
        with info_col:
            st.markdown("### Score Breakdown")
            breakdown = [
                ("AEO Alignment",        audit.get("aeo_alignment", 0),        30,
                 "Intent vs. keyword optimisation"),
                ("Review Sentiment Gap", audit.get("sentiment_gap", 0),         25,
                 "Unmet expectations from reviews"),
                ("Contextual Authority", audit.get("contextual_authority", 0),  25,
                 "Common sense coverage"),
                ("Listing Quality",      audit.get("listing_quality", 0),       20,
                 "Structure & specificity"),
            ]
            for label, score, max_score, desc in breakdown:
                pct = score / max_score if max_score else 0
                bar_color = "normal" if pct >= 0.7 else "off" if pct < 0.4 else "normal"
                st.markdown(f"**{label}** — {score}/{max_score}")
                st.caption(desc)
                st.progress(pct)

        # Analysis summary
        st.markdown("### 🔍 Expert Verdict")
        st.markdown(audit.get("analysis_summary", "—"))

        # Gaps & contradictions
        gap_col, contra_col = st.columns(2)
        with gap_col:
            st.markdown("**Key Gaps**")
            for g in audit.get("key_gaps", []):
                st.markdown(f"⚠️ {g}")
            st.markdown("**Buyer Intents Missed**")
            intents = audit.get("top_intents_missed", [])
            if intents:
                for i in intents:
                    st.markdown(f"🎯 {i}")
            else:
                st.caption("None identified")

        with contra_col:
            st.markdown("**Review ↔ Listing Contradictions**")
            contras = audit.get("review_contradictions", [])
            if contras:
                for c in contras:
                    st.markdown(f"❌ {c}")
            else:
                st.markdown("✅ No major contradictions found")

        # Optimized bullets
        st.markdown("### ✨ Rufus-Optimized Listing Bullets")
        st.caption("Rewritten to match buyer intent signals and pass Rufus ranking criteria.")
        bullets = audit.get("optimized_bullets", [])
        if bullets:
            for i, b in enumerate(bullets, 1):
                st.markdown(
                    f'<div class="opt-bullet"><strong>{i}.</strong> {b}</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.caption("No rewritten bullets available.")

        # ── Pixii CTA ─────────────────────────────────────────────────────────
        st.divider()
        st.markdown(
            """
            <div style="
                background: linear-gradient(135deg, #1a1d24 0%, #12151c 100%);
                border: 1px solid #FF6B35;
                border-radius: 16px;
                padding: 28px 32px;
                margin-top: 8px;
            ">
                <div style="font-size:1.3rem; font-weight:800; margin-bottom:6px;">
                    🚀 Ready to Improve Performance?
                </div>
                <div style="color:#aaa; font-size:.95rem; margin-bottom:20px;">
                    Your listing copy is optimized — now close the loop with visuals that convert.
                </div>
                <div style="display:flex; gap:32px; margin-bottom:24px; flex-wrap:wrap;">
                    <div style="color:#ccc; font-size:.9rem;">
                        📸 <strong>Improve product visuals</strong><br>
                        <span style="color:#888;">Studio-quality images that match buyer intent</span>
                    </div>
                    <div style="color:#ccc; font-size:.9rem;">
                        🎯 <strong>Strengthen positioning</strong><br>
                        <span style="color:#888;">Lifestyle context that speaks to your persona</span>
                    </div>
                    <div style="color:#ccc; font-size:.9rem;">
                        ✨ <strong>Add lifestyle context</strong><br>
                        <span style="color:#888;">Show the product in use, not just on a shelf</span>
                    </div>
                </div>
                <a href="https://pixii.ai" target="_blank" style="
                    display: inline-block;
                    background: #FF6B35;
                    color: white;
                    font-weight: 700;
                    font-size: .95rem;
                    padding: 12px 28px;
                    border-radius: 8px;
                    text-decoration: none;
                    letter-spacing: .01em;
                ">
                    Generate high-converting visuals with Pixii →
                </a>
                <div style="color:#555; font-size:.78rem; margin-top:12px;">
                    Powered by Pixii · AI-generated product photography for Amazon sellers
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ── Router ────────────────────────────────────────────────────────────────────

def main():
    mode = st.session_state.mode
    if mode is None:
        render_landing()
    elif mode == "shopper":
        render_shopper()
    elif mode == "seller":
        render_seller()


if __name__ == "__main__":
    main()
