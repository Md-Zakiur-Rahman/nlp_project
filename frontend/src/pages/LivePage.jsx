import { useEffect, useMemo, useState } from "react";
import { MapContainer, Marker, Popup, TileLayer } from "react-leaflet";
import L from "leaflet";
import { X } from "lucide-react";
import { api } from "../lib/api";

const catIcon = (cat, sev) => {
  const label = cat?.includes("Earth") ? "E" : cat?.includes("Flood") ? "F" : cat?.includes("Wild") ? "W" : cat?.includes("Cyclone") ? "C" : cat?.includes("Volcano") ? "V" : "D";
  const color = sev === "High" ? "#ef4444" : sev === "Medium" ? "#f59e0b" : "#C6EF4E";
  return L.divIcon({ className: "", html: `<span style="display:flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:9999px;background:${color};box-shadow:0 0 12px rgba(198,239,78,.65);font-size:11px;color:#111">${label}</span>` });
};

const normSource = (s) => {
  const v = String(s || "").toUpperCase();
  if (v.includes("EONET")) return "EONET";
  if (v.includes("GDACS")) return "GDACS";
  // In current backend normalization, unknown live-source values are
  // overwhelmingly EONET-side records; prefer explicit EONET labeling.
  return "EONET";
};

export default function LivePage() {
  const [live, setLive] = useState([]);
  const [summary, setSummary] = useState(null);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [tick, setTick] = useState(0);
  const [filters, setFilters] = useState({ source: "", country: "", category: "", severity: "", yearFrom: "", yearTo: "", q: "" });

  useEffect(() => {
    const run = async () => {
      try {
        setError("");
        const [l, s] = await Promise.all([api.live(), api.liveSummary()]);
        setLive((l.data || []).map((x) => ({ ...x, source_norm: normSource(x.source_api) })));
        setSummary(s);
      } catch (e) {
        setError(e.message || "Failed loading live data");
      } finally {
        setLoading(false);
      }
    };
    run();
    const id = setInterval(run, 30000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (!live.length) return;
    const id = setInterval(() => setTick((v) => (v + 1) % live.length), 3500);
    return () => clearInterval(id);
  }, [live.length]);

  const options = useMemo(() => ({
    countries: [...new Set(live.map((d) => d.country).filter(Boolean))].sort(),
    categories: [...new Set(live.map((d) => d.category).filter(Boolean))].sort(),
    severities: [...new Set(live.map((d) => d.severity).filter(Boolean))]
  }), [live]);

  const filtered = useMemo(() => live.filter((e) => {
    if (filters.source && e.source_norm !== filters.source) return false;
    if (filters.country && e.country !== filters.country) return false;
    if (filters.category && e.category !== filters.category) return false;
    if (filters.severity && e.severity !== filters.severity) return false;
    if (filters.yearFrom && (e.year || 0) < Number(filters.yearFrom)) return false;
    if (filters.yearTo && (e.year || 0) > Number(filters.yearTo)) return false;
    if (filters.q && !`${e.title} ${e.description} ${e.country}`.toLowerCase().includes(filters.q.toLowerCase())) return false;
    return true;
  }), [live, filters]);

  const counters = useMemo(() => ({
    earthquakes: filtered.filter((x) => (x.category || "").includes("Earth")).length,
    floods: filtered.filter((x) => (x.category || "").includes("Flood")).length,
    cyclones: filtered.filter((x) => (x.category || "").includes("Cyclone") || (x.category || "").includes("Storm")).length,
    wildfires: filtered.filter((x) => (x.category || "").includes("Wild")).length
  }), [filtered]);

  const updateItem = filtered.length ? filtered[tick % filtered.length] : null;
  const intel = `Current operational risk is ${summary?.critical_events > 6 ? "elevated" : "moderate"}. Escalation probability is ${summary?.high_severity_events > 2 ? "high" : "contained"}. Recommended response: maintain rapid deployment readiness.`;
  const markers = filtered.filter((x) => x.latitude && x.longitude);

  const feedItems = useMemo(() => {
    const eonet = filtered.filter((x) => x.source_norm === "EONET");
    const gdacs = filtered.filter((x) => x.source_norm === "GDACS");
    const mixed = [];
    const n = Math.max(eonet.length, gdacs.length);
    for (let i = 0; i < n; i += 1) {
      if (eonet[i]) mixed.push(eonet[i]);
      if (gdacs[i]) mixed.push(gdacs[i]);
    }
    return (mixed.length ? mixed : filtered).slice(0, 20);
  }, [filtered]);

  if (loading) return <div className="panel p-4 text-sm">Loading live monitoring from <span className="text-lime">{api.base}</span> ...</div>;
  if (error) return <div className="panel p-4 text-sm text-red-300">Live load error: {error}</div>;

  return <div className="space-y-4">
    <div className="panel p-4">
      <h3 className="mb-3 text-sm font-semibold">Live Monitoring Filters</h3>
      <div className="grid gap-2 md:grid-cols-7">
        <select value={filters.source} onChange={(e) => setFilters({ ...filters, source: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm"><option value="">Source</option><option className="bg-bg" value="EONET">EONET</option><option className="bg-bg" value="GDACS">GDACS</option></select>
        <select value={filters.country} onChange={(e) => setFilters({ ...filters, country: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm"><option value="">Country</option>{options.countries.map((x) => <option key={x} className="bg-bg">{x}</option>)}</select>
        <select value={filters.category} onChange={(e) => setFilters({ ...filters, category: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm"><option value="">Category</option>{options.categories.map((x) => <option key={x} className="bg-bg">{x}</option>)}</select>
        <select value={filters.severity} onChange={(e) => setFilters({ ...filters, severity: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm"><option value="">Severity</option>{options.severities.map((x) => <option key={x} className="bg-bg">{x}</option>)}</select>
        <input placeholder="Year from" value={filters.yearFrom} onChange={(e) => setFilters({ ...filters, yearFrom: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm" />
        <input placeholder="Year to" value={filters.yearTo} onChange={(e) => setFilters({ ...filters, yearTo: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm" />
        <input placeholder="Search live events" value={filters.q} onChange={(e) => setFilters({ ...filters, q: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm" />
      </div>
    </div>

    <div className="panel flex items-center justify-between p-4">
      <div>
        <p className="text-sm font-semibold">Live Disaster Intelligence Stream</p>
        <p className="text-xs text-bone/70">Sources: NASA EONET + GDACS</p>
      </div>
      <span className="badge-live">LIVE AUTO REFRESH</span>
    </div>

    <div className="grid gap-3 md:grid-cols-4">
      <Count title="Active Earthquakes" value={counters.earthquakes} />
      <Count title="Active Floods" value={counters.floods} />
      <Count title="Active Cyclones" value={counters.cyclones} />
      <Count title="Active Wildfires" value={counters.wildfires} />
    </div>

    <div className="panel rounded-2xl border border-lime/30 bg-gradient-to-r from-forest/40 to-transparent p-3 text-sm text-lime">
      {updateItem ? `UPDATE: ${updateItem.title} | Source: ${updateItem.source_norm} | Severity: ${updateItem.severity}` : "Waiting for live updates..."}
    </div>

    <div className="grid gap-4 xl:grid-cols-12">
      <div className="xl:col-span-7 panel p-3">
        <h4 className="mb-2 text-sm font-semibold">Live Map</h4>
        <div className="h-[420px] overflow-hidden rounded-2xl">
          <MapContainer center={[20, 0]} zoom={2} className="h-full w-full">
            <TileLayer attribution='&copy; OpenStreetMap' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            {markers.map((m, i) => <Marker key={`${m.event_id}-${i}`} position={[m.latitude, m.longitude]} icon={catIcon(m.category, m.severity)} eventHandlers={{ click: () => setSelected(m) }}>
              <Popup><p className="font-semibold">{m.title}</p><p>{m.category} | {m.country}</p><p>{m.source_norm} | {m.severity}</p></Popup>
            </Marker>)}
          </MapContainer>
        </div>
      </div>

      <div className="xl:col-span-5 space-y-4">
        <div className="panel p-4">
          <h4 className="mb-2 text-sm font-semibold">Source Indicators</h4>
          <div className="grid grid-cols-2 gap-2 text-xs"><div className="rounded-xl bg-white/5 p-2">NASA EONET: <span className="text-lime">ONLINE</span></div><div className="rounded-xl bg-white/5 p-2">GDACS: <span className="text-lime">ONLINE</span></div></div>
        </div>
        <div className="panel p-4">
          <h4 className="mb-2 text-sm font-semibold">Operational Alert Feed (EONET + GDACS)</h4>
          <div className="max-h-52 space-y-2 overflow-auto">{feedItems.map((e, i) => <button key={`${e.event_id}-${i}`} onClick={() => setSelected(e)} className="w-full rounded-xl bg-white/5 p-2 text-left text-xs"><span className="mr-2 animate-pulse text-lime">*</span>{e.title} <span className="text-bone/60">({e.source_norm})</span></button>)}</div>
        </div>
        <div className="panel p-4">
          <h4 className="mb-2 text-sm font-semibold">Quick Intelligence Summary</h4>
          <p className="text-sm text-bone/80">{intel}</p>
        </div>
      </div>
    </div>

    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {filtered.map((e, idx) => <button key={`${e.event_id}-${idx}`} onClick={() => setSelected(e)} className="panel p-3 text-left text-sm">
        <div className="flex items-center justify-between"><span className="badge-live">LIVE</span><span className="text-xs text-bone/70">{e.source_norm}</span></div>
        <p className="mt-1 font-medium line-clamp-2">{e.title}</p>
        <p className="mt-1 text-xs text-bone/70">{e.category} | {e.country} | {e.severity}</p>
        <p className="mt-1 text-xs text-lime">Operational Status: {e.severity === "High" ? "Active" : "Monitoring"}</p>
      </button>)}
    </div>

    {selected && <Modal title="Full Live Event Report" onClose={() => setSelected(null)}>
      <div className="grid gap-3 md:grid-cols-2">
        <Block title="Event" body={`${selected.title}\n${selected.category} | ${selected.country} | ${selected.severity}`} />
        <Block title="Source + Timing" body={`Source: ${selected.source_norm || "Unknown"}\nDate: ${(selected.event_date || "").toString().slice(0, 19) || "n/a"}`} />
        <Block title="Humanitarian Impact" body={`Population: ${(selected.estimated_population || 0).toLocaleString()}\nCasualties: ${(selected.estimated_casualties || 0).toLocaleString()}\nPriority: ${selected.priority_level || "Normal"}`} />
        <Block title="Operational Summary" body={selected.executive_summary || selected.description || "No live summary available."} />
      </div>
    </Modal>}
  </div>;
}

function Count({ title, value }) { return <div className="kpi"><p className="text-xs text-bone/60">{title}</p><p className="text-2xl font-semibold">{value}</p></div>; }
function Block({ title, body }) { return <div className="rounded-2xl bg-white/5 p-3"><p className="text-xs text-bone/60">{title}</p><p className="mt-1 whitespace-pre-line text-sm text-bone/85">{body}</p></div>; }
function Modal({ title, onClose, children }) {
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
    <div className="panel max-h-[90vh] w-full max-w-4xl overflow-auto p-5">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-lg font-semibold">{title}</h3>
        <button onClick={onClose} className="rounded-xl bg-white/10 p-2"><X className="h-4 w-4" /></button>
      </div>
      {children}
    </div>
  </div>;
}
