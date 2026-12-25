import { AlertTriangle, ChevronDown, CircleHelp, CirclePause, Eye, ShieldAlert } from "lucide-react";
import { alertDoubt, clock, describeAlert, headline, sevenNumbers } from "../useLiveState.js";
import CopyCommand from "./CopyCommand.jsx";
import SpotlightCard from "./reactbits/SpotlightCard.jsx";
import "../radar.css";
import "../live.css";

const START = String.raw`.\.venv312\Scripts\python.exe live_detector.py --interface Wi-Fi`;
const ICONS = { alert: ShieldAlert, unsure: CircleHelp, stopped: CirclePause, quiet: Eye, waiting: Eye };

function Tile({ label, value, note }) {
  return (
    <SpotlightCard className="metric-tile">
      <span className="metric-tile-label">{label}</span>
      <strong className="metric-tile-value">{value}</strong>
      <span className="metric-tile-sub">{note}</span>
    </SpotlightCard>
  );
}

function Alert({ alert, open }) {
  const doubt = alertDoubt(alert);
  return (
    <details className="live-alert" open={open}>
      <summary>
        <span className="live-alert-time">{clock(alert.raised_us)}</span>
        <span className="live-alert-what">
          <strong>{describeAlert(alert.numbers)}</strong>
          <span>{alert.source} to {alert.target}</span>
          {doubt && <span className="live-alert-doubt">Unreliable window</span>}
        </span>
        <span className="live-alert-score">Score {alert.chance.toFixed(2)}</span>
        <ChevronDown className="live-alert-arrow" size={18} aria-hidden="true" />
      </summary>
      <p className="live-alert-note">
        The seven numbers the model used
        {alert.windows > 1 ? `, from the strongest of ${alert.windows} windows` : ""}. It alerts at a score of 0.30 or more.
        {doubt && <strong> {doubt}</strong>}
      </p>
      <dl className="live-numbers">
        {sevenNumbers(alert.numbers).map(([label, value]) => (
          <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
        ))}
      </dl>
    </details>
  );
}

export default function LiveMonitorPage({ state: { status, error } }) {
  const top = error ? { tone: "stopped", title: "No connection to the dashboard", detail: error }
    : status ? headline(status)
      : { tone: "waiting", title: "Checking the detector", detail: "" };
  const Icon = ICONS[top.tone];
  const running = status?.running === true;

  return (
    <section className="live-page" aria-labelledby="live-heading">
      <h2 id="live-heading" className="page-title">Live Monitor</h2>
      <p className="lede">
        Watches how each device behaves towards another for 30 seconds, then asks a small model
        whether it looks like an attack.
      </p>
      <div className="scope-banner" role="note">
        <AlertTriangle size={18} aria-hidden="true" />
        <span>
          Finds noisy patterns only, such as port scans and connection floods. It can miss long,
          paused and IPv6 connections. It does not find hidden malware or botnets. An alert is an
          estimate, not proof.
        </span>
      </div>

      <div className={`live-headline is-${top.tone}`} data-testid="live-headline">
        <Icon size={34} aria-hidden="true" />
        <div>
          {/* Only the short title is read aloud, so a screen reader isn't interrupted all the time. */}
          <strong role="status">{top.title}</strong>
          {top.detail && <p>{top.detail}</p>}
        </div>
      </div>

      {running && (
        <div className="radar-metrics">
          <Tile label="Connections this window" value={status.window.connections.toLocaleString("en-US")}
            note={`Finished since ${clock(status.window.start_us)}`} />
          <Tile label="Still open" value={status.open_connections.toLocaleString("en-US")} note="Counted when they end" />
          <Tile label="Delay" value={`${status.lag_seconds.toFixed(1)} s`} note="Over 5 seconds is unreliable" />
          <Tile label="Packets lost" value={status.dropped.toLocaleString("en-US")} note="Since the detector started" />
        </div>
      )}

      {status && !running && (
        <div className="stream-panel">
          <h3 className="section-title">Start the detector</h3>
          <p className="live-start">
            Run this in a second PowerShell window, from the project folder. Use it only on your own
            network, and tell everyone connected to it first.
          </p>
          <CopyCommand text={START} />
        </div>
      )}

      {status && (running || status.alerts.length > 0) && (
        <div className="stream-panel">
          <h3 className="section-title">{running ? "Latest alerts" : "Alerts before it stopped"}</h3>
          {status.alerts.length === 0 ? <p className="live-start">None so far.</p>
            : status.alerts.map((alert, index) => (
              <Alert key={`${alert.start_us} ${alert.source} ${alert.target}`} alert={alert} open={index === 0} />
            ))}
          {running && status.recording && <p className="live-start">This session is being recorded, without real addresses.</p>}
        </div>
      )}
    </section>
  );
}
