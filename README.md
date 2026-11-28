# B2B Marketing Funnel & Ad Spend ROI Optimizer

End-to-end B2B marketing funnel analysis, channel unit-economics modeling, and ad-spend budget optimization built with **Python (`pandas`, `numpy`, `scipy`/`matplotlib`)**, **PostgreSQL (`pgAdmin 4`)**, and **SQL** using the **Olist Marketing Funnel** dataset (MQLs + Closed-Won B2B Seller Deals) paired with a documented monthly channel spend schedule.

---

## Executive Summary & Headline Findings

* **Funnel Scale & Conversion:** Across `8,000` marketing qualified leads (MQLs), `842` converted into closed-won B2B accounts (`10.53%` overall MQL-to-won conversion rate), led by `Organic Search` at `$1,535,282.86/day` in sales velocity (`50.2` avg days to close).
* **Spend vs. Return:** Against `$275,850.24` in modeled channel spend (`$22,987.52/month` across `12` active cohort months), the funnel generated `$121,960,807.20` in estimated annual revenue (`442.13x` blended ROAS; `$34.48` blended CPL; `$327.61` blended CAC).
* **Top vs. Lagging Channels:** `Organic Search` leads ROAS at `2343.36x` (`$121.36` CAC), whereas `Paid Social` trails at `66.82x` ROAS (`$969.98` CAC).
* **Budget Reallocation Opportunity:** Reallocating the fixed `$22,987.52` monthly budget toward higher-ROAS channels (`Organic Search`, `Direct Traffic`, and `Other / Unattributed`) under diminishing-returns elasticity (`beta = 0.65`) and `0.40x–2.50x` channel bounds projects a **`+52.68%` lift** in estimated monthly revenue (`$10,163,400.60` to `$15,517,478.96`) and **`+25.40`** additional monthly won deals (`70.17` to `95.56`).

---

## Data Architecture & Methodology

1. **Data Cleaning & Validation (`src/clean_funnel.py`):**
   * Deduplicated `mql_id` records across `olist_marketing_qualified_leads_dataset.csv` and `olist_closed_deals_dataset.csv`.
   * Standardized acquisition channels (`origin` mapped into clean B2B channel buckets), parsed `first_contact_date` and `won_date`, and flagged negative or anomalous cycle durations.
   * Imputed missing `declared_monthly_revenue` values on closed-won deals using segment/non-zero median GMV and modeled a **10%** B2B marketplace take-rate to estimate annualized revenue.
   * **Spend Assumption Note:** Because public CRM datasets do not include proprietary ad spend, `monthly_channel_spend.csv` models realistic monthly channel spend aligned to MQL volume and base CPL assumptions for unit-economics and reallocation analysis.
2. **PostgreSQL Warehouse & Views (`sql/01_schema_and_load.sql`):**
   * Loaded `b2b_funnel` and `monthly_channel_spend` into PostgreSQL (`b2b_funnel_roi`) and created `vw_channel_monthly_performance` for unified cohort-channel reporting.
3. **SQL Funnel & ROI Analysis (`sql/02_funnel_roi_analysis.sql`):**
   * Computed blended KPIs, channel CAC/ROAS rankings, sales velocity (`$/day`), top closed-won business segments, and rolling 3-month ROAS trends.
4. **Budget Optimization (`src/roi_optimizer.py`):**
   * Modeled diminishing-returns curves per channel to recommend an optimized spend mix under fixed-budget and channel-bound constraints.

---

## Key SQL Findings (Queries 1–5)

### 1. Executive Funnel & Ad Spend Summary (Query 1)
* **Total MQLs:** `8,000` | **Closed-Won Deals:** `842` | **Overall Win Rate:** `10.53%`
* **Total Channel Spend:** `$275,850.24` | **Estimated Annual Revenue:** `$121,960,807.20`
* **Blended CPL:** `$34.48` | **Blended CAC:** `$327.61` | **Blended ROAS:** `442.13x`

### 2. Channel Unit Economics & ROAS Ranking (Query 2)
| Channel | MQLs | Closed-Won | MQL → Won % | Spend ($) | CPL ($) | CAC ($) | Est. Annual Rev ($) | ROAS | Rank |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Organic Search** | `2,296` | `271` | `11.80%` | `$32,889.18` | `$14.32` | `$121.36` | `$77,071,200.00` | `2343.36x` | `1` |
| **Direct Traffic** | `499` | `56` | `11.22%` | `$4,757.20` | `$9.53` | `$84.95` | `$3,372,000.00` | `708.82x` | `2` |
| **Other / Unattributed** | `1,374` | `200` | `14.56%` | `$35,766.83` | `$26.03` | `$178.83` | `$12,195,607.20` | `340.98x` | `3` |
| **Referral** | `284` | `24` | `8.45%` | `$6,170.28` | `$21.73` | `$257.10` | `$1,440,000.00` | `233.38x` | `4` |
| **Paid Search** | `1,586` | `195` | `12.30%` | `$109,743.78` | `$69.20` | `$562.79` | `$21,802,800.00` | `198.67x` | `5` |
| **Email Marketing** | `493` | `15` | `3.04%` | `$8,941.35` | `$18.14` | `$596.09` | `$858,000.00` | `95.96x` | `6` |
| **Display Ads** | `118` | `6` | `5.08%` | `$4,833.34` | `$40.96` | `$805.56` | `$360,000.00` | `74.48x` | `7` |
| **Paid Social** | `1,350` | `75` | `5.56%` | `$72,748.28` | `$53.89` | `$969.98` | `$4,861,200.00` | `66.82x` | `8` |

### 3. B2B Sales Velocity by Channel (Query 3)
* **Fastest Revenue Velocity:** **Organic Search** leads at **$1,535,282.86/day** (`271` wins, `$284,395.57` avg annual deal value, `50.2` avg days to close; `14.5` median days), followed by **Paid Search** at **$385,208.48/day** (`195` wins, `56.6` avg days to close).
* **Slowest / Bottleneck Channel:** **Email Marketing** trails at **$16,436.78/day** (`15` wins, `52.2` avg days to close), while **Paid Social** exhibits the longest average sales cycle at **61.0** days (`30.0` median days).

### 4. Top Closed-Won Business Segments (Query 4)
* **Top Revenue Segments (`COUNT >= 15`):** **Construction Tools House Garden** (`69` wins, `9.79%` win share, `$64,554,007.20` est. annual revenue, `60.7` avg days to close), **Home Decor** (`105` wins, `14.89%` win share, `$6,792,000.00` est. annual revenue, `50.1` avg days), and **Health Beauty** (`93` wins, `13.19%` win share, `$5,634,000.00` est. annual revenue, `35.5` avg days).

### 5. Monthly Cohort & Rolling 3-Month ROAS Trend (Query 5)
* **Peak Monthly / Rolling 3M ROAS:** **2018-05** reached the highest monthly ROAS at **1498.63x** (`$45,196.44` spend vs. `$67,732,800.00` est. annual revenue) and the peak rolling 3-month ROAS at **725.47x**.
* **Key Trend Takeaway:** Win rates and ROAS expanded markedly from **2018-01** (`13.32%` win rate, `266.00x` monthly ROAS) onward compared to early cohorts (`2017-07` to `2017-12`, where win rates ranged from `0.84%` to `5.50%`), driven by higher MQL volume and larger won deal sizes in 2018.

---

## Budget Reallocation & Optimization Output

* **Baseline vs. Optimized Spend:** Holding total monthly spend constant at **`$22,987.52`**, the optimizer increases **Organic Search** (`+150.00%`, to `$6,851.91/mo`), **Direct Traffic** (`+150.00%`, to `$991.08/mo`), and **Other / Unattributed** (`+140.04%`, to `$7,154.66/mo`), while reducing **Paid Search** (`-48.74%`, to `$4,688.19/mo`), **Paid Social** (`-60.00%`, to `$2,424.94/mo`), **Email Marketing** (`-60.00%`, to `$298.05/mo`), and **Display Ads** (`-60.00%`, to `$161.11/mo`).
* **Projected Impact:** Estimated monthly revenue increases by **`+52.68%`** (`+$5,354,078.36/mo`), and estimated monthly closed-won deals rise by **`+25.40`** (`70.17` to `95.56`).

| Channel | Baseline ROAS | Baseline Spend ($/mo) | Optimized Spend ($/mo) | Spend Change (%) | Baseline Est. Rev ($/mo) | Optimized Est. Rev ($/mo) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Organic Search** | `2,343.36x` | `$2,740.76` | `$6,851.91` | `+150.00%` | `$6,422,600.00` | `$11,651,232.82` |
| **Direct Traffic** | `708.82x` | `$396.43` | `$991.08` | `+150.00%` | `$281,000.00` | `$509,761.84` |
| **Other / Unattributed** | `340.98x` | `$2,980.57` | `$7,154.66` | `+140.04%` | `$1,016,300.60` | `$1,795,603.49` |
| **Referral** | `233.38x` | `$514.19` | `$417.57` | `-18.79%` | `$120,000.00` | `$104,816.14` |
| **Paid Search** | `198.67x` | `$9,145.32` | `$4,688.19` | `-48.74%` | `$1,816,900.00` | `$1,176,807.59` |
| **Email Marketing** | `95.96x` | `$745.11` | `$298.05` | `-60.00%` | `$71,500.00` | `$39,413.50` |
| **Display Ads** | `74.48x` | `$402.78` | `$161.11` | `-60.00%` | `$30,000.00` | `$16,537.13` |
| **Paid Social** | `66.82x` | `$6,062.36` | `$2,424.94` | `-60.00%` | `$405,100.00` | `$223,306.43` |

![Channel ROI & Funnel Performance](outputs/channel_roi_comparison.png)
![Budget Reallocation & Cohort Trends](outputs/budget_optimization_summary.png)

---

## Repository Structure

```text
b2b-funnel-roi-optimizer/
├── data/
│   ├── raw/                  # Olist raw CSVs (kept local via .gitignore)
│   └── processed/            # clean_b2b_funnel.csv & monthly_channel_spend.csv
├── sql/
│   ├── 01_schema_and_load.sql
│   └── 02_funnel_roi_analysis.sql
├── src/
│   ├── clean_funnel.py
│   └── roi_optimizer.py
├── outputs/                  # Generated charts & optimization summary CSVs
└── README.md
