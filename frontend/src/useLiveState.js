// Live Monitor: reads the detector's status once a second, only while its tab is open.
// The functions above the hook turn that status into plain words, so they can be tested alone.
import { useEffect, useState } from "react";
import { fetchLiveStatus } from "./radarApi.js";

const POLL_MS = 1000;
const ANSWER_MS = 4000;   // the server normally answers at once
const SECOND_US = 1_000_000;
const WINDOW_US = 30 * SECOND_US;
// A window is scored 6 seconds after it ends. Then its alert stays at the top for a minute.
const SHOW_ALERT_US = 66 * SECOND_US;
const STARTED_LATE = "the detector started part-way through";

const whole = (value) => Math.round(value).toLocaleString("en-US");
const count = (value, one, many) => `${whole(value)} ${Math.round(value) === 1 ? one : many}`;

export function clock(us) {
  return new Date(us / 1000).toLocaleTimeString("en-GB");
}

// What the device did, not an attack name: the model only says "attack" or "normal".
export function describeAlert({ connections, ports }) {
  if (ports >= 10) return `Tried ${whole(ports)} different ports in 30 seconds`;
  const where = Math.round(ports) === 1 ? "one port" : `${whole(ports)} ports`;
  return `Made ${count(connections, "connection", "connections")} to ${where} in 30 seconds`;
}

export function sevenNumbers(numbers) {
  return [
    ["Connections", whole(numbers.connections)],
    ["Different ports tried", whole(numbers.ports)],
    ["Most connections to one port", whole(numbers.same_port)],
    ["No data came back", `${Math.round(numbers.no_reply_share * 100)}%`],
    ["Average sent", `${whole(numbers.avg_sent)} bytes`],
    ["Average received", `${whole(numbers.avg_received)} bytes`],
    ["Average length", `${numbers.avg_seconds.toFixed(2)} seconds`],
  ];
}

// An alert from a doubtful window is still shown, but it always says so.
export function alertDoubt({ reasons = [], windows }) {
  if (!reasons.length) return "";
  const where = windows > 1 ? "at least one of these windows" : "this window";
  return `Capture was unreliable in ${where}: ${reasons.join(", ")}.`;
}

// The one line at the top of the page. Doubtful capture must never look like "nothing found".
export function headline(status) {
  if (!status.running) {
    const when = status.updated_us ? `Last update at ${clock(status.updated_us)}.` : "";
    return { tone: "stopped", title: "Detector stopped", detail: [status.error, when].filter(Boolean).join(" ") };
  }
  const last = status.last_window;
  const doubts = (status.window?.reasons ?? []).filter((reason) => reason !== STARTED_LATE);
  if (last && !last.reliable) doubts.push(...last.reasons.filter((reason) => !doubts.includes(reason)));
  // If the last window alerted, its own alert is shown, however long ago that was.
  const alerted = last?.alerts > 0;
  const alert = status.alerts.find((item) => status.updated_us - item.end_us <= SHOW_ALERT_US
    || (alerted && item.end_us === last.start_us + WINDOW_US));
  doubts.push(...(alert?.reasons ?? []).filter((reason) => !doubts.includes(reason)));
  const doubt = doubts.length ? `Capture unreliable: ${doubts.join(", ")}.` : "";
  if (alert) {
    return {
      tone: "alert",
      title: "Possible attack",
      detail: `${alert.source} to ${alert.target}: ${describeAlert(alert.numbers).toLowerCase()}. ${doubt}`.trim(),
    };
  }
  if (alerted) {
    return {
      tone: "alert",
      title: "Possible attack",
      detail: `Something looked like a noisy attack from ${clock(last.start_us)} to ${clock(last.start_us + WINDOW_US)}. ${doubt}`.trim(),
    };
  }
  if (doubt) {
    return { tone: "unsure", title: "Can't tell right now", detail: `${doubt} An attack could have been missed.` };
  }
  if (!last && status.window?.reasons.includes(STARTED_LATE)) {
    // An alert from this first window would be marked unreliable, so a test must wait.
    return { tone: "waiting", title: "Starting", detail: "Wait for \"Watching\" before you test. The next full 30-second window begins in a moment." };
  }
  if (!last) {
    return { tone: "waiting", title: "Watching", detail: "The first result comes after the first 30-second window." };
  }
  if (!last.connections) {
    // The wrong adapter looks exactly like this, so it must not read as good news.
    return { tone: "unsure", title: "No traffic seen", detail: "No connection finished in the last window. Check that the right network adapter was chosen." };
  }
  return {
    tone: "quiet",
    title: "No alert",
    detail: `Nothing looked like a noisy attack from ${clock(last.start_us)} to ${clock(last.start_us + WINDOW_US)}.`,
  };
}

export default function useLiveState(active) {
  const [status, setStatus] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!active) return undefined;
    const controller = new AbortController();
    let timer;
    const poll = async () => {
      const answer = await fetchLiveStatus(controller.signal, ANSWER_MS);
      if (controller.signal.aborted) return;
      setError(answer.ok ? "" : answer.error);
      setStatus(answer.ok ? answer : null);   // never leave an old result on screen
      timer = window.setTimeout(poll, POLL_MS);
    };
    poll();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
      setStatus(null);
    };
  }, [active]);

  return { status, error };
}
