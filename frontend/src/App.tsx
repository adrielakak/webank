import { useState, useEffect, lazy, Suspense } from "react";
import { ThemeProvider } from "./components/theme-provider";
import { ErrorBoundary } from "./components/ErrorBoundary";

const LandingPage = lazy(() => import("./pages/Landing"));
const Platform = lazy(() => import("./pages/Platform"));
const Team = lazy(() => import("./pages/Team"));
const Legal = lazy(() => import("./pages/Legal"));

function PageFallback() {
  return (
    <div className="min-h-screen w-full bg-[#070B09] flex flex-col items-center justify-center text-[#9BA39F]">
      <div className="w-6 h-6 border-2 border-white/10 border-t-emerald-500 rounded-full animate-spin mb-3" />
      <span className="text-xs font-mono tracking-wider text-[#68706C]">Loading Adastra</span>
    </div>
  );
}

export default function App() {
  const [currentPath, setCurrentPath] = useState(window.location.hash || "#/");
  const [autoOpenAssessment, setAutoOpenAssessment] = useState(false);
  const [initialProfile, setInitialProfile] = useState<string | undefined>(undefined);

  useEffect(() => {
    const handleHashChange = () => {
      const hash = window.location.hash || "#/";
      setCurrentPath(hash);
      if (hash.includes("kyc=true") || hash.includes("assessment=true")) {
        setAutoOpenAssessment(true);
      }
    };
    window.addEventListener("hashchange", handleHashChange);
    return () => window.removeEventListener("hashchange", handleHashChange);
  }, []);

  const navigate = (path: string) => {
    window.location.hash = path;
    setCurrentPath(path);
    window.scrollTo(0, 0);
  };

  const handleLaunchCockpit = (options?: { openAssessment?: boolean; targetProfile?: string }) => {
    setAutoOpenAssessment(options?.openAssessment ?? false);
    if (options?.targetProfile) {
      setInitialProfile(options.targetProfile);
    }
    navigate("#app");
  };

  return (
    <ThemeProvider defaultTheme="dark" storageKey="vite-ui-theme">
      <div className="min-h-screen font-sans antialiased">
        <ErrorBoundary fallbackTitle="Cockpit Error Encountered">
          <Suspense fallback={<PageFallback />}>
            {currentPath.startsWith("#app") ? (
              <Platform
                onNavigateHome={() => navigate("#/")}
                initialOpenAssessment={autoOpenAssessment}
                initialProfile={initialProfile}
              />
            ) : currentPath === "#team" ? (
              <Team onNavigateHome={() => navigate("#/")} />
            ) : currentPath === "#legal" ? (
              <Legal onNavigateHome={() => navigate("#/")} />
            ) : (
              <LandingPage
                onNavigateApp={handleLaunchCockpit}
                onNavigateTeam={() => navigate("#team")}
                onNavigateLegal={() => navigate("#legal")}
              />
            )}
          </Suspense>
        </ErrorBoundary>
      </div>
    </ThemeProvider>
  );
}
