import { useEffect, useState } from "react";
import { api } from "../api.js";
import DeviceModal from "./DeviceModal.jsx";

const COLUMNS = [
  ["asset_tag", "Asset tag"], ["device_type", "Type"], ["manufacturer", "Maker"], ["model", "Model"],
  ["status", "Status"], ["assigned_to", "Assigned to"], ["country", "Country"], ["warranty_end", "Warranty end"],
  ["cost", "Cost"],
];

export function IssueChips({ issues, labels }) {
  if (!issues?.length) return null;
  return (
    <span className="chips">
      {issues.map((i) => (
        <span key={i} className="chip" title={labels[i]}>{labels[i] || i}</span>
      ))}
    </span>
  );
}

export default function Devices({ meta }) {
  const [filters, setFilters] = useState({ search: "", country: "", status: "", device_type: "", has_issues: false });
  const [debounced, setDebounced] = useState("");
  const [sort, setSort] = useState({ sort_by: "asset_tag", sort_dir: "asc" });
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    const t = setTimeout(() => { setDebounced(filters.search); setPage(1); }, 300);
    return () => clearTimeout(t);
  }, [filters.search]);

  useEffect(() => {
    const ctrl = new AbortController();
    setLoading(true);
    setError("");
    api.devices({ ...filters, search: debounced, ...sort, page, page_size: 25 }, ctrl.signal)
      .then(setData)
      .catch((e) => e.name !== "AbortError" && setError(e.message))
      .finally(() => !ctrl.signal.aborted && setLoading(false));
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced, filters.country, filters.status, filters.device_type, filters.has_issues, sort, page, reload]);

  const setFilter = (k, v) => { setFilters((f) => ({ ...f, [k]: v })); setPage(1); };
  const toggleSort = (col) =>
    setSort((s) => ({ sort_by: col, sort_dir: s.sort_by === col && s.sort_dir === "asc" ? "desc" : "asc" }));
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <section>
      <div className="filters">
        <input type="search" placeholder="Search tag, serial, model, person…" value={filters.search}
               onChange={(e) => setFilters((f) => ({ ...f, search: e.target.value }))} aria-label="Search" />
        <select value={filters.country} onChange={(e) => setFilter("country", e.target.value)} aria-label="Country">
          <option value="">All countries</option>
          {meta.countries.map((c) => <option key={c}>{c}</option>)}
        </select>
        <select value={filters.status} onChange={(e) => setFilter("status", e.target.value)} aria-label="Status">
          <option value="">All statuses</option>
          {meta.statuses.map((s) => <option key={s}>{s}</option>)}
        </select>
        <select value={filters.device_type} onChange={(e) => setFilter("device_type", e.target.value)} aria-label="Type">
          <option value="">All types</option>
          {meta.device_types.map((t) => <option key={t}>{t}</option>)}
        </select>
        <label className="check">
          <input type="checkbox" checked={filters.has_issues} onChange={(e) => setFilter("has_issues", e.target.checked)} />
          Only records with issues
        </label>
      </div>

      {error && (
        <p className="banner error">
          {error} <button className="link" onClick={() => setReload((n) => n + 1)}>Try again</button>
        </p>
      )}

      <div className="table-wrap" aria-busy={loading}>
        <table>
          <thead>
            <tr>
              {COLUMNS.map(([key, label]) => (
                <th key={key} onClick={() => toggleSort(key)} className="sortable">
                  {label}{sort.sort_by === key ? (sort.sort_dir === "asc" ? " ▲" : " ▼") : ""}
                </th>
              ))}
              <th>Issues</th>
            </tr>
          </thead>
          <tbody>
            {data?.items.map((d) => (
              <tr key={d.id} onClick={() => setEditing(d)} tabIndex={0}
                  onKeyDown={(e) => e.key === "Enter" && setEditing(d)}>
                <td><strong>{d.asset_tag}</strong></td>
                <td>{d.device_type}</td><td>{d.manufacturer}</td><td>{d.model}</td>
                <td><span className={`status s-${d.status.replace(" ", "-").toLowerCase()}`}>{d.status}</span></td>
                <td>{d.assigned_to || <span className="muted">—</span>}</td>
                <td>{d.country}</td><td>{d.warranty_end || <span className="muted">—</span>}</td>
                <td className="num">{d.cost == null ? <span className="muted">—</span> : d.cost.toLocaleString()}</td>
                <td><IssueChips issues={d.issues} labels={meta.issue_labels} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        {loading && !data && <p className="state">Loading devices…</p>}
        {!loading && !error && data?.items.length === 0 && (
          <p className="state">No devices match these filters. Clear a filter or change the search.</p>
        )}
      </div>

      <div className="pager">
        <span className="muted">{data ? `${data.total} devices` : ""}{loading && data ? " · updating…" : ""}</span>
        <span>
          <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
          <span className="page-num">Page {page} of {pages}</span>
          <button disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
        </span>
      </div>

      {editing && (
        <DeviceModal device={editing} meta={meta} onClose={() => setEditing(null)}
                     onSaved={() => { setEditing(null); setReload((n) => n + 1); }} />
      )}
    </section>
  );
}
