import { useEffect, useState } from "react";
import { api } from "./api.js";
import Devices from "./components/Devices.jsx";
import Dashboard from "./components/Dashboard.jsx";
import Review from "./components/Review.jsx";

const TABS = ["Devices", "Dashboard", "AI review"];

export default function App() {
  const [tab, setTab] = useState("Devices");
  const [meta, setMeta] = useState(null);
  const [metaError, setMetaError] = useState("");

  useEffect(() => {
    api.meta().then(setMeta).catch((e) => setMetaError(e.message));
  }, []);

  return (
    <div className="shell">
      <header className="top">
        <h1>Asset Desk</h1>
        <nav>
          {TABS.map((t) => (
            <button key={t} className={t === tab ? "tab active" : "tab"} onClick={() => setTab(t)}>
              {t}
            </button>
          ))}
        </nav>
      </header>
      <main>
        {metaError && <p className="banner error">{metaError}</p>}
        {!meta && !metaError && <p className="muted">Loading…</p>}
        {meta && tab === "Devices" && <Devices meta={meta} />}
        {meta && tab === "Dashboard" && <Dashboard />}
        {meta && tab === "AI review" && <Review meta={meta} />}
      </main>
    </div>
  );
}
