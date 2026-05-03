-- RufusLens Neon PostgreSQL Schema
-- Run this once against your Neon database to initialize tables.

CREATE TABLE IF NOT EXISTS shopper_queries (
    id              SERIAL PRIMARY KEY,
    query           TEXT NOT NULL,
    intent_profile  JSONB,
    cosmo_triples   JSONB,
    data_tier       VARCHAR(20) NOT NULL DEFAULT 'claude',
    response        TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS seller_audits (
    id                          SERIAL PRIMARY KEY,
    input_url                   TEXT,
    asin                        VARCHAR(20),
    product_title               TEXT,
    aeo_score                   NUMERIC(5,2),
    sentiment_gap_score         NUMERIC(5,2),
    contextual_authority_score  NUMERIC(5,2),
    listing_quality_score       NUMERIC(5,2),
    total_score                 NUMERIC(5,2),
    data_tier                   VARCHAR(20),
    optimized_listing           TEXT,
    raw_analysis                JSONB,
    created_at                  TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_shopper_created ON shopper_queries(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_seller_created  ON seller_audits(created_at DESC);
