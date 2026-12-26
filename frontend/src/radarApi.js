// Pure API client for the Attack Radar replay, "Sneak Past the AI" game and Live Monitor endpoints.
// Never logs to console.error so failed or unavailable server states stay clean in the UI.

function timeoutSignal(timeoutMs) {
  // Older mobile Safari (< iOS 16) lacks AbortSignal.timeout; fall back gracefully.
  if (typeof AbortSignal !== "undefined" && typeof AbortSignal.timeout === "function") {
    return AbortSignal.timeout(timeoutMs);
  }
  return undefined;
}

async function requestJson(url, options = {}, timeoutMs = 15_000) {
  let response;
  try {
    response = await fetch(url, {
      ...options,
      signal: options.signal ?? timeoutSignal(timeoutMs),
    });
  } catch (error) {
    if (error.name === "AbortError") return { ok: false, aborted: true, status: 0, error: "" };
    return {
      ok: false,
      status: 0,
      offline: true,
      error: "Could not reach the local server. Make sure serve_dashboard.py is running.",
    };
  }
  const body = await response.json().catch(() => null);
  if (!response.ok || !body?.ok) {
    return {
      ok: false,
      status: response.status,
      retryAfterSeconds: body?.retry_after_seconds ?? null,
      error: body?.error || `Server returned status ${response.status}.`,
    };
  }
  return body;
}

export function fetchRadarInfo(signal) {
  return requestJson("/api/radar/info", { signal });
}

export async function fetchRadarState(after = 0, signal) {
  const read = (cursor) => requestJson(`/api/radar/state?after=${encodeURIComponent(cursor)}`, { signal });
  const snapshot = await read(after);
  // A background tab may have missed hundreds of events. Show the newest window.
  if (snapshot.ok && snapshot.more && snapshot.counts?.processed > 80) {
    return read(snapshot.counts.processed - 80);
  }
  return snapshot;
}

export function sendRadarControl(action, speed) {
  const payload = speed == null ? { action } : { action, speed };
  return requestJson("/api/radar/control", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

// With timeoutMs, a server that stays silent counts as an error, so an old result can't stay on
// screen. The caller's own signal still cancels the request at any moment.
export async function fetchLiveStatus(signal, timeoutMs) {
  if (!timeoutMs) return requestJson("/api/live/status", { signal });
  const limit = new AbortController();
  const cancel = () => limit.abort();
  let late = false;
  const timer = setTimeout(() => { late = true; limit.abort(); }, timeoutMs);
  if (signal?.aborted) cancel();
  signal?.addEventListener("abort", cancel);
  try {
    const answer = await requestJson("/api/live/status", { signal: limit.signal });
    if (answer.ok || !late || signal?.aborted) return answer;
    return { ok: false, status: 0, offline: true, error: "The local server did not answer in time. Trying again." };
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", cancel);
  }
}

export function fetchGameInfo(signal) {
  return requestJson("/api/game/info", { signal });
}

export function fetchGameLeaderboard(signal) {
  return requestJson("/api/game/leaderboard", { signal });
}

export function submitGameFlow(payload) {
  return requestJson("/api/game/submit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function resetGameLeaderboard() {
  return requestJson("/api/game/reset", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: "{}",
  });
}
