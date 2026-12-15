import { ChartColumnBig, FileUp, Gauge, BookOpen, LayoutDashboard, Siren } from "lucide-react";

export const VIEWS = [
  // "short" is the tab's label on a phone screen, where six full titles don't fit.
  { id: "overview", title: "Overview", short: "Overview", icon: LayoutDashboard },
  { id: "analyze", title: "Analyze CSV", short: "Analyze", icon: FileUp },
  { id: "alerts", title: "Alerts", short: "Alerts", icon: Siren },
  { id: "attacks", title: "Attack Statistics", short: "Attacks", icon: ChartColumnBig },
  { id: "performance", title: "Model Performance", short: "Performance", icon: Gauge },
  { id: "about", title: "About the Model", short: "About", icon: BookOpen },
];

export function viewFromHash(hash) {
  const id = hash.replace(/^#\/?/, "");
  return VIEWS.find((view) => view.id === id) ?? VIEWS[0];
}
