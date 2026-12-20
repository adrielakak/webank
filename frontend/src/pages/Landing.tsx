import { useEffect, useState } from "react";
import Navbar from "../components/layout/Navbar";
import HeroSection from "../components/landing/HeroSection";
import SuitabilityAndMethod from "../components/landing/SuitabilityAndMethod";
import TreeShapSection from "../components/landing/TreeShapSection";
import BacktestSection from "../components/landing/BacktestSection";
import ReproduceFaqFooter from "../components/landing/ReproduceFaqFooter";
import { fetchCaseStudies, fetchQuintileData, fetchStocks } from "../api";
import type {
  BacktestMonthSeries,
  BacktestQuadrant,
  BacktestSummary,
  CaseStudy,
  QuintileMonth,
  QuintileSummary,
  StockPoint,
} from "../types";

interface LandingProps {
  onNavigateApp: (options?: { openAssessment?: boolean; targetProfile?: string }) => void;
  onNavigateTeam?: () => void;
  onNavigateLegal?: () => void;
}

export default function Landing({ onNavigateApp, onNavigateTeam, onNavigateLegal }: LandingProps) {
  const [stocks, setStocks] = useState<StockPoint[]>([]);
  const [hoveredStock, setHoveredStock] = useState<StockPoint | null>(null);
  const [caseStudies, setCaseStudies] = useState<CaseStudy[]>([]);
  const [quintileMonthly, setQuintileMonthly] = useState<QuintileMonth[]>([]);
  const [quintileSummary, setQuintileSummary] = useState<QuintileSummary[]>([]);
  const [quadrantMonthly, setQuadrantMonthly] = useState<BacktestMonthSeries[]>([]);
  const [quadrants, setQuadrants] = useState<BacktestQuadrant[]>([]);
  const [backtestSummary, setBacktestSummary] = useState<BacktestSummary | null>(null);

  useEffect(() => {
    let active = true;

    fetchStocks("2023-12-31")
      .then((res) => {
        if (!active) return;
        setStocks(res.stocks);
        const crash = res.stocks.find((s) => s.stkcd === 628);
        setHoveredStock(crash || res.stocks[0] || null);
      })
      .catch(() => {});

    fetchCaseStudies()
      .then((res) => {
        if (active) setCaseStudies(res);
      })
      .catch(() => {});

    fetchQuintileData()
      .then((res) => {
        if (!active) return;
        setQuintileMonthly(res.monthly);
        setQuintileSummary(res.summary);
        setQuadrantMonthly(res.quadrantMonthly);
        setQuadrants(res.quadrants);
        setBacktestSummary(res.backtestSummary);
      })
      .catch(() => {});

    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="min-h-screen bg-[#f5f5f7] text-[#111614] flex flex-col">
      <Navbar
        onLaunch={() => onNavigateApp({ openAssessment: false })}
        onNavigateTeam={onNavigateTeam}
      />

      <main className="ad-main flex-1">
        <HeroSection
          stocks={stocks}
          hoveredStock={hoveredStock}
          onHoverStock={setHoveredStock}
          onOpenCockpit={() => onNavigateApp({ openAssessment: false })}
        />

        <SuitabilityAndMethod
          stocks={stocks}
          onEnterProfile={(profileCode) =>
            onNavigateApp({ openAssessment: false, targetProfile: profileCode })
          }
        />

        <TreeShapSection caseStudies={caseStudies} />

        <BacktestSection
          quintileMonthly={quintileMonthly}
          quintileSummary={quintileSummary}
          quadrantMonthly={quadrantMonthly}
          quadrants={quadrants}
          backtestSummary={backtestSummary}
        />

        <ReproduceFaqFooter
          onOpenCockpit={() => onNavigateApp({ openAssessment: false })}
          onNavigateTeam={onNavigateTeam}
          onNavigateLegal={onNavigateLegal}
        />
      </main>
    </div>
  );
}
