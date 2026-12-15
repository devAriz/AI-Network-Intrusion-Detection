import { useEffect, useState } from "react";
import Masthead from "./components/Masthead.jsx";
import OverviewPage from "./components/OverviewPage.jsx";
import AnalyzePage from "./components/AnalyzePage.jsx";
import AlertsPage from "./components/AlertsPage.jsx";
import AttacksPage from "./components/AttacksPage.jsx";
import PerformancePage from "./components/PerformancePage.jsx";
import AboutPage from "./components/AboutPage.jsx";
import useOverviewState from "./useOverviewState.js";
import useAnalyzeState from "./useAnalyzeState.js";
import useAlertsState from "./useAlertsState.js";
import useAttackState from "./useAttackState.js";
import useFileComparison from "./useFileComparison.js";
import { viewFromHash } from "./views.js";

export default function App() {
  // The view comes from the address (#/overview, #/analyze, ...), so Back and Forward work.
  const [view, setView] = useState(() => viewFromHash(window.location.hash));
  // Kept here, above the views, so each page's choices and results survive a visit elsewhere.
  const overview = useOverviewState();
  const analyze = useAnalyzeState();
  // Alerts shows the flagged rows of the Analyze CSV results, so both pages share one file.
  const alerts = useAlertsState(analyze.result);
  const attacks = useAttackState();
  // The other models' labels for the current analysis, for Attack Statistics.
  const fileComparison = useFileComparison(analyze);
  const [comparison, setComparison] = useState(overview.model.id);

  useEffect(() => {
    const onHashChange = () => {
      setView(viewFromHash(window.location.hash));
      document.getElementById("main").focus({ preventScroll: true });
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  useEffect(() => {
    document.title = view.id === "overview" ? "Network Intrusion Detection" : `${view.title} | Network Intrusion Detection`;
    window.scrollTo(0, 0);
  }, [view]);

  let page;
  if (view.id === "overview") page = <OverviewPage state={overview} />;
  else if (view.id === "analyze") page = <AnalyzePage state={analyze} />;
  else if (view.id === "alerts") page = <AlertsPage analyze={analyze} alerts={alerts} />;
  else if (view.id === "attacks") {
    page = <AttacksPage state={attacks} overview={overview} analyze={analyze} comparison={fileComparison} />;
  }
  else if (view.id === "performance") page = <PerformancePage selected={comparison} onSelect={setComparison} />;
  else page = <AboutPage />;

  return (
    <div className="page">
      <Masthead current={view.id} flags={analyze.current ? analyze.result.counts.Suspicious : null} />
      <main id="main" tabIndex={-1} aria-label={view.title}>
        {/* Keyed by view, so each page change plays a short fade-in (none with reduced motion). */}
        <div key={view.id} className="view-enter">{page}</div>
      </main>
      <footer className="foot"><span>AI-Based Network Intrusion Detection System</span>
        <span>Recorded traffic only · Educational use</span></footer>
    </div>
  );
}
