import { useState } from "react";

/**
 * How the Alerts page is set to show its list: as cards, grouped by inputs or as a table;
 * the order; the traffic filters; the page and the alert selected in the table. It lives in
 * App, so it survives a visit to another page. The alerts themselves come from the Analyze
 * CSV results; every new analysis (another file or model, or the same model again) starts
 * the list from its first page, with no search and no selection.
 */
export default function useAlertsState(result) {
  const [layout, setLayout] = useState("cards"); // "cards", "groups" or "table"
  const [order, setOrder] = useState("file");
  const [filters, setFilters] = useState([]); // ids from TRAFFIC_FILTERS
  // Store the run number only. Keeping the old result would retain a cleared file.
  const analysisId = result?.analysisId;
  const [view, setView] = useState({});
  const { page = 0, search = "", selectedRow = null } = view.analysisId === analysisId ? view : {};
  const update = (changes) => setView({ analysisId, search, page, selectedRow, ...changes });

  return {
    layout,
    grouped: layout === "groups",
    order,
    filters,
    page,
    search,
    selectedRow,
    actions: {
      setLayout(next) {
        setLayout(next);
        update({ page: 0 });
      },
      setGrouped(on) {
        setLayout(on ? "groups" : "cards");
        update({ page: 0 });
      },
      setOrder(next) {
        setOrder(next);
        update({ page: 0 });
      },
      toggleFilter(id) {
        setFilters((now) => (now.includes(id) ? now.filter((f) => f !== id) : [...now, id]));
        update({ page: 0 });
      },
      clearFilters() {
        setFilters([]);
        update({ page: 0, search: "" });
      },
      setSearch(next) {
        update({ search: next, page: 0 });
      },
      setPage(next) {
        update({ page: next });
      },
      selectRow(row) {
        update({ selectedRow: row });
      },
    },
  };
}
