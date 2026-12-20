import { useEffect, useRef, useState } from "react";
import AdastraLogo from "../ui/AdastraLogo";

interface NavbarProps {
  onLaunch: () => void;
  onNavigateTeam?: () => void;
}

const SECTIONS = [
  { id: "hero", index: "00", label: "Overview" },
  { id: "suitability", index: "01", label: "Suitability" },
  { id: "architecture", index: "02", label: "Method" },
  { id: "showcase", index: "03", label: "TreeSHAP" },
  { id: "alpha", index: "04", label: "Backtest" },
  { id: "reproduce", index: "05", label: "Reproduce" },
];

export default function Navbar({ onLaunch, onNavigateTeam }: NavbarProps) {
  const [isCompact, setIsCompact] = useState(false);
  const [isLight, setIsLight] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const [progress, setProgress] = useState(0);
  const [activeSection, setActiveSection] = useState(SECTIONS[0]);
  const navRef = useRef<HTMLElement>(null);

  useEffect(() => {
    let raf = 0;

    const update = () => {
      raf = 0;
      const y = window.scrollY;
      setIsCompact(y > 80);

      const heroEl = document.getElementById("hero");
      if (heroEl) {
        const rect = heroEl.getBoundingClientRect();
        setIsLight(rect.bottom <= 68);
      }

      const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      const pct = Math.min(100, Math.max(0, Math.round((y / maxScroll) * 100)));
      setProgress(pct);

      const probe = y + window.innerHeight * 0.32;
      let current = SECTIONS[0];
      for (const sec of SECTIONS) {
        const el = document.getElementById(sec.id);
        if (el && el.offsetTop <= probe) {
          current = sec;
        }
      }
      setActiveSection(current);
    };

    const onScroll = () => {
      if (!raf) raf = window.requestAnimationFrame(update);
    };

    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (raf) window.cancelAnimationFrame(raf);
    };
  }, []);

  useEffect(() => {
    if (!isOpen) return;
    const onDocClick = (e: MouseEvent) => {
      if (navRef.current && !navRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("click", onDocClick);
    return () => document.removeEventListener("click", onDocClick);
  }, [isOpen]);

  const scrollToSection = (e: React.MouseEvent<HTMLAnchorElement>, id: string) => {
    e.preventDefault();
    setIsOpen(false);
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  const navClasses = [
    "ad-nav",
    isLight ? "light" : "",
    isCompact ? "island-compact" : "",
    isOpen ? "island-open" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <header
      ref={navRef}
      className={navClasses}
      onMouseEnter={() => setIsOpen(true)}
      onMouseLeave={() => setIsOpen(false)}
    >
      <div className="ad-nav-inner">
        <a
          href="#hero"
          onClick={(e) => {
            e.preventDefault();
            setIsOpen(false);
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
          className="ad-brand focus:outline-none"
          aria-label="Adastra home"
        >
          <AdastraLogo variant={isLight ? "light" : "dark"} />
        </a>

        <button
          type="button"
          className="ad-island-status"
          onClick={() => setIsOpen((v) => !v)}
          aria-label="Toggle navigation"
          aria-expanded={isOpen}
        >
          <span className="ad-island-dot" aria-hidden="true" />
          <span className="ad-island-section-wrap">
            <span className="ad-island-index">{activeSection.index}</span>
            <span className="ad-island-sep" aria-hidden="true">/</span>
            <span>{activeSection.label}</span>
          </span>
          <span className="ad-island-percent">{progress}%</span>
        </button>

        <nav className="ad-nav-links" aria-label="Main navigation">
          {SECTIONS.slice(1).map((sec) => (
            <a
              key={sec.id}
              href={`#${sec.id}`}
              onClick={(e) => scrollToSection(e, sec.id)}
              className={activeSection.id === sec.id ? "active-nav" : ""}
            >
              {sec.label}
            </a>
          ))}
          {onNavigateTeam && (
            <button
              type="button"
              onClick={() => {
                setIsOpen(false);
                onNavigateTeam();
              }}
            >
              Team
            </button>
          )}
        </nav>

        <button
          type="button"
          onClick={() => {
            setIsOpen(false);
            onLaunch();
          }}
          className="ad-pill ad-pill-sm ad-pill-light ad-nav-cta"
        >
          Open cockpit
        </button>
      </div>

      <div className="ad-progress-track" aria-hidden="true">
        <div
          className="ad-progress-bar"
          style={{ transform: `scaleX(${progress / 100})` }}
        />
      </div>
    </header>
  );
}
