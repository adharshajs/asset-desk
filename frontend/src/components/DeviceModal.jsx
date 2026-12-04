import { useState } from "react";
import { api } from "../api.js";
import { IssueChips } from "./Devices.jsx";

const TEXT_FIELDS = [
  ["serial_number", "Serial number"], ["manufacturer", "Manufacturer"], ["model", "Model"], ["assigned_to", "Assigned to"],
];

export default function DeviceModal({ device, meta, onClose, onSaved }) {
  const [form, setForm] = useState({
    serial_number: device.serial_number ?? "", device_type: device.device_type, manufacturer: device.manufacturer,
    model: device.model, status: device.status, assigned_to: device.assigned_to ?? "", country: device.country,
    purchase_date: device.purchase_date ?? "", warranty_end: device.warranty_end ?? "",
    cost: device.cost ?? "",
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  async function save(e) {
    e.preventDefault();
    // Send only what changed; empty optional fields clear the value.
    const body = {};
    for (const [k, v] of Object.entries(form)) {
      const original = device[k] ?? "";
      if (String(v) === String(original)) continue;
      body[k] = v === "" ? null : k === "cost" ? Number(v) : v;
    }
    if (Object.keys(body).length === 0) return onClose();
    setSaving(true);
    setError("");
    try {
      await api.updateDevice(device.id, body);
      onSaved();
    } catch (err) {
      setError(err.message);
      setSaving(false);
    }
  }

  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <form className="modal" onSubmit={save} role="dialog" aria-modal="true" aria-label={`Edit ${device.asset_tag}`}>
        <h2>{device.asset_tag}</h2>
        <IssueChips issues={device.issues} labels={meta.issue_labels} />
        <div className="grid">
          {TEXT_FIELDS.map(([k, label]) => (
            <label key={k}>{label}<input value={form[k]} onChange={set(k)} /></label>
          ))}
          <label>Type
            <select value={form.device_type} onChange={set("device_type")}>
              {meta.device_types.map((t) => <option key={t}>{t}</option>)}
            </select>
          </label>
          <label>Status
            <select value={form.status} onChange={set("status")}>
              {meta.statuses.map((s) => <option key={s}>{s}</option>)}
            </select>
          </label>
          <label>Country
            <select value={form.country} onChange={set("country")}>
              {meta.countries.map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
          <label>Purchase date<input type="date" value={form.purchase_date} onChange={set("purchase_date")} /></label>
          <label>Warranty end<input type="date" value={form.warranty_end} onChange={set("warranty_end")} /></label>
          <label>Cost<input type="number" step="0.01" value={form.cost} onChange={set("cost")} /></label>
        </div>
        {error && <p className="banner error">{error}</p>}
        <div className="actions">
          <button type="button" onClick={onClose}>Cancel</button>
          <button type="submit" className="primary" disabled={saving}>{saving ? "Saving…" : "Save changes"}</button>
        </div>
      </form>
    </div>
  );
}
