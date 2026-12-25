// Replay state hook for the Attack Radar page. Kept strictly separate from styling.
// Only fetches/polls while `active` is true so unrelated tabs never make background calls.
import { useCallback, useEffect, useRef, useState } from "react";
import { fetchRadarInfo, fetchRadarState, sendRadarControl } from "./radarApi.js";

export const MAX_STREAM_ROWS = 80;
const POLL_MS = 250;

const EMPTY_COUNTS = {
  processed: 0,
  caught: 0,
  missed: 0,
  false_alarms: 0,
  correct_normal: 0,
};

export function mergeReplayEvents(existing, incoming, limit = MAX_STREAM_ROWS) {
  if (!incoming?.length) return existing;
  // Store newest judged flows first so the live feed reads top-down like a SOC console.
  const combined = [...incoming].reverse().concat(existing);
  return combined.length > limit ? combined.slice(0, limit) : combined;
}

export function formatReplayClock(ms) {
  const totalSeconds = Math.max(0, Math.floor((ms || 0) / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

export default function useRadarState(active) {
  const [info, setInfo] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("ready");
  const [speed, setSpeed] = useState(1);
  const [clockMs, setClockMs] = useState(0);
  const [durationMs, setDurationMs] = useState(0);
  const [counts, setCounts] = useState(EMPTY_COUNTS);
  const [burst, setBurst] = useState(null);
  const [events, setEvents] = useState([]);

  const runRef = useRef(null);
  const cursorRef = useRef(0);
  const inFlightRef = useRef(false);

  const applySnapshot = useCallback((snapshot) => {
    const newRun = runRef.current !== null && snapshot.run !== runRef.current;
    runRef.current = snapshot.run;
    setStatus(snapshot.status);
    setSpeed(snapshot.speed);
    setClockMs(snapshot.clock_ms);
    setDurationMs(snapshot.duration_ms);
    setCounts(snapshot.counts || EMPTY_COUNTS);
    setBurst(snapshot.burst || null);

    if (newRun) {
      cursorRef.current = 0;
      setEvents([]);
    }
    if (Array.isArray(snapshot.events)) {
      cursorRef.current = snapshot.next ?? cursorRef.current;
      if (newRun) {
        setEvents(mergeReplayEvents([], snapshot.events));
      } else if (snapshot.events.length > 0) {
        setEvents((prev) => mergeReplayEvents(prev, snapshot.events));
      }
    }
  }, []);

  const pollOnce = useCallback(async (signal) => {
    if (inFlightRef.current) return;
    inFlightRef.current = true;
    try {
      const data = await fetchRadarState(cursorRef.current, signal);
      if (data.aborted) return;
      if (!data.ok) {
        setError(data.error);
        return;
      }
      setError("");
      // If a reset happened on the server between polls, re-sync from 0 cleanly.
      if (runRef.current !== null && data.run !== runRef.current) {
        cursorRef.current = 0;
        const fresh = await fetchRadarState(0, signal);
        if (fresh.ok) applySnapshot(fresh);
        return;
      }
      applySnapshot(data);
    } finally {
      inFlightRef.current = false;
    }
  }, [applySnapshot]);

  // Initial load whenever the user opens the Attack Radar tab.
  useEffect(() => {
    setInfo(null);
    if (!active) return undefined;
    const controller = new AbortController();
    let cancelled = false;
    setLoading(true);
    Promise.all([
      fetchRadarInfo(controller.signal),
      fetchRadarState(cursorRef.current, controller.signal),
    ]).then(([infoRes, stateRes]) => {
      if (cancelled) return;
      setLoading(false);
      if (!infoRes.ok) {
        if (!infoRes.aborted) setError(infoRes.error);
        return;
      }
      if (stateRes.ok) {
        setInfo(infoRes);
        setError("");
        if (runRef.current !== null && stateRes.run !== runRef.current) {
          cursorRef.current = 0;
          fetchRadarState(0, controller.signal).then((fresh) => {
            if (!cancelled && fresh.ok) applySnapshot(fresh);
          });
          return;
        }
        applySnapshot(stateRes);
      } else if (!stateRes.aborted) {
        setError(stateRes.error);
      }
    });
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [active, applySnapshot]);

  // Poll at ~4 Hz while playing so flows stream smoothly in time order.
  useEffect(() => {
    if (!active || !info || status !== "playing") return undefined;
    const controller = new AbortController();
    const timer = window.setInterval(() => {
      pollOnce(controller.signal);
    }, POLL_MS);
    return () => {
      window.clearInterval(timer);
      controller.abort();
    };
  }, [active, info, status, pollOnce]);

  const runControl = useCallback(async (action, nextSpeed) => {
    if (!info) return;
    setBusy(true);
    try {
      const res = await sendRadarControl(action, nextSpeed);
      if (!res.ok) {
        setError(res.error);
        return;
      }
      setError("");
      applySnapshot(res);
      if (action === "start" || action === "pause" || action === "reset") {
        await pollOnce();
      }
    } finally {
      setBusy(false);
    }
  }, [applySnapshot, pollOnce, info]);

  return {
    info,
    loading,
    error,
    busy,
    status,
    speed,
    clockMs,
    durationMs,
    counts,
    burst,
    events,
    start: () => runControl("start"),
    pause: () => runControl("pause"),
    reset: () => runControl("reset"),
    changeSpeed: (next) => runControl("speed", next),
  };
}
