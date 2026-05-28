const resolveBase = () => {
  if (import.meta.env.VITE_API_BASE) return import.meta.env.VITE_API_BASE;
  if (typeof window !== "undefined") {
    const host = window.location.hostname || "127.0.0.1";
    return `http://${host}:8000`;
  }
  return "http://127.0.0.1:8000";
};

const BASE = resolveBase();

async function request(path, options = {}) {
  const url = `${BASE}${path}`;
  let res;
  try {
    res = await fetch(url, options);
  } catch (err) {
    console.error("API network error", { url, err });
    throw new Error(`Network error while calling ${url}. Check backend host/port and CORS.`);
  }

  if (!res.ok) {
    const text = await res.text().catch(() => "");
    console.error("API response error", { url, status: res.status, body: text });
    throw new Error(`${path} failed with ${res.status}${text ? `: ${text.slice(0, 180)}` : ""}`);
  }

  try {
    return await res.json();
  } catch (err) {
    console.error("API JSON parse error", { url, err });
    throw new Error(`Invalid JSON returned by ${path}`);
  }
}

export const api = {
  base: BASE,
  health: () => request("/health"),
  historical: (params = "") => request(`/historical${params}`),
  historicalSummary: () => request("/historical/summary"),
  historicalAnalytics: () => request("/historical/analytics"),
  live: () => request("/live"),
  liveSummary: () => request("/live/summary"),
  map: (source = "both") => request(`/map?source=${source}`),
  predict: (body) => request("/predict", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  intelligence: (body) => request("/intelligence", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
};
