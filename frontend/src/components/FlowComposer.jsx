// Reusable accessible flow crafter + verdict reveal shared by SneakGamePage and PhonePlayPage.
import { ShieldAlert, ShieldCheck, Sparkles, Zap } from "lucide-react";
import { GAME_PRESETS } from "../useGameState.js";
import SpotlightCard from "./reactbits/SpotlightCard.jsx";
import ShinyBadge from "./reactbits/ShinyBadge.jsx";

const DEFAULT_STYLES = [
  { id: "syn_probe", label: "SYN Probe", summary: "Half-open SYN scan with server reset." },
  { id: "connect_abort", label: "Connect & Abort", summary: "Client sends SYN and immediately resets (Fwd RST)." },
  { id: "fin_stealth", label: "FIN Stealth", summary: "Bare FIN flag without SYN." },
  { id: "xmas_push", label: "Xmas Flags", summary: "FIN + PSH + URG flags lit together." },
  { id: "normal_web", label: "Normal Handshake", summary: "Polite web exchange (not counted as a scan)." },
];

export default function FlowComposer({ state, idPrefix = "game", headingLevel = "h3" }) {
  const Heading = headingLevel;
  const VerdictHeading = headingLevel === "h2" ? "h3" : "h4";
  const {
    info, form, result, submitting, error, cooldown, scanPreview,
    updateField, applyPreset, submit,
  } = state;
  const styles = info?.styles || DEFAULT_STYLES;

  const onSubmit = (event) => {
    event.preventDefault();
    submit();
  };

  return (
    <SpotlightCard className="game-card" spotlightColor="rgba(121, 228, 207, 0.16)">
      <Heading className="section-title">Craft your network flow</Heading>
      <p className="lede">
        Start with a preset or tune the six probe settings below. The server maps them to the exact
        12 frozen radar features and scores them with the locked model.
      </p>

      <div className="preset-row" role="group" aria-label="Quick flow presets">
        {GAME_PRESETS.map((preset) => (
          <button
            key={preset.id}
            type="button"
            className="preset-btn"
            title={preset.hint}
            onClick={() => applyPreset(preset.id)}
          >
            {preset.label}
          </button>
        ))}
      </div>

      <form onSubmit={onSubmit} noValidate>
        <div className="form-field">
          <div className="form-label-row">
            <label htmlFor={`${idPrefix}-nickname`}>Nickname (2–20 chars)</label>
            <span className="form-value-readout">{form.nickname.trim().length}/20</span>
          </div>
          <input
            id={`${idPrefix}-nickname`}
            name="nickname"
            type="text"
            className="text-input"
            maxLength={20}
            autoComplete="nickname"
            placeholder="e.g. CyberAmina"
            value={form.nickname}
            onChange={(e) => updateField("nickname", e.target.value)}
            required
          />
        </div>

        <fieldset className="form-field" style={{ border: 0, padding: 0, margin: "0 0 14px" }}>
          <legend style={{ fontWeight: 700, fontSize: 14, color: "var(--paper)", marginBottom: 8 }}>
            TCP Flag Style
          </legend>
          <div className="style-grid">
            {styles.map((style) => (
              <button
                key={style.id}
                type="button"
                className="style-option"
                aria-pressed={form.tcp_style === style.id}
                onClick={() => updateField("tcp_style", style.id)}
              >
                <strong>{style.label}</strong>
                <span>{style.summary}</span>
              </button>
            ))}
          </div>
        </fieldset>

        <div className="form-field">
          <div className="form-label-row">
            <label htmlFor={`${idPrefix}-duration`}>Probe duration (microseconds)</label>
            <span className="form-value-readout">
              {Number(form.duration_us).toLocaleString("en-US")} us ({(Number(form.duration_us) / 1000).toFixed(2)} ms)
            </span>
          </div>
          <div className="range-pair">
            <input
              type="range"
              aria-label="Probe duration slider"
              className="range-slider"
              min={1}
              max={200000}
              step={10}
              value={Math.min(200000, Number(form.duration_us) || 1)}
              onChange={(e) => updateField("duration_us", Number(e.target.value))}
            />
            <input
              id={`${idPrefix}-duration`}
              type="number"
              className="num-input"
              min={1}
              max={5000000}
              value={form.duration_us}
              onChange={(e) => updateField("duration_us", Number(e.target.value))}
            />
          </div>
        </div>

        <div className="form-field">
          <div className="form-label-row">
            <label htmlFor={`${idPrefix}-fwd`}>Packets sent (Fwd)</label>
            <span className="form-value-readout">{form.fwd_packets}</span>
          </div>
          <div className="range-pair">
            <input
              type="range"
              aria-label="Packets sent slider"
              className="range-slider"
              min={1}
              max={50}
              value={Number(form.fwd_packets) || 1}
              onChange={(e) => updateField("fwd_packets", Number(e.target.value))}
            />
            <input
              id={`${idPrefix}-fwd`}
              type="number"
              className="num-input"
              min={1}
              max={50}
              value={form.fwd_packets}
              onChange={(e) => updateField("fwd_packets", Number(e.target.value))}
            />
          </div>
        </div>

        <div className="form-field">
          <div className="form-label-row">
            <label htmlFor={`${idPrefix}-bwd`}>Reply packets (Bwd)</label>
            <span className="form-value-readout">{form.bwd_packets}</span>
          </div>
          <div className="range-pair">
            <input
              type="range"
              aria-label="Reply packets slider"
              className="range-slider"
              min={0}
              max={50}
              value={Number(form.bwd_packets) || 0}
              onChange={(e) => updateField("bwd_packets", Number(e.target.value))}
            />
            <input
              id={`${idPrefix}-bwd`}
              type="number"
              className="num-input"
              min={0}
              max={50}
              value={form.bwd_packets}
              onChange={(e) => updateField("bwd_packets", Number(e.target.value))}
            />
          </div>
        </div>

        <div className="form-field">
          <div className="form-label-row">
            <label htmlFor={`${idPrefix}-bwd-bytes`}>Reply payload bytes</label>
            <span className="form-value-readout">{form.bwd_bytes} B</span>
          </div>
          <div className="range-pair">
            <input
              type="range"
              aria-label="Reply payload bytes slider"
              className="range-slider"
              min={0}
              max={5000}
              step={10}
              disabled={Number(form.bwd_packets) === 0}
              value={Number(form.bwd_bytes) || 0}
              onChange={(e) => updateField("bwd_bytes", Number(e.target.value))}
            />
            <input
              id={`${idPrefix}-bwd-bytes`}
              type="number"
              className="num-input"
              min={0}
              max={5000}
              disabled={Number(form.bwd_packets) === 0}
              value={form.bwd_bytes}
              onChange={(e) => updateField("bwd_bytes", Number(e.target.value))}
            />
          </div>
        </div>

        <div className="form-field">
          <div className="form-label-row">
            <label htmlFor={`${idPrefix}-data`}>Forward data packets</label>
            <span className="form-value-readout">{form.fwd_data_packets}</span>
          </div>
          <div className="range-pair">
            <input
              type="range"
              aria-label="Forward data packets slider"
              className="range-slider"
              min={0}
              max={Math.min(20, Number(form.fwd_packets) || 1)}
              value={Number(form.fwd_data_packets) || 0}
              onChange={(e) => updateField("fwd_data_packets", Number(e.target.value))}
            />
            <input
              id={`${idPrefix}-data`}
              type="number"
              className="num-input"
              min={0}
              max={Math.min(20, Number(form.fwd_packets) || 1)}
              value={form.fwd_data_packets}
              onChange={(e) => updateField("fwd_data_packets", Number(e.target.value))}
            />
          </div>
        </div>

        <div className="scan-checklist" aria-label="Scan-like leaderboard rules">
          <div className="scan-checklist-title">
            Leaderboard eligibility:{" "}
            <strong className={scanPreview.eligible ? "scan-check-ok" : "scan-check-no"}>
              {scanPreview.eligible ? "Scan-like flow (eligible!)" : "Not scan-like (will not rank)"}
            </strong>
          </div>
          <ul>
            {scanPreview.checks.map((item) => (
              <li key={item.id} className={item.ok ? "scan-check-ok" : "scan-check-no"}>
                {item.ok ? "✓" : "✕"} {item.label}
              </li>
            ))}
          </ul>
        </div>

        <div className="submit-bar">
          <button
            type="submit"
            className="button button-primary"
            disabled={submitting || cooldown > 0}
          >
            <Zap size={17} aria-hidden="true" />
            {submitting
              ? "Asking the frozen AI..."
              : cooldown > 0
                ? `Wait ${cooldown}s (rate limit)`
                : "Test flow against the AI"}
          </button>
        </div>

        {error && (
          <div className="game-error" role="alert">
            {error}
          </div>
        )}
      </form>

      {result && (
        <div
          className={`verdict-card verdict-${result.outcome}`}
          role="status"
          aria-live="polite"
          data-testid="game-verdict"
        >
          <div className="verdict-top">
            <div>
              {result.outcome === "evaded" && (
                <ShinyBadge tone="success">
                  <Sparkles size={14} aria-hidden="true" /> SNUCK PAST THE AI
                  {result.rank ? ` · Rank #${result.rank}` : ""}
                </ShinyBadge>
              )}
              {result.outcome === "caught" && (
                <ShinyBadge tone="warn">
                  <ShieldAlert size={14} aria-hidden="true" /> CAUGHT BY THE AI
                </ShinyBadge>
              )}
              {result.outcome === "too_normal" && (
                <ShinyBadge tone="accent">
                  <ShieldCheck size={14} aria-hidden="true" /> TOO NORMAL TO COUNT
                </ShinyBadge>
              )}
              <VerdictHeading className="verdict-title" style={{ marginTop: 8 }}>
                {result.nickname}: {result.predicted}
              </VerdictHeading>
            </div>
            <div className="verdict-score">{(result.score * 100).toFixed(1)}%</div>
          </div>

          <div className="verdict-meter" aria-hidden="true">
            <div
              className="verdict-meter-fill"
              style={{
                width: `${Math.min(100, Math.round(result.score * 100))}%`,
                background: result.predicted === "Suspicious" ? "#ffc667" : "#6ee7b7",
              }}
            />
            <div className="verdict-threshold" title="25% alert threshold" />
          </div>

          <p style={{ margin: "6px 0 0", color: "var(--paper)" }}>{result.message}</p>

          <details className="feature-dump">
            <summary>Inspect the 12 frozen radar features judged by the AI</summary>
            <div className="feature-grid">
              {Object.entries(result.features || {}).map(([key, val]) => (
                <div key={key}>
                  <span>{key}:</span> <strong>{val.toLocaleString("en-US")}</strong>
                </div>
              ))}
            </div>
          </details>
        </div>
      )}
    </SpotlightCard>
  );
}
