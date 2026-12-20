// Adastra API Client with automatic static 2023 snapshot fallback.
// Probes /api/health once per session and verifies JSON content-type so
// static SPA rewrites (200 OK text/html) cleanly trigger the client-side engine.

import {
  demoAssessInvestorProfile,
  demoFetchBacktest,
  demoFetchCaseStudies,
  demoFetchDates,
  demoFetchPortfolioRecommendation,
  demoFetchQuintileData,
  demoFetchStats,
  demoFetchStockDetail,
  demoFetchStocks,
  demoInitAuthSession,
  demoSendAdviserChat,
} from "./demoEngine";
import type {
  DatesResponse,
  StocksResponse,
  StockDetail,
  MarketStats,
  BacktestResponse,
  InvestorQuestionnaireAnswers,
  InvestorProfileResult,
  PortfolioRecommendation,
  AdviserChatResponse,
  CaseStudy,
  QuintileMonth,
  QuintileSummary,
} from "./types";

export type ApiMode = "detecting" | "live" | "static";

const API_BASE = import.meta.env.VITE_API_URL || "/api";

let apiMode: ApiMode = "detecting";
let probePromise: Promise<ApiMode> | null = null;
const modeListeners = new Set<(mode: ApiMode) => void>();

function setApiMode(next: ApiMode) {
  if (apiMode === next) return;
  apiMode = next;
  modeListeners.forEach((cb) => cb(next));
}

export function getApiMode(): ApiMode {
  return apiMode;
}

export function isStaticDemoMode(): boolean {
  return apiMode === "static";
}

export function subscribeApiMode(listener: (mode: ApiMode) => void): () => void {
  modeListeners.add(listener);
  return () => {
    modeListeners.delete(listener);
  };
}

export function checkBackendAvailable(): Promise<ApiMode> {
  if (apiMode !== "detecting") {
    return Promise.resolve(apiMode);
  }
  if (probePromise) {
    return probePromise;
  }

  // In production static builds without an explicit backend URL, go straight to static mode
  if (import.meta.env.PROD && !import.meta.env.VITE_API_URL) {
    setApiMode("static");
    return Promise.resolve("static");
  }

  probePromise = (async () => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 1200);
    try {
      const res = await fetch(`${API_BASE}/health`, { signal: controller.signal });
      const contentType = (res.headers.get("content-type") || "").toLowerCase();
      if (res.ok && contentType.includes("application/json")) {
        const body = (await res.json()) as { status?: string };
        if (body && body.status === "running") {
          setApiMode("live");
          return "live";
        }
      }
      setApiMode("static");
      return "static";
    } catch {
      setApiMode("static");
      return "static";
    } finally {
      clearTimeout(timer);
    }
  })();

  return probePromise;
}

let activeSessionToken: string | null =
  typeof window !== "undefined" ? localStorage.getItem("adastra_session_token") : null;

export function setSessionToken(token: string | null) {
  activeSessionToken = token;
  if (token && typeof window !== "undefined") {
    localStorage.setItem("adastra_session_token", token);
  } else if (typeof window !== "undefined") {
    localStorage.removeItem("adastra_session_token");
  }
}

export function getSessionToken(): string | null {
  return activeSessionToken;
}

function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  if (activeSessionToken) {
    headers["Authorization"] = `Bearer ${activeSessionToken}`;
    headers["X-Adastra-Session-Token"] = activeSessionToken;
  }
  return headers;
}

async function fetchJSON<T>(url: string, timeoutMs = 6000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, {
      headers: { ...getAuthHeaders() },
      signal: controller.signal,
    });
    const contentType = (res.headers.get("content-type") || "").toLowerCase();
    if (!res.ok || !contentType.includes("application/json")) {
      throw new Error(`API Error ${res.status}: ${res.statusText}`);
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

async function postJSON<T>(url: string, body: unknown, timeoutMs = 4000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    const contentType = (res.headers.get("content-type") || "").toLowerCase();
    if (!res.ok || !contentType.includes("application/json")) {
      throw new Error(`API Error ${res.status}: ${res.statusText}`);
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

async function withFallback<T>(liveCall: () => Promise<T>, fallbackCall: () => Promise<T>): Promise<T> {
  const mode = await checkBackendAvailable();
  if (mode === "static") {
    return fallbackCall();
  }
  try {
    return await liveCall();
  } catch {
    setApiMode("static");
    return fallbackCall();
  }
}

export async function fetchDates(): Promise<DatesResponse> {
  return withFallback(
    () => fetchJSON<DatesResponse>(`${API_BASE}/dates`),
    () => demoFetchDates()
  );
}

export async function fetchStocks(date?: string): Promise<StocksResponse> {
  const query = date ? `?date=${date}` : "";
  return withFallback(
    () => fetchJSON<StocksResponse>(`${API_BASE}/stocks${query}`),
    () => demoFetchStocks(date)
  );
}

export async function fetchStockDetail(
  stkcd: number,
  date?: string,
  profile?: string
): Promise<StockDetail> {
  const params = new URLSearchParams();
  if (date) params.append("date", date);
  if (profile) params.append("profile", profile);
  const query = params.toString() ? `?${params.toString()}` : "";
  return withFallback(
    () => fetchJSON<StockDetail>(`${API_BASE}/stocks/${stkcd}${query}`),
    () => demoFetchStockDetail(stkcd, date, profile)
  );
}

export async function fetchStats(date?: string): Promise<MarketStats> {
  const query = date ? `?date=${date}` : "";
  return withFallback(
    () => fetchJSON<MarketStats>(`${API_BASE}/stats${query}`),
    () => demoFetchStats(date)
  );
}

export async function fetchBacktest(date?: string): Promise<BacktestResponse> {
  const query = date ? `?date=${date}` : "";
  return withFallback(
    () => fetchJSON<BacktestResponse>(`${API_BASE}/backtest${query}`),
    () => demoFetchBacktest(date)
  );
}

export async function fetchQuintileData(): Promise<{
  summary: QuintileSummary[];
  monthly: QuintileMonth[];
  quadrants: BacktestResponse["quadrants"];
  quadrantMonthly: BacktestResponse["monthly_series"];
  backtestSummary: BacktestResponse["summary"];
}> {
  return demoFetchQuintileData();
}

export async function fetchCaseStudies(): Promise<CaseStudy[]> {
  return demoFetchCaseStudies();
}

export async function assessInvestorProfile(
  answers: InvestorQuestionnaireAnswers,
  investorName: string = "Client"
): Promise<InvestorProfileResult> {
  const res = await withFallback(
    () =>
      postJSON<InvestorProfileResult & { session_token?: string }>(
        `${API_BASE}/profile/assess`,
        { answers, investor_name: investorName }
      ),
    () => demoAssessInvestorProfile(answers, investorName)
  );
  if ("session_token" in res && typeof res.session_token === "string") {
    setSessionToken(res.session_token);
  }
  return res;
}

export async function initAuthSession(
  investorName: string = "Client",
  initialProfile: string = "C3"
): Promise<{ session_token: string; status: string; profile: string }> {
  const res = await withFallback(
    () =>
      postJSON<{ session_token: string; status: string; profile: string }>(
        `${API_BASE}/auth/session`,
        { investor_name: investorName, initial_profile: initialProfile }
      ),
    () => demoInitAuthSession(investorName, initialProfile)
  );
  if (res.session_token) {
    setSessionToken(res.session_token);
  }
  return res;
}

export async function fetchPortfolioRecommendation(
  profile: string = "C3",
  date?: string,
  budget: number = 100000.0,
  topK: number = 5
): Promise<PortfolioRecommendation> {
  const params = new URLSearchParams({
    profile,
    budget: budget.toString(),
    top_k: topK.toString(),
  });
  if (date) params.append("date", date);
  return withFallback(
    () => fetchJSON<PortfolioRecommendation>(`${API_BASE}/portfolio/recommend?${params.toString()}`),
    () => demoFetchPortfolioRecommendation(profile, date, budget, topK)
  );
}

export async function sendAdviserChat(
  message: string,
  profile: string = "C3",
  date?: string,
  stkcd?: number
): Promise<AdviserChatResponse> {
  return withFallback(
    () =>
      postJSON<AdviserChatResponse>(`${API_BASE}/adviser/chat`, {
        message,
        profile,
        date,
        stkcd,
      }),
    () => demoSendAdviserChat(message, profile, date, stkcd)
  );
}
