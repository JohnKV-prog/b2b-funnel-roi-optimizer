-- ============================================================================
-- Project: B2B Marketing Funnel & Ad Spend ROI Optimizer
-- File:    sql/02_funnel_roi_analysis.sql
-- Purpose: Executive funnel KPIs, channel unit economics (CPL, CAC, ROAS),
--          sales velocity, segment performance, and monthly cohort trends
-- ============================================================================

-- Query 1: Executive Funnel & Ad Spend Summary
SELECT
    SUM(mql_count) AS total_mqls,
    SUM(won_deals) AS total_closed_won,
    ROUND(SUM(won_deals)::NUMERIC / NULLIF(SUM(mql_count), 0) * 100, 2) AS overall_win_rate_pct,
    ROUND(SUM(monthly_spend_usd), 2) AS total_spend_usd,
    ROUND(SUM(booked_annual_revenue), 2) AS total_annual_revenue_usd,
    ROUND(SUM(monthly_spend_usd) / NULLIF(SUM(mql_count), 0), 2) AS blended_cpl_usd,
    ROUND(SUM(monthly_spend_usd) / NULLIF(SUM(won_deals), 0), 2) AS blended_cac_usd,
    ROUND(SUM(booked_annual_revenue) / NULLIF(SUM(monthly_spend_usd), 0), 2) AS blended_roas
FROM vw_channel_monthly_performance;


-- Query 2: Channel Unit Economics (Win Rate, CPL, CAC, Net ROAS & Efficiency Rank)
WITH channel_totals AS (
    SELECT
        channel,
        SUM(mql_count) AS mqls,
        SUM(won_deals) AS closed_won,
        SUM(monthly_spend_usd) AS total_spend,
        SUM(booked_annual_revenue) AS total_revenue
    FROM vw_channel_monthly_performance
    GROUP BY channel
)
SELECT
    channel,
    mqls,
    closed_won,
    ROUND(closed_won::NUMERIC / NULLIF(mqls, 0) * 100, 2) AS mql_to_won_pct,
    ROUND(total_spend, 2) AS total_spend_usd,
    ROUND(total_spend / NULLIF(mqls, 0), 2) AS cpl_usd,
    ROUND(total_spend / NULLIF(closed_won, 0), 2) AS cac_usd,
    ROUND(total_revenue, 2) AS annual_revenue_usd,
    ROUND(total_revenue / NULLIF(total_spend, 0), 2) AS roas,
    ROUND(total_revenue - total_spend, 2) AS net_contribution_usd,
    RANK() OVER (ORDER BY (total_revenue / NULLIF(total_spend, 0)) DESC) AS roas_rank
FROM channel_totals
ORDER BY roas DESC;


-- Query 3: B2B Sales Velocity by Acquisition Channel
-- Formula: Sales Velocity ($/day) = (Won Deals * Avg Deal Value) / Avg Sales Cycle Days
WITH velocity_base AS (
    SELECT
        channel,
        COUNT(*) FILTER (WHERE is_closed_won = 1) AS won_deals,
        ROUND(AVG(estimated_annual_revenue) FILTER (WHERE is_closed_won = 1), 2) AS avg_deal_value_usd,
        ROUND(AVG(days_to_close) FILTER (WHERE is_closed_won = 1), 1) AS avg_cycle_days,
        ROUND(
            (PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY days_to_close)
             FILTER (WHERE is_closed_won = 1))::NUMERIC, 1
        ) AS median_cycle_days
    FROM b2b_funnel
    GROUP BY channel
)
SELECT
    channel,
    won_deals,
    avg_deal_value_usd,
    avg_cycle_days,
    median_cycle_days,
    ROUND((won_deals * avg_deal_value_usd) / NULLIF(avg_cycle_days, 0), 2) AS sales_velocity_usd_per_day
FROM velocity_base
WHERE won_deals > 0
ORDER BY sales_velocity_usd_per_day DESC;


-- Query 4: Top B2B Business Segments Among Closed-Won Deals
SELECT
    business_segment,
    COUNT(*) AS won_deals,
    ROUND(COUNT(*)::NUMERIC / SUM(COUNT(*)) OVER () * 100, 2) AS share_of_wins_pct,
    ROUND(AVG(days_to_close), 1) AS avg_days_to_close,
    ROUND(SUM(estimated_annual_revenue), 2) AS total_annual_revenue_usd,
    ROUND(AVG(estimated_annual_revenue), 2) AS avg_annual_deal_usd
FROM b2b_funnel
WHERE is_closed_won = 1
GROUP BY business_segment
HAVING COUNT(*) >= 15
ORDER BY total_annual_revenue_usd DESC;


-- Query 5: Monthly Cohort Spend, Conversion & Rolling 3-Month ROAS Trend
WITH monthly_summary AS (
    SELECT
        cohort_month,
        SUM(mql_count) AS mqls,
        SUM(won_deals) AS won_deals,
        ROUND(SUM(monthly_spend_usd), 2) AS spend_usd,
        ROUND(SUM(booked_annual_revenue), 2) AS revenue_usd
    FROM vw_channel_monthly_performance
    GROUP BY cohort_month
)
SELECT
    cohort_month,
    mqls,
    won_deals,
    ROUND(won_deals::NUMERIC / NULLIF(mqls, 0) * 100, 2) AS win_rate_pct,
    spend_usd,
    revenue_usd,
    ROUND(revenue_usd / NULLIF(spend_usd, 0), 2) AS monthly_roas,
    ROUND(
        SUM(revenue_usd) OVER (ORDER BY cohort_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) /
        NULLIF(SUM(spend_usd) OVER (ORDER BY cohort_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0),
        2
    ) AS rolling_3m_roas
FROM monthly_summary
ORDER BY cohort_month;
