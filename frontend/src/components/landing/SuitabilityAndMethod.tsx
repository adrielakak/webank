import { useMemo, useState } from "react";
import { Check, ShieldCheck } from "lucide-react";
import { RISK_META } from "./HeroSection";
import { CountUpNumber, ScrollReveal } from "../ui/MotionPrimitives";
import type { StockPoint } from "../../types";

const CSRC_PROFILES = [
  {
    code: "R1",
    label: "Conservative",
    category: "C1",
    allowed: [0],
    drawdown: "0% to -3%",
    description:
      "Strict principal preservation. Only assets classified in the lowest predicted risk tier remain eligible.",
  },
  {
    code: "R2",
    label: "Steady",
    category: "C2",
    allowed: [0, 1],
    drawdown: "-5% to -8%",
    description:
      "Modest growth with low drawdown exposure. High and Severe tail-risk tiers are strictly excluded.",
  },
  {
    code: "R3",
    label: "Balanced",
    category: "C3",
    allowed: [0, 1, 2],
    drawdown: "-10% to -15%",
    description:
      "Balanced capital growth across stable tiers. Elevated crash posteriors trigger mandatory suitability warnings.",
  },
  {
    code: "R4",
    label: "Growth",
    category: "C4",
    allowed: [0, 1, 2, 3],
    drawdown: "-15% to -25%",
    description:
      "Active capital appreciation tolerating cyclical swings. Severe tail-risk regimes remain flagged.",
  },
  {
    code: "R5",
    label: "Aggressive",
    category: "C5",
    allowed: [0, 1, 2, 3, 4],
    drawdown: "> -30%",
    description:
      "Full universe access for high-risk mandates, backed by explicit TreeSHAP risk decompositions.",
  },
];

const PIPELINE_STEPS = [
  {
    num: "1",
    title: "110 leak-free clues",
    body: "90 lagged firm fundamentals (4 to 6 month filing delays), 10 behavioral peer and panic features shifted by t-1, and 10 Ridge-orthogonalized news shocks.",
    meta: "297,577 stock-months (2006 to 2023)",
  },
  {
    num: "2",
    title: "Expanding walk-forward",
    body: "Trained strictly on past years from 2012 to 2022 with per-fold [-5, 5] winsorization and Ridge refits, then scored once on the blind 2023 holdout.",
    meta: "Log-Loss 1.5550 / Severe AUC 0.6804",
  },
  {
    num: "3",
    title: "TreeSHAP and CSRC rules",
    body: "Every risk score breaks down into exact additive feature drivers and maps directly onto CSRC R1 to R5 ceilings with a SHA-256 audit digest.",
    meta: "15% severe-crash warning guardrail",
  },
];

interface SuitabilityAndMethodProps {
  stocks: StockPoint[];
  onEnterProfile: (profileCode: string) => void;
}

export default function SuitabilityAndMethod({
  stocks,
  onEnterProfile,
}: SuitabilityAndMethodProps) {
  const [selectedCode, setSelectedCode] = useState("R3");

  const activeProfile =
    CSRC_PROFILES.find((p) => p.code === selectedCode) || CSRC_PROFILES[2];

  const eligibleCount = useMemo(() => {
    const allowedSet = new Set(activeProfile.allowed);
    return stocks.filter((s) => allowedSet.has(s.predicted_risk)).length;
  }, [stocks, activeProfile]);

  return (
    <>
      {/* Section 01: CSRC Suitability Simulator */}
      <section className="ad-section" id="suitability">
        <div className="ad-wrap">
          <ScrollReveal>
            <h2 className="ad-headline">
              Suitability matched to <span className="soft">every mandate</span>
            </h2>
            <p className="ad-sub">
              Preview how each official CSRC risk tier filters the Dec 2023 universe before opening the interactive cockpit.
            </p>
          </ScrollReveal>

          <ScrollReveal delayMs={80} className="mt-12 grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
            <div className="lg:col-span-5 ad-card overflow-hidden divide-y divide-black/[0.06] flex flex-col justify-center">
              {CSRC_PROFILES.map((p) => {
                const selected = p.code === selectedCode;
                return (
                  <button
                    key={p.code}
                    type="button"
                    onClick={() => setSelectedCode(p.code)}
                    className={`w-full px-6 py-4 text-left flex items-center justify-between transition-colors cursor-pointer ${
                      selected
                        ? "bg-[#047857]/[0.07] text-[#111614]"
                        : "text-[#4b5752] hover:bg-black/[0.025]"
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <span
                        className={`font-mono text-xs px-2.5 py-0.5 rounded-full font-medium ${
                          selected
                            ? "bg-[#047857] text-white"
                            : "bg-[#f0f2f1] text-[#4b5752]"
                        }`}
                      >
                        {p.category} / {p.code}
                      </span>
                      <span className="text-[15px] font-semibold tracking-[-0.01em]">
                        {p.label}
                      </span>
                    </div>
                    <span className="text-xs font-mono text-[#64706b]">{p.drawdown}</span>
                  </button>
                );
              })}
            </div>

            <div className="lg:col-span-7 ad-card p-7 sm:p-9 flex flex-col justify-between gap-6">
              <div className="space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="text-xs font-mono text-[#047857] font-medium">
                      Mandate {activeProfile.category} / {activeProfile.code}
                    </div>
                    <h3 className="text-2xl sm:text-3xl font-semibold tracking-[-0.025em] text-[#111614] mt-1">
                      {activeProfile.label}
                    </h3>
                  </div>
                  <div className="text-right">
                    <div className="text-3xl font-mono font-semibold text-[#047857]">
                      <CountUpNumber value={eligibleCount} durationMs={480} />
                      <span className="text-base text-[#64706b]"> / {stocks.length || 300}</span>
                    </div>
                    <div className="text-xs text-[#64706b]">Eligible in Dec 2023 snapshot</div>
                  </div>
                </div>

                <p className="text-[15.5px] text-[#4b5752] leading-relaxed">
                  {activeProfile.description}
                </p>

                <div className="flex flex-wrap gap-2 pt-4 border-t border-black/[0.06]">
                  {[0, 1, 2, 3, 4].map((tier) => {
                    const permitted = activeProfile.allowed.includes(tier);
                    return (
                      <span
                        key={tier}
                        className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-mono ${
                          permitted
                            ? "bg-[#047857]/10 text-[#047857] font-medium"
                            : "bg-[#f0f2f1] text-[#8a9490] line-through"
                        }`}
                      >
                        {permitted && <Check className="w-3.5 h-3.5" />}
                        <span>{RISK_META[tier].label}</span>
                      </span>
                    );
                  })}
                </div>
              </div>

              <div>
                <button
                  type="button"
                  onClick={() => onEnterProfile(activeProfile.code)}
                  className="ad-pill ad-pill-dark h-11 px-5 text-sm"
                >
                  <ShieldCheck className="w-4 h-4" />
                  <span>Enter cockpit as {activeProfile.code}</span>
                </button>
              </div>
            </div>
          </ScrollReveal>
        </div>
      </section>

      {/* Section 02: Asymmetric editorial methodology (zero 3-card template, zero 4-box KPI row) */}
      <section className="ad-section pt-0" id="architecture">
        <div className="ad-wrap">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-16 items-start">
            <ScrollReveal className="lg:col-span-5 lg:sticky lg:top-28">
              <h2 className="ad-headline !text-left">
                Three clues, <span className="soft">zero peeking ahead</span>
              </h2>
              <p className="mt-4 text-base text-[#4b5752] leading-relaxed">
                Every reporting lag, outlier cap, and news filter runs strictly inside past years before scoring the 37,231 unseen stock-months of 2023.
              </p>

              <div className="mt-10 pt-8 border-t border-black/[0.08] grid grid-cols-2 gap-8">
                <div>
                  <div className="text-4xl sm:text-5xl font-semibold tracking-[-0.035em] text-[#047857]">
                    <CountUpNumber value={9.97} decimals={2} prefix="+" suffix="%" durationMs={900} />
                  </div>
                  <p className="mt-1.5 text-sm text-[#4b5752]">
                    Safest quintile net return in 2023 after 20 bps monthly fees
                  </p>
                </div>
                <div>
                  <div className="text-4xl sm:text-5xl font-semibold tracking-[-0.035em] text-[#111614]">
                    <CountUpNumber value={0.6804} decimals={4} durationMs={900} />
                  </div>
                  <p className="mt-1.5 text-sm text-[#4b5752]">
                    Severe-risk ROC-AUC with 1.5550 calibrated log-loss
                  </p>
                </div>
              </div>
            </ScrollReveal>

            <div className="lg:col-span-7 divide-y divide-black/[0.08] border-y border-black/[0.08]">
              {PIPELINE_STEPS.map((step, idx) => (
                <ScrollReveal
                  key={step.num}
                  delayMs={idx * 70}
                  className="py-8 first:pt-2 grid grid-cols-1 sm:grid-cols-12 gap-4 sm:gap-6 items-baseline"
                >
                  <div className="sm:col-span-2 text-xs font-mono font-semibold text-[#047857]">
                    0{step.num}
                  </div>
                  <div className="sm:col-span-10 space-y-2">
                    <h3 className="text-xl sm:text-2xl font-semibold tracking-[-0.025em] text-[#111614]">
                      {step.title}
                    </h3>
                    <p className="text-[15.5px] text-[#4b5752] leading-relaxed">{step.body}</p>
                    <p className="pt-1 text-xs font-medium text-[#64706b]">{step.meta}</p>
                  </div>
                </ScrollReveal>
              ))}
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
