const BASE = import.meta.env.VITE_API_URL || "";

function message(detail, status) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => `${(d.loc || []).slice(1).join(".") || "value"}: ${d.msg}`).join("; ");
  }
  return `Request failed (${status})`;
}

async function request(path, { method = "GET", body, signal } = {}) {
  let res;
  try {
    res = await fetch(BASE + path, {
      method,
      signal,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch (e) {
    if (e.name === "AbortError") throw e;
    throw new Error("Cannot reach the server. Check that the backend is running.");
  }
  if (!res.ok) {
    let detail;
    try {
      detail = (await res.json()).detail;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(message(detail, res.status));
  }
  return res.json();
}

export const api = {
  meta: () => request("/api/meta"),
  summary: () => request("/api/summary"),
  devices: (params, signal) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => v !== "" && v !== false && v != null && q.set(k, v));
    return request(`/api/devices?${q}`, { signal });
  },
  updateDevice: (id, body) => request(`/api/devices/${id}`, { method: "PATCH", body }),
  scan: () => request("/api/ai/scan", { method: "POST" }),
  suggestions: () => request("/api/suggestions"),
  approve: (id) => request(`/api/suggestions/${id}/approve`, { method: "POST" }),
  reject: (id) => request(`/api/suggestions/${id}/reject`, { method: "POST" }),
};
