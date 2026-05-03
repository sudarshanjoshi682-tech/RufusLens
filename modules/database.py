import os
import json
import psycopg
from psycopg.rows import dict_row


def _connect():
    url = os.getenv("DATABASE_URL")
    if not url:
        return None
    try:
        return psycopg.connect(url)
    except Exception:
        return None


def init_db() -> bool:
    conn = _connect()
    if not conn:
        return False
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS shopper_queries (
                    id             SERIAL PRIMARY KEY,
                    query          TEXT NOT NULL,
                    intent_profile JSONB,
                    cosmo_triples  JSONB,
                    data_tier      VARCHAR(20) NOT NULL DEFAULT 'claude',
                    response       TEXT,
                    created_at     TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS seller_audits (
                    id                         SERIAL PRIMARY KEY,
                    input_url                  TEXT,
                    asin                       VARCHAR(20),
                    product_title              TEXT,
                    aeo_score                  NUMERIC(5,2),
                    sentiment_gap_score        NUMERIC(5,2),
                    contextual_authority_score NUMERIC(5,2),
                    listing_quality_score      NUMERIC(5,2),
                    total_score                NUMERIC(5,2),
                    data_tier                  VARCHAR(20),
                    optimized_listing          TEXT,
                    raw_analysis               JSONB,
                    created_at                 TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_shopper_created ON shopper_queries(created_at DESC)"
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_seller_created ON seller_audits(created_at DESC)"
            )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def save_shopper_query(
    query: str,
    intent_profile: dict,
    triples: list,
    response: str,
    data_tier: str,
) -> bool:
    conn = _connect()
    if not conn:
        return False
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO shopper_queries
                    (query, intent_profile, cosmo_triples, data_tier, response)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    query,
                    json.dumps(intent_profile),
                    json.dumps(triples),
                    data_tier,
                    response,
                ),
            )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def save_seller_audit(input_url: str, audit: dict, data_tier: str) -> bool:
    conn = _connect()
    if not conn:
        return False
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO seller_audits
                    (input_url, asin, product_title,
                     aeo_score, sentiment_gap_score,
                     contextual_authority_score, listing_quality_score,
                     total_score, data_tier, optimized_listing, raw_analysis)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    input_url,
                    audit.get("asin", ""),
                    audit.get("product_title", ""),
                    audit.get("aeo_alignment", 0),
                    audit.get("sentiment_gap", 0),
                    audit.get("contextual_authority", 0),
                    audit.get("listing_quality", 0),
                    audit.get("total_score", 0),
                    data_tier,
                    "\n".join(audit.get("optimized_bullets", [])),
                    json.dumps(audit),
                ),
            )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def get_recent_shopper_queries(limit: int = 6) -> list:
    conn = _connect()
    if not conn:
        return []
    try:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT id, query, data_tier, created_at
                FROM shopper_queries
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (limit,),
            )
            return cur.fetchall()
    except Exception:
        return []
    finally:
        conn.close()


def get_recent_seller_audits(limit: int = 6) -> list:
    conn = _connect()
    if not conn:
        return []
    try:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT id, product_title, asin, total_score, data_tier, created_at
                FROM seller_audits
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (limit,),
            )
            return cur.fetchall()
    except Exception:
        return []
    finally:
        conn.close()
