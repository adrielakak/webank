import { useMemo, useState } from "react";
import { Layers } from "lucide-react";
import { CountUpNumber, ScrollReveal } from "../ui/MotionPrimitives";
import type { CaseStudy } from "../../types";

interface TreeShapSectionProps {
  caseStudies: CaseStudy[];
}

export default function TreeShapSection({ caseStudies }: TreeShapSectionProps) {
  const [activeCaseType, setActiveCaseType] = useState<"severe_crash" | "alpha_opportunity">(
    "severe_crash"
  );

  const activeCase =
    caseStudies.find((c) => c.case_type === activeCaseType) || caseStudies[0];

  const maxAbsShap = useMemo(() => {
    if (!activeCase) return 1;
    return Math.max(0.1, ...activeCase.top_drivers.map((d) => Math.abs(d.shap_contribution)));
  }, [activeCase]);

  return (
    <section className="ad-section pt-0" id="showcase">
      <div className="ad-wrap">
        <ScrollReveal>
          <h2 className="ad-headline">
            Every alert <span className="soft">explained clearly</span>
          </h2>
          <p className="ad-sub">
            Exact multiclass TreeSHAP decomposes every warning into readable financial and behavioral drivers on two real December 2023 stocks.
          </p>
        </ScrollReveal>

        <div className="mt-10 flex justify-center">
          <div className="inline-flex rounded-full bg-[#e6ebe8] p-1">
            <button
              type="button"
              onClick={() => setActiveCaseType("severe_crash")}
              className={`px-4 py-2 rounded-full text-xs font-medium transition-colors cursor-pointer ${
                activeCaseType === "severe_crash"
                  ? "bg-[#111614] text-white"
                  : "text-[#4b5752] hover:text-[#111614]"
              }`}
            >
              000628 Crash (-15.54%)
            </button>
            <button
              type="button"
              onClick={() => setActiveCaseType("alpha_opportunity")}
              className={`px-4 py-2 rounded-full text-xs font-medium transition-colors cursor-pointer ${
                activeCaseType === "alpha_opportunity"
                  ? "bg-[#111614] text-white"
                  : "text-[#4b5752] hover:text-[#111614]"
              }`}
            >
              000409 Winner (+17.67%)
            </button>
          </div>
        </div>

        {activeCase && (
          <ScrollReveal delayMs={80} className="mt-6 ad-dark-stage p-6 sm:p-9">
            <div className="relative z-10 grid grid-cols-1 lg:grid-cols-12 gap-8">
              <div className="lg:col-span-5 space-y-6">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <div className="text-xs font-mono text-white/50">{activeCase.date}</div>
                    <h3 className="text-3xl font-mono font-semibold text-white mt-1">
                      #{activeCase.stkcd}
                    </h3>
                  </div>
                  <span
                    className={`px-3 py-1 rounded-full text-xs font-mono border ${
                      activeCase.case_type === "severe_crash"
                        ? "border-red-400/35 bg-red-500/15 text-red-300"
                        : "border-emerald-400/35 bg-emerald-500/15 text-emerald-300"
                    }`}
                  >
                    {activeCase.case_type === "severe_crash" ? "Severe Risk" : "No Risk"}
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-4 py-4 border-y border-white/[0.1]">
                  <div>
                    <div className="text-xs text-white/50">Predicted odds</div>
                    <div
                      className={`text-2xl font-mono font-semibold mt-0.5 ${
                        activeCase.case_type === "severe_crash"
                          ? "text-red-400"
                          : "text-emerald-400"
                      }`}
                    >
                      <CountUpNumber
                        value={
                          activeCase.case_type === "severe_crash"
                            ? activeCase.prob_severe_risk * 100
                            : activeCase.prob_no_risk * 100
                        }
                        decimals={1}
                        suffix="%"
                        durationMs={520}
                      />
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-white/50">Realized next-month</div>
                    <div
                      className={`text-2xl font-mono font-semibold mt-0.5 ${
                        activeCase.actual_return_pct >= 0 ? "text-emerald-400" : "text-red-400"
                      }`}
                    >
                      <CountUpNumber
                        value={activeCase.actual_return_pct}
                        decimals={2}
                        prefix={activeCase.actual_return_pct >= 0 ? "+" : ""}
                        suffix="%"
                        durationMs={520}
                      />
                    </div>
                  </div>
                </div>

                <div className="space-y-2.5">
                  <div className="text-xs font-mono text-white/50">Five-class probability split</div>
                  {[
                    { label: "No Risk", prob: activeCase.prob_no_risk, color: "#10b981" },
                    { label: "Low Risk", prob: activeCase.prob_low_risk, color: "#3b82f6" },
                    { label: "Medium Risk", prob: activeCase.prob_medium_risk, color: "#f59e0b" },
                    { label: "High Risk", prob: activeCase.prob_high_risk, color: "#f97316" },
                    { label: "Severe Risk", prob: activeCase.prob_severe_risk, color: "#ef4444" },
                  ].map((row) => (
                    <div key={row.label} className="grid grid-cols-12 items-center gap-2 text-xs">
                      <span className="col-span-4 text-white/75">{row.label}</span>
                      <div className="col-span-6 h-1.5 bg-white/[0.08] rounded-full overflow-hidden">
                        <div
                          className="h-full rounded-full"
                          style={{
                            width: `${Math.min(100, row.prob * 100)}%`,
                            backgroundColor: row.color,
                          }}
                        />
                      </div>
                      <span className="col-span-2 text-right font-mono text-white">
                        {(row.prob * 100).toFixed(1)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="lg:col-span-7 lg:border-l lg:border-white/[0.08] lg:pl-8 flex flex-col justify-between">
                <div className="flex items-center justify-between mb-6">
                  <div>
                    <h4 className="text-base font-semibold text-white">Top TreeSHAP Drivers</h4>
                    <p className="text-xs text-white/55 mt-0.5">
                      Log-odds attribution to predicted risk regime
                    </p>
                  </div>
                  <Layers className="w-4 h-4 text-emerald-400" />
                </div>

                <div className="space-y-4">
                  {activeCase.top_drivers.map((d) => {
                    const pct = Math.min(100, (Math.abs(d.shap_contribution) / maxAbsShap) * 100);
                    const positive = d.shap_contribution >= 0;
                    const barColor =
                      activeCase.case_type === "severe_crash"
                        ? positive
                          ? "#ef4444"
                          : "#10b981"
                        : positive
                        ? "#10b981"
                        : "#f59e0b";
                    return (
                      <div key={d.feature} className="space-y-1.5">
                        <div className="flex items-center justify-between text-xs gap-3">
                          <div className="flex items-center gap-2 min-w-0">
                            <span className="font-mono text-white truncate">{d.feature}</span>
                            <span className="text-[11px] text-white/45 hidden sm:inline">
                              {d.family}
                            </span>
                          </div>
                          <span className="font-mono text-white shrink-0">
                            {positive ? "+" : ""}
                            {d.shap_contribution.toFixed(3)}
                          </span>
                        </div>
                        <div className="h-2 bg-white/[0.08] rounded-full overflow-hidden">
                          <div
                            className="h-full rounded-full"
                            style={{ width: `${pct}%`, backgroundColor: barColor }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </ScrollReveal>
        )}
      </div>
    </section>
  );
}
