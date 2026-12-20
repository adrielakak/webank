import { useState } from "react";
import { ArrowRight, Check, Copy } from "lucide-react";
import AdastraLogo from "../ui/AdastraLogo";
import { CountUpNumber, ScrollReveal } from "../ui/MotionPrimitives";

const REPRO_CMD = "python3 report/code/02_ml_pipeline_v5.py && python3 report/code/03_backtest_2023.py";

const FAQS = [
  {
    q: "Why predict five crash-risk tiers instead of exact monthly returns?",
    a: "In China A-shares, monthly return standard deviation (15.4%) is fourteen times larger than the mean gain (+1.1%). Five calibrated probability buckets reduce noise and map directly onto CSRC R1 to R5 investor-suitability rules.",
  },
  {
    q: "How does Adastra guarantee zero look-ahead bias?",
    a: "Five walls are enforced in code: 4- and 6-month accounting filing lags, t-1 lagged peer rewards, fold-only [-5, 5] outlier capping, pre-2023 news PCA, and expanding-window Ridge news orthogonalization refitted inside every year prior to scoring.",
  },
  {
    q: "Why benchmark against equal-weighted A-shares (+2.66%) instead of CSI 300 (-11.38%)?",
    a: "Because our model evaluates all investable China A-shares equally. Comparing against the exact investable universe eliminates mega-cap selection bias and follows CFA/GIPS presentation discipline.",
  },
  {
    q: "Does this web cockpit require a live Python backend?",
    a: "No. Everything on this site and inside the interactive cockpit runs locally in your browser from precomputed, verified 2023 out-of-sample inference snapshots, while automatically connecting to FastAPI when run locally.",
  },
];

interface ReproduceFaqFooterProps {
  onOpenCockpit: () => void;
  onNavigateTeam?: () => void;
  onNavigateLegal?: () => void;
}

export default function ReproduceFaqFooter({
  onOpenCockpit,
  onNavigateTeam,
  onNavigateLegal,
}: ReproduceFaqFooterProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard?.writeText(REPRO_CMD).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    });
  };

  return (
    <>
      <section className="ad-section pt-0" id="reproduce">
        <div className="ad-wrap ad-wrap-narrow">
          <ScrollReveal>
            <h2 className="ad-headline">
              Reproduce locally, <span className="soft">verify every number</span>
            </h2>
            <p className="ad-sub">
              Every table, figure, and TreeSHAP case study comes from our standalone, leak-free Python scripts.
            </p>
          </ScrollReveal>

          <ScrollReveal delayMs={70} className="ad-terminal mt-10">
            <div className="relative px-5 py-5 sm:px-6 sm:py-6 font-mono text-xs sm:text-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="overflow-x-auto space-y-1">
                <p className="m-0 text-white/45"># Run leak-free LightGBM walk-forward and 2023 holdout</p>
                <p className="m-0 text-white break-all sm:whitespace-nowrap">
                  <span className="text-emerald-400 mr-2">$</span>
                  {REPRO_CMD}
                </p>
              </div>
              <button
                type="button"
                onClick={handleCopy}
                className="ad-pill ad-pill-sm bg-white/15 hover:bg-white/25 text-white shrink-0 w-full sm:w-auto"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-300" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copied ? "Copied" : "Copy"}</span>
              </button>
            </div>
          </ScrollReveal>

          <ScrollReveal delayMs={100} className="ad-faq mt-12 grid gap-2.5">
            <div id="faq" className="grid gap-2.5">
              {FAQS.map((item) => (
                <details key={item.q}>
                  <summary>{item.q}</summary>
                  <p>{item.a}</p>
                </details>
              ))}
            </div>
          </ScrollReveal>
        </div>
      </section>

      {/* Final Dark Rounded CTA Card */}
      <section className="ad-section pt-0">
        <div className="ad-wrap">
          <ScrollReveal className="ad-dark-stage px-7 py-14 sm:px-14 sm:py-20 text-center">
            <div className="relative z-10 max-w-2xl mx-auto">
              <h2 className="ad-display-sm">
                Explore all <CountUpNumber value={37231} locale durationMs={900} /> predictions in the cockpit
              </h2>
              <p className="mt-4 text-base sm:text-lg text-white/75 leading-relaxed">
                Inspect every stock on the 2D risk-return frontier, run CSRC suitability profiling, and read exact TreeSHAP breakdowns.
              </p>
              <div className="mt-8 flex flex-wrap items-center justify-center gap-3.5">
                <button
                  type="button"
                  onClick={onOpenCockpit}
                  className="ad-pill ad-pill-light ad-pill-lg"
                >
                  <span>Open interactive cockpit</span>
                  <ArrowRight className="w-4 h-4" />
                </button>
                <a
                  href="https://github.com/adrielakak/webank"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="ad-pill ad-pill-glass ad-pill-lg"
                >
                  <span>View on GitHub</span>
                </a>
              </div>
            </div>
          </ScrollReveal>
        </div>
      </section>

      <footer className="ad-footer py-10">
        <div className="ad-wrap flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-xs text-[#64706b] border-t border-black/[0.08] pt-8">
          <div className="flex items-center gap-4">
            <AdastraLogo variant="light" />
            <span>Team Adastra, 2026</span>
          </div>
          <div className="flex items-center gap-6">
            <button
              type="button"
              onClick={onOpenCockpit}
              className="hover:text-[#111614] transition-colors cursor-pointer bg-transparent border-0 p-0"
            >
              Cockpit
            </button>
            {onNavigateTeam && (
              <button
                type="button"
                onClick={onNavigateTeam}
                className="hover:text-[#111614] transition-colors cursor-pointer bg-transparent border-0 p-0"
              >
                Team
              </button>
            )}
            {onNavigateLegal && (
              <button
                type="button"
                onClick={onNavigateLegal}
                className="hover:text-[#111614] transition-colors cursor-pointer bg-transparent border-0 p-0"
              >
                Legal
              </button>
            )}
          </div>
        </div>
      </footer>
    </>
  );
}
