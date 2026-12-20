import { ArrowLeft } from "lucide-react";
import AdastraLogo from "../components/ui/AdastraLogo";

interface LegalProps {
  onNavigateHome: () => void;
}

export default function Legal({ onNavigateHome }: LegalProps) {
  return (
    <div className="min-h-screen bg-[#f5f5f7] text-[#111614] flex flex-col items-center py-14 md:py-20 px-5 md:px-10">
      <div className="max-w-3xl w-full">
        <div className="flex items-center justify-between mb-12">
          <button
            type="button"
            onClick={onNavigateHome}
            className="ad-pill ad-pill-sm bg-white text-[#111614] border border-black/10 hover:bg-[#e8ecea]"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Back to home</span>
          </button>
          <AdastraLogo variant="light" />
        </div>

        <h1 className="text-4xl sm:text-5xl font-semibold tracking-[-0.03em] leading-[1.06] mb-10">
          Legal and terms
        </h1>

        <div className="space-y-5 text-sm text-[#4b5752] leading-relaxed">
          <section className="ad-tile p-7 space-y-3">
            <h2 className="text-lg font-semibold tracking-[-0.02em] text-[#111614]">Academic disclaimer</h2>
            <p>
              Adastra is an academic research interface built for quantitative risk analytics and educational demonstration. Nothing presented on this platform constitutes licensed financial or investment advice.
            </p>
            <p>
              All 2023 out-of-sample figures come from historical expanding-window backtests with explicit statistical caveats. Past performance does not guarantee future results.
            </p>
          </section>

          <section className="ad-tile p-7 space-y-3">
            <h2 className="text-lg font-semibold tracking-[-0.02em] text-[#111614]">Data and privacy</h2>
            <p>
              The static 2023 demo snapshot serves pre-aggregated model inference outputs in the browser. Proprietary raw CSMAR market datasets are excluded from the repository and client bundle.
            </p>
            <p>
              When using the client-side KYC simulator, your selected risk profile is stored locally in browser storage and is never transmitted to third-party servers.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
