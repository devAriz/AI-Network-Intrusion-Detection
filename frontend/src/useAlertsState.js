import { useState } from "react";

/**
 * How the Alerts page is set to show its list: one card per alert or grouped, the order,
 * and the page. It lives in App, so it survives a visit to another page. The alerts
 * themselves come from the Analyze CSV results; every new analysis (another file or model,
 * or the same model again) starts the list from its first page.
 */
export default function useAlertsState(result) {
  const [grouped, setGrouped] = useState(false);
  const [order, setOrder] = useState("file");
  // Store the run number only. Keeping the old result would retain a cleared file.
  const analysisId = result?.analysisId;
  const [view, setView] = useState({});
  const { page = 0, search = "" } = view.analysisId === analysisId ? view : {};

  return {
    grouped,
    order,
    page,
    search,
    actions: {
      setGrouped(on) {
        setGrouped(on);
        setView({ analysisId, search, page: 0 });
      },
      setOrder(next) {
        setOrder(next);
        setView({ analysisId, search, page: 0 });
      },
      setSearch(next) {
        setView({ analysisId, search: next, page: 0 });
      },
      setPage(next) {
        setView({ analysisId, search, page: next });
      },
    },
  };
}
