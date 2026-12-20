# Adastra

**Explainable Five-Class Tail-Risk Prediction for China A-Shares (2006 to 2023)**  
Business Analytics Group Project | Prof. Halis Sak | Team Adastra  
Adriel Kourlate, Khushi Mistry, Dong Zixuan, Aadithyan Sajith Kumar

---

## Overview

In China A-shares, monthly stock volatility (15.4%) is roughly fourteen times larger than the average monthly return (+1.1%), making point-return regression noisy and unstable. **Adastra** reframes the task as **calibrated five-class risk probability estimation** aligned with China Securities Regulatory Commission (CSRC) investor-suitability tiers (R1 No Risk through R5 Severe Crash), paired with exact multiclass **TreeSHAP** explanations.

The modeling pipeline combines three empirical signal families across **297,577 clean stock-month observations** covering **4,341 unique China A-share firms** (February 2006 to December 2023):

1. **Firm Fundamentals (90 features):** Global Factor Data accounting and market characteristics (Jensen, Kelly, & Pedersen, 2023; Sak, Huang, & Chng, 2024), enforcing 4-month quarterly and 6-month annual reporting lags.
2. **Behavioral Spillovers & Downside Panic (10 features):** Prospect Theory value scores (Tversky & Kahneman, 1992; Barberis et al., 2016) and leave-one-out `k = 100` nearest peer returns by TK value and nominal price (Liu et al., 2026), strictly lagged by one month (`t - 1`).
3. **Orthogonalized Financial News Shocks (10 features):** Pre-2023 Chinese financial news embeddings compressed via `IncrementalPCA`, purged of fundamental overlap via standardized, `[-5, 5]`-winsorized multi-target Ridge regression (`alpha = 1,000`) refitted inside every expanding walk-forward fold (Didisheim et al., 2026).

---

## Data Confidentiality Notice

Due to licensing agreements covering institutional data (CSMAR, JKP), **raw proprietary datasets are excluded from this repository** via `.gitignore`.

- All reported metrics, tables, figures, and case studies were computed locally from the real institutional panel in a strictly leak-free, 100% endogenous Python pipeline.
- To allow full public auditing of the backend and web application without raw data, the repository includes a synthetic fallback generator (`synthetic_fallback.py`) and a static 2023 demo snapshot (`frontend/public/demo-data/`).

---

## Key Out-of-Sample Results (Blind 2023 Holdout, N = 37,231)

Models were tuned chronologically on 2018 to 2021 (validated on 2022), evaluated across 11 expanding walk-forward folds (2012 to 2022), and scored once on the untouched 2023 holdout.

### Model Comparison (2023 Holdout)

| Model | Log-Loss | Severe-Risk ROC-AUC | Q1 Safest Net Return (20 bps/mo) |
| :--- | ---: | ---: | ---: |
| **LightGBM (Unweighted)** | **1.5550** | 0.6804 | **+9.97%** |
| LightGBM (Balanced) | 1.5914 | **0.6842** | +9.75% |
| Random Forest | 1.5806 | 0.6812 | +6.75% |
| Logistic Regression | 1.5683 | 0.6699 | +4.85% |

### 2023 Portfolio Screening (Unweighted LightGBM)

| Portfolio | Avg. Monthly | Cumulative Gross | Cumulative Net (20 bps/mo) | Max Drawdown |
| :--- | ---: | ---: | ---: | ---: |
| **Q1 (Lowest Predicted Crash Risk)** | **+1.10%** | **+12.62%** | **+9.97%** | **-6.80%** |
| Q5 (Highest Predicted Crash Risk) | -0.67% | -8.36% | -10.55% | -15.16% |
| Equal-Weighted Investable Benchmark | +0.30% | +2.66% | +2.66% | -10.91% |

- **Benchmark transparency:** Evaluated against the equal-weighted investable A-share universe (+2.66% in 2023), not the capitalization-weighted CSI 300 index (-11.38%).
- **Statistical caveat:** While 2023 returns decrease strictly monotonically from Q1 (+12.62%) to Q5 (-8.36%) with a ~21-point cumulative spread, a single 12-month test window provides low statistical power (`t = 1.28`, `p = 0.226`). We treat 2023 as directional risk-sorting evidence pending multi-year Newey-West testing.

---

## Deliverables

- **Academic Report (28 pages, Quarto + Typst):** [`report/Adastra_Business_Analytics_Report.pdf`](report/Adastra_Business_Analytics_Report.pdf) ([source `.qmd`](report/Adastra_Business_Analytics_Report.qmd))
- **Presentation Deck (15 slides):** [`report/Adastra_Presentation.pptx`](report/Adastra_Presentation.pptx) | [`report/Adastra_Presentation.pdf`](report/Adastra_Presentation.pdf)
- **Speaking Guide (~9 min total):** [`report/Speaker_Script_2m15_Each.md`](report/Speaker_Script_2m15_Each.md)
- **Clean Reproducible Pipeline Scripts:** [`report/code/`](report/code/) (`01_pca_embeddings.py`, `02_ml_pipeline_v5.py`, `03_backtest_2023.py`, `04_generate_report_figures.py`)
- **AI Use Process Note:** [`report/README_AI_Process.md`](report/README_AI_Process.md)

---

## Repository Structure

```text
webank/
├── README.md                              # Project overview and quickstart
├── start.sh                               # Launch FastAPI backend + Vite frontend
├── requirements.txt                       # Python dependencies
├── synthetic_fallback.py                  # Synthetic dataset generator for public testing
├── ml_pipeline/                           # Full ML pipeline (PCA + walk-forward LightGBM)
│   ├── pca_embeddings.py
│   └── ml_pipeline_v5.py
├── backtest_2023.py                       # 2023 quintile and quadrant backtest script
├── backend/                               # FastAPI API, CSRC compliance, advisory, TreeSHAP XAI
├── frontend/                              # React + Vite + Tailwind interactive web cockpit
├── report/                                # Quarto report, slides, speaker guide, figures, clean code
├── scripts/                               # Presentation builder, figure generator, static demo exporter
├── dashboard_data/                        # Verified metrics, model outputs, and case studies
└── tests/                                 # Automated backend unit & integration test suite (21/21)
```

---

## Quickstart

### 1. Run Backend + Frontend Locally
```bash
pip install -r requirements.txt
cd frontend && npm install && cd ..
./start.sh
```
- Backend API: `http://localhost:8000` (`http://localhost:8000/docs`)
- Frontend Cockpit: `http://localhost:5173` (also works statically without the backend via precomputed 2023 demo snapshots)

### 2. Run Automated Tests
```bash
python3 tests/run_tests.py
```

### 3. Rebuild Report & Slides
```bash
# Recompile Quarto academic report
cd report && quarto render Adastra_Business_Analytics_Report.qmd && cd ..

# Regenerate 15-slide PowerPoint deck
python3 scripts/build_presentation.py
```

---

## Team & Supervision

- **Team Adastra:** Adriel Kourlate, Khushi Mistry, Dong Zixuan, Aadithyan Sajith Kumar
- **Academic Supervision:** Prof. Halis Sak
- **License:** MIT
