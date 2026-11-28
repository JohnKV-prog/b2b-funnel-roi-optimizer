"""
Project: B2B Marketing Funnel & Ad Spend ROI Optimizer
Script:  src/roi_optimizer.py
Purpose: 1. Aggregate channel funnel metrics & baseline monthly spend from processed CSVs
         2. Fit diminishing-returns curves per channel anchored to observed performance
         3. Optimize monthly budget allocation under fixed total spend & channel bounds
         4. Export allocation summary CSV and comparison charts to outputs/
"""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

try:
    from scipy.optimize import minimize
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

PROCESSED_DIR = Path("data/processed")
OUTPUTS_DIR = Path("outputs")
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

# Diminishing returns elasticity (0 < beta < 1 => concave marginal return)
ELASTICITY_BETA = 0.65
MIN_SPEND_MULT = 0.40
MAX_SPEND_MULT = 2.50


def load_and_build_channel_baseline() -> tuple[pd.DataFrame, int]:
    funnel_path = PROCESSED_DIR / "clean_b2b_funnel.csv"
    spend_path = PROCESSED_DIR / "monthly_channel_spend.csv"

    funnel = pd.read_csv(funnel_path)
    spend = pd.read_csv(spend_path)

    active_months = max(spend["cohort_month"].nunique(), 1)

    mql_agg = (
        funnel.groupby("channel", as_index=False)
        .agg(
            total_mqls=("mql_id", "count"),
            won_deals=("is_closed_won", "sum"),
            total_annual_revenue=("estimated_annual_revenue", "sum"),
        )
    )

    spend_agg = (
        spend.groupby("channel", as_index=False)
        .agg(total_spend=("monthly_spend_usd", "sum"))
    )

    df = pd.merge(mql_agg, spend_agg, on="channel", how="left")
    df["total_spend"] = df["total_spend"].fillna(0.0)

    # Convert cumulative figures to average monthly baseline
    df["baseline_monthly_spend"] = df["total_spend"] / active_months
    df["baseline_monthly_rev"] = df["total_annual_revenue"] / active_months
    df["mql_to_won_rate"] = np.where(
        df["total_mqls"] > 0, df["won_deals"] / df["total_mqls"], 0.0
    )
    df["avg_rev_per_win"] = np.where(
        df["won_deals"] > 0, df["total_annual_revenue"] / df["won_deals"], 0.0
    )
    df["baseline_roas"] = np.where(
        df["baseline_monthly_spend"] > 0,
        df["baseline_monthly_rev"] / df["baseline_monthly_spend"],
        0.0,
    )
    df["baseline_cac"] = np.where(
        df["won_deals"] > 0,
        df["total_spend"] / df["won_deals"],
        np.nan,
    )

    # Keep only channels with positive baseline spend for spend reallocation
    df = df[df["baseline_monthly_spend"] > 0].copy().reset_index(drop=True)

    # Calibrate scale factor alpha so R(S_0) = baseline_monthly_rev when S = S_0
    # R(S) = alpha * S^beta  =>  alpha = R_0 / (S_0 ^ beta)
    df["alpha"] = df["baseline_monthly_rev"] / (
        np.power(df["baseline_monthly_spend"], ELASTICITY_BETA)
    )

    return df, active_months


def predict_revenue(spend_vec: np.ndarray, alpha_vec: np.ndarray, beta: float = ELASTICITY_BETA) -> np.ndarray:
    safe_spend = np.maximum(spend_vec, 0.0)
    return alpha_vec * np.power(safe_spend, beta)


def optimize_budget(df: pd.DataFrame) -> pd.DataFrame:
    s0 = df["baseline_monthly_spend"].to_numpy(dtype=float)
    alpha = df["alpha"].to_numpy(dtype=float)
    total_budget = float(np.sum(s0))

    lower = s0 * MIN_SPEND_MULT
    upper = s0 * MAX_SPEND_MULT

    def neg_total_rev(x: np.ndarray) -> float:
        return -float(np.sum(predict_revenue(x, alpha, ELASTICITY_BETA)))

    if HAS_SCIPY:
        bounds = list(zip(lower, upper))
        constraints = [{"type": "eq", "fun": lambda x: float(np.sum(x)) - total_budget}]
        res = minimize(
            neg_total_rev,
            x0=s0.copy(),
            method="SLSQP",
            bounds=bounds,
            constraints=constraints,
            options={"ftol": 1e-12, "maxiter": 500},
        )
        opt_spend = res.x
    else:
        # Projected-gradient fallback if scipy is not installed
        x = np.clip(s0.copy(), lower, upper)
        for _ in range(4000):
            grad = ELASTICITY_BETA * alpha * np.power(np.maximum(x, 1e-6), ELASTICITY_BETA - 1.0)
            x = np.clip(x + 0.05 * grad, lower, upper)
            # Project back onto budget hyperplane while respecting bounds
            for _ in range(25):
                diff = np.sum(x) - total_budget
                if abs(diff) < 1e-6:
                    break
                active = (x > lower + 1e-9) if diff > 0 else (x < upper - 1e-9)
                if not np.any(active):
                    break
                x[active] -= diff / np.sum(active)
                x = np.clip(x, lower, upper)
        opt_spend = x

    opt_rev = predict_revenue(opt_spend, alpha, ELASTICITY_BETA)

    out = df.copy()
    out["opt_monthly_spend"] = opt_spend
    out["spend_delta_usd"] = out["opt_monthly_spend"] - out["baseline_monthly_spend"]
    out["spend_delta_pct"] = np.where(
        out["baseline_monthly_spend"] > 0,
        (out["spend_delta_usd"] / out["baseline_monthly_spend"]) * 100.0,
        0.0,
    )
    out["opt_monthly_rev"] = opt_rev
    out["rev_delta_usd"] = out["opt_monthly_rev"] - out["baseline_monthly_rev"]
    out["opt_roas"] = np.where(
        out["opt_monthly_spend"] > 0,
        out["opt_monthly_rev"] / out["opt_monthly_spend"],
        0.0,
    )

    # Estimate incremental monthly won deals based on implied revenue per win
    out["baseline_monthly_wins"] = np.where(
        out["avg_rev_per_win"] > 0,
        out["baseline_monthly_rev"] / out["avg_rev_per_win"],
        0.0,
    )
    out["opt_monthly_wins"] = np.where(
        out["avg_rev_per_win"] > 0,
        out["opt_monthly_rev"] / out["avg_rev_per_win"],
        0.0,
    )
    out["wins_delta"] = out["opt_monthly_wins"] - out["baseline_monthly_wins"]

    return out.sort_values("baseline_roas", ascending=False).reset_index(drop=True)


def save_charts(df: pd.DataFrame) -> None:
    plt.style.use("seaborn-v0_8-whitegrid")

    # Chart 1: Baseline ROAS & CAC by Channel
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    ordered = df.sort_values("baseline_roas", ascending=True)

    ax1.barh(ordered["channel"], ordered["baseline_roas"], color="#1B2A4A")
    ax1.set_title("Baseline ROAS by Channel (Log Scale)", fontsize=12, fontweight="bold")
    ax1.set_xscale("log")
    ax1.set_xlabel("ROAS (x, Log Scale)")

    cac_ordered = df.dropna(subset=["baseline_cac"]).sort_values("baseline_cac", ascending=False)
    ax2.barh(cac_ordered["channel"], cac_ordered["baseline_cac"], color="#E11D48")
    ax2.set_title("Modeled CAC per Closed-Won Deal ($)", fontsize=12, fontweight="bold")
    ax2.set_xlabel("CAC (USD)")

    plt.tight_layout()
    plt.savefig(OUTPUTS_DIR / "channel_roi_comparison.png", dpi=200)
    plt.close(fig)

    # Chart 2: Baseline vs. Optimized Monthly Spend & Revenue Lift
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    plot_df = df.sort_values("baseline_monthly_spend", ascending=True)

    y = np.arange(len(plot_df))
    height = 0.38

    ax1.barh(y - height / 2, plot_df["baseline_monthly_spend"], height, label="Current Avg Monthly Spend", color="#64748B")
    ax1.barh(y + height / 2, plot_df["opt_monthly_spend"], height, label="Optimized Monthly Spend", color="#2563EB")
    ax1.set_yticks(y)
    ax1.set_yticklabels(plot_df["channel"])
    ax1.set_title("Current vs. Optimized Monthly Spend ($)", fontsize=12, fontweight="bold")
    ax1.set_xlabel("Monthly Spend (USD)")
    ax1.legend()

    base_total_rev = df["baseline_monthly_rev"].sum()
    opt_total_rev = df["opt_monthly_rev"].sum()
    lift_pct = ((opt_total_rev - base_total_rev) / base_total_rev * 100.0) if base_total_rev > 0 else 0.0

    ax2.bar(
        ["Current Allocation", "Optimized Allocation"],
        [base_total_rev / 1e6, opt_total_rev / 1e6],
        color=["#64748B", "#059669"],
        width=0.5,
    )
    ax2.set_title(f"Est. Monthly Revenue Run-Rate (+{lift_pct:.2f}% Lift)", fontsize=12, fontweight="bold")
    ax2.set_ylabel("Estimated Monthly Revenue ($ Millions)")

    plt.tight_layout()
    plt.savefig(OUTPUTS_DIR / "budget_optimization_summary.png", dpi=200)
    plt.close(fig)


def main() -> None:
    df, active_months = load_and_build_channel_baseline()
    opt_df = optimize_budget(df)
    save_charts(opt_df)

    summary_csv = OUTPUTS_DIR / "budget_reallocation_summary.csv"
    opt_df.to_csv(summary_csv, index=False)

    base_spend = opt_df["baseline_monthly_spend"].sum()
    opt_spend = opt_df["opt_monthly_spend"].sum()
    base_rev = opt_df["baseline_monthly_rev"].sum()
    opt_rev = opt_df["opt_monthly_rev"].sum()
    rev_lift_pct = ((opt_rev - base_rev) / base_rev * 100.0) if base_rev > 0 else 0.0
    base_wins = opt_df["baseline_monthly_wins"].sum()
    opt_wins = opt_df["opt_monthly_wins"].sum()

    print("\n=== B2B AD SPEND OPTIMIZER SUMMARY ===")
    print(f"Active Cohort Months:       {active_months}")
    print(f"Fixed Monthly Budget:       ${base_spend:,.2f} -> ${opt_spend:,.2f}")
    print(f"Baseline Monthly Est. Rev:  ${base_rev:,.2f}")
    print(f"Optimized Monthly Est. Rev: ${opt_rev:,.2f} ({rev_lift_pct:+.2f}%)")
    print(f"Monthly Est. Won Deals:     {base_wins:.2f} -> {opt_wins:.2f} ({opt_wins - base_wins:+.2f})")
    print("\n--- Channel Allocation Breakdown ---")
    cols = [
        "channel",
        "baseline_roas",
        "baseline_monthly_spend",
        "opt_monthly_spend",
        "spend_delta_pct",
        "baseline_monthly_rev",
        "opt_monthly_rev",
    ]
    print(opt_df[cols].to_string(index=False, float_format=lambda v: f"{v:,.2f}"))
    print(f"\nSaved: {summary_csv}")
    print(f"Saved charts in: {OUTPUTS_DIR}/")


if __name__ == "__main__":
    main()