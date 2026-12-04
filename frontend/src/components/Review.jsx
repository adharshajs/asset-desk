import { useEffect, useState } from "react";
import { api } from "../api.js";

const show = (v) => (v === null || v === undefined ? "(empty)" : v);

export default function Review({ meta }) {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");

  const load = () => api.suggestions().then(setItems).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  async function scan() {
    setBusy(true); setError(""); setNote("");
    try {
      const r = await api.scan();
      setNote(
        r.analysed === 0
          ? "Nothing new to check."
          : `Checked ${r.analysed} devices, ${r.created} suggestions added` +
            (r.discarded ? `, ${r.discarded} discarded as invalid` : "") +
            (r.remaining ? `. ${r.remaining} more devices to check, scan again.` : ".")
      );
      await load();
    } catch (e) { setError(e.message); }
    setBusy(false);
  }

  async function decide(id, action) {
    setError("");
    try {
      await api[action](id);
      setItems((list) => list.filter((s) => s.id !== id));
    } catch (e) { setError(e.message); load(); }
  }

  return (
    <section>
      <div className="review-head">
        <div>
          <h2>AI review</h2>
          <p className="muted">Mode: {meta.llm_mode}. Nothing changes until you approve it.</p>
        </div>
        <button className="primary" onClick={scan} disabled={busy}>{busy ? "Checking…" : "Scan for problems"}</button>
      </div>
      {note && <p className="banner ok">{note}</p>}
      {error && <p className="banner error">{error}</p>}
      {!items && !error && <p className="state">Loading suggestions…</p>}
      {items?.length === 0 && <p className="state">No suggestions waiting. Run a scan to look for problems.</p>}
      <ul className="suggestions">
        {items?.map((s) => (
          <li key={s.id}>
            <div>
              <strong>{s.asset_tag}</strong> <span className="muted">{s.field.replace("_", " ")}</span>
              <div className="diff"><del>{show(s.current_value)}</del> <span>→</span> <ins>{show(s.suggested_value)}</ins></div>
              <p className="muted">{s.reason}</p>
            </div>
            <div className="decide">
              <span className={`conf c-${s.confidence}`}>{s.confidence} confidence</span>
              <button onClick={() => decide(s.id, "reject")}>Reject</button>
              <button className="primary" onClick={() => decide(s.id, "approve")}>Approve</button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
