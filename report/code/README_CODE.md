# Reproducible Source Code Archive: Team Adastra

Business Analytics Group Project · *Predicting Equity Tail Risk in China A-Shares (2006–2023)*  
**Authors:** Adriel Kourlate · Khushi Mistry · Dong Zixuan · Aadithyan Sajith Kumar  
**Instructor:** Prof. Halis Sak

## Files Included

| Script | Role in Pipeline |
|---|---|
| `01_pca_embeddings.py` | Streaming `IncrementalPCA` compression (1,024-d → 30-d, fitted strictly on `date < 2023`, `batch_size = 20,000`). Requires the raw 2.1 GB news archive (excluded for storage/licensing; output `embeddings_pca.parquet` is preserved). |
| `02_ml_pipeline_v5.py` | Main leak-free, 100% endogenous pipeline: data hygiene, $k=100$ lagged TK & Price peer rewards, training-only feature selection, winsorized `[-5, 5]` Standardized Ridge news shocks ($\alpha = 1{,}000$, refitted per expanding fold), Optuna TPE tuning, 4-model Walk-Forward (2012–2022), 2023 holdout comparison, 4-way feature ablation, exact multiclass TreeSHAP + 2 case studies, and endogenous 2023 backtests. |
| `03_backtest_2023.py` | Standalone verification script printing exact 2023 Tail-Risk Quintiles (Q1–Q5) and 2D Risk-Return Quadrants with two-sided $t$-tests. |
| `04_generate_report_figures.py` | Generates all 8 publication-grade 300 DPI PNG figures in `../figures/` from `dashboard_data/`. |

## Execution (from repository root)

```bash
# Optional (if raw 2.1 GB embedding archive is available locally):
python3 report/code/01_pca_embeddings.py

# Full leak-free pipeline & outputs in dashboard_data/
python3 ml_pipeline/ml_pipeline_v5.py

# Independent backtest verification printout
python3 backtest_2023.py

# Regenerate all 8 report figures at 300 DPI
python3 scripts/generate_report_figures.py

# Recompile Quarto Typst PDF report
quarto render report/Adastra_Business_Analytics_Report.qmd --to typst
```

## Key Python Dependencies

`python>=3.10`, `pandas`, `numpy`, `pyarrow`, `scikit-learn`, `lightgbm`, `optuna`, `scipy`, `matplotlib`.
