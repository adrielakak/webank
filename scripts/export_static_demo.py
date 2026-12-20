"""Export a compact, verified 2023 static demo bundle for zero-backend hosting.

Reads model inference outputs in dashboard_data/ (and optional monthly returns
for indexed 5-year trajectories in teacher data/features_light.parquet) and
writes compact JSON files to frontend/public/demo-data/.

Run from repo root:
    python3 scripts/export_static_demo.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DASH_DIR = ROOT / "dashboard_data"
OUT_DIR = ROOT / "frontend" / "public" / "demo-data"
HISTORY_PATH = ROOT / "teacher data" / "features_light.parquet"

RISK_LABELS = {
    0: "No Risk",
    1: "Low Risk",
    2: "Medium Risk",
    3: "High Risk",
    4: "Severe Risk",
}

RISK_COLORS = {
    0: "#10b981",
    1: "#3b82f6",
    2: "#f59e0b",
    3: "#f97316",
    4: "#ef4444",
}

# All flagship & case-study tickers always retained in the showcase cohort
PRIORITY_TICKERS = [
    628,     # Dec 2023 verified Severe Crash case study
    409,     # Dec 2023 verified Alpha Opportunity case study
    688566,  # Case study referenced in tests / docs
    300699,  # Case study referenced in tests / docs
    600519, 1, 601318, 600036, 300750, 2594, 858, 601899, 601012, 600900,
    2415, 600276, 300059, 601888, 300015, 603288, 600030, 601166, 600887,
    2304, 2714, 601988, 601398, 601288, 601939, 300274, 688981, 603986,
    300124, 2475, 2460, 603501, 688111, 688008, 2466, 601633, 600690,
    333, 651,
    603392, 301076, 688301, 605577, 300949, 605118, 300812, 300862, 688577, 605117,
]

TARGET_COHORT_SIZE = 300
RANDOM_SEED = 42


def _round_float(val: Any, digits: int = 4) -> float:
    try:
        f = float(val)
        if np.isnan(f) or np.isinf(f):
            return 0.0
        return round(f, digits)
    except (TypeError, ValueError):
        return 0.0


def _parse_shap(raw: Any) -> dict[str, float]:
    if isinstance(raw, dict):
        d = raw
    elif isinstance(raw, str):
        try:
            d = json.loads(raw)
        except json.JSONDecodeError:
            return {}
    else:
        return {}
    out: dict[str, float] = {}
    for k, v in d.items():
        out[str(k)] = _round_float(v, 4)
    return out


def _write_json(path: Path, payload: Any) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(DASH_DIR / "dashboard_points.parquet")
    df["date_dt"] = pd.to_datetime(df["date"])
    df["date_str"] = df["date_dt"].dt.strftime("%Y-%m-%d")
    df["stkcd"] = df["stkcd"].astype(int)

    df_exp = pd.read_csv(DASH_DIR / "expected_return_2023.csv")
    df_exp["date_str"] = pd.to_datetime(df_exp["date"]).dt.strftime("%Y-%m-%d")
    df_exp["stkcd"] = df_exp["Stkcd"].astype(int)

    merged = pd.merge(
        df,
        df_exp[["stkcd", "date_str", "expected_return_z"]],
        on=["stkcd", "date_str"],
        how="left",
    )
    merged["expected_return_z"] = merged["expected_return_z"].fillna(0.0)

    # Cross-sectional z-score of risk_x for 4-quadrant classification
    def _zscore(s: pd.Series) -> pd.Series:
        std = s.std()
        return (s - s.mean()) / std if std and std > 0 else s * 0.0

    merged["news_risk_z"] = merged.groupby("date_str")["risk_x"].transform(_zscore)
    conds = [
        (merged["expected_return_z"] > 0) & (merged["news_risk_z"] < 0),
        (merged["expected_return_z"] > 0) & (merged["news_risk_z"] >= 0),
        (merged["expected_return_z"] <= 0) & (merged["news_risk_z"] < 0),
        (merged["expected_return_z"] <= 0) & (merged["news_risk_z"] >= 0),
    ]
    merged["quadrant"] = np.select(
        conds, ["Opportunity", "Speculative", "Defensive", "Avoid"], default="Unknown"
    )

    dates = sorted(merged["date_str"].unique().tolist())

    # 1. dates.json
    dates_payload = {
        "dates": dates,
        "count": len(dates),
        "is_synthetic": False,
        "dataset_label": "2023 Out-of-Sample A-Share Snapshot",
    }

    # 2. Full-universe monthly stats.json (computed on all 37,231 rows)
    stats_map: dict[str, dict[str, Any]] = {}
    for d in dates:
        sub = merged[merged["date_str"] == d]
        total = int(len(sub))
        counts = sub["predicted_risk"].value_counts().to_dict()
        c0 = int(counts.get(0, 0))
        c1 = int(counts.get(1, 0))
        c2 = int(counts.get(2, 0))
        c3 = int(counts.get(3, 0))
        c4 = int(counts.get(4, 0))
        stats_map[d] = {
            "date": d,
            "total_stocks": total,
            "avg_volatility": _round_float(sub["risk_x"].mean(), 5),
            "median_volatility": _round_float(sub["risk_x"].median(), 5),
            "avg_return": _round_float(sub["return_y"].mean(), 5),
            "median_return": _round_float(sub["return_y"].median(), 5),
            "is_synthetic": False,
            "dataset_label": "2023 Out-of-Sample A-Share Snapshot",
            "risk_distribution": {
                "no_risk": c0,
                "low_risk": c1,
                "medium_risk": c2,
                "high_risk": c3,
                "severe_risk": c4,
            },
            "risk_percentages": {
                "no_risk": _round_float(c0 / total * 100, 2) if total else 0.0,
                "low_risk": _round_float(c1 / total * 100, 2) if total else 0.0,
                "medium_risk": _round_float(c2 / total * 100, 2) if total else 0.0,
                "high_risk": _round_float(c3 / total * 100, 2) if total else 0.0,
                "severe_risk": _round_float(c4 / total * 100, 2) if total else 0.0,
            },
        }

    # 3. Verified backtest picks from Opportunity quadrant (full universe)
    top_opp = merged[merged["quadrant"] == "Opportunity"].sort_values("return_y", ascending=False).head(12)
    top_picks_all_time = []
    pick_tickers: set[int] = set()
    for _, r in top_opp.iterrows():
        stk = int(r["stkcd"])
        pick_tickers.add(stk)
        top_picks_all_time.append({
            "stkcd": stk,
            "date": str(r["date_str"]),
            "month_label": pd.to_datetime(r["date_str"]).strftime("%b %Y"),
            "return_y": _round_float(r["return_y"] * 100, 2),
            "risk_x": _round_float(r["risk_x"] * 100, 2),
            "sector": str(r.get("sector", "Unknown")),
            "market_equity": _round_float(r.get("market_equity", 0), 1),
            "predicted_risk": int(r["predicted_risk"]),
            "actual_risk": int(r["actual_risk"]),
        })

    by_month_picks: dict[str, list[dict[str, Any]]] = {}
    for d in dates:
        m_key = d[:7]
        m_sub = (
            merged[(merged["date_str"] == d) & (merged["quadrant"] == "Opportunity")]
            .sort_values("return_y", ascending=False)
            .head(6)
        )
        picks = []
        for _, r in m_sub.iterrows():
            stk = int(r["stkcd"])
            pick_tickers.add(stk)
            picks.append({
                "stkcd": stk,
                "date": str(r["date_str"]),
                "month_label": pd.to_datetime(r["date_str"]).strftime("%b %Y"),
                "return_y": _round_float(r["return_y"] * 100, 2),
                "risk_x": _round_float(r["risk_x"] * 100, 2),
                "sector": str(r.get("sector", "Unknown")),
                "market_equity": _round_float(r.get("market_equity", 0), 1),
                "predicted_risk": int(r["predicted_risk"]),
                "actual_risk": int(r["actual_risk"]),
            })
        by_month_picks[m_key] = picks

    # Verified CSV summaries for backtest.json
    km = pd.read_csv(DASH_DIR / "backtest_2023_key_metrics.csv").iloc[0]
    bm_df = pd.read_csv(DASH_DIR / "backtest_2023_monthly_performance.csv")
    qs_df = pd.read_csv(DASH_DIR / "backtest_2023_quadrant_summary.csv")
    qb_df = pd.read_csv(DASH_DIR / "quintile_backtest_2023.csv")
    qm_df = pd.read_csv(DASH_DIR / "quintile_monthly_2023.csv")

    monthly_series = []
    for _, r in bm_df.iterrows():
        monthly_series.append({
            "date": str(r["date"]),
            "month": str(r["month"]),
            "month_label": str(r["month_label"]),
            "strategy_ret": _round_float(r["strategy_ret"], 2),
            "strategy_net_ret": _round_float(r["strategy_net_ret"], 2),
            "benchmark_ret": _round_float(r["benchmark_ret"], 2),
            "avoid_ret": _round_float(r["avoid_ret"], 2),
            "defensive_ret": _round_float(r["defensive_ret"], 2),
            "speculative_ret": _round_float(r["speculative_ret"], 2),
            "alpha_ret": _round_float(r["alpha_ret"], 2),
            "strategy_cum": _round_float(r["strategy_cum"], 2),
            "strategy_net_cum": _round_float(r["strategy_net_cum"], 2),
            "benchmark_cum": _round_float(r["benchmark_cum"], 2),
            "avoid_cum": _round_float(r["avoid_cum"], 2),
            "defensive_cum": _round_float(r["defensive_cum"], 2),
            "speculative_cum": _round_float(r["speculative_cum"], 2),
            "outperformed": bool(r["outperformed"]),
        })

    quad_colors = {
        "Opportunity": "#10b981",
        "Speculative": "#3b82f6",
        "Defensive": "#f59e0b",
        "Avoid": "#ef4444",
    }
    quadrants = []
    for _, r in qs_df.iterrows():
        q_key = str(r["quadrant"])
        quadrants.append({
            "key": q_key,
            "label": str(r["label"]),
            "role": str(r["role"]),
            "avg_monthly_return": _round_float(r["avg_monthly_return_pct"], 2),
            "cum_return": _round_float(r["cum_return_2023_pct"], 2),
            "count": int(r["total_signals_count"]),
            "color": quad_colors.get(q_key, "#6b7280"),
        })

    quintile_summary = []
    for _, r in qb_df.iterrows():
        quintile_summary.append({
            "portfolio": str(r["portfolio"]),
            "avg_monthly_return_pct": _round_float(r["avg_monthly_return_pct"], 3),
            "cum_return_gross_pct": _round_float(r["cum_return_gross_pct"], 2),
            "cum_return_net_pct": _round_float(r["cum_return_net_pct"], 2),
            "ann_volatility_pct": _round_float(r["ann_volatility_pct"], 2),
            "sharpe_gross": _round_float(r["sharpe_gross"], 2),
            "max_drawdown_pct": _round_float(r["max_drawdown_pct"], 2),
            "total_stock_months": int(r["total_stock_months"]),
        })

    quintile_monthly = []
    for _, r in qm_df.iterrows():
        dt = pd.to_datetime(str(r["date"]))
        quintile_monthly.append({
            "date": str(r["date"]),
            "month_label": dt.strftime("%b %Y"),
            "q1_ret_pct": _round_float(r["q1_ret_pct"], 2),
            "q1_net_ret_pct": _round_float(r["q1_net_ret_pct"], 2),
            "q5_ret_pct": _round_float(r["q5_ret_pct"], 2),
            "benchmark_ret_pct": _round_float(r["benchmark_ret_pct"], 2),
            "spread_q1_q5_pct": _round_float(r["spread_q1_q5_pct"], 2),
            "q1_cum_gross_pct": _round_float(r["q1_cum_gross_pct"], 2),
            "q1_cum_net_pct": _round_float(r["q1_cum_net_pct"], 2),
            "q5_cum_gross_pct": _round_float(r["q5_cum_gross_pct"], 2),
            "benchmark_cum_pct": _round_float(r["benchmark_cum_pct"], 2),
        })

    backtest_payload = {
        "summary": {
            "strategy_cum_return": _round_float(km["strategy_cum_return"], 2),
            "strategy_cum_return_net": _round_float(km["strategy_cum_return_net"], 2),
            "benchmark_cum_return": _round_float(km["benchmark_cum_return"], 2),
            "net_alpha": _round_float(km["gross_alpha"], 2),
            "net_alpha_after_cost": _round_float(km["net_alpha"], 2),
            "strategy_sharpe": _round_float(km["strategy_sharpe"], 2),
            "strategy_sharpe_net": _round_float(km["strategy_sharpe_net"], 2),
            "benchmark_sharpe": _round_float(km["benchmark_sharpe"], 2),
            "strategy_max_dd": _round_float(km["strategy_max_dd"], 2),
            "benchmark_max_dd": _round_float(km["benchmark_max_dd"], 2),
            "monthly_win_rate": _round_float(km["monthly_win_rate"], 1),
            "win_months_count": int(km["win_months_count"]),
            "total_months_count": int(km["total_months_count"]),
            "total_signals": int(km["total_signals"]),
            "total_observations": int(km["total_observations"]),
        },
        "monthly_series": monthly_series,
        "quadrants": quadrants,
        "top_picks_all_time": top_picks_all_time,
        "by_month_picks": by_month_picks,
        "latest_month": dates[-1][:7] if dates else "2023-12",
        "quintile_summary": quintile_summary,
        "quintile_monthly": quintile_monthly,
    }

    # 4. Select deterministic curated cohort (~300 stocks tracked across 2023)
    available_stkcds = set(merged["stkcd"].unique().tolist())
    cohort: list[int] = []
    seen: set[int] = set()

    for code in PRIORITY_TICKERS + sorted(pick_tickers):
        if code in available_stkcds and code not in seen:
            cohort.append(code)
            seen.add(code)

    # Stratified fill across predicted_risk x sector using Dec 2023 snapshot
    rng = np.random.default_rng(RANDOM_SEED)
    dec_df = merged[merged["date_str"] == dates[-1]].copy()
    dec_df = dec_df[~dec_df["stkcd"].isin(seen)]
    remaining_needed = max(0, TARGET_COHORT_SIZE - len(cohort))
    if remaining_needed > 0 and not dec_df.empty:
        dec_df["stratum"] = dec_df["predicted_risk"].astype(str) + "_" + dec_df["sector"].astype(str)
        strata = sorted(dec_df["stratum"].unique().tolist())
        per_stratum = max(1, remaining_needed // len(strata))
        extras: list[int] = []
        for s in strata:
            pool = dec_df[dec_df["stratum"] == s]["stkcd"].tolist()
            if not pool:
                continue
            k = min(per_stratum, len(pool))
            chosen = rng.choice(pool, size=k, replace=False)
            extras.extend(int(x) for x in chosen)
        # Shuffle and top up if still short
        if len(extras) < remaining_needed:
            leftover = [int(x) for x in dec_df["stkcd"].tolist() if int(x) not in set(extras)]
            rng.shuffle(leftover)
            extras.extend(leftover[: remaining_needed - len(extras)])
        elif len(extras) > remaining_needed:
            rng.shuffle(extras)
            extras = extras[:remaining_needed]
        for code in extras:
            if code not in seen:
                cohort.append(code)
                seen.add(code)

    cohort_set = set(cohort)
    sub_all = merged[merged["stkcd"].isin(cohort_set)].copy()

    # 5. Monthly stocks_2023-MM-DD.json
    total_bytes = 0
    for d in dates:
        sub_m = sub_all[sub_all["date_str"] == d].sort_values("stkcd")
        records = []
        for _, r in sub_m.iterrows():
            pred = int(r["predicted_risk"])
            act = int(r["actual_risk"])
            records.append({
                "stkcd": int(r["stkcd"]),
                "risk_x": _round_float(r["risk_x"], 4),
                "return_y": _round_float(r["return_y"], 4),
                "expected_return_z": _round_float(r["expected_return_z"], 3),
                "quadrant": str(r["quadrant"]),
                "predicted_risk": pred,
                "actual_risk": act,
                "prob_no_risk": _round_float(r["prob_class_0"], 4),
                "prob_low_risk": _round_float(r["prob_class_1"], 4),
                "prob_medium_risk": _round_float(r["prob_class_2"], 4),
                "prob_high_risk": _round_float(r["prob_class_3"], 4),
                "prob_severe_risk": _round_float(r["prob_class_4"], 4),
                "risk_label": RISK_LABELS.get(pred, "Unknown"),
                "risk_color": RISK_COLORS.get(pred, "#6b7280"),
                "market_equity": _round_float(r["market_equity"], 1),
                "sector": str(r.get("sector", "Unknown")),
                "top_shap": _parse_shap(r.get("top_shap_features", "{}")),
                "tk_peer_reward": _round_float(r.get("tk_peer_reward", 0.0), 4),
                "is_imputed": bool(r.get("is_imputed", False)),
            })
        b = _write_json(
            OUT_DIR / f"stocks_{d}.json",
            {"date": d, "count": len(records), "stocks": records},
        )
        total_bytes += b

    # 6. Precompute 2023 timelines + indexed 5-year history (base 100) for cohort
    history_map: dict[str, list[dict[str, Any]]] = {}
    if HISTORY_PATH.exists():
        h_df = pd.read_parquet(HISTORY_PATH, columns=["stkcd", "date", "ret"])
        h_df["stkcd"] = h_df["stkcd"].astype(int)
        h_df = h_df[h_df["stkcd"].isin(cohort_set)].copy()
        h_df["date_dt"] = pd.to_datetime(h_df["date"])
        h_df = h_df[h_df["date_dt"] <= pd.Timestamp("2023-12-31")]
        h_df = h_df.sort_values(["stkcd", "date_dt"])
        for stk, grp in h_df.groupby("stkcd"):
            tail = grp.tail(60)
            idx_val = 100.0
            pts = []
            for _, row in tail.iterrows():
                r_val = float(row["ret"]) if pd.notna(row["ret"]) else 0.0
                r_val = float(np.clip(r_val, -0.5, 1.0))
                idx_val *= 1.0 + r_val
                pts.append({
                    "month": row["date_dt"].strftime("%Y-%m"),
                    "value": round(idx_val, 2),
                })
            if pts:
                history_map[str(int(stk))] = pts

    timelines_payload: dict[str, dict[str, Any]] = {}
    for stk, grp in sub_all.sort_values(["stkcd", "date_str"]).groupby("stkcd"):
        stk_key = str(int(stk))
        t_rows = []
        fallback_hist = []
        idx_val = 100.0
        for _, r in grp.iterrows():
            pred = int(r["predicted_risk"])
            act = int(r["actual_risk"])
            ret_val = float(r["return_y"]) if pd.notna(r["return_y"]) else 0.0
            idx_val *= 1.0 + float(np.clip(ret_val, -0.5, 1.0))
            fallback_hist.append({
                "month": str(r["date_str"])[:7],
                "value": round(idx_val, 2),
            })
            t_rows.append({
                "date": str(r["date_str"]),
                "month_label": pd.to_datetime(r["date_str"]).strftime("%b %y"),
                "return_y": _round_float(r["return_y"], 4),
                "risk_x": _round_float(r["risk_x"], 4),
                "predicted_risk": pred,
                "actual_risk": act,
                "risk_label": RISK_LABELS.get(pred, "Unknown"),
                "actual_risk_label": RISK_LABELS.get(act, "Unknown"),
                "risk_color": RISK_COLORS.get(pred, "#6b7280"),
                "is_exact": pred == act,
                "is_conservative": pred > act,
            })
        timelines_payload[stk_key] = {
            "timeline_2023": t_rows,
            "history_data": history_map.get(stk_key, fallback_hist),
        }

    # 7. Clean case_studies.json copy
    case_studies = json.loads((DASH_DIR / "shap_case_studies.json").read_text(encoding="utf-8"))

    total_bytes += _write_json(OUT_DIR / "dates.json", dates_payload)
    total_bytes += _write_json(OUT_DIR / "stats.json", stats_map)
    total_bytes += _write_json(OUT_DIR / "backtest.json", backtest_payload)
    total_bytes += _write_json(OUT_DIR / "timelines.json", timelines_payload)
    total_bytes += _write_json(OUT_DIR / "case_studies.json", case_studies)

    print(f"Exported {len(dates)} months, cohort={len(cohort)} unique stocks")
    print(f"Priority check: 628={628 in cohort_set}, 409={409 in cohort_set}, 688566={688566 in cohort_set}, 300699={300699 in cohort_set}, 600519={600519 in cohort_set}")
    print(f"Total bundle size: {total_bytes / 1024:.1f} KB ({total_bytes / (1024*1024):.2f} MB)")
    for p in sorted(OUT_DIR.glob("*.json")):
        print(f"  {p.name}: {p.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
