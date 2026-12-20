import { ArrowLeft } from "lucide-react";
import AdastraLogo from "../components/ui/AdastraLogo";

interface TeamProps {
  onNavigateHome: () => void;
}

export default function Team({ onNavigateHome }: TeamProps) {
  const teamMembers = [
    { name: "Adriel Kourlate", role: "Team Adastra Member" },
    { name: "Khushi Mistry", role: "Team Adastra Member" },
    { name: "Dong Zixuan", role: "Team Adastra Member" },
    { name: "Aadithyan Sajith Kumar", role: "Team Adastra Member" },
  ];

  const advisor = {
    name: "Prof. Halis Sak",
    role: "Academic Advisor and Faculty Mentor",
    affiliation: "Business Analytics and Quantitative Finance Supervision",
  };

  return (
    <div className="min-h-screen bg-[#f5f5f7] text-[#111614] flex flex-col items-center py-14 md:py-20 px-5 md:px-10">
      <div className="max-w-4xl w-full">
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

        <p className="text-xs font-mono text-[#047857] mb-3">Team Adastra, 2026</p>
        <h1 className="text-4xl sm:text-5xl font-semibold tracking-[-0.03em] leading-[1.06] mb-3">
          Research and engineering team
        </h1>
        <p className="text-[#4b5752] mb-12 max-w-xl text-base leading-relaxed">
          Four students building explainable tail-risk intelligence and CSRC suitability analytics for China A-Shares.
        </p>

        <h2 className="text-xs font-mono text-[#64706b] mb-4">Core members</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-10">
          {teamMembers.map((member) => (
            <div key={member.name} className="ad-tile p-6 flex flex-col gap-1.5">
              <h3 className="text-base font-semibold tracking-[-0.015em] text-[#111614]">{member.name}</h3>
              <p className="text-xs font-mono text-[#4b5752]">{member.role}</p>
            </div>
          ))}
        </div>

        <h2 className="text-xs font-mono text-[#64706b] mb-4">Academic supervision</h2>
        <div className="ad-tile p-6 flex flex-col gap-1.5">
          <h3 className="text-base font-semibold tracking-[-0.015em] text-[#111614]">{advisor.name}</h3>
          <p className="text-xs font-mono text-[#047857]">{advisor.role}</p>
          <p className="text-sm text-[#4b5752] mt-1">{advisor.affiliation}</p>
        </div>
      </div>
    </div>
  );
}
