import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Like the Streamlit app, the page only listens on this computer (127.0.0.1), always on the
// same port so the launch instructions stay correct. Requests to /api go to the local
// Python server (serve_dashboard.py, port 8765), which runs predict_csv.py.
const api = { "/api": { target: "http://127.0.0.1:8765" } };

export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", port: 5173, strictPort: true, proxy: api },
  preview: { host: "127.0.0.1", port: 4173, strictPort: true, proxy: api },
});
