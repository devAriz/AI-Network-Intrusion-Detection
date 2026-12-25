import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { createHash } from "node:crypto";
import { readFileSync, readdirSync, writeFileSync } from "node:fs";

// Record content before compilation and after output. ZIP extraction changes mtimes.
function fingerprints(files) {
  return Object.fromEntries(files.sort().map(file => [
    file, createHash("sha256").update(readFileSync(file)).digest("hex"),
  ]));
}

function buildRecord() {
  let inputs;
  return {
    name: "dashboard-build-record",
    apply: "build",
    buildStart() {
      const files = ["index.html", "package.json", "package-lock.json", "vite.config.js"];
      for (const dir of ["src", "public"]) {
        for (const entry of readdirSync(dir, { recursive: true, withFileTypes: true })) {
          if (entry.isFile()) files.push(entry.parentPath.replaceAll("\\", "/") + "/" + entry.name);
        }
      }
      inputs = fingerprints(files);
    },
    writeBundle(_, bundle) {
      const outputs = fingerprints(["dist/favicon.svg", ...Object.keys(bundle).map(name => "dist/" + name)]);
      writeFileSync("dist/build.json", JSON.stringify({ inputs, outputs }, null, 2) + "\n");
    },
  };
}

// The page only listens on this computer (127.0.0.1), always on the
// same port so the launch instructions stay correct. Requests to /api go to the local
// Python server (serve_dashboard.py, port 8765), which runs predict_csv.py.
const api = { "/api": { target: "http://127.0.0.1:8765" } };

export default defineConfig({
  plugins: [react(), buildRecord()],
  server: { host: "127.0.0.1", port: 5173, strictPort: true, proxy: api },
  preview: { host: "127.0.0.1", port: 4173, strictPort: true, proxy: api },
});
