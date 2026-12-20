"""
generate_report_figures.py: Publication-Grade Figures (unslop Editorial System)
================================================================================
Reads strictly from the verified, leak-free outputs in `dashboard_data/` and
renders 8 original 300 DPI figures into `report/figures/`, while refreshing the
legacy dashboard PNG artifacts so zero stale charts remain in the repository.

Design System (unslop × data-visualization):
  • Canvas:       #FFFFFF
  • Primary Ink:  #181A1F   | Secondary: #4B5563  | Muted: #64748B
  • Gridline:     #E2E5EA (horizontal only; top & right spines hidden)
  • Primary Accent: Deep Ink Blue #1D4ED8
  • Colorblind-safe semantic palette: Teal #0F766E, Amber #D97706,
    Muted Crimson #B91C1C, Cool Grey #94A3B8
"""

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

# ── Paths ──────────────────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(PROJECT_ROOT, "dashboard_data")
FIG_DIR = os.path.join(PROJECT_ROOT, "report", "figures")
os.makedirs(FIG_DIR, exist_ok=True)

# ── Design Tokens ──────────────────────────────────────────────────────────────
BG = "#FFFFFF"
INK = "#181A1F"
INK_2 = "#4B5563"
MUTED = "#64748B"
GRID = "#E2E5EA"
ACCENT = "#1D4ED8"
TEAL = "#0F766E"
AMBER = "#D97706"
CRIMSON = "#B91C1C"
GREY_MID = "#64748B"
GREY_LIGHT = "#94A3B8"
GREY_PALE = "#F1F5F9"
SLATE_SOFT = "#DBEAFE"

FAMILY_COLORS = {
    "Volatility & Microstructure": ACCENT,
    "Fundamental & Momentum": GREY_MID,
    "Engineered Risk Signal": TEAL,
    "Behavioral Peer Signal": AMBER,
    "Orthogonal News Shock": CRIMSON,
}

HUMAN_NAMES = {
    "ivol_ff3_21d": "Idiosyncratic Volatility (FF3, 21d)",
    "ivol_capm_252d": "Idiosyncratic Volatility (CAPM, 252d)",
    "ivol_capm_21d": "Idiosyncratic Volatility (CAPM, 21d)",
    "ivol_hxz4_21d": "Idiosyncratic Volatility (HXZ4, 21d)",
    "rvol_21d": "Realized Volatility (21d)",
    "rmax1_21d": "Max Daily Return (21d)",
    "rmax5_21d": "Top-5 Daily Return Avg (21d)",
    "rmax5_rvol_21d": "Lottery Ratio (MAX5 / RVOL)",
    "rskew_21d": "Return Skewness (21d)",
    "iskew_ff3_21d": "Idiosyncratic Skewness (FF3, 21d)",
    "iskew_capm_21d": "Idiosyncratic Skewness (CAPM, 21d)",
    "coskew_21d": "Coskewness (21d)",
    "turnover_126d": "Share Turnover (126d)",
    "turnover_var_126d": "Turnover Volatility (126d)",
    "dolvol_126d": "Dollar Volume (126d)",
    "dolvol_var_126d": "Dollar Volume Volatility (126d)",
    "ami_126d": "Amihud Illiquidity (126d)",
    "bidaskhl_21d": "Bid-Ask Spread Proxy (HL, 21d)",
    "beta_60m": "Market Beta (60m)",
    "betadown_252d": "Downside Beta (252d)",
    "beta_dimson_21d": "Dimson Beta (21d)",
    "betabab_1260d": "BAB Beta (1260d)",
    "corr_1260d": "Market Correlation (1260d)",
    "prc": "Share Price (RMB)",
    "market_equity": "Market Equity (Size)",
    "be_me": "Book-to-Market Ratio",
    "ret_1_0": "Short-Term Reversal (1m)",
    "ret_3_1": "Short-Term Momentum (3-1m)",
    "ret_6_1": "Momentum (6-1m)",
    "ret_9_1": "Momentum (9-1m)",
    "ret_12_1": "Momentum (12-1m)",
    "ret_12_7": "Intermediate Momentum (12-7m)",
    "resff3_6_1": "Residual Momentum (FF3, 6-1m)",
    "resff3_12_1": "Residual Momentum (FF3, 12-1m)",
    "vol_x_neg_momentum": "Asymmetric Panic Signal",
    "drawdown_proxy": "52-Week Drawdown Proxy",
    "distance_to_sma": "Market Cap / 6m SMA",
    "sma_6m": "Market Cap 6m SMA",
    "volatility_3m": "Market Cap 3m Volatility",
    "financial_stress": "Composite Financial Stress",
    "momentum_reversal": "Momentum Reversal (1m - 12m)",
    "size_vol_ratio": "Size / Volatility Ratio",
    "tk_peer_reward_lag1": "TK Peer Reward (lag t-1)",
    "price_peer_reward_lag1": "Price Peer Reward (lag t-1)",
    "prc_highprc_252d": "Price / 52-Week High",
    "age": "Listing Age (months)",
    "qmj": "Quality Minus Junk (QMJ)",
    "qmj_safety": "QMJ Safety",
    "qmj_prof": "QMJ Profitability",
    "qmj_growth": "QMJ Growth",
    "zero_trades_21d": "Zero-Trade Days (21d)",
    "zero_trades_126d": "Zero-Trade Days (126d)",
    "zero_trades_252d": "Zero-Trade Days (252d)",
    "z_score": "Altman Z-Score",
    "at_me": "Assets-to-Market",
    "debt_me": "Debt-to-Market",
    "ni_me": "Earnings-to-Price",
    "sale_me": "Sales-to-Price",
    "ocf_me": "Cash Flow-to-Price",
    "fcf_me": "Free Cash Flow-to-Price",
    "div12m_me": "Dividend Yield (12m)",
    "ep_me": "Earnings-to-Price",
    "niq_su": "Earnings Surprise (SUE)",
    "saleq_su": "Sales Surprise",
}
for i in range(10):
    HUMAN_NAMES[f"news_pca_{i}_shock"] = f"News Shock PC {i} (Ridge Resid.)"
    HUMAN_NAMES[f"news_pca_{i}"] = f"News Embedding PC {i} (Raw)"


def apply_style():
    plt.rcParams.update({
        "figure.facecolor": BG,
        "axes.facecolor": BG,
        "savefig.facecolor": BG,
        "font.family": "sans-serif",
        "font.sans-serif": ["Helvetica Neue", "Helvetica", "DejaVu Sans", "Arial"],
        "font.size": 9.5,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.titlecolor": INK,
        "axes.labelsize": 9.5,
        "axes.labelcolor": INK_2,
        "axes.edgecolor": GRID,
        "axes.linewidth": 0.8,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "legend.frameon": False,
        "legend.fontsize": 8.5,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "figure.dpi": 150,
    })


def clean_ax(ax, grid_axis="y"):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(GRID)
    ax.spines["bottom"].set_color(GRID)
    if grid_axis:
        ax.grid(True, axis=grid_axis, color=GRID, linewidth=0.6, zorder=0)
        ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=5)


def add_title(fig, title, subtitle, x=0.01, y_title=0.985, y_sub=0.935):
    fig.text(x, y_title, title, fontsize=13, fontweight="bold", color=INK, va="top", ha="left")
    fig.text(x, y_sub, subtitle, fontsize=9, color=MUTED, va="top", ha="left")


def fig1_sample_and_classes():
    cov = pd.read_csv(os.path.join(DATA_DIR, "monthly_coverage.csv"))
    cov["date"] = pd.to_datetime(cov["date"])
    cls = pd.read_csv(os.path.join(DATA_DIR, "class_distribution.csv"))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4), gridspec_kw={"width_ratios": [1.35, 1.0]})

    # Panel A: Monthly coverage
    ax1.plot(cov["date"], cov["n_stocks"], color=ACCENT, linewidth=1.7, zorder=3)
    ax1.fill_between(cov["date"], 0, cov["n_stocks"], color=ACCENT, alpha=0.07, zorder=2)
    ax1.axvspan(pd.Timestamp("2023-01-01"), pd.Timestamp("2023-12-31"),
                color=AMBER, alpha=0.10, zorder=1, label="2023 Out-of-Sample Holdout")
    ax1.axvline(pd.Timestamp("2023-01-01"), color=AMBER, linestyle="--", linewidth=1.0, zorder=2)
    ax1.text(pd.Timestamp("2022-11-15"), 3850, "Holdout\n2023", ha="right", va="top",
             fontsize=7.8, color="#92400E", fontweight="bold")
    ax1.set_title("A. Active A-Share Universe Over Time", loc="left", pad=8, fontsize=10.5)
    ax1.set_ylabel("Unique stocks per month")
    ax1.set_ylim(0, 4100)
    ax1.yaxis.set_major_formatter(mticker.StrMethodFormatter("{x:,.0f}"))
    ax1.xaxis.set_major_locator(mdates.YearLocator(3))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    clean_ax(ax1, "y")

    # Panel B: 5-class regime distribution
    x = np.arange(len(cls))
    w = 0.36
    b1 = ax2.bar(x - w / 2, cls["train_pct"], width=w, color=GREY_LIGHT, label="Train (2006–2022)", zorder=3)
    b2 = ax2.bar(x + w / 2, cls["test_pct"], width=w, color=ACCENT, label="Holdout (2023)", zorder=3)
    for bars, col in [(b1, MUTED), (b2, ACCENT)]:
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 0.6, f"{h:.1f}%",
                     ha="center", va="bottom", fontsize=7.0, color=col)
    short_labels = ["No Risk\n(≥+5%)", "Low\n(0 to 5%)", "Medium\n(-5 to 0%)", "High\n(-10 to -5%)", "Severe\n(<-10%)"]
    ax2.set_xticks(x)
    ax2.set_xticklabels(short_labels, fontsize=7.8, color=INK_2)
    ax2.set_ylabel("Share of stock-months (%)")
    ax2.set_ylim(0, 39.5)
    ax2.set_title("B. Five-Class Return Regime Shares", loc="left", pad=8, fontsize=10.5)
    ax2.legend(loc="upper right", fontsize=8)
    clean_ax(ax2, "y")

    add_title(
        fig,
        "China A-Share Panel Expands Nearly Fivefold While 2023 Exhibits Milder Tails",
        "Sample: CSMAR & news-covered A-shares, 2006–2023 (N = 297,577 stock-months; 4,341 unique stocks; 215 months)",
        x=0.055, y_title=0.98, y_sub=0.925,
    )
    fig.subplots_adjust(left=0.065, right=0.98, top=0.80, bottom=0.14, wspace=0.22)
    out = os.path.join(FIG_DIR, "fig1_sample_and_classes.png")
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig2_walkforward_comparison():
    wf = pd.read_csv(os.path.join(DATA_DIR, "walkforward_all_models.csv"))
    fig, ax = plt.subplots(figsize=(10.6, 4.7))

    styles = {
        "LightGBM (Unweighted)": (ACCENT, "-", 2.3, "o", 5.0, 4),
        "LightGBM (Balanced)": (TEAL, "--", 1.7, "s", 4.0, 3),
        "Random Forest": (GREY_MID, "-.", 1.5, "^", 4.0, 2),
        "Logistic Regression": (GREY_LIGHT, ":", 1.6, "d", 3.8, 1),
    }

    regimes = [
        (2015, "2015\nA-share crash"),
        (2018, "2018\nTrade friction"),
        (2020, "2020\nCOVID-19"),
        (2022, "2022\nLockdowns"),
    ]
    for yr, lbl in regimes:
        ax.axvline(yr, color="#CBD5E1", linestyle="-", linewidth=0.8, zorder=0)
        ax.text(yr, 0.625, lbl, ha="center", va="top", fontsize=7.3, color=MUTED)

    for m_name, (color, ls, lw, marker, ms, z) in styles.items():
        sub = wf[wf["model"] == m_name].sort_values("year")
        mean_val = sub["test_auc"].mean()
        ax.plot(
            sub["year"], sub["test_auc"],
            color=color, linestyle=ls, linewidth=lw,
            marker=marker, markersize=ms, zorder=z,
            label=f"{m_name}  (avg {mean_val:.3f})",
        )

    ax.axhline(0.50, color="#94A3B8", linestyle=":", linewidth=0.9, zorder=0)
    ax.text(2012.05, 0.502, "Random baseline (0.500)", fontsize=7.4, color=MUTED, va="bottom")

    ax.set_xticks(range(2012, 2023))
    ax.set_ylabel("Weighted OvR ROC-AUC (out-of-sample)")
    ax.set_ylim(0.450, 0.638)
    ax.set_xlim(2011.75, 2022.25)
    ax.legend(
        loc="lower center", bbox_to_anchor=(0.5, 1.01),
        ncol=4, fontsize=7.6, frameon=False,
    )
    clean_ax(ax, "y")

    add_title(
        fig,
        "Nonlinear Tree Models Consistently Outperform Linear Baselines Across Market Regimes",
        "Expanding Walk-Forward 5-class validation (2012–2022); Ridge news shocks refitted strictly on years < T",
        x=0.075, y_title=0.985, y_sub=0.93,
    )
    fig.subplots_adjust(left=0.075, right=0.98, top=0.79, bottom=0.11)
    fig.savefig(os.path.join(FIG_DIR, "fig2_walkforward_comparison.png"), dpi=300, bbox_inches="tight")
    # Refresh legacy dashboard learning_curves.png with LightGBM Unweighted train vs test AUC
    plt.close(fig)

    # Also refresh dashboard_data/learning_curves.png cleanly
    sub_lgbm = wf[wf["model"] == "LightGBM (Unweighted)"].sort_values("year")
    fig2, ax2 = plt.subplots(figsize=(9.5, 4.3))
    ax2.plot(sub_lgbm["year"], sub_lgbm["train_auc"], color=GREY_LIGHT, linewidth=1.8, marker="o", ms=4.5, label="Train AUC (expanding)")
    ax2.plot(sub_lgbm["year"], sub_lgbm["test_auc"], color=ACCENT, linewidth=2.2, marker="o", ms=5, label="Out-of-Sample Test AUC")
    ax2.set_xticks(range(2012, 2023))
    ax2.set_ylabel("Weighted OvR ROC-AUC")
    ax2.set_ylim(0.45, 0.90)
    ax2.legend(loc="upper right")
    clean_ax(ax2, "y")
    add_title(fig2, "LightGBM Walk-Forward Learning Curves (2012–2022)",
              "Strict expanding window with leak-free Ridge news shock refitting per fold",
              x=0.08, y_title=0.98, y_sub=0.925)
    fig2.subplots_adjust(left=0.08, right=0.97, top=0.82, bottom=0.12)
    fig2.savefig(os.path.join(DATA_DIR, "learning_curves.png"), dpi=200, bbox_inches="tight")
    plt.close(fig2)


def fig3_ablation_study():
    abl = pd.read_csv(os.path.join(DATA_DIR, "ablation_results.csv"))
    short_specs = [
        "Fundamentals Only\n(90 features)",
        "Fund. + Behavioral\n& Engineered (100)",
        "Fund. + Raw News\nPCA (100 features)",
        "Full Model: News Shocks\n& Peers (110 features)",
    ]
    y = np.arange(len(abl))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.2), sharey=True)

    # Panel A: OvR AUC & Severe-Risk AUC
    h = 0.34
    b1 = ax1.barh(y + h / 2, abl["ovr_auc"], height=h, color=ACCENT, label="5-Class OvR AUC", zorder=3)
    b2 = ax1.barh(y - h / 2, abl["severe_auc"], height=h, color=TEAL, label="Severe-Risk (Class 4) AUC", zorder=3)
    for bars, col in [(b1, ACCENT), (b2, TEAL)]:
        for bar in bars:
            w = bar.get_width()
            ax1.text(w + 0.002, bar.get_y() + bar.get_height() / 2, f"{w:.4f}",
                     va="center", ha="left", fontsize=7.6, color=col)
    ax1.set_yticks(y)
    ax1.set_yticklabels(short_specs, fontsize=8.4, color=INK)
    ax1.set_xlim(0.50, max(abl["severe_auc"].max(), abl["ovr_auc"].max()) + 0.045)
    ax1.set_xlabel("Out-of-sample ROC-AUC")
    ax1.set_title("A. Ranking Discrimination (2023 Holdout)", loc="left", pad=22, fontsize=10.5)
    ax1.legend(
        loc="lower left", bbox_to_anchor=(0.0, 1.01),
        ncol=2, fontsize=7.8, frameon=False,
    )
    clean_ax(ax1, "x")

    # Panel B: Q1 - Q5 monthly spread
    colors = [GREY_LIGHT, GREY_MID, AMBER, ACCENT]
    bars = ax2.barh(y, abl["q1_minus_q5_monthly_pct"], height=0.48, color=colors, zorder=3)
    for bar in bars:
        w = bar.get_width()
        ax2.text(w + 0.04, bar.get_y() + bar.get_height() / 2, f"{w:+.2f}%/mo",
                 va="center", ha="left", fontsize=8.0, color=INK, fontweight="bold")
    ax2.set_xlim(0, max(abl["q1_minus_q5_monthly_pct"].max() * 1.28, 1.0))
    ax2.set_xlabel("Monthly Long-Short Spread: Q1 − Q5 (%)")
    ax2.set_title("B. Economic Tail-Risk Separation (2023)", loc="left", pad=22, fontsize=10.5)
    clean_ax(ax2, "x")

    add_title(
        fig,
        "Feature-Group Ablation: Comparing Fundamentals, Behavioral Peers, and News Shocks",
        "Controlled LightGBM (Unweighted) ablation trained on 2006–2022, evaluated on 2023 holdout (N = 37,231)",
        x=0.055, y_title=0.985, y_sub=0.925,
    )
    fig.subplots_adjust(left=0.20, right=0.97, top=0.75, bottom=0.14, wspace=0.16)
    fig.savefig(os.path.join(FIG_DIR, "fig3_ablation_study.png"), dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig4_confusion_and_calibration():
    with open(os.path.join(DATA_DIR, "classification_metrics_2023.json")) as f:
        cls_info = json.load(f)
    cal = pd.read_csv(os.path.join(DATA_DIR, "calibration_bins_2023.csv"))
    comp = pd.read_csv(os.path.join(DATA_DIR, "model_comparison_2023.csv"))
    lgbm_row = comp[comp["model"] == "LightGBM (Unweighted)"].iloc[0]

    cm = np.array(cls_info["confusion_matrix_unweighted"], dtype=float)
    cm_pct = cm / cm.sum(axis=1, keepdims=True) * 100.0
    labels = ["No Risk", "Low", "Medium", "High", "Severe"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.5), gridspec_kw={"width_ratios": [1.08, 1.0]})

    # Panel A: Row-normalized confusion matrix
    im = ax1.imshow(cm_pct, cmap="Blues", vmin=0, vmax=60, aspect="auto")
    ax1.set_xticks(range(5))
    ax1.set_yticks(range(5))
    ax1.set_xticklabels(labels, fontsize=8.5, color=INK_2)
    ax1.set_yticklabels(labels, fontsize=8.5, color=INK_2)
    ax1.set_xlabel("Predicted risk class")
    ax1.set_ylabel("Actual risk class")
    ax1.set_title("A. Row-Normalized Confusion Matrix", loc="left", pad=8, fontsize=10.5)
    for i in range(5):
        for j in range(5):
            val_p = cm_pct[i, j]
            cnt = int(cm[i, j])
            txt_col = "#FFFFFF" if val_p >= 33 else INK
            ax1.text(j, i, f"{val_p:.1f}%\n({cnt:,})", ha="center", va="center",
                     fontsize=7.3, color=txt_col, fontweight="bold" if i == j else "normal")
    cbar = fig.colorbar(im, ax=ax1, fraction=0.042, pad=0.03)
    cbar.set_label("Row recall (%)", fontsize=8.2, color=INK_2)
    cbar.ax.tick_params(labelsize=7.5, colors=MUTED)
    for spine in ax1.spines.values():
        spine.set_color(GRID)

    # Panel B: Reliability / Calibration curves
    ax2.plot([0, 0.55], [0, 0.55], color=GREY_LIGHT, linestyle="--", linewidth=1.1, label="Perfect calibration")
    for cls_id, name, color, marker in [(0, "No Risk (Class 0)", ACCENT, "o"), (4, "Severe Risk (Class 4)", CRIMSON, "s")]:
        sub = cal[cal["class_id"] == cls_id].sort_values("mean_predicted_prob")
        ax2.plot(sub["mean_predicted_prob"], sub["empirical_freq"],
                 color=color, marker=marker, markersize=5, linewidth=1.9, label=name)
    ax2.set_xlim(0, 0.55)
    ax2.set_ylim(0, 0.55)
    ax2.set_xlabel("Mean predicted probability (decile bins)")
    ax2.set_ylabel("Empirical observed frequency")
    ax2.set_title("B. Probability Reliability Curves", loc="left", pad=8, fontsize=10.5)
    ax2.text(0.03, 0.49,
             f"Multiclass Brier: {lgbm_row['brier_score']:.4f}\n"
             f"Log-Loss: {lgbm_row['log_loss']:.4f}\n"
             f"Accuracy: {lgbm_row['accuracy']*100:.2f}% (vs 20% random)",
             fontsize=7.8, color=INK_2, va="top",
             bbox=dict(boxstyle="round,pad=0.35", facecolor=GREY_PALE, edgecolor=GRID))
    ax2.legend(loc="lower right", fontsize=8.0)
    clean_ax(ax2, "both")

    add_title(
        fig,
        "Predicted Risk Probabilities Align Closely With Realized Frequencies Despite Noisy Argmax",
        "LightGBM (Unweighted) evaluated on 2023 out-of-sample holdout (N = 37,231 stock-months)",
        x=0.055, y_title=0.985, y_sub=0.925,
    )
    fig.subplots_adjust(left=0.07, right=0.975, top=0.80, bottom=0.14, wspace=0.30)
    fig.savefig(os.path.join(FIG_DIR, "fig4_confusion_and_calibration.png"), dpi=300, bbox_inches="tight")
    # Refresh legacy dashboard PNGs
    fig.savefig(os.path.join(DATA_DIR, "confusion_matrix.png"), dpi=160, bbox_inches="tight")
    fig.savefig(os.path.join(DATA_DIR, "calibration_curve.png"), dpi=160, bbox_inches="tight")
    plt.close(fig)


def fig5_shap_global_importance():
    imp = pd.read_csv(os.path.join(DATA_DIR, "shap_global_importance.csv")).head(15).copy()
    imp = imp.iloc[::-1].reset_index(drop=True)
    imp["label"] = imp["feature"].map(lambda x: HUMAN_NAMES.get(x, x))
    colors = [FAMILY_COLORS.get(f, GREY_MID) for f in imp["family"]]

    fig, ax = plt.subplots(figsize=(10.5, 5.4))
    bars = ax.barh(imp["label"], imp["mean_abs_shap_total"], color=colors, height=0.66, zorder=3)
    for bar in bars:
        w = bar.get_width()
        ax.text(w + 0.008, bar.get_y() + bar.get_height() / 2, f"{w:.3f}",
                va="center", ha="left", fontsize=7.8, color=INK_2)

    # Custom legend for feature families present
    present = list(dict.fromkeys(imp["family"].tolist()))
    handles = [plt.Rectangle((0, 0), 1, 1, color=FAMILY_COLORS[f]) for f in present]
    ax.legend(handles, present, loc="lower right", fontsize=8.0, frameon=True, facecolor="#FFFFFF", edgecolor=GRID)
    ax.set_xlabel("Mean sum of absolute TreeSHAP values across 5 classes (log-odds scale)")
    ax.set_xlim(0, imp["mean_abs_shap_total"].max() * 1.15)
    clean_ax(ax, "x")

    add_title(
        fig,
        "Top 15 Global Risk Drivers Under Exact Analytic Multiclass TreeSHAP",
        "Averaged across all 37,231 stock-month predictions in the 2023 out-of-sample holdout",
        x=0.055, y_title=0.985, y_sub=0.935,
    )
    fig.subplots_adjust(left=0.29, right=0.97, top=0.87, bottom=0.11)
    fig.savefig(os.path.join(FIG_DIR, "fig5_shap_global_importance.png"), dpi=300, bbox_inches="tight")
    fig.savefig(os.path.join(DATA_DIR, "feature_importance.png"), dpi=180, bbox_inches="tight")
    plt.close(fig)


def fig6_quintile_monotonicity():
    q = pd.read_csv(os.path.join(DATA_DIR, "quintile_backtest_2023.csv"))
    qm = pd.read_csv(os.path.join(DATA_DIR, "quintile_monthly_2023.csv"))
    q_only = q[q["portfolio"] != "Benchmark_EW"].copy()
    bm_cum = float(q.loc[q["portfolio"] == "Benchmark_EW", "cum_return_gross_pct"].iloc[0])

    spread_m = qm["spread_q1_q5_pct"].mean()
    from scipy import stats
    t_st, p_vl = stats.ttest_1samp(qm["spread_q1_q5_pct"], 0.0)

    labels = ["Q1\nLowest Risk", "Q2", "Q3", "Q4", "Q5\nHighest Risk"]
    bar_colors = [ACCENT, "#60A5FA", GREY_LIGHT, "#FCA5A5", CRIMSON]

    fig, ax = plt.subplots(figsize=(9.8, 4.6))
    bars = ax.bar(labels, q_only["cum_return_gross_pct"], color=bar_colors, width=0.58, zorder=3)
    ax.axhline(0.0, color=INK, linewidth=0.8, zorder=2)
    ax.axhline(bm_cum, color=TEAL, linestyle="--", linewidth=1.3, zorder=2,
               label=f"Equal-Weighted Universe Benchmark ({bm_cum:+.2f}%)")

    for bar, (_, row) in zip(bars, q_only.iterrows()):
        h = bar.get_height()
        va = "bottom" if h >= 0 else "top"
        offset = 0.65 if h >= 0 else -0.65
        ax.text(bar.get_x() + bar.get_width() / 2, h + offset,
                f"{h:+.2f}%\n({row['avg_monthly_return_pct']:+.2f}%/mo)",
                ha="center", va=va, fontsize=8.0, color=INK, fontweight="bold",
                bbox=dict(facecolor="#FFFFFF", edgecolor="none", pad=1.0, alpha=0.88),
                zorder=5)

    ax.text(0.98, 0.94,
            f"Long-Short Spread (Q1 − Q5)\n{spread_m:+.2f}% / month  (t = {t_st:.2f}, p = {p_vl:.4f})",
            transform=ax.transAxes, ha="right", va="top", fontsize=8.4, color=INK,
            bbox=dict(boxstyle="round,pad=0.4", facecolor=SLATE_SOFT, edgecolor=ACCENT, linewidth=0.8))

    ymin = min(q_only["cum_return_gross_pct"].min() - 4.5, -5)
    ymax = max(q_only["cum_return_gross_pct"].max() + 5.0, bm_cum + 5.0)
    ax.set_ylim(ymin, ymax)
    ax.set_ylabel("2023 cumulative return (%, gross)")
    ax.legend(loc="lower left", fontsize=8.4)
    clean_ax(ax, "y")

    add_title(
        fig,
        "Returns Decline Monotonically Across Predicted Severe-Risk Quintiles in 2023",
        "Monthly equal-weighted portfolios sorted by out-of-sample P(Severe Risk); full year 2023 (N = 37,231 stock-months)",
        x=0.075, y_title=0.985, y_sub=0.93,
    )
    fig.subplots_adjust(left=0.08, right=0.97, top=0.83, bottom=0.14)
    fig.savefig(os.path.join(FIG_DIR, "fig6_quintile_monotonicity.png"), dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig7_cumulative_backtest_2023():
    qm = pd.read_csv(os.path.join(DATA_DIR, "quintile_monthly_2023.csv"))
    bm = pd.read_csv(os.path.join(DATA_DIR, "backtest_2023_monthly_performance.csv"))

    # Prepend Dec 2022 = 0% origin
    dates = ["2022-12"] + [d[:7] for d in qm["date"]]
    x = np.arange(len(dates))

    series = [
        ("Q1 Lowest Risk (Gross)", [0.0] + qm["q1_cum_gross_pct"].tolist(), ACCENT, "-", 2.2),
        ("Q1 Lowest Risk (Net 20bps)", [0.0] + qm["q1_cum_net_pct"].tolist(), ACCENT, "--", 1.5),
        ("Opportunity Quad. (Net)", [0.0] + bm["strategy_net_cum"].tolist(), TEAL, "-", 1.9),
        ("EW Universe Benchmark", [0.0] + qm["benchmark_cum_pct"].tolist(), GREY_MID, "-.", 1.5),
        ("Q5 Highest Risk", [0.0] + qm["q5_cum_gross_pct"].tolist(), CRIMSON, "-", 1.9),
    ]

    fig, ax = plt.subplots(figsize=(11.2, 4.9))
    ax.axhline(0.0, color=GRID, linewidth=1.0, zorder=0)

    # Smart offset for direct end labels to prevent overlaps
    end_vals = sorted([(vals[-1], lbl, col) for lbl, vals, col, _, _ in series], key=lambda t: t[0])
    min_gap = 1.65
    adj_y = {}
    prev_y = None
    for val, lbl, _ in end_vals:
        y_pos = val if prev_y is None or val - prev_y >= min_gap else prev_y + min_gap
        adj_y[lbl] = y_pos
        prev_y = y_pos

    for lbl, vals, col, ls, lw in series:
        ax.plot(x, vals, color=col, linestyle=ls, linewidth=lw, label=lbl, zorder=3)
        ax.scatter([x[-1]], [vals[-1]], color=col, s=22, zorder=4)
        ax.text(x[-1] + 0.18, adj_y[lbl], f"{vals[-1]:+.2f}%  {lbl}",
                va="center", ha="left", fontsize=7.6, color=col, fontweight="bold")

    tick_labels = ["Dec\n22"] + [pd.to_datetime(d).strftime("%b\n23") for d in qm["date"]]
    ax.set_xticks(x)
    ax.set_xticklabels(tick_labels, fontsize=7.8, color=INK_2)
    ax.set_xlim(-0.2, len(dates) + 4.0)
    ax.set_ylabel("Cumulative return (%)")
    ax.legend(
        loc="lower left", bbox_to_anchor=(0.0, 1.01),
        ncol=3, fontsize=7.8, frameon=False,
    )
    clean_ax(ax, "y")

    add_title(
        fig,
        "Endogenous Low-Risk Portfolios Compound Gains While High-Risk Stocks Draw Down in 2023",
        "Monthly rebalanced out-of-sample strategies; transaction costs modeled at 20 bps round-trip per month",
        x=0.07, y_title=0.985, y_sub=0.93,
    )
    fig.subplots_adjust(left=0.07, right=0.97, top=0.77, bottom=0.13)
    fig.savefig(os.path.join(FIG_DIR, "fig7_cumulative_backtest_2023.png"), dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig8_behavioral_frontier_2023():
    pts = pd.read_parquet(os.path.join(DATA_DIR, "dashboard_points.parquet"))
    exp = pd.read_csv(os.path.join(DATA_DIR, "expected_return_2023.csv"))
    q_sum = pd.read_csv(os.path.join(DATA_DIR, "backtest_2023_quadrant_summary.csv")).set_index("quadrant")

    pts["date_str"] = pd.to_datetime(pts["date"]).dt.strftime("%Y-%m-%d")
    exp["date_str"] = pd.to_datetime(exp["date"]).dt.strftime("%Y-%m-%d")
    pts["stkcd_str"] = pts["stkcd"].astype(str)
    exp["stkcd_str"] = exp["Stkcd"].astype(str)

    m = pd.merge(pts, exp[["stkcd_str", "date_str", "expected_return_z"]], on=["stkcd_str", "date_str"], how="inner")
    m["risk_z"] = m.groupby("date_str")["prob_class_4"].transform(
        lambda s: (s - s.mean()) / s.std() if s.std() > 0 else 0.0
    )

    # Clean viewport filter (avoids artificial pile-up at plot corners)
    in_bounds = m["risk_z"].between(-2.6, 3.0) & m["expected_return_z"].between(-3.0, 2.6)
    rx = m.loc[in_bounds, "risk_z"].to_numpy()
    ey = m.loc[in_bounds, "expected_return_z"].to_numpy()

    fig, ax = plt.subplots(figsize=(9.6, 5.2))
    hb = ax.hexbin(rx, ey, gridsize=48, cmap="Blues", bins="log", mincnt=2, linewidths=0.15, edgecolors="#FFFFFF", zorder=1)
    cb = fig.colorbar(hb, ax=ax, fraction=0.036, pad=0.02)
    cb.set_label("Stock-month density (log scale)", fontsize=8.3, color=INK_2)
    cb.ax.tick_params(labelsize=7.5, colors=MUTED)

    ax.axvline(0.0, color=INK, linestyle="--", linewidth=0.9, zorder=2)
    ax.axhline(0.0, color=INK, linestyle="--", linewidth=0.9, zorder=2)

    quad_boxes = [
        (-2.45, 2.40, "left", "top", "Opportunity", ACCENT),
        (2.85, 2.40, "right", "top", "Speculative", AMBER),
        (-2.45, -2.80, "left", "bottom", "Defensive", TEAL),
        (2.85, -2.80, "right", "bottom", "Avoid", CRIMSON),
    ]
    for qx, qy, ha, va, qname, qcol in quad_boxes:
        r = q_sum.loc[qname]
        ax.text(
            qx, qy,
            f"{qname}\nAvg {r['avg_monthly_return_pct']:+.2f}%/mo  |  Cum {r['cum_return_2023_pct']:+.2f}%\nn = {int(r['total_signals_count']):,}",
            ha=ha, va=va, fontsize=8.1, color=qcol, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.38", facecolor="#FFFFFF", edgecolor=qcol, alpha=0.92, linewidth=0.9),
            zorder=4,
        )

    ax.set_xlabel("Predicted severe-risk z-score  (standardized P(Severe Risk))")
    ax.set_ylabel("Endogenous expected return z-score  (E[R] from training means)")
    ax.set_xlim(-2.6, 3.0)
    ax.set_ylim(-3.0, 2.6)
    clean_ax(ax, None)

    add_title(
        fig,
        "2023 Endogenous Risk-Return Topology Separates Outperforming and Crash-Prone Quadrants",
        "Cross-sectional monthly z-scores across 37,231 out-of-sample stock-months; zero external forecast inputs",
        x=0.075, y_title=0.985, y_sub=0.93,
    )
    fig.subplots_adjust(left=0.08, right=0.96, top=0.84, bottom=0.12)
    fig.savefig(os.path.join(FIG_DIR, "fig8_behavioral_frontier_2023.png"), dpi=300, bbox_inches="tight")
    fig.savefig(os.path.join(DATA_DIR, "behavioral_efficient_frontier.png"), dpi=180, bbox_inches="tight")
    plt.close(fig)


def main():
    apply_style()
    builders = [
        ("fig1_sample_and_classes", fig1_sample_and_classes),
        ("fig2_walkforward_comparison", fig2_walkforward_comparison),
        ("fig3_ablation_study", fig3_ablation_study),
        ("fig4_confusion_and_calibration", fig4_confusion_and_calibration),
        ("fig5_shap_global_importance", fig5_shap_global_importance),
        ("fig6_quintile_monotonicity", fig6_quintile_monotonicity),
        ("fig7_cumulative_backtest_2023", fig7_cumulative_backtest_2023),
        ("fig8_behavioral_frontier_2023", fig8_behavioral_frontier_2023),
    ]
    for name, fn in builders:
        fn()
        print(f"  Generated {name}.png")
    print(f"All 8 report figures saved to {FIG_DIR}")


if __name__ == "__main__":
    main()
