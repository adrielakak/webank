import { useMemo, useState } from "react";
import { BarChart3 } from "lucide-react";
import { CountUpNumber, ScrollReveal } from "../ui/MotionPrimitives";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
} from "recharts";
import type {
  BacktestMonthSeries,
  BacktestQuadrant,
  BacktestSummary,
  QuintileMonth,
  QuintileSummary,
} from "../../types";

interface BacktestSectionProps {
  quintileMonthly: QuintileMonth[];
  quintileSummary: QuintileSummary[];
  quadrantMonthly: BacktestMonthSeries[];
  quadrants: BacktestQuadrant[];
  backtestSummary: BacktestSummary | null;
}

export default function BacktestSection({
  quintileMonthly,
  quintileSummary,
  quadrantMonthly,
  quadrants,
  backtestSummary,
}: BacktestSectionProps) {
  const [chartMode, setChartMode] = useState<"quintiles" | "quadrants">("quintiles");

  const chartData = useMemo(() => {
    if (chartMode === "quintiles") {
      return quintileMonthly.map((m) => ({
        month: m.month_label.replace(" 2023", ""),
        primaryGross: m.q1_cum_gross_pct,
        primaryNet: m.q1_cum_net_pct,
        benchmark: m.benchmark_cum_pct,
        worst: m.q5_cum_gross_pct,
      }));
    }
    return quadrantMonthly.map((m) => ({
      month: m.month_label.replace(" 2023", ""),
      primaryGross: m.strategy_cum,
      primaryNet: m.strategy_net_cum ?? m.strategy_cum,
      benchmark: m.benchmark_cum,
      worst: m.avoid_cum,
    }));
  }, [chartMode, quintileMonthly, quadrantMonthly]);

  const q1Row = quintileSummary.find((r) => r.portfolio.startsWith("Q1"));
  const q5Row = quintileSummary.find((r) => r.portfolio.startsWith("Q5"));
  const bmRow = quintileSummary.find((r) => r.portfolio.includes("Benchmark"));

  return (
    <section className="ad-section pt-0" id="alpha">
      <div className="ad-wrap space-y-6">
        <ScrollReveal>
          <h2 className="ad-headline">
            Sorting by crash risk builds a{" "}
            <span className="soft">
              <CountUpNumber value={21} prefix="+" suffix="%" durationMs={720} /> staircase
            </span>
          </h2>
          <p className="ad-sub">
            2023 out-of-sample performance across all 37,231 unseen stock-months, rebalanced monthly with 20 bps round-trip friction deducted net.
          </p>
        </ScrollReveal>

        <div className="flex justify-center pt-2">
          <div className="inline-flex rounded-full bg-[#e6ebe8] p-1">
            <button
              type="button"
              onClick={() => setChartMode("quintiles")}
              className={`px-4 py-2 rounded-full text-xs font-medium transition-colors cursor-pointer ${
                chartMode === "quintiles"
                  ? "bg-[#111614] text-white"
                  : "text-[#4b5752] hover:text-[#111614]"
              }`}
            >
              Risk quintiles (Q1 vs Q5)
            </button>
            <button
              type="button"
              onClick={() => setChartMode("quadrants")}
              className={`px-4 py-2 rounded-full text-xs font-medium transition-colors cursor-pointer ${
                chartMode === "quadrants"
                  ? "bg-[#111614] text-white"
                  : "text-[#4b5752] hover:text-[#111614]"
              }`}
            >
              2D quadrants
            </button>
          </div>
        </div>

        <ScrollReveal delayMs={60} className="ad-card p-6 sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#111614]">
              <BarChart3 className="w-4 h-4 text-[#047857]" />
              <span>
                {chartMode === "quintiles"
                  ? "Q1 Lowest Risk vs Equal-Weighted Benchmark vs Q5 Highest Risk"
                  : "Opportunity Quadrant vs Equal-Weighted Benchmark vs Avoid Filter"}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-4 text-[11.5px] font-mono text-[#4b5752]">
              <span className="inline-flex items-center gap-1.5">
                <span className="w-3 h-0.5 bg-[#047857]" />
                <span>{chartMode === "quintiles" ? "Q1 gross (+12.62%)" : "Opportunity gross (+7.68%)"}</span>
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="w-3 h-0.5 border-b border-dashed border-[#10b981]" />
                <span>{chartMode === "quintiles" ? "Q1 net (+9.97%)" : "Opportunity net (+5.14%)"}</span>
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="w-3 h-0.5 bg-[#64706b]" />
                <span>EW benchmark (+2.66%)</span>
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="w-3 h-0.5 bg-[#dc2626]" />
                <span>{chartMode === "quintiles" ? "Q5 (-8.36%)" : "Avoid (-6.40%)"}</span>
              </span>
            </div>
          </div>

          <div className="h-[300px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid stroke="rgba(17,22,20,0.07)" vertical={false} />
                <XAxis
                  dataKey="month"
                  stroke="#64706b"
                  fontSize={11}
                  tickLine={false}
                  axisLine={{ stroke: "rgba(17,22,20,0.12)" }}
                />
                <YAxis
                  stroke="#64706b"
                  fontSize={11}
                  tickLine={false}
                  axisLine={false}
                  tickFormatter={(v) => `${v > 0 ? "+" : ""}${v}%`}
                />
                <ReferenceLine y={0} stroke="rgba(17,22,20,0.2)" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#111614",
                    border: "1px solid rgba(255,255,255,0.12)",
                    borderRadius: "10px",
                    fontSize: "12px",
                    color: "#f5f5f7",
                  }}
                  formatter={(value) => {
                    const n = typeof value === "number" ? value : Number(value);
                    return [`${n >= 0 ? "+" : ""}${n.toFixed(2)}%`, ""];
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="primaryGross"
                  name={chartMode === "quintiles" ? "Q1 gross" : "Opportunity gross"}
                  stroke="#047857"
                  strokeWidth={2.4}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="primaryNet"
                  name={chartMode === "quintiles" ? "Q1 net (20 bps)" : "Opportunity net (20 bps)"}
                  stroke="#10b981"
                  strokeWidth={1.8}
                  strokeDasharray="4 3"
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="benchmark"
                  name="EW benchmark"
                  stroke="#64706b"
                  strokeWidth={1.6}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="worst"
                  name={chartMode === "quintiles" ? "Q5 highest risk" : "Avoid quadrant"}
                  stroke="#dc2626"
                  strokeWidth={1.8}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </ScrollReveal>

        <ScrollReveal delayMs={100} className="ad-card overflow-x-auto">
          {chartMode === "quintiles" ? (
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-black/[0.07] text-[#64706b] font-mono">
                  <th className="py-3.5 px-5 font-medium">Portfolio</th>
                  <th className="py-3.5 px-5 font-medium text-right">Avg monthly</th>
                  <th className="py-3.5 px-5 font-medium text-right">Cum. gross</th>
                  <th className="py-3.5 px-5 font-medium text-right">Cum. net (20 bps)</th>
                  <th className="py-3.5 px-5 font-medium text-right">Sharpe (gross)</th>
                  <th className="py-3.5 px-5 font-medium text-right">Max drawdown</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/[0.05] font-mono">
                {[q1Row, bmRow, q5Row].filter(Boolean).map((row) => (
                  <tr key={row!.portfolio}>
                    <td className="py-3.5 px-5 font-sans text-[#111614] font-semibold">
                      {row!.portfolio === "Benchmark_EW"
                        ? "Equal-Weighted Benchmark"
                        : row!.portfolio}
                    </td>
                    <td className="py-3.5 px-5 text-right text-[#4b5752]">
                      {row!.avg_monthly_return_pct >= 0 ? "+" : ""}
                      {row!.avg_monthly_return_pct.toFixed(2)}%
                    </td>
                    <td
                      className={`py-3.5 px-5 text-right font-semibold ${
                        row!.cum_return_gross_pct >= 0 ? "text-[#047857]" : "text-[#dc2626]"
                      }`}
                    >
                      {row!.cum_return_gross_pct >= 0 ? "+" : ""}
                      {row!.cum_return_gross_pct.toFixed(2)}%
                    </td>
                    <td
                      className={`py-3.5 px-5 text-right font-semibold ${
                        row!.cum_return_net_pct >= 0 ? "text-[#047857]" : "text-[#dc2626]"
                      }`}
                    >
                      {row!.cum_return_net_pct >= 0 ? "+" : ""}
                      {row!.cum_return_net_pct.toFixed(2)}%
                    </td>
                    <td className="py-3.5 px-5 text-right text-[#111614]">
                      {row!.sharpe_gross.toFixed(2)}
                    </td>
                    <td className="py-3.5 px-5 text-right text-[#4b5752]">
                      {row!.max_drawdown_pct.toFixed(2)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-black/[0.07] text-[#64706b] font-mono">
                  <th className="py-3.5 px-5 font-medium">Quadrant</th>
                  <th className="py-3.5 px-5 font-medium text-right">Signals</th>
                  <th className="py-3.5 px-5 font-medium text-right">Avg monthly</th>
                  <th className="py-3.5 px-5 font-medium text-right">2023 cumulative</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/[0.05] font-mono">
                {quadrants.map((q) => (
                  <tr key={q.key}>
                    <td className="py-3.5 px-5 font-sans text-[#111614] font-semibold">
                      {q.label}
                    </td>
                    <td className="py-3.5 px-5 text-right text-[#4b5752]">
                      {q.count.toLocaleString()}
                    </td>
                    <td
                      className={`py-3.5 px-5 text-right font-semibold ${
                        q.avg_monthly_return >= 0 ? "text-[#047857]" : "text-[#dc2626]"
                      }`}
                    >
                      {q.avg_monthly_return >= 0 ? "+" : ""}
                      {q.avg_monthly_return.toFixed(2)}%
                    </td>
                    <td
                      className={`py-3.5 px-5 text-right font-semibold ${
                        q.cum_return >= 0 ? "text-[#047857]" : "text-[#dc2626]"
                      }`}
                    >
                      {q.cum_return >= 0 ? "+" : ""}
                      {q.cum_return.toFixed(2)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </ScrollReveal>

        <p className="text-xs text-[#64706b] leading-relaxed text-center max-w-3xl mx-auto">
          Statistical note: Q1 minus Q5 spread averaged +1.77% per month in 2023 (t = 1.28, p = 0.226 across 12 monthly observations). Treat 2023 returns as directional out-of-sample evidence rather than guaranteed alpha. CSI 300 returned -11.38% over the same period.
          {backtestSummary
            ? ` Opportunity net Sharpe: ${backtestSummary.strategy_sharpe_net?.toFixed(2) ?? "0.28"}.`
            : ""}
        </p>
      </div>
    </section>
  );
}
