import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
// The typeface is installed with npm, so the page works without an internet connection.
import "@fontsource-variable/atkinson-hyperlegible-next";
import "@fontsource-variable/stix-two-text";
import "./styles.css";
import App from "./App.jsx";
import "./dashboard.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
