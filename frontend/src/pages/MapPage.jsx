import { useEffect, useMemo, useState } from "react";
import { MapContainer, Marker, Popup, TileLayer } from "react-leaflet";
import L from "leaflet";
import { api } from "../lib/api";

const makeIcon = (cat, sev) => {
  const label = cat?.includes("Earth") ? "E" : cat?.includes("Flood") ? "F" : cat?.includes("Wild") ? "W" : cat?.includes("Cyclone") ? "C" : cat?.includes("Volcano") ? "V" : "D";
  const color = sev === "High" ? "#ef4444" : sev === "Medium" ? "#f59e0b" : "#C6EF4E";
  return L.divIcon({ className: "", html: `<span style="display:flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:9999px;background:${color};box-shadow:0 0 10px rgba(198,239,78,.8);font-size:11px;color:#111">${label}</span>` });
};

export default function MapPage() {
  const [all, setAll] = useState([]);
  const [selected, setSelected] = useState(null);
  const [filters, setFilters] = useState({ source: "both", country: "", category: "", severity: "", yearFrom: "", yearTo: "" });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        setError("");
        const d = await api.map("both");
        setAll(d.data || []);
      } catch (e) {
        setError(e.message || "Failed loading map data");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const options = useMemo(() => ({
    countries: [...new Set(all.map((x) => x.country).filter(Boolean))].sort(),
    categories: [...new Set(all.map((x) => x.category).filter(Boolean))].sort(),
    severities: [...new Set(all.map((x) => x.severity).filter(Boolean))]
  }), [all]);

  const filtered = useMemo(() => all.filter((e) => {
    if (filters.source !== "both" && e.data_source !== filters.source) return false;
    if (filters.country && e.country !== filters.country) return false;
    if (filters.category && e.category !== filters.category) return false;
    if (filters.severity && e.severity !== filters.severity) return false;
    if (filters.yearFrom && (e.year || 0) < Number(filters.yearFrom)) return false;
    if (filters.yearTo && (e.year || 0) > Number(filters.yearTo)) return false;
    return Boolean(e.latitude && e.longitude);
  }), [all, filters]);

  const markers = filtered.slice(0, 3000);

  if (loading) return <div className="panel p-4 text-sm">Loading map intelligence from <span className="text-lime">{api.base}</span> ...</div>;
  if (error) return <div className="panel p-4 text-sm text-red-300">Map load error: {error}</div>;

  return <div className="space-y-4">
    <div className="panel p-4">
      <h3 className="mb-3 text-sm font-semibold">Geospatial Intelligence Filters</h3>
      <div className="grid gap-2 md:grid-cols-6">
        <select value={filters.source} onChange={(e) => setFilters({ ...filters, source: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm"><option className="bg-bg" value="both">Live/Historical</option><option className="bg-bg" value="live">Live</option><option className="bg-bg" value="historical">Historical</option></select>
        <select value={filters.country} onChange={(e) => setFilters({ ...filters, country: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm"><option value="">Country</option>{options.countries.map((x) => <option key={x} className="bg-bg">{x}</option>)}</select>
        <select value={filters.category} onChange={(e) => setFilters({ ...filters, category: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm"><option value="">Category</option>{options.categories.map((x) => <option key={x} className="bg-bg">{x}</option>)}</select>
        <select value={filters.severity} onChange={(e) => setFilters({ ...filters, severity: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm"><option value="">Severity</option>{options.severities.map((x) => <option key={x} className="bg-bg">{x}</option>)}</select>
        <input placeholder="Year from" value={filters.yearFrom} onChange={(e) => setFilters({ ...filters, yearFrom: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm" />
        <input placeholder="Year to" value={filters.yearTo} onChange={(e) => setFilters({ ...filters, yearTo: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm" />
      </div>
      <p className="mt-2 text-xs text-bone/60">Heatmap mode: simulated by severity color intensity on markers.</p>
    </div>

    <div className="panel overflow-hidden p-2">
      <div className="h-[72vh] rounded-2xl overflow-hidden">
        <MapContainer center={[20, 0]} zoom={2} className="h-full w-full">
          <TileLayer attribution='&copy; OpenStreetMap contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          {markers.map((m, i) => <Marker key={`${m.event_id}-${i}`} position={[m.latitude, m.longitude]} icon={makeIcon(m.category, m.severity)} eventHandlers={{ click: () => setSelected(m) }}>
            <Popup>
              <div className="text-sm space-y-1">
                <p className="font-semibold">{m.title}</p>
                <p>{m.category} | {m.severity}</p>
                <p>{m.country}</p>
                <p>Casualties: {(m.estimated_casualties || 0).toLocaleString()}</p>
                <p>{m.executive_summary || m.description || "Operational summary unavailable"}</p>
              </div>
            </Popup>
          </Marker>)}
        </MapContainer>
      </div>
    </div>

    {selected && <div className="panel p-5 space-y-3">
      <h3 className="text-lg font-semibold">Expanded Marker Intelligence Report</h3>
      <div className="grid gap-3 md:grid-cols-2">
        <Block title="Event" body={`${selected.title}\n${selected.category} | ${selected.country} | ${selected.severity}`} />
        <Block title="Impact" body={`Population: ${(selected.estimated_population || 0).toLocaleString()}\nCasualties: ${(selected.estimated_casualties || 0).toLocaleString()}`} />
        <Block title="Operational Summary" body={selected.executive_summary || selected.description || "No summary available."} />
        <Block title="Response Notes" body={selected.response_plan || "No response plan attached."} />
      </div>
    </div>}
  </div>;
}

function Block({ title, body }) { return <div className="rounded-2xl bg-white/5 p-3"><p className="text-xs text-bone/60">{title}</p><p className="mt-1 whitespace-pre-line text-sm text-bone/85">{body}</p></div>; }
