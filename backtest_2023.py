"""
backtest_2023.py: Standalone Verification of Endogenous 2023 Backtest
======================================================================
Reads the verified, 100% endogenous ML outputs produced by `ml_pipeline_v5.py`
and prints both:
  1. Tail-Risk Quintile Portfolios (Q1 Lowest Risk through Q5 Highest Risk)
  2. 2D Risk-Return Quadrant Portfolios (Opportunity vs. Avoid)

All figures reflect exact matched observations (`len(df_m)`), 20 bps/month
round-trip transaction friction, 1.5% annual risk-free rate, Equal-Weighted
ML Universe Benchmark, and two-sided one-sample t-tests on monthly spreads.
"""

import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

# Ensure repository root is importable
REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from backend.main import _compute_backtest, DATA_PATH, EXPECTED_PATH

QUINTILE_PATH = os.path.join(REPO_ROOT, "dashboard_data", "quintile_backtest_2023.csv")
QUINTILE_MONTHLY_PATH = os.path.join(REPO_ROOT, "dashboard_data", "quintile_monthly_2023.csv")


def main():
    print("=" * 80)
    print("ADASTRA : 2023 OUT-OF-SAMPLE ENDOGENOUS BACKTEST VERIFICATION")
    print("Team Adastra (Adriel, Khushi, Zixuan, Aadithyan) · China A-Shares")
    print("=" * 80)

    if not os.path.exists(DATA_PATH) or not os.path.exists(EXPECTED_PATH):
        print("Error: Required backtest files not found in dashboard_data/.")
        sys.exit(1)

    df_pts = pd.read_parquet(DATA_PATH)
    df_m, bt = _compute_backtest(df_pts, EXPECTED_PATH)

    if bt is None or "summary" not in bt:
        print("Error computing backtest metrics.")
        sys.exit(1)

    s = bt["summary"]
    gross_return = s["strategy_cum_return"]

    # Monthly compounding net of 20 bps round-trip friction per rebalance
    opp_monthly_df = pd.DataFrame(bt["monthly_series"])
    drag_m = 20.0 / 100.0  # percentage points (0.20% per month)
    opp_net_cum = round(float((np.prod(1.0 + (opp_monthly_df["strategy_ret"].to_numpy() - drag_m) / 100.0) - 1.0) * 100.0), 2)
    bm_return = s["benchmark_cum_return"]
    net_alpha = round(opp_net_cum - bm_return, 2)

    # Exact two-sided one-sample t-test on monthly Opportunity - Avoid spread
    opp_minus_avoid = (opp_monthly_df["strategy_ret"] - opp_monthly_df["avoid_ret"]).to_numpy()
    t_oa, p_oa = stats.ttest_1samp(opp_minus_avoid, 0.0)

    print(f"\nDataset Scope (100% Endogenous, Zero External Forecasts):")
    print(f"  • Matched Stock-Month Observations : {len(df_m):,} (Full Year 2023)")
    print(f"  • Opportunity Quadrant Signals     : {s['total_signals']:,}")
    print(f"  • Evaluation Horizon               : {s['total_months_count']} months (Jan 2023 – Dec 2023)")
    print(f"  • Benchmark                        : Equal-Weighted ML Universe Mean (not CSI 300, -11.38%)")

    # ── 1. Tail-Risk Quintiles (Q1–Q5) ─────────────────────────────────────────
    if os.path.exists(QUINTILE_PATH) and os.path.exists(QUINTILE_MONTHLY_PATH):
        q_df = pd.read_csv(QUINTILE_PATH)
        qm_df = pd.read_csv(QUINTILE_MONTHLY_PATH)
        t_q, p_q = stats.ttest_1samp(qm_df["spread_q1_q5_pct"].to_numpy(), 0.0)
        print("\n" + "-" * 80)
        print("1. TAIL-RISK QUINTILES (Sorted on Out-of-Sample P(Severe Risk))")
        print("-" * 80)
        print(f"{'Portfolio':<20} | {'Avg/Mo':>8} | {'Gross':>8} | {'Net 20bp':>8} | {'Sharpe':>7} | {'Max DD':>8} | {'N':>7}")
        print("-" * 80)
        for _, r in q_df.iterrows():
            print(
                f"{r['portfolio']:<20} | {r['avg_monthly_return_pct']:>+7.3f}% | "
                f"{r['cum_return_gross_pct']:>+7.2f}% | {r['cum_return_net_pct']:>+7.2f}% | "
                f"{r['sharpe_gross']:>7.2f} | {r['max_drawdown_pct']:>+7.2f}% | {int(r['total_stock_months']):>7,}"
            )
        print("-" * 80)
        print(
            f"Long-Short Spread (Q1 - Q5): {qm_df['spread_q1_q5_pct'].mean():+.3f}% / month "
            f"(t = {t_q:.3f}, p = {p_q:.4f}; df = {len(qm_df) - 1})"
        )

    # ── 2. 2D Risk-Return Quadrants ────────────────────────────────────────────
    print("\n" + "-" * 80)
    print("2. 2D ENDOGENOUS RISK-RETURN QUADRANT STRATEGY")
    print("-" * 80)
    print(f"{'Metric':<36} | {'Opportunity Quad.':>18} | {'EW Benchmark':>18}")
    print("-" * 80)
    print(f"{'Cumulative Return (Gross)':<36} | {gross_return:>+17.2f}% | {bm_return:>+17.2f}%")
    print(f"{'Cumulative Return (Net of 20 bps/mo)':<36} | {opp_net_cum:>+17.2f}% | {bm_return:>+17.2f}%")
    print(f"{'Net Outperformance (Alpha)':<36} | {net_alpha:>+17.2f}% | {'--':>18}")
    print(f"{'Annualized Sharpe Ratio (Gross)':<36} | {s['strategy_sharpe']:>18.2f} | {s['benchmark_sharpe']:>18.2f}")
    print(f"{'Maximum Drawdown':<36} | {s['strategy_max_dd']:>+17.2f}% | {s['benchmark_max_dd']:>+17.2f}%")
    print(f"{'Monthly Win Rate vs. Benchmark':<36} | {s['monthly_win_rate']:>10.1f}% ({s['win_months_count']}/{s['total_months_count']}) | {'--':>18}")
    print("-" * 80)
    print(f"{'Quadrant':<28} | {'Avg/Mo':>10} | {'Signals':>10}")
    print("-" * 80)
    for q in bt["quadrants"]:
        print(f"{q['label']:<28} | {q['avg_monthly_return']:>+9.2f}% | {q['count']:>10,}")
    print("-" * 80)
    print(
        f"Opportunity - Avoid Spread: {opp_minus_avoid.mean():+.3f}% / month "
        f"(t = {t_oa:.3f}, p = {p_oa:.4f}; df = {len(opp_minus_avoid) - 1})"
    )
    print("=" * 80)


if __name__ == "__main__":
    main()
