// Talks to the local Python server (serve_dashboard.py). Everything stays on this computer:
// the page and the server both run on 127.0.0.1.

export const MAX_UPLOAD_BYTES = 20 * 1024 * 1024; // the same limit as the server

export const SERVER_DOWN =
  "The prediction server isn't running. Start the dashboard with " +
  ".\\start_dashboard.cmd from the project folder.";

/**
 * Send a CSV file's bytes to predict_csv.py with one model.
 * Resolves to { ok: true, ...results } or { ok: false, error, status }.
 */
export async function predict(bytes, modelId) {
  let response;
  try {
    response = await fetch(`/api/predict?model=${encodeURIComponent(modelId)}`, {
      method: "POST",
      headers: { "Content-Type": "text/csv" },
      body: bytes,
      signal: AbortSignal.timeout(180_000),
    });
  } catch (error) {
    if (error.name === "TimeoutError") {
      return { ok: false, status: 408, error: "the server took too long. Try again or use a smaller file." };
    }
    return { ok: false, status: 0, error: SERVER_DOWN, serverDown: true };
  }
  let body = null;
  try {
    body = await response.json();
  } catch {
    // A proxy error page instead of JSON: the Python server isn't answering.
    return { ok: false, status: response.status, error: SERVER_DOWN, serverDown: true };
  }
  // A rejected file comes back as { ok: false, error, columns } with status 200.
  if (!response.ok || !body?.ok) {
    return { ok: false, status: response.status, error: body?.error || "The server returned an invalid response.",
      model: body?.model, columns: body?.columns ?? null };
  }
  if (body.model?.id !== modelId || !Array.isArray(body.rows) || !body.rows.length ||
      !Array.isArray(body.predictions) || body.predictions.length !== body.rows.length ||
      !Array.isArray(body.header) || !Array.isArray(body.inputs) || !body.counts || !body.shares ||
      typeof body.csv !== "string") {
    return { ok: false, status: 502, error: "the server sent incomplete results. Restart the dashboard and try again." };
  }
  return body;
}

/**
 * Ask explain_tree.py for one row's path through the default decision tree.
 * `csv` is a header line and one data row. Resolves to { ok: true, steps, label, ... }
 * or { ok: false, error }.
 */
export async function fetchExplanation(csv, modelId) {
  try {
    const response = await fetch(`/api/explain?model=${encodeURIComponent(modelId)}`, {
      method: "POST",
      headers: { "Content-Type": "text/csv" },
      body: csv,
      signal: AbortSignal.timeout(70_000), // the server may wait 60 seconds for a free slot
    });
    const body = await response.json();
    // A server started before this feature was added doesn't know the address.
    if (response.status === 404) return { ok: false, error: "restart serve_dashboard.py to use this feature." };
    if (body?.ok && Array.isArray(body.steps) && body.label && body.training_counts) return body;
    return { ok: false, error: body?.error || "the server sent an incomplete explanation." };
  } catch (error) {
    if (error.name === "TimeoutError") return { ok: false, error: "the server took too long. Select the row again." };
    return { ok: false, error: SERVER_DOWN };
  }
}

// A Vite proxy failure can be plain text. Keep a more specific JSON message
// (for example, a missing demo file) when the Python server supplied one.
async function exampleError(response) {
  const body = await response.json().catch(() => null);
  if (body?.error) return { ok: false, error: body.error, status: response.status };
  return { ok: false, error: SERVER_DOWN, serverDown: true };
}

// Cache successful lists only. A failed request can be retried from the page.
let examples = null;
export async function listExamples() {
  if (examples) return examples;
  try {
    const response = await fetch("/api/examples", { signal: AbortSignal.timeout(10_000) });
    if (!response.ok) return exampleError(response);
    const list = await response.json();
    if (!Array.isArray(list) || !list.length || !list.every((item) => item?.id && item.file && item.title)) return null;
    examples = list;
    return examples;
  } catch {
    return null;
  }
}

export async function fetchExample(id) {
  let response;
  try {
    response = await fetch(`/api/examples/${encodeURIComponent(id)}`, { signal: AbortSignal.timeout(15_000) });
  } catch {
    return { ok: false, error: SERVER_DOWN, serverDown: true };
  }
  if (!response.ok) return exampleError(response);
  try {
    return { ok: true, bytes: await response.arrayBuffer() };
  } catch {
    // The connection broke while the example was arriving.
    return { ok: false, error: "the example file stopped arriving halfway. Try again." };
  }
}
