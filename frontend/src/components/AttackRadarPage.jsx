import { AlertTriangle, Pause, Play, Radio, RotateCcw, ShieldAlert } from "lucide-react";
import { formatReplayClock } from "../useRadarState.js";
import SquaresGrid from "./reactbits/SquaresGrid.jsx";
import SpotlightCard from "./reactbits/SpotlightCard.jsx";
import DecryptedText from "./reactbits/DecryptedText.jsx";
import ShinyBadge from "./reactbits/ShinyBadge.jsx";
import "../radar.css";

const OUTCOME_LABELS = {
  caught: "Caught",
  missed: "Missed scan",
  false_alarm: "False alarm",
  correct_normal: "Normal",
};

function flagSummary(features) {
  const tags = [];
  if (features["SYN Flag Count"]) tags.push(`SYN:${features["SYN Flag Count"]}`);
  if (features["ACK Flag Count"]) tags.push(`ACK:${features["ACK Flag Count"]}`);
  if (features["Bwd RST Flags"]) tags.push(`BwdRST:${features["Bwd RST Flags"]}`);
  if (features["Fwd RST Flags"]) tags.push(`FwdRST:${features["Fwd RST Flags"]}`);
  if (features["FIN Flag Count"]) tags.push(`FIN:${features["FIN Flag Count"]}`);
  if (features["PSH Flag Count"]) tags.push(`PSH:${features["PSH Flag Count"]}`);
  if (features["URG Flag Count"]) tags.push(`URG:${features["URG Flag Count"]}`);
  return tags.length ? tags.join(" ") : "None";
}

function RadarScope({ events, playing }) {
  // Plot the 24 most recent judged flows as radial blips (angle from seq, radius from score).
  const blips = events.slice(0, 24).map((event) => {
    const angle = ((event.seq * 137.5) % 360) * (Math.PI / 180);
    const radius = 18 + Math.min(1, Math.max(0, event.score)) * 58;
    return {
      seq: event.seq,
      x: 88 + Math.cos(angle) * radius,
      y: 88 + Math.sin(angle) * radius,
      outcome: event.outcome,
    };
  });

  return (
    <div className="radar-scope-wrap" aria-hidden="true">
      <svg className="radar-scope" viewBox="0 0 176 176">
        <circle cx="88" cy="88" r="82" fill="#08131f" stroke="#2b4a61" strokeWidth="1.5" />
        <circle cx="88" cy="88" r="56" fill="none" stroke="#1d384c" strokeDasharray="3 4" />
        <circle cx="88" cy="88" r="32" fill="none" stroke="#1d384c" strokeDasharray="3 4" />
        <line x1="88" y1="6" x2="88" y2="170" stroke="#1a3144" />
        <line x1="6" y1="88" x2="170" y2="88" stroke="#1a3144" />
        <g className={`radar-sweep ${playing ? "is-playing" : ""}`}>
          <path d="M88,88 L88,8 A80,80 0 0,1 144,32 Z" fill="rgba(121, 228, 207, 0.16)" />
          <line x1="88" y1="88" x2="88" y2="8" stroke="#79e4cf" strokeWidth="1.6" />
        </g>
        {blips.map((blip) => (
          <circle
            key={blip.seq}
            cx={blip.x}
            cy={blip.y}
            r={blip.outcome === "caught" || blip.outcome === "false_alarm" ? 4.2 : 3.2}
            fill={
              blip.outcome === "caught" ? "#ffc667"
                : blip.outcome === "missed" ? "#ff8a8a"
                  : blip.outcome === "false_alarm" ? "#ffb347"
                    : "#78b7ff"
            }
          />
        ))}
        <circle cx="88" cy="88" r="3" fill="#79e4cf" />
      </svg>
      <span className="radar-scope-caption">{playing ? "SCANNING REPLAY" : "SCOPE READY"}</span>
    </div>
  );
}

export default function AttackRadarPage({ state }) {
  const {
    info, loading, error, busy, status, speed, clockMs, durationMs,
    counts, burst, events, start, pause, reset, changeSpeed,
  } = state;

  const totalDuration = durationMs || info?.duration_ms || 177_762;
  const progressPct = totalDuration > 0 ? Math.min(100, (clockMs / totalDuration) * 100) : 0;
  const firstScanPct = info?.first_scan_ms && totalDuration > 0
    ? Math.min(100, (info.first_scan_ms / totalDuration) * 100)
    : 21.6;
  const speeds = info?.speeds || [1, 2, 5];
  const threshold = info?.threshold;
  const friday = info?.test_results;

  return (
    <section className="radar-page" aria-labelledby="radar-heading">
      <div className="cyber-hero">
        <SquaresGrid />
        <div className="cyber-hero-inner">
          <div className="cyber-hero-copy">
            <div className="cyber-badges">
              <ShinyBadge tone="warn">
                <ShieldAlert size={14} aria-hidden="true" /> Detects port scans only
              </ShinyBadge>
              <ShinyBadge tone="accent">
                <Radio size={14} aria-hidden="true" /> Recorded Friday Lab Replay · {info ? "Threshold ≥ " + Math.round(threshold * 100) + "%" : error ? "Unavailable" : "Loading model"}
              </ShinyBadge>
            </div>
            <h2 id="radar-heading" className="page-title">
              <DecryptedText text="Attack Radar" />
            </h2>
            <p className="lede">
              Watch the frozen 48-tree Random Forest judge recorded CIC-IDS2017 flows one by one in
              time order as a real port-scan burst hits the lab network.
            </p>
            <div className="scope-banner" role="note">
              <AlertTriangle size={18} aria-hidden="true" />
              <span>
                <strong>Scope — detects port scans only:</strong>{" "}
                {info?.scope || "Port scans only. Recorded CIC-IDS2017 lab traffic (Friday 7 July 2017), replayed on this computer. Not a live network."}{" "}
                Predictions are statistical estimates, never proof of an intrusion.
              </span>
            </div>
          </div>
          <RadarScope events={events} playing={status === "playing"} />
        </div>
      </div>

      {error && (
        <div className="game-error" role="alert">
          {error}
        </div>
      )}

      <div className="radar-controls" aria-label="Replay controls">
        <div className="radar-controls-row">
          <div className="radar-btn-group">
            {status === "playing" ? (
              <button type="button" className="button button-primary" onClick={pause} disabled={busy || !info}>
                <Pause size={17} aria-hidden="true" /> Pause replay
              </button>
            ) : (
              <button type="button" className="button button-primary" onClick={start} disabled={busy || loading || !info}>
                <Play size={17} aria-hidden="true" /> {status === "finished" ? "Replay again" : status === "paused" ? "Resume replay" : "Start replay"}
              </button>
            )}
            <button type="button" className="button button-outline" onClick={reset} disabled={busy || !info}>
              <RotateCcw size={16} aria-hidden="true" /> Reset
            </button>
          </div>

          <div className="speed-group" role="group" aria-label="Replay speed">
            <span className="speed-label">Speed</span>
            {speeds.map((option) => (
              <button
                key={option}
                type="button"
                className="speed-btn"
                aria-pressed={speed === option}
                disabled={busy || !info}
                onClick={() => changeSpeed(option)}
              >
                {option}x
              </button>
            ))}
          </div>
        </div>

        <div className="radar-timeline">
          <div className="radar-timeline-meta">
            <span>
              Replay clock: <strong>{formatReplayClock(clockMs)}</strong> / {formatReplayClock(totalDuration)}
              {" · "}Status: <strong>{status}</strong>
            </span>
            <span>
              Processed: <strong>{counts.processed.toLocaleString("en-US")}</strong> / {(info?.rows ?? 2283).toLocaleString("en-US")} flows
              {" · "}First scan at {info ? `${(info.first_scan_ms / 1000).toFixed(1)}s` : "38.5s"}
            </span>
          </div>
          <div
            className="radar-track"
            role="progressbar"
            aria-label="Replay progress"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(progressPct)}
          >
            <div className="radar-track-fill" style={{ width: `${progressPct}%` }} />
            <div
              className="radar-scan-marker"
              style={{ left: `${firstScanPct}%` }}
              title="First port scan arrives"
            />
          </div>
        </div>
      </div>

      {burst && (
        <div className="burst-banner" role="status" aria-live="polite">
          <div className="burst-banner-main">
            <ShieldAlert size={22} aria-hidden="true" />
            <div>
              <strong>Port-scan burst detected!</strong>{" "}
              {burst.alerts} alerts within {(burst.window_ms / 1000).toFixed(0)}s at replay time{" "}
              {(burst.offset_ms / 1000).toFixed(1)}s.
            </div>
          </div>
        </div>
      )}

      <div className="radar-metrics" aria-label="Live replay counters">
        <SpotlightCard className="metric-tile metric-caught" spotlightColor="rgba(244, 180, 79, 0.22)">
          <span className="metric-tile-label">Caught port scans</span>
          <strong className="metric-tile-value" data-testid="radar-caught">{counts.caught.toLocaleString("en-US")}</strong>
          <span className="metric-tile-sub">True positives {info && "(score ≥ " + Math.round(threshold * 100) + "%)"}</span>
        </SpotlightCard>
        <SpotlightCard className="metric-tile metric-missed" spotlightColor="rgba(255, 138, 138, 0.22)">
          <span className="metric-tile-label">Missed port scans</span>
          <strong className="metric-tile-value" data-testid="radar-missed">{counts.missed.toLocaleString("en-US")}</strong>
          <span className="metric-tile-sub">False negatives (slipped past)</span>
        </SpotlightCard>
        <SpotlightCard className="metric-tile metric-fp" spotlightColor="rgba(255, 209, 128, 0.22)">
          <span className="metric-tile-label">False alarms</span>
          <strong className="metric-tile-value" data-testid="radar-false-alarms">{counts.false_alarms.toLocaleString("en-US")}</strong>
          <span className="metric-tile-sub">Normal flows flagged by mistake</span>
        </SpotlightCard>
        <SpotlightCard className="metric-tile metric-normal" spotlightColor="rgba(120, 183, 255, 0.22)">
          <span className="metric-tile-label">Correct normal</span>
          <strong className="metric-tile-value" data-testid="radar-normal">{counts.correct_normal.toLocaleString("en-US")}</strong>
          <span className="metric-tile-sub">Benign flows cleared</span>
        </SpotlightCard>
      </div>

      {friday && (
        <div className="friday-strip" aria-label="Saved full Friday test results">
          <span>
            <strong>Full held-out Friday test (85,115 flows):</strong>{" "}
            {friday.caught.toLocaleString("en-US")} / {friday.scans.toLocaleString("en-US")} scans caught
            {" "}({(friday.recall * 100).toFixed(2)}% recall) ·{" "}
            {friday.false_alarms.toLocaleString("en-US")} / {friday.normal.toLocaleString("en-US")} false alarms
            {" "}({((friday.false_alarms / friday.normal) * 100).toFixed(2)}%) ·{" "}
            {(friday.accuracy * 100).toFixed(2)}% accuracy
          </span>
          <span>Clip above is a 3-minute attack excerpt, not the full test score.</span>
        </div>
      )}

      <div className="stream-panel">
        <div className="stream-head">
          <h3 className="section-title">Live judged flow stream</h3>
          <span className="setting-note">
            Showing newest {events.length} judged flows (every flow scored live by the frozen model)
          </span>
        </div>
        {events.length === 0 ? (
          <p className="lede">
            Press <strong>Start replay</strong> to stream Friday&apos;s recorded flows through the frozen
            model. Try <strong>5x</strong> speed to jump into the port-scan burst faster.
          </p>
        ) : (
          <div className="stream-scroll" tabIndex={0} role="region" aria-label="Judged flows">
            <table className="stream-table">
              <thead>
                <tr>
                  <th scope="col">Time</th>
                  <th scope="col">Duration</th>
                  <th scope="col">Fwd / Bwd pkts</th>
                  <th scope="col">TCP flags</th>
                  <th scope="col">AI score</th>
                  <th scope="col">Verdict</th>
                  <th scope="col">Actual</th>
                  <th scope="col">Outcome</th>
                </tr>
              </thead>
              <tbody>
                {events.map((event) => (
                  <tr key={event.seq}>
                    <td>{(event.offset_ms / 1000).toFixed(2)}s</td>
                    <td>{event.features["Flow Duration"].toLocaleString("en-US")} us</td>
                    <td>{event.features["Total Fwd Packet"]} / {event.features["Total Bwd packets"]}</td>
                    <td>{flagSummary(event.features)}</td>
                    <td>
                      <span className="score-bar-cell">
                        <span className="score-mini-track" aria-hidden="true">
                          <span
                            className={`score-mini-fill ${event.predicted === "Suspicious" ? "is-alert" : ""}`}
                            style={{ width: `${Math.min(100, Math.round(event.score * 100))}%` }}
                          />
                        </span>
                        {(event.score * 100).toFixed(1)}%
                      </span>
                    </td>
                    <td>{event.predicted}</td>
                    <td>{event.attack_type}</td>
                    <td>
                      <span className={`outcome-pill pill-${event.outcome}`}>
                        {OUTCOME_LABELS[event.outcome] || event.outcome}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
