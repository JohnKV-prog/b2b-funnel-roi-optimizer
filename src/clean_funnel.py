"""
Project: B2B Marketing Funnel & Ad Spend ROI Optimizer
Script:  src/clean_funnel.py
Purpose: 1. Load raw Olist B2B MQL and Closed Deals datasets
         2. Audit nulls, standardize channel names, and validate funnel timestamps
         3. Engineer sales cycle velocity, stage flags, and estimated deal value
         4. Generate a documented monthly channel spend table for ROI modeling
         5. Export clean analytical CSVs to data/processed/
"""

from pathlib import Path
import numpy as np
import pandas as pd

RAW_DIR = Path("data/raw")
PROCESSED_DIR = Path("data/processed")
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def load_raw_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    mql_path = RAW_DIR / "olist_marketing_qualified_leads_dataset.csv"
    deals_path = RAW_DIR / "olist_closed_deals_dataset.csv"

    mqls = pd.read_csv(mql_path)
    deals = pd.read_csv(deals_path)
    print(f"Loaded MQLs: {len(mqls):,} rows | Closed Deals: {len(deals):,} rows")
    return mqls, deals


def clean_and_merge_funnel(mqls: pd.DataFrame, deals: pd.DataFrame) -> pd.DataFrame:
    # 1. Deduplicate primary keys
    mqls = mqls.drop_duplicates(subset=["mql_id"]).copy()
    deals = deals.drop_duplicates(subset=["mql_id"]).copy()

    # 2. Standardize acquisition channel ('origin')
    channel_map = {
        "organic_search": "Organic Search",
        "paid_search": "Paid Search",
        "social": "Paid Social",
        "display": "Display Ads",
        "email": "Email Marketing",
        "referral": "Referral",
        "direct_traffic": "Direct Traffic",
        "other": "Other / Unattributed",
        "other_publicities": "Other / Unattributed",
        "unknown": "Other / Unattributed",
    }
    mqls["channel"] = (
        mqls["origin"]
        .fillna("unknown")
        .str.strip()
        .str.lower()
        .map(channel_map)
        .fillna("Other / Unattributed")
    )

    # 3. Parse timestamps
    mqls["first_contact_date"] = pd.to_datetime(mqls["first_contact_date"], errors="coerce")
    deals["won_date"] = pd.to_datetime(deals["won_date"], errors="coerce")

    # 4. Left join MQLs -> Closed Deals
    funnel = pd.merge(
        mqls[["mql_id", "first_contact_date", "landing_page_id", "channel"]],
        deals[
            [
                "mql_id",
                "seller_id",
                "sdr_id",
                "sr_id",
                "won_date",
                "business_segment",
                "lead_type",
                "lead_behaviour_profile",
                "has_company",
                "has_gtin",
                "average_stock",
                "business_type",
                "declared_product_catalog_size",
                "declared_monthly_revenue",
            ]
        ],
        on="mql_id",
        how="left",
    )

    # 5. Funnel stage & data-quality validation flags
    funnel["is_closed_won"] = funnel["won_date"].notna().astype(int)
    funnel["days_to_close"] = (funnel["won_date"] - funnel["first_contact_date"]).dt.days

    # Flag negative cycle anomalies (won_date logged before first_contact_date)
    invalid_dates = funnel["days_to_close"] < 0
    if invalid_dates.any():
        print(f"Warning: {invalid_dates.sum()} rows had won_date < first_contact_date; setting days_to_close to NaN.")
        funnel.loc[invalid_dates, "days_to_close"] = np.nan

    # Cohort month based on MQL entry
    funnel["cohort_month"] = funnel["first_contact_date"].dt.to_period("M").astype(str)

    # 6. Impute categorical fields cleanly
    cat_cols = ["business_segment", "lead_type", "lead_behaviour_profile", "business_type"]
    for col in cat_cols:
        funnel[col] = funnel[col].fillna("Not Captured").str.replace("_", " ").str.title()

    # 7. Estimate Annual Platform Take-Rate Revenue per Won Seller
    # Note: Many sellers leave declared_monthly_revenue as 0; impute median non-zero segment GMV
    # and apply an illustrative 10% B2B marketplace take-rate for LTV/ROAS modeling.
    non_zero_gmv = funnel.loc[funnel["declared_monthly_revenue"] > 0, "declared_monthly_revenue"]
    median_gmv = non_zero_gmv.median() if not non_zero_gmv.empty else 15000.0

    funnel["estimated_monthly_gmv"] = np.where(
        funnel["is_closed_won"] == 1,
        np.where(funnel["declared_monthly_revenue"] > 0, funnel["declared_monthly_revenue"], median_gmv),
        0.0,
    )
    funnel["estimated_annual_revenue"] = (funnel["estimated_monthly_gmv"] * 12 * 0.10).round(2)

    return funnel


def build_monthly_channel_spend(funnel: pd.DataFrame) -> pd.DataFrame:
    """
    Constructs a realistic monthly channel ad-spend schedule aligned to actual MQL volume
    so SQL and Python scripts can evaluate CPL, CAC, and budget reallocation scenarios.
    """
    # Realistic B2B cost-per-MQL assumptions (USD) by acquisition channel
    base_cpl = {
        "Paid Search": 68.0,
        "Paid Social": 54.0,
        "Display Ads": 42.0,
        "Email Marketing": 18.0,
        "Organic Search": 14.0,   # Content/SEO allocation
        "Referral": 22.0,
        "Direct Traffic": 10.0,
        "Other / Unattributed": 25.0,
    }

    monthly_mqls = (
        funnel.groupby(["cohort_month", "channel"], as_index=False)
        .agg(mql_count=("mql_id", "count"), won_count=("is_closed_won", "sum"))
        .sort_values(["cohort_month", "channel"])
    )

    rng = np.random.default_rng(seed=42)
    noise = rng.uniform(0.90, 1.12, size=len(monthly_mqls))

    monthly_mqls["assumed_cpl_usd"] = monthly_mqls["channel"].map(base_cpl)
    monthly_mqls["monthly_spend_usd"] = (
        monthly_mqls["mql_count"] * monthly_mqls["assumed_cpl_usd"] * noise
    ).round(2)

    return monthly_mqls[["cohort_month", "channel", "monthly_spend_usd"]]


def main() -> None:
    mqls, deals = load_raw_data()
    clean_funnel = clean_and_merge_funnel(mqls, deals)
    monthly_spend = build_monthly_channel_spend(clean_funnel)

    funnel_out = PROCESSED_DIR / "clean_b2b_funnel.csv"
    spend_out = PROCESSED_DIR / "monthly_channel_spend.csv"

    clean_funnel.to_csv(funnel_out, index=False)
    monthly_spend.to_csv(spend_out, index=False)

    print("\n--- Pipeline Summary ---")
    print(f"Total Clean MQLs:     {len(clean_funnel):,}")
    print(f"Total Closed-Won:     {clean_funnel['is_closed_won'].sum():,}")
    print(f"Overall MQL->Won %:   {clean_funnel['is_closed_won'].mean() * 100:.2f}%")
    print(f"Median Sales Cycle:   {clean_funnel['days_to_close'].median():.1f} days")
    print(f"Exported: {funnel_out} & {spend_out}")


if __name__ == "__main__":
    main()
