"""
ml_pipeline_v5.py: Strictly Leak-Free 5-Class Risk Classification Pipeline
===========================================================================
Team Adastra (Adriel Kourlate, Khushi Mistry, Dong Zixuan, Aadithyan Sajith Kumar)
Business Analytics Group Project · China A-Shares (2006–2023)

Key methodological guarantees:
  1. Drops observations with missing target return (`ret`) and restricts the
     empirical window to complete calendar years 2006–2023 (no partial Jan 2024).
  2. Constructs behavioral peer rewards (`k = 100` nearest TK-value peers and
     `k = 100` nearest nominal-price peers) and shifts them strictly by t-1.
  3. Selects top 100 fundamental/engineered features strictly on the training
     window (`year < 2023`) to avoid selection leakage.
  4. Fits Standardized Ridge orthogonalization (Didisheim et al., 2026) strictly
     inside each expanding Walk-Forward fold (`year < T`) and strictly on
     `year < 2023` for the final holdout test set.
  5. Compares 4 models on the exact same 5-class risk target:
       - Multinomial Logistic Regression
       - Random Forest
       - LightGBM (Unweighted, Optuna TPE-tuned on 2018–2021 / val 2022)
       - LightGBM (Balanced class weights, Optuna TPE-tuned)
  6. Runs a 4-way feature-group ablation study on the 2023 holdout.
  7. Computes exact analytic multiclass TreeSHAP explanations for all 2023 rows
     and saves two concrete stock-month case studies.
  8. Computes 100% endogenous expected returns E[R_i] = sum_k P(k|x_i) * R_bar_k
     using historical training class means (`year < 2023`), overwriting
     `dashboard_data/expected_return_2023.csv` so the entire repo shares one
     single source of truth.
"""

import json
import os
import subprocess
import sys
import time
import warnings

import lightgbm as lgb
import numpy as np
import optuna
import pandas as pd
from scipy import stats
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

warnings.filterwarnings("ignore")
optuna.logging.set_verbosity(optuna.logging.WARNING)

# ── Paths & constants ──────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = (
    os.path.dirname(SCRIPT_DIR)
    if os.path.basename(SCRIPT_DIR) == "ml_pipeline"
    else SCRIPT_DIR
)
TEACHER_DATA_DIR = os.path.join(PROJECT_ROOT, "teacher data")
DASHBOARD_DATA_DIR = os.path.join(PROJECT_ROOT, "dashboard_data")
os.makedirs(DASHBOARD_DATA_DIR, exist_ok=True)

SEED = 42
N_CLASSES = 5
K_PEERS = 100
RIDGE_ALPHA = 1000.0
FRICTION_BPS_ROUND_TRIP = 20  # 20 bps/month (stamp duty + commissions + slippage)
ANNUAL_RF_RATE = 0.015        # 1.5% annual risk-free benchmark
OPTUNA_TRIALS = 15

RISK_LABELS = ["No Risk", "Low Risk", "Medium Risk", "High Risk", "Severe Risk"]
RISK_DESCRIPTIONS = {
    0: "No Risk (ret >= +5%)",
    1: "Low Risk (0% <= ret < +5%)",
    2: "Medium Risk (-5% <= ret < 0%)",
    3: "High Risk (-10% <= ret < -5%)",
    4: "Severe Risk (ret < -10%)",
}


# ── Helper functions ───────────────────────────────────────────────────────────
def assign_risk_class(ret_values: np.ndarray) -> np.ndarray:
    """Map realized monthly stock returns to 5 CSRC-aligned risk classes."""
    target = np.empty(len(ret_values), dtype=int)
    target[ret_values >= 0.05] = 0
    target[(ret_values >= 0.0) & (ret_values < 0.05)] = 1
    target[(ret_values >= -0.05) & (ret_values < 0.0)] = 2
    target[(ret_values >= -0.10) & (ret_values < -0.05)] = 3
    target[ret_values < -0.10] = 4
    return target


def compute_peer_reward_for_month(df_month: pd.DataFrame, col: str, k: int = K_PEERS) -> pd.Series:
    """Compute leave-one-out mean return of the k nearest cross-sectional peers.

    Uses sorted 1-D search window (exact k nearest neighbors in O(N log N))
    instead of O(N^2) pairwise sorting for clean scalability and identical results.
    """
    valid_mask = df_month[col].notna() & df_month["ret"].notna()
    out = pd.Series(np.nan, index=df_month.index, dtype=float)
    if valid_mask.sum() < k + 1:
        return out

    df_valid = df_month.loc[valid_mask].sort_values(col)
    vals = df_valid[col].to_numpy(dtype=float)
    rets = df_valid["ret"].to_numpy(dtype=float)
    n = len(vals)
    peer_mean = np.empty(n, dtype=float)

    for i in range(n):
        lo = max(0, i - k)
        hi = min(n, i + k + 1)
        cand_idx = np.arange(lo, hi)
        cand_idx = cand_idx[cand_idx != i]
        dists = np.abs(vals[cand_idx] - vals[i])
        if len(cand_idx) > k:
            nearest = cand_idx[np.argpartition(dists, k)[:k]]
        else:
            nearest = cand_idx
        peer_mean[i] = rets[nearest].mean()

    out.loc[df_valid.index] = peer_mean
    return out


def compute_news_shocks(
    df_train: pd.DataFrame,
    df_eval: pd.DataFrame,
    fc_cols: list[str],
    pca_cols: list[str],
    alpha: float = RIDGE_ALPHA,
) -> tuple[np.ndarray, np.ndarray, list[str], float]:
    """Extract orthogonal news shock residuals via Standardized Ridge regression.

    Fits median imputer, standard scaler, and Ridge(alpha) exclusively on
    `df_train`, clips standardized predictors to [-5, 5] (winsorizing extreme
    accounting-ratio outliers such as `eq_dur` and `kz_index` that otherwise
    explode linear projections), and applies the fitted mapping to both
    `df_train` and `df_eval` to guarantee zero look-ahead bias (Didisheim et al., 2026).

    Returns:
        train_shocks: (n_train, len(pca_cols)) array of orthogonalized residuals
        eval_shocks:  (n_eval, len(pca_cols)) array of orthogonalized residuals
        shock_cols:   list of residual column names
        mean_r2_oos:  mean out-of-sample R^2 of fundamentals predicting raw news PCA
    """
    X_tr_raw = df_train[fc_cols].to_numpy(dtype=float)
    X_ev_raw = df_eval[fc_cols].to_numpy(dtype=float)

    prep = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])
    X_tr = np.clip(prep.fit_transform(X_tr_raw), -5.0, 5.0)
    X_ev = np.clip(prep.transform(X_ev_raw), -5.0, 5.0)

    # Fit multi-target Ridge in a single vectorized call for speed & precision
    y_tr = df_train[pca_cols].fillna(0.0).to_numpy(dtype=float)
    y_ev = df_eval[pca_cols].fillna(0.0).to_numpy(dtype=float)

    ridge = Ridge(alpha=alpha)
    ridge.fit(X_tr, y_tr)

    y_tr_hat = ridge.predict(X_tr)
    y_ev_hat = ridge.predict(X_ev)

    train_shocks = y_tr - y_tr_hat
    eval_shocks = y_ev - y_ev_hat

    # Compute mean OOS R^2 across PCA components (quantifies predictable news share)
    ss_res = np.sum((y_ev - y_ev_hat) ** 2, axis=0)
    ss_tot = np.sum((y_ev - y_ev.mean(axis=0, keepdims=True)) ** 2, axis=0)
    r2_per_comp = np.where(ss_tot > 0, 1.0 - ss_res / ss_tot, 0.0)
    mean_r2_oos = float(np.mean(r2_per_comp))

    shock_cols = [f"{c}_shock" for c in pca_cols]
    return train_shocks, eval_shocks, shock_cols, mean_r2_oos


def multiclass_brier_score(y_true: np.ndarray, proba: np.ndarray) -> float:
    """Multiclass Brier score: mean sum_k (p_ik - y_ik)^2 (lower is better)."""
    y_onehot = np.eye(proba.shape[1])[y_true]
    return float(np.mean(np.sum((proba - y_onehot) ** 2, axis=1)))


def evaluate_predictions(y_true: np.ndarray, proba: np.ndarray) -> dict:
    """Compute standardized multiclass classification and calibration metrics."""
    y_pred = np.argmax(proba, axis=1)
    labels = list(range(N_CLASSES))
    proba_clipped = np.clip(proba, 1e-12, 1.0)
    proba_clipped = proba_clipped / proba_clipped.sum(axis=1, keepdims=True)

    try:
        ovr_auc = float(roc_auc_score(y_true, proba_clipped, multi_class="ovr", average="weighted"))
    except ValueError:
        ovr_auc = 0.5

    y_severe = (y_true == 4).astype(int)
    try:
        severe_auc = float(roc_auc_score(y_severe, proba_clipped[:, 4]))
    except ValueError:
        severe_auc = 0.5

    severe_mask = y_true == 4
    severe_recall = float((y_pred[severe_mask] == 4).mean()) if severe_mask.sum() > 0 else 0.0

    return {
        "ovr_auc": ovr_auc,
        "severe_auc": severe_auc,
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "severe_recall": severe_recall,
        "log_loss": float(log_loss(y_true, proba_clipped, labels=labels)),
        "brier_score": multiclass_brier_score(y_true, proba_clipped),
    }


def compute_quintile_stats(df_eval: pd.DataFrame, prob_severe: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Form monthly equal-weighted quintiles sorted on P(Severe Risk).

    Q1 holds the lowest predicted crash probability (defensive long basket);
    Q5 holds the highest predicted crash probability (avoid / short basket).
    """
    tmp = df_eval[["stkcd", "date_str", "ret"]].copy()
    tmp["prob_severe"] = prob_severe
    # Rank within each month to avoid ties collapsing quintiles
    tmp["rank_pct"] = tmp.groupby("date_str")["prob_severe"].rank(method="first", pct=True)
    tmp["quintile"] = pd.cut(
        tmp["rank_pct"],
        bins=[0.0, 0.2, 0.4, 0.6, 0.8, 1.0],
        labels=["Q1 (Lowest Risk)", "Q2", "Q3", "Q4", "Q5 (Highest Risk)"],
        include_lowest=True,
    )

    monthly_q = tmp.groupby(["date_str", "quintile"], observed=True)["ret"].mean().unstack()
    monthly_bm = tmp.groupby("date_str")["ret"].mean()
    monthly_q["Benchmark_EW"] = monthly_bm
    monthly_q["Spread_Q1_Q5"] = monthly_q["Q1 (Lowest Risk)"] - monthly_q["Q5 (Highest Risk)"]

    rf_m = ANNUAL_RF_RATE / 12.0
    drag_per_month = FRICTION_BPS_ROUND_TRIP / 10000.0
    annual_rows = []
    for col in ["Q1 (Lowest Risk)", "Q2", "Q3", "Q4", "Q5 (Highest Risk)", "Benchmark_EW"]:
        s = monthly_q[col].dropna()
        cum_gross = float((1.0 + s).prod() - 1.0)
        cum_net = float((1.0 + (s - drag_per_month)).prod() - 1.0) if col != "Benchmark_EW" else cum_gross
        vol_ann = float(s.std(ddof=1) * np.sqrt(12)) if len(s) > 1 else 0.0
        excess = s - rf_m
        sharpe = float((excess.mean() / excess.std(ddof=1)) * np.sqrt(12)) if excess.std(ddof=1) > 0 else 0.0
        cum_curve = (1.0 + s).cumprod().to_numpy()
        peaks = np.maximum.accumulate(np.insert(cum_curve, 0, 1.0))[1:]
        max_dd = float(np.min((cum_curve - peaks) / peaks))
        n_sig = int((tmp["quintile"] == col).sum()) if col != "Benchmark_EW" else int(len(tmp))
        annual_rows.append({
            "portfolio": col,
            "avg_monthly_return_pct": round(float(s.mean() * 100), 3),
            "cum_return_gross_pct": round(cum_gross * 100, 2),
            "cum_return_net_pct": round(cum_net * 100, 2),
            "ann_volatility_pct": round(vol_ann * 100, 2),
            "sharpe_gross": round(sharpe, 2),
            "max_drawdown_pct": round(max_dd * 100, 2),
            "total_stock_months": n_sig,
        })

    # Add Q1 - Q5 Long-Short spread statistics (two-sided t-test)
    spread = monthly_q["Spread_Q1_Q5"].dropna()
    t_stat, p_val = stats.ttest_1samp(spread, 0.0)
    spread_info = {
        "q1_minus_q5_monthly_pct": round(float(spread.mean() * 100), 3),
        "q1_minus_q5_cum_pct": round(float(((1.0 + spread).prod() - 1.0) * 100), 2),
        "q1_minus_q5_tstat": round(float(t_stat), 3),
        "q1_minus_q5_pval": float(p_val),
        "q1_net_cum_pct": annual_rows[0]["cum_return_net_pct"],
        "q1_gross_cum_pct": annual_rows[0]["cum_return_gross_pct"],
        "q1_sharpe_gross": annual_rows[0]["sharpe_gross"],
        "q1_win_rate_pct": round(float((monthly_q["Q1 (Lowest Risk)"] >= monthly_q["Benchmark_EW"]).mean() * 100), 1),
    }

    # Monthly cumulative curves for plotting
    monthly_out = pd.DataFrame({
        "date": monthly_q.index,
        "q1_ret_pct": (monthly_q["Q1 (Lowest Risk)"] * 100).round(3),
        "q1_net_ret_pct": ((monthly_q["Q1 (Lowest Risk)"] - drag_per_month) * 100).round(3),
        "q2_ret_pct": (monthly_q["Q2"] * 100).round(3),
        "q3_ret_pct": (monthly_q["Q3"] * 100).round(3),
        "q4_ret_pct": (monthly_q["Q4"] * 100).round(3),
        "q5_ret_pct": (monthly_q["Q5 (Highest Risk)"] * 100).round(3),
        "benchmark_ret_pct": (monthly_q["Benchmark_EW"] * 100).round(3),
        "spread_q1_q5_pct": (monthly_q["Spread_Q1_Q5"] * 100).round(3),
        "q1_cum_gross_pct": (((1.0 + monthly_q["Q1 (Lowest Risk)"]).cumprod() - 1.0) * 100).round(2),
        "q1_cum_net_pct": (((1.0 + (monthly_q["Q1 (Lowest Risk)"] - drag_per_month)).cumprod() - 1.0) * 100).round(2),
        "q5_cum_gross_pct": (((1.0 + monthly_q["Q5 (Highest Risk)"]).cumprod() - 1.0) * 100).round(2),
        "benchmark_cum_pct": (((1.0 + monthly_q["Benchmark_EW"]).cumprod() - 1.0) * 100).round(2),
    }).reset_index(drop=True)

    return pd.DataFrame(annual_rows), monthly_out, spread_info


def compute_quadrant_backtest(df_eval: pd.DataFrame, expected_ret_z: np.ndarray, prob_severe: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Compute endogenous 2D Risk-Return quadrant portfolio performance."""
    tmp = df_eval[["stkcd", "date_str", "ret"]].copy()
    tmp["expected_return_z"] = expected_ret_z
    tmp["prob_severe"] = prob_severe
    tmp["news_risk_z"] = tmp.groupby("date_str")["prob_severe"].transform(
        lambda x: (x - x.mean()) / x.std() if x.std() > 0 else 0.0
    )

    conds = [
        (tmp["expected_return_z"] > 0) & (tmp["news_risk_z"] < 0),
        (tmp["expected_return_z"] > 0) & (tmp["news_risk_z"] >= 0),
        (tmp["expected_return_z"] <= 0) & (tmp["news_risk_z"] < 0),
        (tmp["expected_return_z"] <= 0) & (tmp["news_risk_z"] >= 0),
    ]
    quads = ["Opportunity", "Speculative", "Defensive", "Avoid"]
    tmp["quadrant"] = np.select(conds, quads, default="Defensive")

    months = sorted(tmp["date_str"].unique())
    drag_m = FRICTION_BPS_ROUND_TRIP / 10000.0
    rf_m = ANNUAL_RF_RATE / 12.0

    opp_rets, bm_rets, av_rets = [], [], []
    cum = {k: 1.0 for k in ["strat", "strat_net", "bm", "avoid", "def", "spec"]}
    monthly_rows = []

    for m in months:
        sub = tmp[tmp["date_str"] == m]
        r_opp = float(sub.loc[sub["quadrant"] == "Opportunity", "ret"].mean())
        r_bm = float(sub["ret"].mean())
        r_av = float(sub.loc[sub["quadrant"] == "Avoid", "ret"].mean())
        r_def = float(sub.loc[sub["quadrant"] == "Defensive", "ret"].mean())
        r_spec = float(sub.loc[sub["quadrant"] == "Speculative", "ret"].mean())

        opp_rets.append(r_opp)
        bm_rets.append(r_bm)
        av_rets.append(r_av)

        cum["strat"] *= 1.0 + r_opp
        cum["strat_net"] *= 1.0 + (r_opp - drag_m)
        cum["bm"] *= 1.0 + r_bm
        cum["avoid"] *= 1.0 + r_av
        cum["def"] *= 1.0 + r_def
        cum["spec"] *= 1.0 + r_spec

        dt = pd.to_datetime(m)
        monthly_rows.append({
            "date": m,
            "month": m[:7],
            "month_label": dt.strftime("%b %Y"),
            "strategy_ret": round(r_opp * 100, 2),
            "strategy_net_ret": round((r_opp - drag_m) * 100, 2),
            "benchmark_ret": round(r_bm * 100, 2),
            "avoid_ret": round(r_av * 100, 2),
            "defensive_ret": round(r_def * 100, 2),
            "speculative_ret": round(r_spec * 100, 2),
            "alpha_ret": round((r_opp - r_bm) * 100, 2),
            "strategy_cum": round((cum["strat"] - 1.0) * 100, 2),
            "strategy_net_cum": round((cum["strat_net"] - 1.0) * 100, 2),
            "benchmark_cum": round((cum["bm"] - 1.0) * 100, 2),
            "avoid_cum": round((cum["avoid"] - 1.0) * 100, 2),
            "defensive_cum": round((cum["def"] - 1.0) * 100, 2),
            "speculative_cum": round((cum["spec"] - 1.0) * 100, 2),
            "outperformed": bool(r_opp >= r_bm),
        })

    opp_arr = np.array(opp_rets)
    bm_arr = np.array(bm_rets)
    av_arr = np.array(av_rets)
    spread_arr = opp_arr - av_arr
    t_stat, p_val = stats.ttest_1samp(spread_arr, 0.0)

    def _sharpe(arr):
        ex = arr - rf_m
        return round(float(ex.mean() / ex.std(ddof=1) * np.sqrt(12)), 2) if ex.std(ddof=1) > 0 else 0.0

    def _max_dd(arr):
        c = np.cumprod(1.0 + arr)
        p = np.maximum.accumulate(np.insert(c, 0, 1.0))[1:]
        return round(float(np.min((c - p) / p) * 100), 2)

    strat_cum_pct = round((cum["strat"] - 1.0) * 100, 2)
    strat_net_pct = round((cum["strat_net"] - 1.0) * 100, 2)
    bm_cum_pct = round((cum["bm"] - 1.0) * 100, 2)
    wins = int(sum(1 for r in monthly_rows if r["outperformed"]))
    win_rate = round(wins / len(monthly_rows) * 100, 1)

    key_metrics_df = pd.DataFrame([{
        "strategy_cum_return": strat_cum_pct,
        "strategy_cum_return_net": strat_net_pct,
        "benchmark_cum_return": bm_cum_pct,
        "gross_alpha": round(strat_cum_pct - bm_cum_pct, 2),
        "net_alpha": round(strat_net_pct - bm_cum_pct, 2),
        "strategy_sharpe": _sharpe(opp_arr),
        "strategy_sharpe_net": _sharpe(opp_arr - drag_m),
        "benchmark_sharpe": _sharpe(bm_arr),
        "strategy_max_dd": _max_dd(opp_arr),
        "benchmark_max_dd": _max_dd(bm_arr),
        "monthly_win_rate": win_rate,
        "win_months_count": wins,
        "total_months_count": len(monthly_rows),
        "total_signals": int((tmp["quadrant"] == "Opportunity").sum()),
        "total_observations": int(len(tmp)),
        "opp_minus_avoid_monthly_pct": round(float(spread_arr.mean() * 100), 3),
        "opp_minus_avoid_tstat": round(float(t_stat), 3),
        "opp_minus_avoid_pval": float(p_val),
    }])

    quad_meta = {
        "Opportunity": ("Opportunity (Top-Left)", "AI Long Alpha (High E[R], Low Tail Risk)", "#1D4ED8"),
        "Speculative": ("Speculative (Top-Right)", "High Volatility Momentum Upside", "#D97706"),
        "Defensive": ("Defensive (Bottom-Left)", "Capital Preservation (Low Tail Risk)", "#0F766E"),
        "Avoid": ("Avoid (Bottom-Right)", "Strict Exclusion / Crash-Prone Basket", "#B91C1C"),
    }
    quad_rows = []
    for q in quads:
        sub_q = tmp[tmp["quadrant"] == q]
        q_m = sub_q.groupby("date_str")["ret"].mean()
        lbl, role, hx = quad_meta[q]
        quad_rows.append({
            "quadrant": q,
            "label": lbl,
            "role": role,
            "avg_monthly_return_pct": round(float(q_m.mean() * 100), 2),
            "cum_return_2023_pct": round(float(((1.0 + q_m).prod() - 1.0) * 100), 2),
            "total_signals_count": int(len(sub_q)),
            "color_hex": hx,
        })

    return key_metrics_df, pd.DataFrame(monthly_rows), pd.DataFrame(quad_rows), {
        "t_stat": round(float(t_stat), 3),
        "p_val": float(p_val),
        "spread_monthly_pct": round(float(spread_arr.mean() * 100), 3),
    }


def make_lightgbm_params(best_params: dict, class_weight=None) -> dict:
    """Assemble standardized LightGBM multiclass parameter dictionary."""
    params = dict(best_params)
    params.update({
        "objective": "multiclass",
        "num_class": N_CLASSES,
        "class_weight": class_weight,
        "random_state": SEED,
        "n_jobs": -1,
        "verbose": -1,
    })
    return params


# ══════════════════════════════════════════════════════════════════════════════
# MAIN EXECUTION
# ══════════════════════════════════════════════════════════════════════════════
def main():
    t_start = time.time()
    print("=" * 72)
    print("ADASTRA PIPELINE v5 (STRICT LEAK-FREE, 100% ENDOGENOUS BENCHMARK)")
    print("=" * 72)

    # ── PHASE 1: DATA LOADING & HYGIENE ────────────────────────────────────────
    print("\n[PHASE 1] Loading datasets & applying exact sample filters...")
    df_features = pd.read_parquet(os.path.join(TEACHER_DATA_DIR, "features_light.parquet"))
    df_pca = pd.read_parquet(os.path.join(TEACHER_DATA_DIR, "embeddings_pca.parquet"))
    df_tk = pd.read_csv(os.path.join(TEACHER_DATA_DIR, "TK_Values_ref_rf.csv"))

    n_feat_raw = len(df_features)
    n_pca_raw = len(df_pca)

    df_merged = pd.merge(df_features, df_pca, on=["stkcd", "date"], how="inner")
    n_merged_raw = len(df_merged)
    n_stocks_raw = int(df_merged["stkcd"].nunique())

    df_merged["date"] = pd.to_datetime(df_merged["date"]).dt.to_period("M")
    df_merged["year"] = df_merged["date"].dt.year

    # Drop missing realized returns (fixes Bug #1: silent NaN -> Class 2 mislabeling)
    n_missing_ret = int(df_merged["ret"].isna().sum())
    df_merged = df_merged.dropna(subset=["ret"]).copy()

    # Restrict strictly to complete calendar years 2006–2023 (drop partial Jan 2024)
    n_partial_2024 = int((df_merged["year"] > 2023).sum())
    df_merged = df_merged[df_merged["year"] <= 2023].copy()

    # Merge Tversky-Kahneman (TK) prospect-theory values (Barberis et al., 2016)
    df_tk.rename(columns={"Stkcd": "stkcd", "TK": "raw_tk"}, inplace=True)
    df_tk["date"] = pd.to_datetime(df_tk["date"]).dt.to_period("M")
    # Deduplicate safety check on (stkcd, date)
    df_tk = df_tk.drop_duplicates(subset=["stkcd", "date"])
    df_merged = pd.merge(df_merged, df_tk[["stkcd", "date", "raw_tk"]], on=["stkcd", "date"], how="left")

    # Sort and reset index BEFORE rolling operations (guarantees exact alignment)
    df_merged = df_merged.sort_values(["stkcd", "date"]).reset_index(drop=True)
    df_merged["date_str"] = df_merged["date"].dt.to_timestamp("M").dt.strftime("%Y-%m-%d")
    df_merged["target"] = assign_risk_class(df_merged["ret"].to_numpy(dtype=float))

    n_final = len(df_merged)
    n_train_total = int((df_merged["year"] < 2023).sum())
    n_test_2023 = int((df_merged["year"] == 2023).sum())
    n_stocks_final = int(df_merged["stkcd"].nunique())
    n_stocks_train = int(df_merged.loc[df_merged["year"] < 2023, "stkcd"].nunique())
    n_stocks_2023 = int(df_merged.loc[df_merged["year"] == 2023, "stkcd"].nunique())

    attrition = {
        "features_light_rows": n_feat_raw,
        "embeddings_pca_rows": n_pca_raw,
        "merged_raw_rows": n_merged_raw,
        "merged_raw_unique_stocks": n_stocks_raw,
        "dropped_missing_ret": n_missing_ret,
        "dropped_partial_2024": n_partial_2024,
        "final_sample_rows_2006_2023": n_final,
        "final_unique_stocks": n_stocks_final,
        "train_2006_2022_rows": n_train_total,
        "train_2006_2022_unique_stocks": n_stocks_train,
        "holdout_2023_rows": n_test_2023,
        "holdout_2023_unique_stocks": n_stocks_2023,
        "unique_months_2006_2023": int(df_merged["date"].nunique()),
    }
    with open(os.path.join(DASHBOARD_DATA_DIR, "sample_attrition.json"), "w") as f:
        json.dump(attrition, f, indent=2)

    print(f"  Merged raw rows (2006–2024): {n_merged_raw:,} ({n_stocks_raw:,} stocks)")
    print(f"  Dropped missing `ret`:       {n_missing_ret:,}")
    print(f"  Dropped partial Jan 2024:    {n_partial_2024:,}")
    print(f"  Final sample (2006–2023):    {n_final:,} ({n_stocks_final:,} stocks, {attrition['unique_months_2006_2023']} months)")
    print(f"    • Train (2006–2022):       {n_train_total:,} ({n_stocks_train:,} stocks)")
    print(f"    • Holdout (2023):          {n_test_2023:,} ({n_stocks_2023:,} stocks)")

    # ── PHASE 2: BEHAVIORAL PEERS & ENGINEERED FEATURES ────────────────────────
    print("\n[PHASE 2] Engineering behavioral peers (k=100, t-1 lagged) & risk features...")
    t0 = time.time()
    df_merged["tk_peer_reward"] = df_merged.groupby("date", group_keys=False).apply(
        lambda g: compute_peer_reward_for_month(g, "raw_tk", k=K_PEERS)
    )
    df_merged["price_peer_reward"] = df_merged.groupby("date", group_keys=False).apply(
        lambda g: compute_peer_reward_for_month(g, "prc", k=K_PEERS)
    )
    print(f"  Peer rewards computed in {time.time() - t0:.1f}s")

    # Strict t-1 shift within each stock (zero contemporaneous target leakage)
    df_merged = df_merged.sort_values(["stkcd", "date"]).reset_index(drop=True)
    df_merged["tk_peer_reward_lag1"] = df_merged.groupby("stkcd")["tk_peer_reward"].shift(1).fillna(0.0)
    df_merged["price_peer_reward_lag1"] = df_merged.groupby("stkcd")["price_peer_reward"].shift(1).fillna(0.0)

    # Non-linear technical, distress, and behavioral interaction features
    df_merged["sma_6m"] = df_merged.groupby("stkcd")["market_equity"].transform(lambda s: s.rolling(6).mean())
    df_merged["volatility_3m"] = df_merged.groupby("stkcd")["market_equity"].transform(lambda s: s.rolling(3).std())
    df_merged["distance_to_sma"] = df_merged["market_equity"] / (df_merged["sma_6m"] + 1e-9)
    df_merged["vol_x_neg_momentum"] = df_merged["ivol_ff3_21d"] * np.clip(-df_merged["ret_1_0"], 0.0, None)
    df_merged["drawdown_proxy"] = 1.0 - df_merged["prc_highprc_252d"].fillna(1.0)
    df_merged["financial_stress"] = (
        df_merged["z_score"].fillna(0.0) * (-1.0)
        + df_merged["kz_index"].fillna(0.0)
        + df_merged["o_score"].fillna(0.0)
    )
    df_merged["momentum_reversal"] = df_merged["ret_1_0"].fillna(0.0) - df_merged["ret_12_1"].fillna(0.0)
    df_merged["size_vol_ratio"] = df_merged["market_equity"].fillna(0.0) / (df_merged["ivol_ff3_21d"].fillna(0.01) + 1e-9)

    # ── Export descriptive statistics, class distribution & monthly coverage ───
    desc_vars = [
        ("ret", "Monthly Stock Return (target source)"),
        ("market_equity", "Market Equity (RMB Millions)"),
        ("prc", "Share Price (RMB)"),
        ("ivol_ff3_21d", "Idiosyncratic Volatility (FF3, 21d)"),
        ("ivol_capm_252d", "Idiosyncratic Volatility (CAPM, 252d)"),
        ("be_me", "Book-to-Market Ratio"),
        ("ret_1_0", "Short-Term Reversal (1-Month Return)"),
        ("ret_12_1", "Momentum (12-1 Month Return)"),
        ("z_score", "Altman Z-Score"),
        ("raw_tk", "Prospect Theory TK Value (Barberis et al.)"),
        ("tk_peer_reward_lag1", "TK Peer Reward (lag t-1, k=100)"),
        ("price_peer_reward_lag1", "Price Peer Reward (lag t-1, k=100)"),
        ("vol_x_neg_momentum", "Asymmetric Panic Signal"),
        ("financial_stress", "Composite Financial Stress Index"),
        ("news_pca_0", "News Embedding PC 0 (raw)"),
        ("news_pca_1", "News Embedding PC 1 (raw)"),
    ]
    desc_rows = []
    for col, label in desc_vars:
        s = df_merged[col]
        valid = s.dropna()
        desc_rows.append({
            "variable": col,
            "description": label,
            "n_valid": int(len(valid)),
            "missing_pct": round(float(s.isna().mean() * 100), 2),
            "mean": round(float(valid.mean()), 4),
            "std": round(float(valid.std()), 4),
            "p5": round(float(valid.quantile(0.05)), 4),
            "median": round(float(valid.median()), 4),
            "p95": round(float(valid.quantile(0.95)), 4),
        })
    pd.DataFrame(desc_rows).to_csv(os.path.join(DASHBOARD_DATA_DIR, "descriptive_stats.csv"), index=False)

    # Class distribution (Train 2006–2022 vs Holdout 2023)
    class_rows = []
    train_sub = df_merged[df_merged["year"] < 2023]
    test_sub = df_merged[df_merged["year"] == 2023]
    r_bar_train = {}
    for cls in range(N_CLASSES):
        m_tr = train_sub["target"] == cls
        m_te = test_sub["target"] == cls
        mean_tr = float(train_sub.loc[m_tr, "ret"].mean())
        mean_te = float(test_sub.loc[m_te, "ret"].mean())
        r_bar_train[cls] = mean_tr
        class_rows.append({
            "class_id": cls,
            "label": RISK_LABELS[cls],
            "rule": RISK_DESCRIPTIONS[cls],
            "train_count": int(m_tr.sum()),
            "train_pct": round(float(m_tr.mean() * 100), 2),
            "train_mean_ret_pct": round(mean_tr * 100, 2),
            "test_count": int(m_te.sum()),
            "test_pct": round(float(m_te.mean() * 100), 2),
            "test_mean_ret_pct": round(mean_te * 100, 2),
        })
    pd.DataFrame(class_rows).to_csv(os.path.join(DASHBOARD_DATA_DIR, "class_distribution.csv"), index=False)

    # Monthly stock coverage (2006–2023)
    cov = df_merged.groupby("date_str")["stkcd"].nunique().reset_index()
    cov.columns = ["date", "n_stocks"]
    cov.to_csv(os.path.join(DASHBOARD_DATA_DIR, "monthly_coverage.csv"), index=False)

    print("  Saved descriptive_stats.csv, class_distribution.csv, monthly_coverage.csv")
    print("  Training-only conditional mean returns R_bar_k (2006–2022):")
    for cls in range(N_CLASSES):
        print(f"    Class {cls} ({RISK_LABELS[cls]:11s}): {r_bar_train[cls]*100:+6.2f}%")

    # ── PHASE 3: STRICT TRAINING-ONLY FEATURE SELECTION ────────────────────────
    print("\n[PHASE 3] Selecting top 100 firm/behavioral features strictly on year < 2023...")
    exclude_cols = {
        "stkcd", "date", "date_str", "year", "target",
        "ret", "next_ret", "raw_tk", "tk_peer_reward", "price_peer_reward", "tk_decile",
    }
    all_candidate_cols = [c for c in df_merged.columns if c not in exclude_cols]
    pca_all_cols = [c for c in all_candidate_cols if c.startswith("news_pca_")]
    fc_candidate_cols = [c for c in all_candidate_cols if c not in pca_all_cols]

    # Compute missing rates strictly on training window (year < 2023)
    train_missing = df_merged.loc[df_merged["year"] < 2023, fc_candidate_cols].isna().mean().sort_values()
    top_100_fcs = train_missing.head(100).index.tolist()
    top_10_pca = [f"news_pca_{i}" for i in range(10) if f"news_pca_{i}" in pca_all_cols]

    engineered_behavioral = [
        "sma_6m", "volatility_3m", "distance_to_sma", "vol_x_neg_momentum",
        "drawdown_proxy", "financial_stress", "momentum_reversal", "size_vol_ratio",
        "tk_peer_reward_lag1", "price_peer_reward_lag1",
    ]
    pure_fundamentals = [c for c in top_100_fcs if c not in engineered_behavioral]
    included_eng = [c for c in engineered_behavioral if c in top_100_fcs]
    shock_cols_names = [f"{c}_shock" for c in top_10_pca]

    with open(os.path.join(DASHBOARD_DATA_DIR, "selected_features.json"), "w") as f:
        json.dump({
            "top_100_fcs": top_100_fcs,
            "pure_fundamentals": pure_fundamentals,
            "engineered_and_behavioral": included_eng,
            "top_10_pca": top_10_pca,
            "top_10_pca_shocks": shock_cols_names,
            "total_features": len(top_100_fcs) + len(shock_cols_names),
        }, f, indent=2)

    print(f"  Selected {len(top_100_fcs)} non-news features ({len(pure_fundamentals)} JKP factors + {len(included_eng)} behavioral/engineered)")
    print(f"  + {len(top_10_pca)} orthogonalized news shocks = {len(top_100_fcs) + len(top_10_pca)} total features")

    # ── PHASE 4: LEAK-FREE OPTUNA TUNING (TRAIN 2018–2021 / VAL 2022) ──────────
    print("\n[PHASE 4] Optuna TPE hyperparameter tuning (train 2018–2021, val 2022)...")
    # Fit Ridge strictly on year < 2022 so 2022 validation has zero look-ahead
    opt_pre_train = df_merged[df_merged["year"] < 2022]
    opt_val_df = df_merged[df_merged["year"] == 2022]
    sh_pre, sh_val, shock_cols, opt_r2 = compute_news_shocks(opt_pre_train, opt_val_df, top_100_fcs, top_10_pca)

    opt_tr_mask = (opt_pre_train["year"] >= 2018).to_numpy()
    X_opt_tr = np.hstack([opt_pre_train.loc[opt_tr_mask, top_100_fcs].to_numpy(dtype=float), sh_pre[opt_tr_mask]])
    y_opt_tr = opt_pre_train.loc[opt_tr_mask, "target"].to_numpy()
    X_opt_va = np.hstack([opt_val_df[top_100_fcs].to_numpy(dtype=float), sh_val])
    y_opt_va = opt_val_df["target"].to_numpy()

    print(f"  Optuna split: Train (2018–2021)={len(X_opt_tr):,} | Val (2022)={len(X_opt_va):,} | Ridge OOS R²(news)={opt_r2:.3f}")

    def _run_optuna(class_weight, study_name: str):
        def objective(trial):
            params = {
                "n_estimators": trial.suggest_int("n_estimators", 150, 380),
                "learning_rate": trial.suggest_float("learning_rate", 0.02, 0.08, log=True),
                "max_depth": trial.suggest_int("max_depth", 3, 6),
                "num_leaves": trial.suggest_int("num_leaves", 15, 45),
                "min_child_samples": trial.suggest_int("min_child_samples", 60, 260),
                "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 0.9),
                "subsample": trial.suggest_float("subsample", 0.6, 0.9),
                "subsample_freq": 1,
                "reg_alpha": trial.suggest_float("reg_alpha", 1e-2, 5.0, log=True),
                "reg_lambda": trial.suggest_float("reg_lambda", 1e-2, 5.0, log=True),
                "objective": "multiclass",
                "num_class": N_CLASSES,
                "class_weight": class_weight,
                "random_state": SEED,
                "n_jobs": -1,
                "verbose": -1,
            }
            clf = lgb.LGBMClassifier(**params)
            clf.fit(
                X_opt_tr, y_opt_tr,
                eval_set=[(X_opt_va, y_opt_va)],
                callbacks=[lgb.early_stopping(stopping_rounds=25, verbose=False)],
            )
            preds = clf.predict_proba(X_opt_va)
            return float(roc_auc_score(y_opt_va, preds, multi_class="ovr", average="weighted"))

        study = optuna.create_study(
            direction="maximize",
            study_name=study_name,
            sampler=optuna.samplers.TPESampler(seed=SEED),
        )
        study.optimize(objective, n_trials=OPTUNA_TRIALS, show_progress_bar=False)
        return study.best_params, float(study.best_value)

    best_unw_params, best_unw_auc = _run_optuna(None, "lgbm_unweighted")
    best_bal_params, best_bal_auc = _run_optuna("balanced", "lgbm_balanced")
    print(f"  Best Val AUC (2022) | Unweighted: {best_unw_auc:.4f} | Balanced: {best_bal_auc:.4f}")

    with open(os.path.join(DASHBOARD_DATA_DIR, "optuna_best_params.json"), "w") as f:
        json.dump({
            "val_year": 2022,
            "train_years": "2018-2021",
            "n_trials": OPTUNA_TRIALS,
            "lgbm_unweighted": {"best_val_ovr_auc": round(best_unw_auc, 5), "params": best_unw_params},
            "lgbm_balanced": {"best_val_ovr_auc": round(best_bal_auc, 5), "params": best_bal_params},
        }, f, indent=2)

    # ── PHASE 5: STRICT EXPANDING WALK-FORWARD (2012–2022, ALL 4 MODELS) ───────
    print("\n[PHASE 5] Expanding Walk-Forward Validation (2012–2022) across 4 models...")
    print("  (Ridge News Shocks refitted strictly on year < T inside every single fold)")
    test_years = list(range(2012, 2023))
    wf_rows = []
    ridge_r2_by_year = []

    for test_year in test_years:
        tr_df = df_merged[df_merged["year"] < test_year]
        te_df = df_merged[df_merged["year"] == test_year]

        sh_tr, sh_te, _, r2_oos = compute_news_shocks(tr_df, te_df, top_100_fcs, top_10_pca)
        ridge_r2_by_year.append({"year": test_year, "ridge_oos_r2": round(r2_oos, 4)})

        X_tr = np.hstack([tr_df[top_100_fcs].to_numpy(dtype=float), sh_tr])
        y_tr = tr_df["target"].to_numpy()
        X_te = np.hstack([te_df[top_100_fcs].to_numpy(dtype=float), sh_te])
        y_te = te_df["target"].to_numpy()

        models = {
            "Logistic Regression": Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("clip", FunctionTransformer(np.clip, kw_args={"a_min": -5.0, "a_max": 5.0})),
                ("clf", LogisticRegression(C=0.5, max_iter=200, random_state=SEED)),
            ]),
            "Random Forest": Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("clf", RandomForestClassifier(
                    n_estimators=80, max_depth=10, min_samples_leaf=50,
                    n_jobs=-1, random_state=SEED,
                )),
            ]),
            "LightGBM (Unweighted)": lgb.LGBMClassifier(**make_lightgbm_params(best_unw_params, None)),
            "LightGBM (Balanced)": lgb.LGBMClassifier(**make_lightgbm_params(best_bal_params, "balanced")),
        }

        fold_summary = []
        for m_name, clf in models.items():
            clf.fit(X_tr, y_tr)
            p_te = clf.predict_proba(X_te)
            p_tr = clf.predict_proba(X_tr)
            metrics_te = evaluate_predictions(y_te, p_te)
            train_auc = float(roc_auc_score(y_tr, np.clip(p_tr, 1e-12, 1.0), multi_class="ovr", average="weighted"))
            wf_rows.append({
                "year": test_year,
                "model": m_name,
                "train_size": len(X_tr),
                "test_size": len(X_te),
                "train_auc": round(train_auc, 5),
                "test_auc": round(metrics_te["ovr_auc"], 5),
                "severe_auc": round(metrics_te["severe_auc"], 5),
                "test_accuracy": round(metrics_te["accuracy"], 5),
                "macro_f1": round(metrics_te["macro_f1"], 5),
                "severe_recall": round(metrics_te["severe_recall"], 5),
                "log_loss": round(metrics_te["log_loss"], 5),
                "brier_score": round(metrics_te["brier_score"], 5),
            })
            fold_summary.append(f"{m_name.split()[0]}={metrics_te['ovr_auc']:.3f}")

        print(f"  {test_year} (n_tr={len(X_tr):,}, n_te={len(X_te):,}, R²={r2_oos:.3f}): " + " | ".join(fold_summary))

    df_wf_all = pd.DataFrame(wf_rows)
    df_wf_all.to_csv(os.path.join(DASHBOARD_DATA_DIR, "walkforward_all_models.csv"), index=False)
    pd.DataFrame(ridge_r2_by_year).to_csv(os.path.join(DASHBOARD_DATA_DIR, "ridge_r2_by_year.csv"), index=False)

    # Save LightGBM (Unweighted) slice to walkforward_lgbm_v5.csv for backward compatibility
    df_wf_lgbm = df_wf_all[df_wf_all["model"] == "LightGBM (Unweighted)"][
        ["year", "train_auc", "test_auc", "severe_auc", "test_accuracy", "log_loss", "brier_score"]
    ].copy()
    df_wf_lgbm.to_csv(os.path.join(DASHBOARD_DATA_DIR, "walkforward_lgbm_v5.csv"), index=False)

    print("\n  Walk-Forward Mean Metrics (2012–2022):")
    wf_agg = df_wf_all.groupby("model")[["train_auc", "test_auc", "severe_auc", "test_accuracy", "severe_recall", "log_loss", "brier_score"]].mean()
    print(wf_agg.round(4).to_string())

    # ── PHASE 6: FINAL 2023 HOLDOUT COMPARISON (ALL 4 MODELS) ──────────────────
    print("\n[PHASE 6] Final 2023 Holdout Evaluation (Train 2006–2022 -> Test 2023)...")
    tr_final_df = df_merged[df_merged["year"] < 2023].reset_index(drop=True)
    te_final_df = df_merged[df_merged["year"] == 2023].reset_index(drop=True)

    sh_tr_fin, sh_te_fin, shock_cols, r2_2023 = compute_news_shocks(
        tr_final_df, te_final_df, top_100_fcs, top_10_pca
    )
    feature_names = top_100_fcs + shock_cols
    X_tr_fin = np.hstack([tr_final_df[top_100_fcs].to_numpy(dtype=float), sh_tr_fin])
    y_tr_fin = tr_final_df["target"].to_numpy()
    X_te_fin = np.hstack([te_final_df[top_100_fcs].to_numpy(dtype=float), sh_te_fin])
    y_te_fin = te_final_df["target"].to_numpy()

    print(f"  Ridge OOS R² predicting raw news PCA from fundamentals (2023): {r2_2023:.4f}")

    final_models = {
        "Logistic Regression": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("clip", FunctionTransformer(np.clip, kw_args={"a_min": -5.0, "a_max": 5.0})),
            ("clf", LogisticRegression(C=0.5, max_iter=200, random_state=SEED)),
        ]),
        "Random Forest": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("clf", RandomForestClassifier(
                n_estimators=100, max_depth=10, min_samples_leaf=50,
                n_jobs=-1, random_state=SEED,
            )),
        ]),
        "LightGBM (Unweighted)": lgb.LGBMClassifier(**make_lightgbm_params(best_unw_params, None)),
        "LightGBM (Balanced)": lgb.LGBMClassifier(**make_lightgbm_params(best_bal_params, "balanced")),
    }

    comp_rows = []
    fitted_models = {}
    holdout_probas = {}

    for m_name, clf in final_models.items():
        clf.fit(X_tr_fin, y_tr_fin)
        p_te = clf.predict_proba(X_te_fin)
        metrics_te = evaluate_predictions(y_te_fin, p_te)
        _, _, q_spread = compute_quintile_stats(te_final_df, p_te[:, 4])
        fitted_models[m_name] = clf
        holdout_probas[m_name] = p_te

        wf_mean_auc = float(df_wf_all.loc[df_wf_all["model"] == m_name, "test_auc"].mean())
        wf_mean_sev = float(df_wf_all.loc[df_wf_all["model"] == m_name, "severe_auc"].mean())

        comp_rows.append({
            "model": m_name,
            "wf_mean_ovr_auc": round(wf_mean_auc, 4),
            "wf_mean_severe_auc": round(wf_mean_sev, 4),
            "holdout_ovr_auc": round(metrics_te["ovr_auc"], 4),
            "holdout_severe_auc": round(metrics_te["severe_auc"], 4),
            "accuracy": round(metrics_te["accuracy"], 4),
            "macro_f1": round(metrics_te["macro_f1"], 4),
            "severe_recall": round(metrics_te["severe_recall"], 4),
            "log_loss": round(metrics_te["log_loss"], 4),
            "brier_score": round(metrics_te["brier_score"], 4),
            "q1_minus_q5_monthly_pct": q_spread["q1_minus_q5_monthly_pct"],
            "q1_gross_cum_pct": q_spread["q1_gross_cum_pct"],
            "q1_net_cum_pct": q_spread["q1_net_cum_pct"],
            "q1_sharpe_gross": q_spread["q1_sharpe_gross"],
        })

    df_comp_2023 = pd.DataFrame(comp_rows)
    df_comp_2023.to_csv(os.path.join(DASHBOARD_DATA_DIR, "model_comparison_2023.csv"), index=False)
    print("\n  2023 Holdout Model Comparison:")
    print(df_comp_2023.to_string(index=False))

    # Select primary production model (LightGBM Unweighted for probability calibration)
    primary_name = "LightGBM (Unweighted)"
    lgb_model = fitted_models[primary_name]
    proba_test = holdout_probas[primary_name]
    y_pred_final = np.argmax(proba_test, axis=1)

    # ── PHASE 7: FEATURE-GROUP ABLATION STUDY (2023 HOLDOUT) ───────────────────
    print("\n[PHASE 7] Running controlled 4-way Feature-Group Ablation Study...")
    ablation_specs = [
        ("Fundamentals Only", pure_fundamentals, None),
        ("Fundamentals + Behavioral & Eng.", top_100_fcs, None),
        ("Fundamentals + Raw News PCA", pure_fundamentals, te_final_df[top_10_pca].fillna(0.0).to_numpy(dtype=float)),
        ("Full Model (+ News Shocks & Peers)", top_100_fcs, sh_te_fin),
    ]
    raw_pca_tr = tr_final_df[top_10_pca].fillna(0.0).to_numpy(dtype=float)

    ablation_rows = []
    for abl_name, base_cols, extra_te in ablation_specs:
        X_a_tr = tr_final_df[base_cols].to_numpy(dtype=float)
        X_a_te = te_final_df[base_cols].to_numpy(dtype=float)
        if abl_name == "Fundamentals + Raw News PCA":
            X_a_tr = np.hstack([X_a_tr, raw_pca_tr])
            X_a_te = np.hstack([X_a_te, extra_te])
        elif abl_name == "Full Model (+ News Shocks & Peers)":
            X_a_tr = np.hstack([X_a_tr, sh_tr_fin])
            X_a_te = np.hstack([X_a_te, extra_te])

        clf_abl = lgb.LGBMClassifier(**make_lightgbm_params(best_unw_params, None))
        clf_abl.fit(X_a_tr, y_tr_fin)
        p_abl = clf_abl.predict_proba(X_a_te)
        m_abl = evaluate_predictions(y_te_fin, p_abl)
        _, _, q_abl = compute_quintile_stats(te_final_df, p_abl[:, 4])

        ablation_rows.append({
            "specification": abl_name,
            "n_features": int(X_a_tr.shape[1]),
            "ovr_auc": round(m_abl["ovr_auc"], 4),
            "severe_auc": round(m_abl["severe_auc"], 4),
            "accuracy": round(m_abl["accuracy"], 4),
            "log_loss": round(m_abl["log_loss"], 4),
            "brier_score": round(m_abl["brier_score"], 4),
            "q1_minus_q5_monthly_pct": q_abl["q1_minus_q5_monthly_pct"],
            "q1_minus_q5_tstat": q_abl["q1_minus_q5_tstat"],
            "q1_minus_q5_pval": round(q_abl["q1_minus_q5_pval"], 5),
            "q1_net_cum_pct": q_abl["q1_net_cum_pct"],
            "q1_sharpe_gross": q_abl["q1_sharpe_gross"],
        })

    df_ablation = pd.DataFrame(ablation_rows)
    df_ablation.to_csv(os.path.join(DASHBOARD_DATA_DIR, "ablation_results.csv"), index=False)
    print(df_ablation.to_string(index=False))

    # ── PHASE 8: CLASSIFICATION DETAILS & CALIBRATION BINS ─────────────────────
    print("\n[PHASE 8] Exporting 2023 confusion matrix, calibration bins & class report...")
    cm = confusion_matrix(y_te_fin, y_pred_final, labels=list(range(N_CLASSES)))
    cls_rep = classification_report(y_te_fin, y_pred_final, target_names=RISK_LABELS, output_dict=True, zero_division=0)
    balanced_cm = confusion_matrix(y_te_fin, np.argmax(holdout_probas["LightGBM (Balanced)"], axis=1), labels=list(range(N_CLASSES)))

    with open(os.path.join(DASHBOARD_DATA_DIR, "classification_metrics_2023.json"), "w") as f:
        json.dump({
            "primary_model": primary_name,
            "ridge_oos_r2_2023": round(r2_2023, 4),
            "ridge_oos_r2_wf_mean": round(float(np.mean([r["ridge_oos_r2"] for r in ridge_r2_by_year])), 4),
            "confusion_matrix_unweighted": cm.tolist(),
            "confusion_matrix_balanced": balanced_cm.tolist(),
            "classification_report_unweighted": cls_rep,
            "r_bar_train_pct": {str(k): round(v * 100, 2) for k, v in r_bar_train.items()},
        }, f, indent=2)

    # Reliability / calibration bins (10 quantile bins) for Class 0 and Class 4
    cal_rows = []
    for cls_id, cls_name in [(0, "No Risk"), (4, "Severe Risk")]:
        p_cls = proba_test[:, cls_id]
        y_bin = (y_te_fin == cls_id).astype(float)
        edges = np.quantile(p_cls, np.linspace(0, 1, 11))
        edges[0] = -1e-9
        edges[-1] = 1.0 + 1e-9
        for b in range(10):
            mask = (p_cls > edges[b]) & (p_cls <= edges[b + 1])
            if mask.sum() == 0:
                continue
            cal_rows.append({
                "class_id": cls_id,
                "class_name": cls_name,
                "bin": b + 1,
                "n_obs": int(mask.sum()),
                "mean_predicted_prob": round(float(p_cls[mask].mean()), 5),
                "empirical_freq": round(float(y_bin[mask].mean()), 5),
            })
    pd.DataFrame(cal_rows).to_csv(os.path.join(DASHBOARD_DATA_DIR, "calibration_bins_2023.csv"), index=False)

    # ── PHASE 9: EXACT ANALYTIC MULTICLASS TREESHAP ────────────────────────────
    print("\n[PHASE 9] Computing exact analytic multiclass TreeSHAP on 2023 holdout...")
    contribs_raw = lgb_model.predict(X_te_fin, pred_contrib=True)
    n_feats = len(feature_names)
    stride = n_feats + 1

    contrib_abs_sum = np.zeros((len(contribs_raw), n_feats), dtype=float)
    contrib_cls4_signed = contribs_raw[:, 4 * stride: 4 * stride + n_feats]
    contrib_cls0_signed = contribs_raw[:, 0 * stride: 0 * stride + n_feats]

    for cls_idx in range(N_CLASSES):
        start = cls_idx * stride
        contrib_abs_sum += np.abs(contribs_raw[:, start: start + n_feats])

    # Global importance table (top 25 features)
    mean_abs_total = contrib_abs_sum.mean(axis=0)
    mean_abs_cls4 = np.abs(contrib_cls4_signed).mean(axis=0)
    top_global_idx = np.argsort(mean_abs_total)[::-1][:25]

    def _feature_family(name: str) -> str:
        if name.endswith("_shock"):
            return "Orthogonal News Shock"
        if name in {"tk_peer_reward_lag1", "price_peer_reward_lag1"}:
            return "Behavioral Peer Signal"
        if name in {"sma_6m", "volatility_3m", "distance_to_sma", "vol_x_neg_momentum",
                    "drawdown_proxy", "financial_stress", "momentum_reversal", "size_vol_ratio"}:
            return "Engineered Risk Signal"
        if any(tok in name for tok in ["ivol", "rvol", "beta", "rmax", "rskew", "iskew", "coskew", "turnover", "dolvol", "ami_", "zero_trades", "bidask", "prc", "corr_"]):
            return "Volatility & Microstructure"
        return "Fundamental & Momentum"

    global_imp_rows = []
    for rank_i, idx in enumerate(top_global_idx, start=1):
        fname = feature_names[idx]
        global_imp_rows.append({
            "rank": rank_i,
            "feature": fname,
            "family": _feature_family(fname),
            "mean_abs_shap_total": round(float(mean_abs_total[idx]), 6),
            "mean_abs_shap_severe": round(float(mean_abs_cls4[idx]), 6),
        })
    pd.DataFrame(global_imp_rows).to_csv(os.path.join(DASHBOARD_DATA_DIR, "shap_global_importance.csv"), index=False)

    # Extract per-row top 5 signed SHAP drivers (for Severe Risk explanation clarity)
    top_features_list = []
    for i in range(len(contrib_abs_sum)):
        row = contrib_abs_sum[i]
        top_idx = np.argsort(row)[-5:][::-1]
        top_dict = {feature_names[idx]: round(float(row[idx]), 6) for idx in top_idx}
        top_features_list.append(json.dumps(top_dict))

    # Build 2 real, concrete stock-month case studies (one crash, one strong gain)
    def _build_case(row_idx: int, case_type: str) -> dict:
        row = te_final_df.iloc[row_idx]
        s_cls4 = contrib_cls4_signed[row_idx]
        s_cls0 = contrib_cls0_signed[row_idx]
        driver_vec = s_cls4 if case_type == "severe_crash" else s_cls0
        top_d_idx = np.argsort(np.abs(driver_vec))[-5:][::-1]
        drivers = [
            {
                "feature": feature_names[j],
                "family": _feature_family(feature_names[j]),
                "feature_value": round(float(X_te_fin[row_idx, j]), 4) if not np.isnan(X_te_fin[row_idx, j]) else None,
                "shap_contribution": round(float(driver_vec[j]), 4),
            }
            for j in top_d_idx
        ]
        return {
            "case_type": case_type,
            "stkcd": str(int(row["stkcd"])).zfill(6),
            "date": str(row["date_str"]),
            "actual_return_pct": round(float(row["ret"] * 100), 2),
            "actual_class": int(y_te_fin[row_idx]),
            "prob_no_risk": round(float(proba_test[row_idx, 0]), 4),
            "prob_low_risk": round(float(proba_test[row_idx, 1]), 4),
            "prob_medium_risk": round(float(proba_test[row_idx, 2]), 4),
            "prob_high_risk": round(float(proba_test[row_idx, 3]), 4),
            "prob_severe_risk": round(float(proba_test[row_idx, 4]), 4),
            "top_drivers": drivers,
        }

    crash_candidates = np.where((y_te_fin == 4) & (te_final_df["ret"].to_numpy() < -0.15) & (te_final_df["ret"].to_numpy() > -0.35))[0]
    crash_idx = int(crash_candidates[np.argmax(proba_test[crash_candidates, 4])]) if len(crash_candidates) > 0 else int(np.argmax(proba_test[:, 4]))

    alpha_candidates = np.where((y_te_fin == 0) & (te_final_df["ret"].to_numpy() > 0.08) & (te_final_df["ret"].to_numpy() < 0.25))[0]
    alpha_idx = int(alpha_candidates[np.argmax(proba_test[alpha_candidates, 0])]) if len(alpha_candidates) > 0 else int(np.argmax(proba_test[:, 0]))

    case_studies = [
        _build_case(crash_idx, "severe_crash"),
        _build_case(alpha_idx, "alpha_opportunity"),
    ]
    with open(os.path.join(DASHBOARD_DATA_DIR, "shap_case_studies.json"), "w") as f:
        json.dump(case_studies, f, indent=2)
    print(f"  Saved global SHAP importance & 2 case studies: {[c['stkcd'] + ' (' + c['date'] + ')' for c in case_studies]}")

    # ── PHASE 10: 100% ENDOGENOUS EXPECTED RETURN & 2023 BACKTESTS ─────────────
    print("\n[PHASE 10] Computing 100% endogenous expected returns & 2023 backtests...")
    r_bar_vec = np.array([r_bar_train[k] for k in range(N_CLASSES)], dtype=float)
    exp_ret = proba_test @ r_bar_vec
    exp_ret_series = pd.Series(exp_ret, index=te_final_df.index)
    exp_ret_z = exp_ret_series.groupby(te_final_df["date_str"]).transform(
        lambda x: (x - x.mean()) / x.std() if x.std() > 0 else 0.0
    ).to_numpy()

    # Overwrite expected_return_2023.csv with 100% endogenous ML forecasts (single source of truth)
    df_exp_out = pd.DataFrame({
        "Stkcd": te_final_df["stkcd"].values,
        "date": pd.to_datetime(te_final_df["date_str"]).dt.strftime("%Y/%-m/%-d").values,
        "expected_return_z": np.round(exp_ret_z, 6),
        "expected_return_raw": np.round(exp_ret, 6),
        "ret": te_final_df["ret"].values,
    })
    df_exp_out.to_csv(os.path.join(DASHBOARD_DATA_DIR, "expected_return_2023.csv"), index=False)

    # Tail-Risk Quintiles (Q1..Q5 sorted on P(Severe Risk))
    df_q_summary, df_q_monthly, q_spread_info = compute_quintile_stats(te_final_df, proba_test[:, 4])
    df_q_summary.to_csv(os.path.join(DASHBOARD_DATA_DIR, "quintile_backtest_2023.csv"), index=False)
    df_q_monthly.to_csv(os.path.join(DASHBOARD_DATA_DIR, "quintile_monthly_2023.csv"), index=False)

    # 2D Risk-Return Quadrants (endogenous E[R]_z vs P(Severe)_z)
    df_bt_key, df_bt_monthly, df_bt_quad, bt_ttest = compute_quadrant_backtest(
        te_final_df, exp_ret_z, proba_test[:, 4]
    )
    df_bt_key.to_csv(os.path.join(DASHBOARD_DATA_DIR, "backtest_2023_key_metrics.csv"), index=False)
    df_bt_monthly.to_csv(os.path.join(DASHBOARD_DATA_DIR, "backtest_2023_monthly_performance.csv"), index=False)
    df_bt_quad.to_csv(os.path.join(DASHBOARD_DATA_DIR, "backtest_2023_quadrant_summary.csv"), index=False)

    print("\n  --- Endogenous 2023 Tail-Risk Quintiles (by P(Severe Risk)) ---")
    print(df_q_summary.to_string(index=False))
    print(f"  Q1 - Q5 Spread: {q_spread_info['q1_minus_q5_monthly_pct']:+.3f}%/mo "
          f"(t = {q_spread_info['q1_minus_q5_tstat']:.3f}, p = {q_spread_info['q1_minus_q5_pval']:.5f})")

    print("\n  --- Endogenous 2023 2D Quadrant Strategy ---")
    print(df_bt_quad[["quadrant", "avg_monthly_return_pct", "cum_return_2023_pct", "total_signals_count"]].to_string(index=False))
    km = df_bt_key.iloc[0]
    print(f"  Opportunity Gross: {km['strategy_cum_return']:+.2f}% | Net (20bps/mo): {km['strategy_cum_return_net']:+.2f}% | "
          f"EW Benchmark: {km['benchmark_cum_return']:+.2f}% | Sharpe: {km['strategy_sharpe']:.2f} | "
          f"Opp-Avoid: {km['opp_minus_avoid_monthly_pct']:+.3f}%/mo (t={km['opp_minus_avoid_tstat']:.3f}, p={km['opp_minus_avoid_pval']:.5f})")

    # ── PHASE 11: EXPORT results_2023.parquet & SYNC DASHBOARD ─────────────────
    print("\n[PHASE 11] Exporting results_2023.parquet & syncing dashboard_points.parquet...")
    df_export = pd.DataFrame({
        "stkcd": te_final_df["stkcd"].values,
        "date": te_final_df["date_str"].values,
        "actual_return": te_final_df["ret"].values,
        "actual_risk": y_te_fin,
        "predicted_risk": y_pred_final,
        # Strictly lagged behavioral peers (zero contemporaneous leakage)
        "tk_peer_reward": te_final_df["tk_peer_reward_lag1"].values,
        "price_peer_reward": te_final_df["price_peer_reward_lag1"].values,
        "top_shap_features": top_features_list,
        "shap_method": "LightGBM TreeSHAP (exact, multiclass)",
        "model_type": "LGBM_MULTICLASS_V5_ENDOGENOUS",
        "prob_no_risk": proba_test[:, 0],
        "prob_low_risk": proba_test[:, 1],
        "prob_medium_risk": proba_test[:, 2],
        "prob_high_risk": proba_test[:, 3],
        "prob_severe_risk": proba_test[:, 4],
    })
    df_export.to_parquet(os.path.join(DASHBOARD_DATA_DIR, "results_2023.parquet"), index=False)

    subprocess.run([sys.executable, os.path.join(PROJECT_ROOT, "backend", "prepare_data.py")], check=True)
    print(f"\nPIPELINE v5 COMPLETE in {time.time() - t_start:.1f}s")
    print("=" * 72)


if __name__ == "__main__":
    main()
