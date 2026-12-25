import { Activity, ChartColumnBig, FileUp, Gamepad2, Gauge, BookOpen, LayoutDashboard, Radar, Siren } from "lucide-react";

export const VIEWS = [
  // hiddenInPresentation leaves a page out of the menu. Its address, such as #/about, still works.
  // "short" is the tab's label on a phone screen, where full titles don't fit.
  { id: "overview", title: "Overview", short: "Overview", icon: LayoutDashboard },
  { id: "analyze", title: "Analyze CSV", short: "Analyze", icon: FileUp },
  { id: "alerts", title: "Alerts", short: "Alerts", icon: Siren },
  { id: "attacks", title: "Attack Statistics", short: "Attacks", icon: ChartColumnBig },
  { id: "performance", title: "Model Performance", short: "Models", icon: Gauge },
  { id: "about", title: "About the Model", short: "About", icon: BookOpen, hiddenInPresentation: true },
  { id: "radar", title: "Attack Radar", short: "Radar", icon: Radar, requiresRadar: true },
  { id: "game", title: "Sneak Past AI", short: "Game", icon: Gamepad2, requiresRadar: true, hiddenInPresentation: true },
  { id: "live", title: "Live Monitor", short: "Live", icon: Activity, requiresLive: true },
];

export function viewFromHash(hash) {
  const id = hash.replace(/^#\/?/, "");
  return VIEWS.find((view) => view.id === id) ?? VIEWS[0];
}

// Attack Radar, the game and Live Monitor need model files that the student ZIP leaves out.
export function menuViews({ radar, live }) {
  return VIEWS.filter((view) => !view.hiddenInPresentation
    && (radar || !view.requiresRadar) && (live || !view.requiresLive));
}
