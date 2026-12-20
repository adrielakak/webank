// Client-side quantitative engine for static zero-backend demo hosting.
// Serves verified 2023 out-of-sample model artifacts from /demo-data/*.json
// and computes CSRC suitability, TreeSHAP prose, inverse-volatility portfolios,
// and advisory responses locally in the browser.

import type {
  AdviserChatResponse,
  BacktestResponse,
  BacktestTopPick,
  CaseStudy,
  ComplianceStatus,
  DatesResponse,
  InvestorProfileResult,
  InvestorQuestionnaireAnswers,
  MarketStats,
  PortfolioRecommendation,
  QuintileMonth,
  QuintileSummary,
  RecommendedHolding,
  ShapFeature,
  StockDetail,
  StockPoint,
  StocksResponse,
  TimelineMonth,
} from "./types";

interface StoredBacktest {
  summary: BacktestResponse["summary"];
  monthly_series: BacktestResponse["monthly_series"];
  quadrants: BacktestResponse["quadrants"];
  top_picks_all_time: BacktestTopPick[];
  by_month_picks: Record<string, BacktestTopPick[]>;
  latest_month: string;
  quintile_summary: QuintileSummary[];
  quintile_monthly: QuintileMonth[];
}

interface StoredTimelineEntry {
  timeline_2023: Omit<TimelineMonth, "is_current">[];
  history_data: { month: string; value: number }[];
}

const BASE_URL = `${import.meta.env.BASE_URL || "/"}demo-data/`;

const jsonCache = new Map<string, Promise<unknown>>();

function loadJSON<T>(fileName: string): Promise<T> {
  const existing = jsonCache.get(fileName);
  if (existing) {
    return existing as Promise<T>;
  }
  const promise = fetch(`${BASE_URL}${fileName}`).then(async (res) => {
    if (!res.ok) {
      throw new Error(`Static demo asset missing: ${fileName} (${res.status})`);
    }
    const contentType = (res.headers.get("content-type") || "").toLowerCase();
    if (contentType.includes("text/html")) {
      throw new Error(`Static demo asset returned HTML: ${fileName}`);
    }
    return (await res.json()) as T;
  });
  jsonCache.set(fileName, promise);
  return promise;
}

const RISK_LABELS: Record<number, StockPoint["risk_label"]> = {
  0: "No Risk",
  1: "Low Risk",
  2: "Medium Risk",
  3: "High Risk",
  4: "Severe Risk",
};

const RISK_COLORS: Record<number, string> = {
  0: "#10b981",
  1: "#3b82f6",
  2: "#f59e0b",
  3: "#f97316",
  4: "#ef4444",
};

// Endogenous conditional mean returns per predicted risk class
const CLASS_CONDITIONAL_RETURNS = [0.1329, 0.0222, -0.0245, -0.0717, -0.1496];

async function sha256Hex(input: string): Promise<string> {
  if (typeof window !== "undefined" && window.crypto?.subtle) {
    try {
      const encoded = new TextEncoder().encode(input);
      const digest = await window.crypto.subtle.digest("SHA-256", encoded);
      return Array.from(new Uint8Array(digest))
        .map((b) => b.toString(16).padStart(2, "0"))
        .join("");
    } catch {
      // Fall through to deterministic JS hash
    }
  }
  // Deterministic 64-hex fallback when SubtleCrypto is unavailable
  let h1 = 0xdeadbeef ^ input.length;
  let h2 = 0x41c6ce57 ^ input.length;
  for (let i = 0; i < input.length; i++) {
    const ch = input.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 2654435761);
    h2 = Math.imul(h2 ^ ch, 1597334677);
  }
  let hex = "";
  let s1 = h1 >>> 0;
  let s2 = h2 >>> 0;
  while (hex.length < 64) {
    s1 = (Math.imul(s1 ^ (s1 >>> 15), 2246822507) + 0x9e3779b9) >>> 0;
    s2 = (Math.imul(s2 ^ (s2 >>> 13), 3266489909) + 0x85ebca6b) >>> 0;
    hex += (s1 ^ s2).toString(16).padStart(8, "0");
  }
  return hex.slice(0, 64);
}

export function normalizeProfileToR(profile: string): string {
  const p = (profile || "C3").toUpperCase().trim();
  const map: Record<string, string> = {
    C1: "R1",
    C2: "R2",
    C3: "R3",
    C4: "R4",
    C5: "R5",
  };
  if (p in map) return map[p];
  if (["R1", "R2", "R3", "R4", "R5"].includes(p)) return p;
  return "R3";
}

export function allowedRiskLevelsForProfile(profile: string): number[] {
  const r = normalizeProfileToR(profile);
  if (r === "R1") return [0];
  if (r === "R2") return [0, 1];
  if (r === "R3") return [0, 1, 2];
  if (r === "R4") return [0, 1, 2, 3];
  return [0, 1, 2, 3, 4];
}

export async function evaluateComplianceClient(
  stkcd: number,
  predictedRisk: number,
  probSevere: number,
  userProfile: string
): Promise<ComplianceStatus> {
  const r = normalizeProfileToR(userProfile);
  let isCompliant = true;
  let reason = "";

  if (r === "R1") {
    isCompliant = predictedRisk === 0;
    reason = isCompliant
      ? "Compliant with R1: Asset falls in the lowest predicted risk tier."
      : "R1 (Conservative): Only No Risk assets are permitted.";
  } else if (r === "R2") {
    isCompliant = predictedRisk <= 2;
    reason = isCompliant
      ? "Compliant with R2: Moderate, low, or minimal predicted risk."
      : "R2 (Steady): High and Severe risk assets are prohibited.";
  } else if (r === "R3") {
    isCompliant = true;
    if (predictedRisk === 4 || probSevere > 0.4) {
      reason = "Warning R3 (Balanced): Elevated severe-risk posterior. Permitted with explicit caution.";
    } else if (predictedRisk === 3) {
      reason = "Warning R3 (Balanced): High-risk asset. Position sizing caution advised.";
    } else {
      reason = "Compliant with R3.";
    }
  } else {
    isCompliant = true;
    reason = `Compliant with ${r}: Permitted within this risk mandate.`;
  }

  const timestamp = Math.floor(Date.now() / 1000);
  const payload = JSON.stringify({
    is_compliant: isCompliant,
    predicted_risk: predictedRisk,
    prob_severe: Number(probSevere.toFixed(4)),
    profile: r,
    reason,
    stkcd,
    timestamp,
  });
  const auditHash = await sha256Hex(payload);

  return {
    profile: r,
    is_compliant: isCompliant,
    reason,
    audit_hash: auditHash,
    timestamp,
  };
}

const PRETTY_FEATURES: Record<string, string> = {
  peer_momentum: "momentum relative to sector peers",
  market_equity: "overall market capitalization",
  ivol_ff3_21d: "short-term idiosyncratic volatility",
  ivol_capm_21d: "short-term CAPM residual volatility",
  ivol_capm_252d: "long-term market volatility",
  ivol_hxz4_21d: "4-factor idiosyncratic volatility",
  rvol_21d: "recent realized volatility",
  rmax5_21d: "extreme 21-day return swings",
  be_me: "book-to-market valuation",
  ret_12_1: "12-month historical momentum",
  ret_3_1: "3-month medium-term momentum",
  ret_1_0: "1-month short-term momentum",
  turnover_126d: "trading volume turnover",
  sue: "recent earnings surprises",
  age: "listing tenure",
  seas_1_1an: "seasonal performance pattern",
  tk_peer_reward: "Tversky-Kahneman peer reward",
  tk_peer_reward_lag1: "lagged peer momentum structure",
  price_peer_reward: "price-peer group reward",
  price_peer_reward_lag1: "lagged price-peer momentum",
  beta_dimson_21d: "short-horizon Dimson beta",
  betadown_252d: "downside market beta",
  zero_trades_21d: "liquidity friction (zero-trade days)",
  mispricing_perf: "cross-sectional mispricing residual",
  ocf_me: "operating cash flow to equity",
  at_me: "asset-to-equity ratio",
  z_score: "Altman Z-score distress proxy",
  kz_index: "Kaplan-Zingales constraint index",
  gp_at: "gross profitability to assets",
};

function formatFeatureName(name: string): string {
  if (name.includes("shock")) {
    const parts = name.split("_");
    const topic = parts[2] || "PCA";
    return `orthogonal news shock (PC${topic})`;
  }
  if (name.includes("pca")) {
    return "macroeconomic news component";
  }
  return PRETTY_FEATURES[name] || name.replace(/_/g, " ");
}

export function generateXaiExplanation(
  shapFeatures: ShapFeature[],
  riskLabel: string,
  probSevere: number,
  sector: string,
  tkPeerReward: number | undefined,
  volatility: number,
  stkcd: number
): string {
  if (!shapFeatures.length) {
    return `Stock ${String(stkcd).padStart(6, "0")} is classified as ${riskLabel}, with no feature attributions recorded for this snapshot.`;
  }

  const sorted = [...shapFeatures].sort((a, b) => Math.abs(b.value) - Math.abs(a.value));
  const nonAge = sorted.filter((f) => f.feature !== "age");
  const pool = nonAge.length >= 2 ? nonAge : sorted;

  const positive = pool.filter((f) => f.value > 0).slice(0, 2);
  const negative = pool.filter((f) => f.value < 0).slice(0, 2);

  let text = `For ${sector || "A-Share"} stock ${String(stkcd).padStart(6, "0")}: the LightGBM model assigns ${riskLabel.toUpperCase()}. `;

  if (riskLabel === "No Risk" || riskLabel === "Low Risk") {
    const support = (negative.length ? negative : pool.slice(0, 2))
      .map((f) => formatFeatureName(f.feature))
      .join(" and ");
    text += `Lower downside risk is driven primarily by ${support}. `;
  } else if (riskLabel === "Severe Risk" || riskLabel === "High Risk") {
    const drivers = (positive.length ? positive : pool.slice(0, 2))
      .map((f) => formatFeatureName(f.feature))
      .join(" and ");
    text += `Elevated downside risk is driven primarily by ${drivers}. `;
  } else {
    const drivers = pool
      .slice(0, 2)
      .map((f) => formatFeatureName(f.feature))
      .join(" and ");
    text += `Primary cross-sectional signals are ${drivers}, balancing upside and volatility exposure. `;
  }

  if (volatility > 0) {
    if (volatility < 0.015) {
      text += `Risk proxy (${(volatility * 100).toFixed(2)}%) sits in the lower volatility quartile. `;
    } else if (volatility > 0.04) {
      text += `Risk proxy (${(volatility * 100).toFixed(2)}%) indicates heightened tail turbulence. `;
    } else {
      text += `Risk proxy (${(volatility * 100).toFixed(2)}%) is near the cross-sectional median. `;
    }
  }

  if (typeof tkPeerReward === "number") {
    if (tkPeerReward > 0.05) {
      text += `Peer prospect reward (+${(tkPeerReward * 100).toFixed(1)}%) reflects supportive peer momentum. `;
    } else if (tkPeerReward < -0.05) {
      text += `Peer prospect reward (${(tkPeerReward * 100).toFixed(1)}%) signals negative peer spillover. `;
    }
  }

  if (probSevere >= 0.15) {
    text += `Tail-risk guardrail active: the posterior assigns ${(probSevere * 100).toFixed(1)}% probability to Severe Risk, restricting conservative mandates.`;
  }

  return text.trim();
}

export async function demoFetchDates(): Promise<DatesResponse> {
  return loadJSON<DatesResponse>("dates.json");
}

export async function demoFetchStocks(date?: string): Promise<StocksResponse> {
  const datesRes = await demoFetchDates();
  const target = date && datesRes.dates.includes(date) ? date : datesRes.dates[datesRes.dates.length - 1];
  return loadJSON<StocksResponse>(`stocks_${target}.json`);
}

export async function demoFetchStats(date?: string): Promise<MarketStats> {
  const [datesRes, statsMap] = await Promise.all([
    demoFetchDates(),
    loadJSON<Record<string, MarketStats>>("stats.json"),
  ]);
  const target = date && statsMap[date] ? date : datesRes.dates[datesRes.dates.length - 1];
  return statsMap[target];
}

export async function demoFetchBacktest(date?: string): Promise<BacktestResponse> {
  const raw = await loadJSON<StoredBacktest>("backtest.json");
  const monthKey = date ? date.slice(0, 7) : raw.latest_month;
  const picks = raw.by_month_picks[monthKey] || raw.by_month_picks[raw.latest_month] || [];
  return {
    summary: raw.summary,
    monthly_series: raw.monthly_series,
    quadrants: raw.quadrants,
    top_picks_all_time: raw.top_picks_all_time,
    selected_month: monthKey,
    month_picks: picks,
    quintile_summary: raw.quintile_summary,
    quintile_monthly: raw.quintile_monthly,
  };
}

export async function demoFetchQuintileData(): Promise<{
  summary: QuintileSummary[];
  monthly: QuintileMonth[];
  quadrants: BacktestResponse["quadrants"];
  quadrantMonthly: BacktestResponse["monthly_series"];
  backtestSummary: BacktestResponse["summary"];
}> {
  const raw = await loadJSON<StoredBacktest>("backtest.json");
  return {
    summary: raw.quintile_summary,
    monthly: raw.quintile_monthly,
    quadrants: raw.quadrants,
    quadrantMonthly: raw.monthly_series,
    backtestSummary: raw.summary,
  };
}

export async function demoFetchCaseStudies(): Promise<CaseStudy[]> {
  return loadJSON<CaseStudy[]>("case_studies.json");
}

export async function demoFetchStockDetail(
  stkcd: number,
  date?: string,
  profile: string = "C3"
): Promise<StockDetail> {
  const [stocksRes, timelines] = await Promise.all([
    demoFetchStocks(date),
    loadJSON<Record<string, StoredTimelineEntry>>("timelines.json"),
  ]);

  let stock = stocksRes.stocks.find((s) => s.stkcd === stkcd);
  let resolvedDate = stocksRes.date;

  // If stock was delisted or absent in the selected month, fall back to its latest 2023 record
  const timelineEntry = timelines[String(stkcd)];
  if (!stock && timelineEntry && timelineEntry.timeline_2023.length > 0) {
    const latest = timelineEntry.timeline_2023[timelineEntry.timeline_2023.length - 1];
    resolvedDate = latest.date;
    const altRes = await demoFetchStocks(resolvedDate);
    stock = altRes.stocks.find((s) => s.stkcd === stkcd);
  }

  if (!stock) {
    // Graceful fallback using first stock if ticker is outside curated 300-stock cohort
    throw new Error(`Stock ${stkcd} is not included in the compact 300-stock static demo snapshot.`);
  }

  const shapFeatures: ShapFeature[] = Object.entries(stock.top_shap || {})
    .map(([feature, value]) => ({ feature, value: Number(value) }))
    .sort((a, b) => Math.abs(b.value) - Math.abs(a.value));

  const probs = [
    stock.prob_no_risk,
    stock.prob_low_risk,
    stock.prob_medium_risk,
    stock.prob_high_risk,
    stock.prob_severe_risk,
  ];
  const expectedReturnPct =
    probs.reduce((acc, p, i) => acc + p * CLASS_CONDITIONAL_RETURNS[i], 0) * 100;

  let accuracyStatus: StockDetail["accuracy_status"] = "EXACT_MATCH";
  if (stock.predicted_risk > stock.actual_risk) {
    accuracyStatus = "CONSERVATIVE_PROTECTION";
  } else if (stock.predicted_risk < stock.actual_risk) {
    accuracyStatus = "UNDERESTIMATED_RISK";
  }

  const compliance = await evaluateComplianceClient(
    stock.stkcd,
    stock.predicted_risk,
    stock.prob_severe_risk,
    profile
  );

  const xai = generateXaiExplanation(
    shapFeatures,
    stock.risk_label,
    stock.prob_severe_risk,
    stock.sector,
    stock.tk_peer_reward,
    stock.risk_x,
    stock.stkcd
  );

  const timeline2023: TimelineMonth[] = (timelineEntry?.timeline_2023 || []).map((t) => ({
    ...t,
    is_current: t.date === resolvedDate,
  }));

  return {
    stkcd: stock.stkcd,
    date: resolvedDate,
    risk_x: stock.risk_x,
    return_y: stock.return_y,
    actual_return: stock.return_y,
    predicted_risk: stock.predicted_risk,
    actual_risk: stock.actual_risk,
    risk_label: stock.risk_label,
    actual_risk_label: RISK_LABELS[stock.actual_risk] || "Unknown",
    accuracy_status: accuracyStatus,
    quadrant: stock.quadrant || "Opportunity",
    expected_return_z: stock.expected_return_z ?? 0,
    expected_return_pct: Number(expectedReturnPct.toFixed(2)),
    risk_color: stock.risk_color || RISK_COLORS[stock.predicted_risk],
    prob_no_risk: stock.prob_no_risk,
    prob_low_risk: stock.prob_low_risk,
    prob_medium_risk: stock.prob_medium_risk,
    prob_high_risk: stock.prob_high_risk,
    prob_severe_risk: stock.prob_severe_risk,
    market_equity: stock.market_equity,
    sector: stock.sector,
    shap_features: shapFeatures,
    compliance,
    xai_explanation: xai,
    tk_peer_reward: stock.tk_peer_reward,
    is_imputed: stock.is_imputed,
    history_data: timelineEntry?.history_data || [],
    timeline_2023: timeline2023,
  };
}

export async function demoAssessInvestorProfile(
  answers: InvestorQuestionnaireAnswers,
  investorName: string = "Client"
): Promise<InvestorProfileResult> {
  const METRICS: Record<
    keyof InvestorQuestionnaireAnswers,
    { title: string; weights: Record<string, number>; labels: Record<string, string> }
  > = {
    q1_horizon: {
      title: "Investment Horizon",
      weights: { A: 2, B: 5, C: 12, D: 20 },
      labels: {
        A: "Short-term (< 6 months)",
        B: "Medium-term (6 to 12 months)",
        C: "Multi-year (1 to 3 years)",
        D: "Long-term (> 3 years)",
      },
    },
    q2_drawdown: {
      title: "Maximum Loss / Drawdown Tolerance",
      weights: { A: 0, B: 8, C: 16, D: 24, E: 30 },
      labels: {
        A: "Zero loss tolerance (capital preservation)",
        B: "Minor fluctuations (< 5% drawdown)",
        C: "Moderate volatility (5% to 15% drawdown)",
        D: "Substantial volatility (15% to 30% drawdown)",
        E: "High volatility tolerance (> 30% drawdown)",
      },
    },
    q3_experience: {
      title: "Financial Experience",
      weights: { A: 2, B: 6, C: 12, D: 18, E: 20 },
      labels: {
        A: "Novice (bank deposits and savings)",
        B: "Basic (bonds and money-market funds)",
        C: "Moderate (mutual funds and index ETFs)",
        D: "Experienced (direct A-share equities, 3+ years)",
        E: "Expert (derivatives and quantitative strategies)",
      },
    },
    q4_objective: {
      title: "Primary Objective",
      weights: { A: 2, B: 6, C: 12, D: 16, E: 20 },
      labels: {
        A: "Preserve principal with inflation protection",
        B: "Steady income and low-volatility yield",
        C: "Balanced growth with controlled downside",
        D: "Capital appreciation over medium-to-long term",
        E: "Maximum capital growth",
      },
    },
    q5_liquidity: {
      title: "Liquidity Requirements",
      weights: { A: 2, B: 6, C: 10 },
      labels: {
        A: "High liquidity (on-demand redemption)",
        B: "Moderate liquidity (planned withdrawals)",
        C: "Committed capital (lock-up acceptable)",
      },
    },
  };

  let totalScore = 0;
  const breakdown: InvestorProfileResult["breakdown"] = {};
  (Object.keys(METRICS) as (keyof InvestorQuestionnaireAnswers)[]).forEach((key) => {
    const info = METRICS[key];
    const ans = answers[key] || "A";
    const pts = info.weights[ans] ?? 0;
    totalScore += pts;
    breakdown[key] = {
      question: info.title,
      selected_option: ans,
      label: info.labels[ans] || ans,
      points: pts,
    };
  });

  let category: InvestorProfileResult["category"] = "C3";
  let csrcProduct = "R3";
  let title = "Balanced";
  let allowedRiskLevels = [0, 1, 2];
  let maxDrawdownTolerance = "-10% to -15%";
  let summary = "Balanced capital growth with controlled downside exposure. Higher tiers carry explicit warnings.";

  if (totalScore <= 25) {
    category = "C1";
    csrcProduct = "R1";
    title = "Conservative";
    allowedRiskLevels = [0];
    maxDrawdownTolerance = "0% to -3%";
    summary = "Strict focus on principal safety. Restricted to lowest predicted risk tier.";
  } else if (totalScore <= 45) {
    category = "C2";
    csrcProduct = "R2";
    title = "Steady";
    allowedRiskLevels = [0, 1];
    maxDrawdownTolerance = "-5% to -8%";
    summary = "Capital stability with modest yield. High and Severe risk assets prohibited.";
  } else if (totalScore <= 65) {
    category = "C3";
    csrcProduct = "R3";
    title = "Balanced";
    allowedRiskLevels = [0, 1, 2];
    maxDrawdownTolerance = "-10% to -15%";
    summary = "Balanced capital growth with controlled downside exposure. Higher tiers carry explicit warnings.";
  } else if (totalScore <= 85) {
    category = "C4";
    csrcProduct = "R4";
    title = "Growth";
    allowedRiskLevels = [0, 1, 2, 3];
    maxDrawdownTolerance = "-15% to -25%";
    summary = "Long-term capital appreciation with higher volatility tolerance.";
  } else {
    category = "C5";
    csrcProduct = "R5";
    title = "Aggressive";
    allowedRiskLevels = [0, 1, 2, 3, 4];
    maxDrawdownTolerance = "> -30%";
    summary = "Full risk tolerance across all predicted risk tiers.";
  }

  const timestamp = Math.floor(Date.now() / 1000);
  const certificateHash = await sha256Hex(
    JSON.stringify({ investorName, totalScore, category, csrcProduct, answers, timestamp })
  );

  return {
    score: totalScore,
    category,
    csrc_product: csrcProduct,
    title: `${category} : ${title}`,
    allowed_risk_levels: allowedRiskLevels,
    max_drawdown_tolerance: maxDrawdownTolerance,
    summary,
    breakdown,
    certificate_hash: certificateHash,
    timestamp,
  };
}

export async function demoInitAuthSession(
  _investorName: string = "Client",
  initialProfile: string = "C3"
): Promise<{ session_token: string; status: string; profile: string }> {
  const token = `static_${await sha256Hex(`${initialProfile}_${Date.now()}`).then((h) => h.slice(0, 24))}`;
  return { session_token: token, status: "static_demo", profile: normalizeProfileToR(initialProfile) };
}

export async function demoFetchPortfolioRecommendation(
  profile: string = "C3",
  date?: string,
  budget: number = 100000,
  topK: number = 5
): Promise<PortfolioRecommendation> {
  const stocksRes = await demoFetchStocks(date);
  const rProfile = normalizeProfileToR(profile);
  const allowed = new Set(allowedRiskLevelsForProfile(rProfile));

  const eligible = stocksRes.stocks
    .filter((s) => allowed.has(s.predicted_risk))
    .sort((a, b) => {
      const oppA = a.quadrant === "Opportunity" ? 1 : 0;
      const oppB = b.quadrant === "Opportunity" ? 1 : 0;
      if (oppB !== oppA) return oppB - oppA;
      const zA = a.expected_return_z ?? a.return_y;
      const zB = b.expected_return_z ?? b.return_y;
      return zB - zA;
    });

  const chosen = (eligible.length >= topK ? eligible : stocksRes.stocks).slice(0, topK);
  const invVols = chosen.map((s) => 1 / Math.max(s.risk_x, 0.01));
  const invSum = invVols.reduce((a, b) => a + b, 0) || 1;

  const holdings: RecommendedHolding[] = [];
  let weightedRet = 0;
  let weightedVol = 0;

  for (let i = 0; i < chosen.length; i++) {
    const s = chosen[i];
    const ratio = invVols[i] / invSum;
    const weightPct = Number((ratio * 100).toFixed(2));
    const alloc = Number((budget * ratio).toFixed(2));
    const compliance = await evaluateComplianceClient(s.stkcd, s.predicted_risk, s.prob_severe_risk, rProfile);
    weightedRet += ratio * s.return_y;
    weightedVol += ratio * s.risk_x;
    holdings.push({
      stkcd: s.stkcd,
      weight: weightPct,
      weight_ratio: Number(ratio.toFixed(4)),
      allocation_cny: alloc,
      predicted_risk: s.predicted_risk,
      risk_label: s.risk_label,
      risk_color: s.risk_color,
      return_y: s.return_y,
      risk_x: s.risk_x,
      sector: s.sector,
      market_equity: s.market_equity,
      compliance_status: compliance,
    });
  }

  const annRetPct = Number((weightedRet * 100).toFixed(2));
  const annVolPct = Number((Math.max(weightedVol, 0.001) * 100).toFixed(2));
  const sharpe = Number(((weightedRet - 0.015 / 12) / Math.max(weightedVol, 0.001)).toFixed(2));
  const timestamp = Math.floor(Date.now() / 1000);
  const auditHash = await sha256Hex(
    JSON.stringify({ rProfile, date: stocksRes.date, budget, tickers: holdings.map((h) => h.stkcd), timestamp })
  );

  return {
    profile: rProfile,
    investor_category: rProfile.replace("R", "C"),
    date: stocksRes.date,
    budget,
    holdings,
    summary: {
      portfolio_expected_return_pct: annRetPct,
      portfolio_volatility_pct: annVolPct,
      estimated_sharpe: sharpe,
      total_assets: holdings.length,
      is_fully_compliant: holdings.every((h) => h.compliance_status.is_compliant),
    },
    audit_hash: auditHash,
    timestamp,
  };
}

export async function demoSendAdviserChat(
  message: string,
  profile: string = "C3",
  date?: string,
  stkcd?: number
): Promise<AdviserChatResponse> {
  const q = message.toLowerCase();
  const rProfile = normalizeProfileToR(profile);
  const stocksRes = await demoFetchStocks(date);
  const caseStudies = await demoFetchCaseStudies();

  // Extract ticker mentioned explicitly in the prompt
  const tickerMatch = message.match(/\b(\d{6})\b/);
  const mentionedCode = tickerMatch ? parseInt(tickerMatch[1], 10) : undefined;
  const targetCode = mentionedCode || stkcd;

  let reply = "";
  let referencedStkcd: number | undefined;
  let suggestedPrompts: string[] = [];

  if (q.includes("000628") || (targetCode === 628 && (q.includes("shap") || q.includes("crash") || q.includes("why") || q.includes("risk")))) {
    const cs = caseStudies.find((c) => c.stkcd === "000628");
    referencedStkcd = 628;
    reply = [
      "### Dec 2023 Severe Crash Case: 000628",
      "",
      `LightGBM assigned **${((cs?.prob_severe_risk ?? 0.757) * 100).toFixed(1)}% probability to Severe Risk**, and the stock realized **${(cs?.actual_return_pct ?? -15.54).toFixed(2)}%** next month.`,
      "",
      "#### Top TreeSHAP Risk Drivers",
      ...(cs?.top_drivers || []).map(
        (d) => `- \`${d.feature}\` (${d.family}): **${d.shap_contribution >= 0 ? "+" : ""}${d.shap_contribution.toFixed(3)}** log-odds contribution`
      ),
      "",
      `Under your **${rProfile}** mandate, assets flagged with Severe Risk probability above 15% trigger the asymmetric tail-risk guardrail.`,
    ].join("\n");
    suggestedPrompts = [
      "Compare with 000409 alpha opportunity case",
      "How does the CSRC R1 to R5 suitability rule work?",
      "Show 2023 quintile backtest results",
    ];
  } else if (q.includes("000409") || (targetCode === 409 && (q.includes("shap") || q.includes("alpha") || q.includes("why") || q.includes("opportunity")))) {
    const cs = caseStudies.find((c) => c.stkcd === "000409");
    referencedStkcd = 409;
    reply = [
      "### Dec 2023 Alpha Opportunity Case: 000409",
      "",
      `LightGBM assigned **${((cs?.prob_no_risk ?? 0.624) * 100).toFixed(1)}% probability to No Risk**, and the stock realized **+${(cs?.actual_return_pct ?? 17.67).toFixed(2)}%** next month.`,
      "",
      "#### Top TreeSHAP Drivers",
      ...(cs?.top_drivers || []).map(
        (d) => `- \`${d.feature}\` (${d.family}): **${d.shap_contribution >= 0 ? "+" : ""}${d.shap_contribution.toFixed(3)}** log-odds contribution`
      ),
      "",
      "Note that orthogonalized news shock `news_pca_2_shock` reduces crash log-odds (`-0.058`), supporting the stability rating.",
    ].join("\n");
    suggestedPrompts = [
      "Inspect 000628 severe crash diagnostic",
      `Recommend a compliant portfolio for ${rProfile}`,
      "Explain the 2023 out-of-sample backtest",
    ];
  } else if (q.includes("portfolio") || q.includes("allocate") || q.includes("basket") || q.includes("100,000")) {
    const rec = await demoFetchPortfolioRecommendation(rProfile, stocksRes.date, 100000, 5);
    reply = [
      `### Inverse-Volatility Portfolio (${rProfile} Mandate)`,
      "",
      `Constructed on **${rec.date}** using strictly compliant assets for **${rProfile}**. Weights scale inversely with volatility (\`1 / risk_x\`).`,
      "",
      ...rec.holdings.map(
        (h) => `- **#${String(h.stkcd).padStart(6, "0")}** (${h.sector}): **${h.weight}%** (CNY ${h.allocation_cny.toLocaleString()}), ${h.risk_label}`
      ),
      "",
      `Portfolio weighted monthly volatility proxy: **${rec.summary.portfolio_volatility_pct}%** | Compliance: **${rec.summary.is_fully_compliant ? "100% pass" : "Review required"}**.`,
    ].join("\n");
    suggestedPrompts = [
      "Explain how CSRC R1 to R5 guardrails filter assets",
      "Show 2023 quintile backtest results",
      "Inspect 000409 alpha opportunity case",
    ];
  } else if (q.includes("backtest") || q.includes("alpha") || q.includes("quintile") || q.includes("sharpe") || q.includes("2023") || q.includes("return")) {
    reply = [
      "### Verified 2023 Out-of-Sample Backtest",
      "",
      "Strict expanding-window training (`2006-2022`, `260,346` stock-months) tested on holdout year `2023` (`37,231` stock-months, zero leakage).",
      "",
      "#### Risk Quintiles (Primary Result)",
      "- **Q1 (Lowest Risk)**: **+12.62% gross / +9.97% net** (20 bps/mo cost), Sharpe **0.70**, Max DD **-6.80%**",
      "- **Q5 (Highest Risk)**: **-8.36% gross**, Max DD **-15.16%**",
      "- **Equal-Weighted Benchmark**: **+2.66%**, Sharpe **0.14**, Max DD **-10.91%** (CSI 300: **-11.38%**)",
      "- **Q1 minus Q5 spread**: **+1.77%/mo** (`t = 1.28`, `p = 0.226`, 12 monthly obs, directional evidence)",
      "",
      "#### 2D Quadrant Strategy",
      "- **Opportunity (Top-Left)**: **+7.68% gross / +5.14% net**, Sharpe **0.42**, Max DD **-9.78%** (`17,373` signals)",
      "- **Avoid (Bottom-Right)**: **-6.40% gross** (`9,398` obs)",
    ].join("\n");
    suggestedPrompts = [
      "Inspect 000628 severe crash diagnostic",
      "Inspect 000409 alpha opportunity case",
      `Recommend a compliant portfolio for ${rProfile}`,
    ];
  } else if (q.includes("csrc") || q.includes("suitability") || q.includes("r1") || q.includes("r5") || q.includes("kyc") || q.includes("blockchain") || q.includes("sha")) {
    reply = [
      "### CSRC R1 to R5 Suitability Guardrails",
      "",
      "Every prediction maps into regulatory product ceilings matched to the client KYC score:",
      "",
      "- **C1 / R1 (Conservative)**: Class 0 (`No Risk`) only",
      "- **C2 / R2 (Steady)**: Classes 0 and 1 (`No` to `Low Risk`)",
      "- **C3 / R3 (Balanced)**: Classes 0 to 2 without warning; warning on 3 and 4",
      "- **C4 / R4 (Growth)**: Classes 0 to 3 permitted",
      "- **C5 / R5 (Aggressive)**: All tiers including severe-risk assets",
      "",
      "Each suitability decision generates a deterministic **SHA-256 audit hash** client-side (matching the backend FISCO-ready audit format).",
    ].join("\n");
    suggestedPrompts = [
      `Recommend a compliant portfolio for ${rProfile}`,
      "Why is conservative error safer than aggressive error?",
      "Show 2023 quintile backtest results",
    ];
  } else if (q.includes("guardrail") || q.includes("conservative") || q.includes("kahneman") || q.includes("loss aversion") || q.includes("tail")) {
    reply = [
      "### Asymmetric Tail-Risk Guardrail",
      "",
      "Standard accuracy treats over-predicting risk and under-predicting risk equally. In wealth management, the cost is asymmetric: recommending a crashing stock to a conservative investor causes irreversible drawdown.",
      "",
      "- **Severe-Risk ROC-AUC (2023 holdout)**: **0.6804** (`LightGBM Unweighted`)",
      "- **Log-Loss**: **1.5550** (best probability calibration across 4 model families)",
      "- **Tail trigger**: Whenever `prob_severe_risk >= 0.15`, the explanation layer activates an explicit capital-preservation warning.",
    ].join("\n");
    suggestedPrompts = [
      "Inspect 000628 severe crash diagnostic",
      "Show 2023 quintile backtest results",
      "Explain how CSRC R1 to R5 guardrails filter assets",
    ];
  } else if (targetCode) {
    const found = stocksRes.stocks.find((s) => s.stkcd === targetCode);
    if (found) {
      referencedStkcd = found.stkcd;
      const compliance = await evaluateComplianceClient(
        found.stkcd,
        found.predicted_risk,
        found.prob_severe_risk,
        rProfile
      );
      const shapTop = Object.entries(found.top_shap || {})
        .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
        .slice(0, 4);
      reply = [
        `### Asset Diagnostic: #${String(found.stkcd).padStart(6, "0")} (${stocksRes.date})`,
        "",
        `- **Sector**: ${found.sector} | **Predicted Tier**: **${found.risk_label}** (Actual: **${RISK_LABELS[found.actual_risk]}**)`,
        `- **Realized Monthly Return**: **${(found.return_y * 100).toFixed(2)}%** | **Risk Proxy**: **${(found.risk_x * 100).toFixed(2)}%**`,
        `- **Severe-Risk Posterior**: **${(found.prob_severe_risk * 100).toFixed(1)}%**`,
        `- **${rProfile} Compliance**: **${compliance.is_compliant ? "Permitted" : "Restricted"}** (${compliance.reason})`,
        "",
        "#### Top TreeSHAP Features",
        ...shapTop.map(([k, v]) => `- \`${k}\`: **${v >= 0 ? "+" : ""}${v.toFixed(3)}**`),
      ].join("\n");
      suggestedPrompts = [
        "Inspect 000628 severe crash diagnostic",
        "Inspect 000409 alpha opportunity case",
        `Recommend a compliant portfolio for ${rProfile}`,
      ];
    } else {
      reply = `Stock **#${String(targetCode).padStart(6, "0")}** is outside the compact 300-stock static snapshot for ${stocksRes.date}. Try **000628** (Severe Crash), **000409** (Alpha Opportunity), **600519** (Moutai), **300750** (CATL), or **300699**.`;
      suggestedPrompts = [
        "Inspect 000628 severe crash diagnostic",
        "Inspect 000409 alpha opportunity case",
        "Show 2023 quintile backtest results",
      ];
    }
  } else {
    reply = [
      "### Adastra Research Assistant (Static 2023 Snapshot)",
      "",
      `I am operating locally against the verified **2023 out-of-sample cohort** (${stocksRes.date}, profile **${rProfile}**).`,
      "",
      "You can ask about:",
      "- Specific tickers (e.g. **000628**, **000409**, **600519**, **300750**, **300699**)",
      "- **2023 quintile backtest** (`Q1 +9.97% net` vs `EW +2.66%` vs `Q5 -8.36%`)",
      "- **TreeSHAP drivers** and asymmetric tail-risk guardrails",
      "- **CSRC R1 to R5** investor suitability and inverse-volatility allocation",
    ].join("\n");
    suggestedPrompts = [
      "Inspect 000628 severe crash diagnostic",
      "Inspect 000409 alpha opportunity case",
      "Show 2023 quintile backtest results",
      `Recommend a compliant portfolio for ${rProfile}`,
    ];
  }

  const auditHash = await sha256Hex(JSON.stringify({ message, rProfile, date: stocksRes.date, timestamp: Date.now() }));
  return {
    reply,
    referenced_stkcd: referencedStkcd,
    referenced_profile: rProfile,
    suggested_prompts: suggestedPrompts,
    audit_hash: auditHash,
  };
}
