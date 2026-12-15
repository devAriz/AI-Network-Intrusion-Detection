import { useState } from "react";
import { Check, Copy } from "lucide-react";

// A PowerShell command with a copy button. The command stays visible, so it can always be
// copied by hand if the browser refuses clipboard access.
export default function CopyCommand({ text }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }
  return (
    <div className="command">
      <code>{text}</code>
      <button type="button" className="icon-button" onClick={copy} aria-label={`Copy command: ${text}`}>
        {copied ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}
      </button>
      <span className="visually-hidden" aria-live="polite">{copied ? "Copied" : ""}</span>
    </div>
  );
}
