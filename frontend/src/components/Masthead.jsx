import { HardDrive } from "lucide-react";
import { menuViews } from "../views.js";

export default function Masthead({ current, flags, available, liveAvailable }) {
  return (
    <header className="site-header">
      <a className="skip" href="#main" onClick={(event) => {
        event.preventDefault();
        document.getElementById("main").focus();
      }}>Skip to content</a>
      <div className="brand-line">
        <h1><a className="brand" href="#/overview">
          <img src="/favicon.svg" alt="" width="38" height="38" />
          Network Intrusion Detection
        </a></h1>
        <span className="mode"><HardDrive size={16} aria-hidden="true" />
          {current === "live" ? " Live on this laptop" : " Offline analysis"}</span>
      </div>
      <nav aria-label="Pages">
        <ul className="page-links">
          {menuViews({ radar: available, live: liveAvailable }).map(({id, title, short, icon: Icon}) => (
            <li key={id}>
              <a href={`#/${id}`} aria-current={id === current ? "page" : undefined}>
                <Icon size={17} strokeWidth={1.9} aria-hidden="true" />
                <span className="nav-long">{title}</span>
                <span className="nav-short">{short}</span>
                {id === "alerts" && flags != null && <span className="flag-count">{flags.toLocaleString("en-US")}</span>}
              </a>
            </li>
          ))}
        </ul>
      </nav>
    </header>
  );
}
