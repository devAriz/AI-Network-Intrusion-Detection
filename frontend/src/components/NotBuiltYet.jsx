import { useState } from "react";
import { Check, Copy } from "lucide-react";

const STREAMLIT_COMMAND = String.raw`.\.venv\Scripts\python.exe -m streamlit run app.py`;

function Command({ text }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false); // the command stays visible, so it can still be copied by hand
    }
  }
  return (
    <div className="command">
      <code>{text}</code>
      <button type="button" className="icon-button" onClick={copy} aria-label="Copy command">
        {copied ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}
      </button>
      <span className="visually-hidden" aria-live="polite">{copied ? "Copied" : ""}</span>
    </div>
  );
}

// The views not built in React yet each point to the working Streamlit app.
export default function NotBuiltYet({ view }) {
  return (
    <div className="not-built">
      <h2 className="not-built-title">{view.title}</h2>
      <p className="lede">
        This view isn&apos;t in the React dashboard yet. It works today in the Streamlit app. Run
        this in PowerShell from the project folder, then choose {view.title} in the app&apos;s
        sidebar:
      </p>
      <Command text={STREAMLIT_COMMAND} />
      <a className="button button-outline" href="#/overview">Back to Overview</a>
    </div>
  );
}
