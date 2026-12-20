# AI Use Process Note - Team Adastra

This short note accompanies our **unedited, complete AI conversation transcripts** submitted in accordance with Appendix C (AI Use Disclosure and Verification). It summarizes how Team Adastra designed, ran, and verified the project independently while using AI tools for engineering audit, debugging, and editorial polish.

## 1. Human Decisions and Project Ownership
- **Problem formulation (September to October 2026):** Following Prof. Halis Sak's guidance, the team framed the problem around 5-class CSRC investor-suitability risk tiers (R1 to R5) rather than point-return regression, prioritizing tail-risk protection and interpretability for retail investors.
- **Data sourcing, confidentiality, and local execution:** All raw institutional datasets (CSMAR monthly returns, JKP factor panel, Tversky-Kahneman prospect values, and pre-2023 Chinese financial news embeddings) remained strictly local on our machine. In particular, the original 2 GB raw news-embeddings parquet file (`China_Ashares_FC_and_NewsEmbedding.parquet`) had already been deleted locally prior to these AI sessions and was never opened, viewed, or uploaded to any AI service. Only local Python scripts read the remaining files in `teacher data/`, and only high-level metadata (file names, shapes, and aggregated script outputs) was ever shared, never raw proprietary rows or embeddings.
- **Critical audit and methodological corrections (December 2026):** The team audited the earlier prototype for potential look-ahead leakage and removed legacy external forecast files, enforcing strict temporal separation: 4- and 6-month accounting lags, `t-1` lagged peer rewards, fold-only `[-5, 5]` outlier capping, pre-2023 news PCA, and expanding-window Ridge orthogonalization (`alpha = 1,000`) refitted inside each fold.
- **Communication choices:** After reviewing the generated slides, the team deliberately simplified technical terminology on the slides and speaking guide so non-specialist audience members could follow the argument without sacrificing numerical accuracy, and inspected the PDF outputs visually (catching and fixing a LibreOffice font-substitution artifact by exporting natively via Keynote).

## 2. How AI Tools Were Used (and Verified)
- **Code review and scripting:** Used to audit leakage paths, implement reproducible training/backtesting/plotting scripts (`code/01` to `code/04`), and automate Quarto/Typst and PowerPoint layout generation.
- **Writing and editing:** Used to tighten structure, check APA 7th citation formatting against the original course papers, and simplify slide phrasing.
- **Independent verification:** Every reported statistic, table, and chart in the report and slides was computed locally by our Python scripts from `dashboard_data/` and cross-checked across all deliverables (297,577 stock-months, 4,341 firms, 2023 blind holdout of 37,231 stock-months, Q1 net return +9.97%, Log-Loss 1.555, Severe-Risk AUC 0.68, and candid 12-month spread significance `t = 1.28`, `p = 0.23`).

## 3. Attached Unedited Transcripts
Complete, unedited conversation logs for every material AI thread are included alongside this note without alteration.
