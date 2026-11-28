-- ============================================================================
-- Project: B2B Marketing Funnel & Ad Spend ROI Optimizer
-- File:    sql/01_schema_and_load.sql
-- Purpose: Create schema, import processed CSVs, validate row counts, and
--          build unified channel-cohort views for ROI modeling
-- ============================================================================

DROP VIEW IF EXISTS vw_channel_monthly_performance;
DROP TABLE IF EXISTS b2b_funnel;
DROP TABLE IF EXISTS monthly_channel_spend;

-- 1. Core Funnel & Closed Deals Table
CREATE TABLE b2b_funnel (
    mql_id                        VARCHAR(50) PRIMARY KEY,
    first_contact_date            DATE NOT NULL,
    landing_page_id               VARCHAR(50),
    channel                       VARCHAR(50) NOT NULL,
    seller_id                     VARCHAR(50),
    sdr_id                        VARCHAR(50),
    sr_id                         VARCHAR(50),
    won_date                      DATE,
    business_segment              VARCHAR(100),
    lead_type                     VARCHAR(100),
    lead_behaviour_profile        VARCHAR(100),
    has_company                   BOOLEAN,
    has_gtin                      BOOLEAN,
    average_stock                 VARCHAR(50),
    business_type                 VARCHAR(100),
    declared_product_catalog_size NUMERIC(12, 2),
    declared_monthly_revenue      NUMERIC(12, 2),
    is_closed_won                 INT NOT NULL,
    days_to_close                 NUMERIC(10, 2),
    cohort_month                  VARCHAR(7) NOT NULL,
    estimated_monthly_gmv         NUMERIC(12, 2) NOT NULL,
    estimated_annual_revenue      NUMERIC(12, 2) NOT NULL
);

-- 2. Monthly Channel Ad Spend Table
CREATE TABLE monthly_channel_spend (
    cohort_month       VARCHAR(7) NOT NULL,
    channel            VARCHAR(50) NOT NULL,
    monthly_spend_usd  NUMERIC(12, 2) NOT NULL,
    PRIMARY KEY (cohort_month, channel)
);

-- ============================================================================
-- IMPORT STEP (Run in pgAdmin 4 GUI before executing below):
-- 1. Right-click b2b_funnel -> Import/Export Data -> data/processed/clean_b2b_funnel.csv
-- 2. Right-click monthly_channel_spend -> Import/Export Data -> data/processed/monthly_channel_spend.csv
-- ============================================================================

-- 3. Post-Load Validation Checks
SELECT
    (SELECT COUNT(*) FROM b2b_funnel) AS total_mqls,
    (SELECT SUM(is_closed_won) FROM b2b_funnel) AS total_won,
    (SELECT COUNT(*) FROM monthly_channel_spend) AS spend_records,
    (SELECT ROUND(SUM(monthly_spend_usd), 2) FROM monthly_channel_spend) AS total_ad_spend;

-- 4. Unified Channel-Month Performance View
CREATE OR REPLACE VIEW vw_channel_monthly_performance AS
WITH funnel_agg AS (
    SELECT
        cohort_month,
        channel,
        COUNT(mql_id) AS mql_count,
        SUM(is_closed_won) AS won_deals,
        ROUND(AVG(days_to_close), 1) AS avg_days_to_close,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY days_to_close) AS median_days_to_close,
        SUM(estimated_annual_revenue) AS booked_annual_revenue
    FROM b2b_funnel
    GROUP BY cohort_month, channel
)
SELECT
    f.cohort_month,
    f.channel,
    f.mql_count,
    f.won_deals,
    s.monthly_spend_usd,
    f.booked_annual_revenue,
    f.avg_days_to_close,
    ROUND(f.median_days_to_close::NUMERIC, 1) AS median_days_to_close
FROM funnel_agg f
LEFT JOIN monthly_channel_spend s
    ON f.cohort_month = s.cohort_month
   AND f.channel = s.channel;
