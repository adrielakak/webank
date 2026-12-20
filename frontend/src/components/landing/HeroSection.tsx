import { useMemo } from "react";
import { ArrowRight, ArrowUpRight } from "lucide-react";
import type { StockPoint } from "../../types";

export const RISK_META: Record<number, { label: string; color: string }> = {
  0: { label: "No Risk", color: "#10b981" },
  1: { label: "Low Risk", color: "#3b82f6" },
  2: { label: "Medium Risk", color: "#f59e0b" },
  3: { label: "High Risk", color: "#f97316" },
  4: { label: "Severe Risk", color: "#ef4444" },
};

interface HeroSectionProps {
  stocks: StockPoint[];
  hoveredStock: StockPoint | null;
  onHoverStock: (stock: StockPoint) => void;
  onOpenCockpit: () => void;
}

export default function HeroSection({
  stocks,
  hoveredStock,
  onHoverStock,
  onOpenCockpit,
}: HeroSectionProps) {
  const scatter = useMemo(() => {
    if (!stocks.length) {
      return { points: [] as StockPoint[], minX: 0, maxX: 0.1, minY: -0.2, maxY: 0.2 };
    }
    const xs = stocks.map((s) => s.risk_x).sort((a, b) => a - b);
    const ys = stocks.map((s) => s.return_y).sort((a, b) => a - b);
    const q = (arr: number[], p: number) =>
      arr[Math.min(arr.length - 1, Math.max(0, Math.floor(arr.length * p)))];
    const minX = q(xs, 0.01);
    const maxX = Math.max(q(xs, 0.99), minX + 0.01);
    const minY = q(ys, 0.02);
    const maxY = Math.max(q(ys, 0.98), minY + 0.05);
    return { points: stocks, minX, maxX, minY, maxY };
  }, [stocks]);

  const zeroTopPct = Math.min(
    92,
    Math.max(8, (1 - (0 - scatter.minY) / (scatter.maxY - scatter.minY || 1)) * 100)
  );

  return (
    <section className="ad-hero" id="hero">
      <div className="ad-wrap grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
        {/* Left: Editorial headline first, zero fake device frame, zero mono slash strip */}
        <div className="lg:col-span-6 text-left">
          <p className="text-sm font-medium text-emerald-400 mb-4">
            China A-Shares Tail-Risk Research (2006 to 2023)
          </p>
          <h1 className="ad-display text-left">
            <span className="soft">Spot crashes,</span>
            <br />
            not exact returns
          </h1>
          <p className="max-w-[520px] mt-6 text-[17px] leading-[1.52] text-white/75">
            Monthly Chinese equity swings are fourteen times larger than average gains. Adastra predicts calibrated five-class crash probabilities with exact TreeSHAP explanations across 4,341 stocks.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3.5">
            <button
              type="button"
              onClick={onOpenCockpit}
              className="ad-pill ad-pill-light ad-pill-lg"
            >
              <span>Open interactive cockpit</span>
              <ArrowRight className="w-4 h-4" />
            </button>
            <a href="#alpha" className="ad-pill ad-pill-glass ad-pill-lg">
              <span>View 2023 backtest</span>
            </a>
          </div>
        </div>

        {/* Right: Clean financial scatter instrument (no MacBook bezel, no fake window dots) */}
        <div className="lg:col-span-6">
          <div className="rounded-[24px] border border-white/[0.1] bg-[#0b120f]/90 overflow-hidden">
            <div className="px-5 py-3.5 border-b border-white/[0.08] flex items-center justify-between">
              <div>
                <div className="text-sm font-medium text-white">Dec 2023 Risk-Return Frontier</div>
                <div className="text-xs text-white/50">
                  Hover any of the {stocks.length || 300} real out-of-sample A-shares
                </div>
              </div>
              <button
                type="button"
                onClick={onOpenCockpit}
                className="inline-flex items-center gap-1 text-xs font-medium text-emerald-400 hover:text-emerald-300 transition-colors cursor-pointer bg-transparent border-0 p-0"
              >
                <span>Explore all</span>
                <ArrowUpRight className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="p-5 pb-3">
              <div className="relative h-[280px] sm:h-[310px]">
                <div
                  className="absolute left-0 right-0 border-t border-dashed border-white/[0.12] pointer-events-none"
                  style={{ top: `${zeroTopPct}%` }}
                />
                {scatter.points.map((s) => {
                  const x = Math.min(
                    100,
                    Math.max(0, ((s.risk_x - scatter.minX) / (scatter.maxX - scatter.minX || 1)) * 100)
                  );
                  const y = Math.min(
                    100,
                    Math.max(0, ((s.return_y - scatter.minY) / (scatter.maxY - scatter.minY || 1)) * 100)
                  );
                  const isActive = hoveredStock?.stkcd === s.stkcd;
                  const color = RISK_META[s.predicted_risk]?.color || "#6b7280";
                  return (
                    <button
                      key={s.stkcd}
                      type="button"
                      onMouseEnter={() => onHoverStock(s)}
                      onFocus={() => onHoverStock(s)}
                      onClick={onOpenCockpit}
                      className="absolute -translate-x-1/2 translate-y-1/2 rounded-full cursor-pointer focus:outline-none"
                      style={{
                        left: `${x}%`,
                        bottom: `${y}%`,
                        width: isActive ? 11 : 6,
                        height: isActive ? 11 : 6,
                        backgroundColor: color,
                        opacity: isActive ? 1 : 0.8,
                        border: isActive ? "2px solid #fff" : "none",
                        zIndex: isActive ? 20 : 1,
                      }}
                      aria-label={`Stock ${String(s.stkcd).padStart(6, "0")} ${s.risk_label}`}
                    />
                  );
                })}
              </div>

              <div className="flex items-center justify-between pt-3 text-[11px] text-white/45">
                <span>Lower predicted crash risk</span>
                <span>Higher predicted crash risk</span>
              </div>
            </div>

            <div className="px-5 py-3.5 border-t border-white/[0.08] bg-black/35 flex flex-wrap items-center justify-between gap-3 text-xs">
              {hoveredStock ? (
                <>
                  <div className="flex items-center gap-2.5">
                    <span
                      className="w-2 h-2 rounded-full shrink-0"
                      style={{ backgroundColor: RISK_META[hoveredStock.predicted_risk]?.color || "#6b7280" }}
                    />
                    <span className="font-mono font-medium text-white">
                      #{String(hoveredStock.stkcd).padStart(6, "0")}
                    </span>
                    <span className="text-white/60">{hoveredStock.sector}</span>
                  </div>
                  <div className="flex items-center gap-4">
                    <span className="text-white/65">{hoveredStock.risk_label}</span>
                    <span
                      className={`font-mono font-medium ${
                        hoveredStock.return_y >= 0 ? "text-emerald-400" : "text-red-400"
                      }`}
                    >
                      {hoveredStock.return_y >= 0 ? "+" : ""}
                      {(hoveredStock.return_y * 100).toFixed(2)}%
                    </span>
                  </div>
                </>
              ) : (
                <span className="text-white/45">Loading Dec 2023 coordinates</span>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
