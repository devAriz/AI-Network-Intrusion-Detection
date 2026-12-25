// Phone-friendly standalone join page served at /play (both loopback and --classroom LAN mode).
// Talks ONLY to /api/game/info, /api/game/leaderboard, and /api/game/submit.
import { Gamepad2, ShieldAlert, Trophy } from "lucide-react";
import useGameState from "../useGameState.js";
import FlowComposer from "./FlowComposer.jsx";
import SquaresGrid from "./reactbits/SquaresGrid.jsx";
import DecryptedText from "./reactbits/DecryptedText.jsx";
import ShinyBadge from "./reactbits/ShinyBadge.jsx";
import "../radar.css";

export default function PhonePlayPage() {
  const game = useGameState(true);
  const leaderboard = game.board?.leaderboard || [];

  return (
    <div className="phone-shell">
      <a
        className="skip"
        href="#play-main"
        onClick={(event) => {
          event.preventDefault();
          document.getElementById("play-main")?.focus();
        }}
      >
        Skip to game
      </a>
      <header className="phone-header">
        <SquaresGrid squareSize={30} speed={0.22} />
        <div className="phone-header-inner">
          <div className="cyber-badges">
            <ShinyBadge tone="accent">
              <Gamepad2 size={14} aria-hidden="true" /> Classroom Game
            </ShinyBadge>
            <ShinyBadge tone="warn">
              <ShieldAlert size={14} aria-hidden="true" /> Port Scans Only · ≥ 25%
            </ShinyBadge>
          </div>
          <h1>
            <DecryptedText text="Sneak Past the AI" />
          </h1>
          <p className="lede" style={{ fontSize: 14, margin: 0 }}>
            Craft a port-scan flow that stays under 25% suspicion to claim #1 on the projector.
          </p>
        </div>
      </header>

      <main id="play-main" tabIndex={-1}>
        {game.loadError && (
          <div className="game-error" role="alert">
            {game.loadError}
          </div>
        )}

        <FlowComposer state={game} idPrefix="phone-game" headingLevel="h2" />

        <section className="game-card" style={{ marginTop: 16 }} aria-labelledby="phone-board-heading">
          <h2 id="phone-board-heading" className="section-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Trophy size={18} aria-hidden="true" style={{ color: "var(--suspicious-light)" }} />
            Top Evaders
          </h2>
          {leaderboard.length === 0 ? (
            <p className="lede" style={{ fontSize: 14 }}>
              No evasions yet — be the first to sneak past the AI!
            </p>
          ) : (
            <ol className="leader-list" data-testid="phone-leaderboard">
              {leaderboard.slice(0, 10).map((entry) => (
                <li key={entry.nickname} className="leader-item">
                  <span className="leader-rank">#{entry.rank}</span>
                  <div>
                    <div className="leader-name">{entry.nickname}</div>
                    <div className="leader-meta">{entry.tcp_style} · {entry.duration_us.toLocaleString("en-US")} us</div>
                  </div>
                  <span className="leader-score">{(entry.score * 100).toFixed(1)}%</span>
                </li>
              ))}
            </ol>
          )}
        </section>
      </main>
    </div>
  );
}
