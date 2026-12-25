import { useEffect, useState } from "react";
import Masthead from "./components/Masthead.jsx";
import OverviewPage from "./components/OverviewPage.jsx";
import AnalyzePage from "./components/AnalyzePage.jsx";
import AlertsPage from "./components/AlertsPage.jsx";
import AttacksPage from "./components/AttacksPage.jsx";
import PerformancePage from "./components/PerformancePage.jsx";
import AboutPage from "./components/AboutPage.jsx";
import AttackRadarPage from "./components/AttackRadarPage.jsx";
import SneakGamePage from "./components/SneakGamePage.jsx";
import LiveMonitorPage from "./components/LiveMonitorPage.jsx";
import PhonePlayPage from "./components/PhonePlayPage.jsx";
import useOverviewState from "./useOverviewState.js";
import useAnalyzeState from "./useAnalyzeState.js";
import useAlertsState from "./useAlertsState.js";
import useAttackState from "./useAttackState.js";
import useFileComparison from "./useFileComparison.js";
import useRadarState from "./useRadarState.js";
import useGameState from "./useGameState.js";
import useLiveState from "./useLiveState.js";
import { fetchLiveStatus } from "./radarApi.js";
import { viewFromHash } from "./views.js";

function isPhonePlayRoute() {
  const path = window.location.pathname.replace(/\/+$/, "");
  const hash = window.location.hash.replace(/^#\/?/, "");
  return path === "/play" || hash === "play";
}

function RadarUnavailable({ available }) {
  if (available === null) return null;
  if (available !== false) return <p>Could not check Radar availability. Restart the dashboard and reload.</p>;
  return <p>Attack Radar and the game need optional files missing from this copy.</p>;
}

function LiveUnavailable({ available }) {
  if (available === null) return null;
  if (available !== false) return <p>Could not check the live detector. Restart the dashboard and reload.</p>;
  return <p>Live Monitor needs the live model, which is missing from this copy.</p>;
}

function DashboardApp({ available }) {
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
  // Radar and Game hooks only fetch/poll while their tab is active.
  const radar = useRadarState(available === true && view.id === "radar");
  const game = useGameState(available === true && view.id === "game");
  // null = not checked yet, undefined = the check failed.
  const [liveAvailable, setLiveAvailable] = useState(null);
  const live = useLiveState(liveAvailable === true && view.id === "live");

  useEffect(() => {
    const controller = new AbortController();
    fetchLiveStatus(controller.signal).then((status) => {
      if (!status.aborted) setLiveAvailable(status.ok ? status.available : undefined);
    });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const onHashChange = () => {
      setView(viewFromHash(window.location.hash));
      document.getElementById("main")?.focus({ preventScroll: true });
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
  else if (view.requiresRadar && available !== true) page = <RadarUnavailable available={available} />;
  else if (view.requiresLive && liveAvailable !== true) page = <LiveUnavailable available={liveAvailable} />;
  else if (view.id === "live") page = <LiveMonitorPage state={live} />;
  else if (view.id === "radar") page = <AttackRadarPage state={radar} />;
  else if (view.id === "game") page = <SneakGamePage state={game} />;
  else page = <AboutPage />;

  return (
    <div className="page">
      <Masthead available={available === true} liveAvailable={liveAvailable === true} current={view.id} flags={analyze.current ? analyze.result.counts.Suspicious : null} />
      <main id="main" tabIndex={-1} aria-label={view.title}>
        {/* Keyed by view, so each page change plays a short fade-in (none with reduced motion). */}
        <div key={view.id} className="view-enter">{page}</div>
      </main>
      <footer className="foot"><span>AI-Based Network Intrusion Detection System</span>
        <span>{view.id === "live" ? "Our own network only" : "Recorded traffic only"} · Educational use</span></footer>
    </div>
  );
}

export default function App() {
  const [available, setAvailable] = useState(null);
  useEffect(() => {
    fetch("/api/game/info")
      .then(response => response.json())
      .then(info => setAvailable(info.radarAvailable))
      .catch(() => setAvailable(undefined));
  }, []);

  const [phonePlay, setPhonePlay] = useState(() => isPhonePlayRoute());

  useEffect(() => {
    const sync = () => setPhonePlay(isPhonePlayRoute());
    window.addEventListener("hashchange", sync);
    window.addEventListener("popstate", sync);
    return () => {
      window.removeEventListener("hashchange", sync);
      window.removeEventListener("popstate", sync);
    };
  }, []);

  useEffect(() => {
    if (phonePlay) document.title = "Sneak Past the AI | Classroom Play";
  }, [phonePlay]);

  if (!phonePlay) return <DashboardApp available={available} />;
  return available === true ? <PhonePlayPage /> : <main className="page"><RadarUnavailable available={available} /></main>;
}
