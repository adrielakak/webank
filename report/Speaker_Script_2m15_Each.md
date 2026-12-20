# Speaking Guide - Team Adastra (2 min 15 sec per Presenter, ~9:00 Total)

> **Final Presenter Order (shown on Slide 1):**
> 1. **Adriel Kourlate** — Opening (Slides 1–2) & Closing (Slides 13–14) (`~2m15` total)
> 2. **Khushi Mistry** — Part 01: The Data & Problem (Slides 3–5) (`~2m15`)
> 3. **Aadithyan Sajith Kumar** — Part 02: Discipline & Model (Slides 6–9) (`~2m15`)
> 4. **Dong Zixuan** — Part 03: Explainability & Proof (Slides 10–12) (`~2m15`)
>
> **Pacing target:** ~125–135 spoken words per minute (~285–300 words per speaker). Slide 15 (Sources) stays up during Q&A.

---

## 1. Adriel Kourlate — Opening (Slides 1–2, `~1m05`)

### Slide 1 — Cover (`~25 sec`)
Good afternoon Professor Sak and everyone. We are Team Adastra: I am Adriel Kourlate, presenting alongside Khushi Mistry, Aadithyan Sajith Kumar, and Dong Zixuan. I will open with our core research question and return at the end for our conclusions, while my teammates walk you through the data, the modeling discipline, and the empirical results. Our central idea is simple: in the Chinese stock market, trying to guess tomorrow's exact stock price mostly chases noise, whereas spotting major crashes early protects real money.

### Slide 2 — Our Question (`~40 sec`)
Exact price guesses chase noise. Crash odds protect money when markets fall. Individual retail investors generate most of the daily trading volume in China A-shares, while banks and wealth platforms must classify every stock into five regulatory risk tiers. So instead of building fragile point-return forecasts, we ask three concrete questions: first, can we test 18 years of real stock data without ever peeking into the future? Second, what warns of a crash beyond standard financial reports? And third, does avoiding crash-prone stocks actually pay off in a blind real-world test? I will now hand over to Khushi for Part 1.

---

## 2. Khushi Mistry — Part 01: The Data & Problem (Slides 3–5, `~2m15`)

### Slide 3 — Section 01: The Data & Problem (`~15 sec`)
Thank you, Adriel. Let us start with the first question: why should we predict crashes instead of trying to predict exact monthly gains? As we will see, monthly price swings in Chinese stocks are fourteen times larger than average gains.

### Slide 4 — Eighteen Years of Real Chinese Stock Data (`~1m00`)
*[Point to the bar chart]* To study this rigorously, we built our panel from 18 years of real institutional Chinese stock records, with zero toy datasets or Kaggle shortcuts. We merge four academic sources: CSMAR official monthly stock returns, Jensen-Kelly-Pedersen company financial health metrics, Tversky-Kahneman investor psychology scores, and Chinese financial news summaries. After removing 2,058 missing return records and 3,933 partial January 2024 rows so every year is complete, we keep 297,577 clean monthly stock records covering 4,341 unique companies. You can see how active market coverage grows steadily from an average of 913 stocks per month in 2007 to 3,103 stocks per month in 2023. Crucially, we train strictly on 2006 to 2022, which is 87 percent of the panel, and lock all of 2023 away as a blind final exam of 37,231 unseen records.

### Slide 5 — Price Swings Are 14x Larger Than Average Gains (`~1m00`)
*[Point to the 5 risk rows]* Here is why exact price forecasting breaks down. In a typical month, a Chinese stock swings by 15.4 percent, while the average monthly gain is only 1.1 percent: fourteen times more volatility than steady return. Instead of fighting that noise with point regression, we align directly with China's official CSRC five-tier investor risk scale and estimate the probability of each stock landing in five clear zones. At the top, R1 No Risk covers gains of plus 5 percent or more, averaging plus 17.0 percent. At the bottom, R4 High Risk covers sharp drops of minus 5 to minus 10 percent, and R5 Severe Crash covers drops worse than minus 10 percent. Historically, almost one in five monthly records, 19.3 percent, falls into that severe crash zone, losing 17.7 percent on average. Now Aadithyan will explain how we build a model that cannot cheat.

---

## 3. Aadithyan Sajith Kumar — Part 02: Discipline & Model (Slides 6–9, `~2m15`)

### Slide 6 — Section 02: Discipline & Model (`~10 sec`)
Thank you, Khushi. In Part 2, I will walk through how we build a model that cannot cheat, using five strict time rules, three types of clues, and four models tested fairly.

### Slide 7 — Five Rules Stop the Model From Peeking Ahead (`~40 sec`)
*[Follow the timeline left to right]* In financial machine learning, even small accidental leaks of future data can make a weak strategy look brilliant on paper. We enforce five strict walls. First, real reporting delays: four months for quarterly filings and six months for annual reports. Second, peer comparisons always use the previous month only. Third, extreme financial ratios are capped using past years' limits only. Fourth, news summaries are rebuilt inside each expanding year from past articles only. And fifth, all 37,231 records of 2023 remain completely untouched until the final test. Zero shortcuts: 100 percent of our risk scores come from our own clean pipeline.

### Slide 8 — Three Types of Clues Feed Four AI Models (`~35 sec`)
Here is the full system in one view. Every stock enters each month with 110 clues: 90 financial health metrics, 10 crowd-behavior clues capturing peer spillovers and downside panic, and 10 fresh news surprises, where we filter out over 96 percent of overlap with old financial facts so news captures genuine surprises only. We rehearse four models year by year from 2012 to 2022: Logistic Regression, Random Forest, and two versions of LightGBM. Out come five calibrated risk probabilities plus clear explanations.

### Slide 9 — Decision Trees Win; Standard LightGBM Leads 2023 (`~50 sec`)
*[Point to top bars]* On the blind 2023 exam, decision-tree models beat the linear baseline by a wide margin. Standard unweighted LightGBM wins overall: it delivers the most accurate crash probabilities, with the lowest error score of 1.555, and the highest return on the safest 20 percent of stocks at plus 9.97 percent after 0.2 percent monthly trading fees. Reweighted LightGBM creates too many false alarms and hurts probability accuracy at 1.591. *[Point to bottom bars]* Testing our clue groups separately reveals a clear split: crowd behavior delivers the biggest return boost at plus 10.86 percent, raw unfiltered news adds noise and pulls return down to plus 9.49 percent, while adding filtered news surprises gives the best probability accuracy overall at 1.555. Next, Zixuan will show what drives every alert and whether it protects real money.

---

## 4. Dong Zixuan — Part 03: Explainability & Proof (Slides 10–12, `~2m15`)

### Slide 10 — Section 03: Explainability & Proof (`~10 sec`)
Thank you, Aadithyan. In Part 3, we ask the two questions that matter most to real investors: can the model explain every warning clearly, and does it protect real money out of sample?

### Slide 11 — Big Swings, Hard-to-Sell Shares, and Peers Drive Alerts (`~1m00`)
*[Point to the left bars]* To open the black box, we computed exact multiclass TreeSHAP across all 37,231 unseen 2023 cases. To be completely transparent, Company Age ranks first at 1.205, which mixes real higher crash risk among newly listed IPO firms with a calendar time trend in an expanding panel, so we highlight it above the bars to keep ranks two through seven easy to compare. Big 1-year price swings, hard-to-trade zero-volume days, 1-month swings, and lottery-style jumps dominate the alerts, and similar-price peer stocks rank sixth overall, confirming behavioral spillover effects. *[Point right]* Two real December 2023 stocks show how readable this is: stock 000628 was flagged with 75.7 percent crash odds due to three-month hype, hard-to-trade shares, and lottery jumps, and it crashed minus 15.5 percent. Meanwhile, established stock 000409 was rated 62.4 percent safe on steady prices and calm news, and gained plus 17.7 percent.

### Slide 12 — Sorting by Crash Risk Builds a +21% Return Staircase (`~1m05`)
*[Point to the diverging bars]* Finally, every month in 2023, we sort all testable Chinese stocks into five equal groups from lowest to highest predicted crash risk. The result is a clean, monotonic staircase: Group 1, the safest 20 percent, earns plus 12.6 percent before fees, or plus 9.97 percent net after 0.2 percent monthly trading fees, stepping smoothly down across Group 2, Group 3, and Group 4 to Group 5, the riskiest 20 percent, at minus 8.4 percent. That is a 21-point performance gap, and the worst temporary drop is cut in half, from minus 15.2 percent down to minus 6.8 percent. On the right, our crash detection AUC reaches 0.68 versus 0.50 for a random guess. Two candid notes: we benchmark fairly against all testable Chinese stocks at plus 2.66 percent rather than CSI 300 at minus 11.38 percent, and because 2023 covers 12 months, the spread t-stat is 1.28, promising directional evidence that warrants multi-year testing. Back to Adriel for our closing takeaways.

---

## 1. Adriel Kourlate — Closing (Slides 13–14, `~1m10`)

### Slide 13 — Three Takeaways, One Transparent Approach (`~50 sec`)
Thank you, Zixuan. To wrap up, three practical takeaways anchor our entire study. First, skip the worst: simply avoiding the riskiest 20 percent of stocks, which fell minus 8.4 percent in 2023, protects investor wealth far more reliably than trying to chase hot winners. Second, warn early using odds: banks and wealth platforms should trigger clear investor suitability alerts whenever crash odds pass 15 percent, instead of relying on rigid yes-or-no labels. Third, stay honest and test further: our 2023 results are encouraging, but one 12-month window is short, so our next steps are running an 11-year significance test, removing company-age bias, and modeling China's daily price limits and trading rules.

### Slide 14 — Closing Statement (`~20 sec`)
Ultimately, you do not need to guess tomorrow's exact price to protect investors. Spot the crash zone early, and explain every warning clearly. Across nearly 300,000 monthly stock records, with zero future peeking and clear explanations, that is what Team Adastra delivers. Thank you for listening, and we are happy to take your questions.
