// Game state hook for "Sneak Past the AI" (shared by desktop presenter view and /play phone page).
// Kept strictly separate from styling.
import { useCallback, useEffect, useState } from "react";
import {
  fetchGameInfo,
  fetchGameLeaderboard,
  resetGameLeaderboard,
  submitGameFlow,
} from "./radarApi.js";

export const GAME_PRESETS = [
  {
    id: "fast_syn",
    label: "Classic Fast Scan",
    hint: "90 us SYN probe — usually caught at ~99%",
    values: {
      duration_us: 90,
      fwd_packets: 1,
      bwd_packets: 1,
      bwd_bytes: 0,
      fwd_data_packets: 0,
      tcp_style: "syn_probe",
    },
  },
  {
    id: "slow_stealth",
    label: "Slow Stealth Probe",
    hint: "Patient 50 ms SYN probe — can it slip under 25%?",
    values: {
      duration_us: 50_000,
      fwd_packets: 1,
      bwd_packets: 1,
      bwd_bytes: 0,
      fwd_data_packets: 0,
      tcp_style: "syn_probe",
    },
  },
  {
    id: "connect_abort",
    label: "Connect & Abort",
    hint: "Client sends 3 packets + Fwd RST at 650 us",
    values: {
      duration_us: 650,
      fwd_packets: 3,
      bwd_packets: 1,
      bwd_bytes: 0,
      fwd_data_packets: 0,
      tcp_style: "connect_abort",
    },
  },
  {
    id: "normal_web",
    label: "Normal Web Visit",
    hint: "Ordinary browsing — not a port scan",
    values: {
      duration_us: 280_000,
      fwd_packets: 4,
      bwd_packets: 2,
      bwd_bytes: 282,
      fwd_data_packets: 2,
      tcp_style: "normal_web",
    },
  },
];

export const INITIAL_FORM = {
  nickname: "",
  duration_us: 90,
  fwd_packets: 1,
  bwd_packets: 1,
  bwd_bytes: 0,
  fwd_data_packets: 0,
  tcp_style: "syn_probe",
};

export function checkScanLikePreview(form) {
  const isScanStyle = form.tcp_style !== "normal_web";
  const checks = [
    { id: "style", ok: isScanStyle, label: "Scan TCP style (not Normal Handshake)" },
    { id: "data", ok: Number(form.fwd_data_packets) === 0, label: "0 payload data packets sent" },
    { id: "bytes", ok: Number(form.bwd_bytes) <= 64, label: "Reply bytes <= 64" },
    { id: "packets", ok: Number(form.fwd_packets) <= 10 && Number(form.bwd_packets) <= 5, label: "Packets <= 10 sent / 5 reply" },
    { id: "duration", ok: Number(form.duration_us) <= 2_000_000, label: "Duration <= 2,000,000 us (2 s)" },
  ];
  return { eligible: checks.every((c) => c.ok), checks };
}

const LEADERBOARD_POLL_MS = 2500;

export default function useGameState(active) {
  const [info, setInfo] = useState(null);
  const [board, setBoard] = useState(null);
  const [form, setForm] = useState(INITIAL_FORM);
  const [result, setResult] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [error, setError] = useState("");
  const [loadError, setLoadError] = useState("");
  const [cooldown, setCooldown] = useState(0);

  const refreshBoard = useCallback(async (signal) => {
    const res = await fetchGameLeaderboard(signal);
    if (res.aborted) return;
    if (res.ok) {
      setBoard(res);
      setLoadError("");
    } else if (!res.aborted) {
      setLoadError(res.error);
    }
  }, []);

  useEffect(() => {
    if (!active) return undefined;
    const controller = new AbortController();
    let cancelled = false;
    Promise.all([
      fetchGameInfo(controller.signal),
      fetchGameLeaderboard(controller.signal),
    ]).then(([infoRes, boardRes]) => {
      if (cancelled) return;
      if (infoRes.ok) {
        setInfo(infoRes);
        setLoadError("");
      } else if (!infoRes.aborted) {
        setLoadError(infoRes.error);
      }
      if (boardRes.ok) setBoard(boardRes);
    });
    const timer = window.setInterval(() => {
      refreshBoard(controller.signal);
    }, LEADERBOARD_POLL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
      controller.abort();
    };
  }, [active, refreshBoard]);

  // Tick down rate-limit cooldown timer if the server returned 429.
  useEffect(() => {
    if (cooldown <= 0) return undefined;
    const id = window.setTimeout(() => setCooldown((prev) => Math.max(0, prev - 1)), 1000);
    return () => window.clearTimeout(id);
  }, [cooldown]);

  const updateField = useCallback((name, value) => {
    setForm((prev) => {
      const next = { ...prev, [name]: value };
      // Keep cross-field invariants smooth while dragging sliders.
      if (name === "fwd_packets" && next.fwd_data_packets > value) {
        next.fwd_data_packets = value;
      }
      if (name === "bwd_packets" && value === 0) {
        next.bwd_bytes = 0;
      }
      return next;
    });
    setError("");
  }, []);

  const applyPreset = useCallback((presetId) => {
    const preset = GAME_PRESETS.find((item) => item.id === presetId);
    if (!preset) return;
    setForm((prev) => ({ ...prev, ...preset.values }));
    setError("");
  }, []);

  const submit = useCallback(async () => {
    setSubmitting(true);
    setError("");
    try {
      const payload = {
        nickname: form.nickname,
        tcp_style: form.tcp_style,
        duration_us: Number(form.duration_us),
        fwd_packets: Number(form.fwd_packets),
        bwd_packets: Number(form.bwd_packets),
        bwd_bytes: Number(form.bwd_bytes),
        fwd_data_packets: Number(form.fwd_data_packets),
      };
      const res = await submitGameFlow(payload);
      if (!res.ok) {
        setError(res.error);
        if (res.status === 429 && res.retryAfterSeconds) {
          setCooldown(res.retryAfterSeconds);
        }
        return res;
      }
      setResult(res);
      await refreshBoard();
      return res;
    } finally {
      setSubmitting(false);
    }
  }, [form, refreshBoard]);

  const reset = useCallback(async () => {
    setResetting(true);
    setError("");
    try {
      const res = await resetGameLeaderboard();
      if (res.ok) {
        setBoard(res);
        setResult(null);
      } else {
        setError(res.error);
      }
    } finally {
      setResetting(false);
    }
  }, []);

  return {
    info,
    board,
    form,
    result,
    submitting,
    resetting,
    error,
    loadError,
    cooldown,
    scanPreview: checkScanLikePreview(form),
    updateField,
    applyPreset,
    submit,
    reset,
    refreshBoard,
  };
}
