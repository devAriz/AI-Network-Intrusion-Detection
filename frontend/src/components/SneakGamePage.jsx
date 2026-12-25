import { useMemo } from "react";
import { Gamepad2, RotateCcw, ShieldAlert, Smartphone, Trophy, Wifi } from "lucide-react";
import { createQrMatrix } from "../qrSvg.js";
import FlowComposer from "./FlowComposer.jsx";
import SquaresGrid from "./reactbits/SquaresGrid.jsx";
import SpotlightCard from "./reactbits/SpotlightCard.jsx";
import DecryptedText from "./reactbits/DecryptedText.jsx";
import ShinyBadge from "./reactbits/ShinyBadge.jsx";
import "../radar.css";

function QrCodeSvg({ url }) {
  const matrix = useMemo(() => {
    try {
      return createQrMatrix(url);
    } catch {
      return null;
    }
  }, [url]);

  if (!matrix) return null;
  const size = matrix.length;
  const quiet = 2;
  const total = size + quiet * 2;
  return (
    <div className="qr-frame">
      <svg
        width="136"
        height="136"
        viewBox={`0 0 ${total} ${total}`}
        role="img"
        aria-label={`QR code for ${url}`}
        shapeRendering="crispEdges"
      >
        <rect width={total} height={total} fill="#ffffff" />
        {matrix.map((row, y) =>
          row.map((cell, x) =>
            cell ? <rect key={`${x}-${y}`} x={x + quiet} y={y + quiet} width="1" height="1" fill="#0a111b" /> : null
          )
        )}
      </svg>
    </div>
  );
}

export default function SneakGamePage({ state }) {
  const { info, board, resetting, loadError, reset } = state;
  const counts = board?.counts || { submissions: 0, caught: 0, evaded: 0, too_normal: 0 };
  const leaderboard = board?.leaderboard || [];
  const recent = board?.recent || [];
  const joinUrl = info?.classroom_url || `${window.location.origin}/play`;

  return (
    <section className="game-page" aria-labelledby="game-heading">
      <div className="cyber-hero">
        <SquaresGrid borderColor="rgba(120, 183, 255, 0.14)" accentColor="rgba(244, 180, 79, 0.14)" />
        <div className="cyber-hero-inner">
          <div className="cyber-hero-copy">
            <div className="cyber-badges">
              <ShinyBadge tone="accent">
                <Gamepad2 size={14} aria-hidden="true" /> Live Classroom Challenge
              </ShinyBadge>
              <ShinyBadge tone="warn">
                <ShieldAlert size={14} aria-hidden="true" /> Port-Scan Model Only · Alert ≥ 25%
              </ShinyBadge>
            </div>
            <h2 id="game-heading" className="page-title">
              <DecryptedText text="Sneak Past the AI" />
            </h2>
            <p className="lede">
              Can you craft a port-scan flow that slips below the frozen model&apos;s 25% alert
              threshold? Lowest AI suspicion score with a genuinely scan-like flow takes #1.
            </p>
          </div>
        </div>
      </div>

      {loadError && (
        <div className="game-error" role="alert">
          {loadError}
        </div>
      )}

      <div className="radar-metrics" aria-label="Classroom game totals">
        <SpotlightCard className="metric-tile metric-evaded" spotlightColor="rgba(110, 231, 183, 0.22)">
          <span className="metric-tile-label">Snuck past AI</span>
          <strong className="metric-tile-value" data-testid="game-evaded">{counts.evaded}</strong>
          <span className="metric-tile-sub">Scan-like flows under 25%</span>
        </SpotlightCard>
        <SpotlightCard className="metric-tile metric-caught" spotlightColor="rgba(244, 180, 79, 0.22)">
          <span className="metric-tile-label">Caught by AI</span>
          <strong className="metric-tile-value" data-testid="game-caught">{counts.caught}</strong>
          <span className="metric-tile-sub">Flagged Suspicious (≥ 25%)</span>
        </SpotlightCard>
        <SpotlightCard className="metric-tile metric-normal" spotlightColor="rgba(120, 183, 255, 0.22)">
          <span className="metric-tile-label">Too normal</span>
          <strong className="metric-tile-value">{counts.too_normal}</strong>
          <span className="metric-tile-sub">Not scan-like (unranked)</span>
        </SpotlightCard>
        <SpotlightCard className="metric-tile" spotlightColor="rgba(121, 228, 207, 0.2)">
          <span className="metric-tile-label">Total attempts</span>
          <strong className="metric-tile-value" data-testid="game-total">{counts.submissions}</strong>
          <span className="metric-tile-sub">Scored by frozen forest</span>
        </SpotlightCard>
      </div>

      <div className="game-grid">
        <FlowComposer state={state} idPrefix="desktop-game" />

        <div>
          <SpotlightCard className="game-card" spotlightColor="rgba(120, 183, 255, 0.16)">
            <div className="qr-card">
              <QrCodeSvg url={joinUrl} />
              <div style={{ flex: "1 1 200px", minWidth: 0 }}>
                <h3 className="section-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <Smartphone size={18} aria-hidden="true" /> Join from your phone
                </h3>
                {info?.classroom_mode ? (
                  <>
                    <p className="lede" style={{ marginTop: 6 }}>
                      Classroom LAN mode is <strong>ON</strong>. Phones can open only the game page:
                    </p>
                    <code className="qr-url">{info.classroom_url}</code>
                  </>
                ) : (
                  <>
                    <p className="lede" style={{ marginTop: 6 }}>
                      Classroom LAN mode is <strong>OFF</strong> (loopback only). To let phones join on
                      Wi-Fi, restart with:
                    </p>
                    <code className="qr-url">.\.venv312\Scripts\python.exe serve_dashboard.py --classroom</code>
                    <p style={{ marginTop: 8, fontSize: 14 }}>
                      <a href="/play" style={{ color: "var(--action)", fontWeight: 700 }}>
                        Open the phone-friendly view on this computer (/play) →
                      </a>
                    </p>
                  </>
                )}
                <div className="wifi-note">
                  <Wifi size={16} aria-hidden="true" style={{ flex: "none", marginTop: 2, color: "var(--action)" }} />
                  <span>
                    University Wi-Fi often blocks phone-to-laptop connections (client isolation).
                    Use a <strong>phone hotspot</strong> as fallback.
                  </span>
                </div>
              </div>
            </div>
          </SpotlightCard>

          <SpotlightCard className="game-card" style={{ marginTop: 18 }} spotlightColor="rgba(110, 231, 183, 0.16)">
            <div className="stream-head">
              <h3 className="section-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <Trophy size={19} aria-hidden="true" style={{ color: "var(--suspicious-light)" }} />
                Evader Leaderboard
              </h3>
              <button
                type="button"
                className="button button-outline"
                onClick={reset}
                disabled={resetting}
              >
                <RotateCcw size={15} aria-hidden="true" /> Reset board
              </button>
            </div>
            <p className="setting-note">
              Lowest AI suspicion score on a scan-like flow wins. Updates automatically.
            </p>

            {leaderboard.length === 0 ? (
              <p className="lede" style={{ marginTop: 12 }}>
                No one has snuck a scan past the AI yet. Try slowing down the probe or changing TCP flags!
              </p>
            ) : (
              <ol className="leader-list" data-testid="game-leaderboard">
                {leaderboard.slice(0, 15).map((entry) => (
                  <li key={entry.nickname} className="leader-item">
                    <span className="leader-rank">#{entry.rank}</span>
                    <div>
                      <div className="leader-name">{entry.nickname}</div>
                      <div className="leader-meta">
                        {entry.tcp_style} · {entry.duration_us.toLocaleString("en-US")} us · {entry.fwd_packets}/{entry.bwd_packets} pkts
                      </div>
                    </div>
                    <span className="leader-score">{(entry.score * 100).toFixed(1)}%</span>
                  </li>
                ))}
              </ol>
            )}

            {recent.length > 0 && (
              <div style={{ marginTop: 18 }}>
                <h4 className="section-title" style={{ fontSize: 16 }}>Recent attempts</h4>
                <ul className="recent-list">
                  {recent.slice(0, 8).map((item) => (
                    <li key={item.seq} className="recent-item">
                      <span>
                        <strong>{item.nickname}</strong> · {item.tcp_style} ({(item.score * 100).toFixed(1)}%)
                      </span>
                      <span className={`outcome-pill pill-${item.outcome}`}>
                        {item.outcome === "evaded" ? "Snuck past" : item.outcome === "caught" ? "Caught" : "Too normal"}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </SpotlightCard>
        </div>
      </div>
    </section>
  );
}
