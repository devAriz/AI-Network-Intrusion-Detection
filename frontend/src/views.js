import { ChartColumnBig, FileUp, Gauge, BookOpen, LayoutDashboard, Siren } from "lucide-react";

export const VIEWS = [
  { id: "overview", title: "Overview", icon: LayoutDashboard },
  { id: "analyze", title: "Analyze CSV", icon: FileUp },
  { id: "alerts", title: "Alerts", icon: Siren },
  { id: "attacks", title: "Attack Statistics", icon: ChartColumnBig },
  { id: "performance", title: "Model Performance", icon: Gauge },
  { id: "about", title: "About the Model", icon: BookOpen },
];

export function viewFromHash(hash) {
  const id = hash.replace(/^#\/?/, "");
  return VIEWS.find((view) => view.id === id) ?? VIEWS[0];
}
