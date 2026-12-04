import { useEffect, useState } from "react";
import { api } from "../api.js";

function Bars({ title, data }) {
  const entries = Object.entries(data);
  const max = Math.max(1, ...entries.map(([, n]) => n));
  return (
    <div className="panel">
      <h3>{title}</h3>
      {entries.map(([name, n]) => (
        <div className="bar-row" key={name}>
          <span className="bar-label">{name}</span>
          <span className="bar-track"><span className="bar-fill" style={{ width: `${(n / max) * 100}%` }} /></span>
          <span className="bar-n">{n}</span>
        </div>
      ))}
    </div>
  );
}

export default function Dashboard() {
  const [s, setS] = useState(null);
  const [error, setError] = useState("");
  const load = () => { setError(""); api.summary().then(setS).catch((e) => setError(e.message)); };
  useEffect(load, []);

  if (error) return <p className="banner error">{error} <button className="link" onClick={load}>Try again</button></p>;
  if (!s) return <p className="state">Loading summary…</p>;
  if (s.total === 0) return <p className="state">No devices yet. Check that the data file was loaded.</p>;

  return (
    <section>
      <div className="stats">
        <div><b>{s.total}</b><span>devices</span></div>
        <div><b>{s.with_issues}</b><span>need attention</span></div>
        <div><b>{s.pending_suggestions}</b><span>AI suggestions waiting</span></div>
      </div>
      <div className="panels">
        <Bars title="By status" data={s.by_status} />
        <Bars title="By country" data={s.by_country} />
        <Bars title="By type" data={s.by_type} />
      </div>
    </section>
  );
}
