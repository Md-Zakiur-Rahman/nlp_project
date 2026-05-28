import { useEffect, useMemo, useState } from "react";
import { MapContainer, Marker, TileLayer, Tooltip } from "react-leaflet";
import L from "leaflet";
import { X } from "lucide-react";
import { api } from "../lib/api";

const pin = L.divIcon({ className: "", html: '<span style="display:block;width:11px;height:11px;border-radius:9999px;background:#C6EF4E;box-shadow:0 0 8px rgba(198,239,78,.8)"></span>' });

export default function HistoricalPage() {
  const [data, setData] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filters, setFilters] = useState({ country: "", category: "", severity: "", yearFrom: "", yearTo: "", q: "" });

  useEffect(() => {
    (async () => {
      setLoading(true);
      setError("");
      try {
        const d = await api.historical("?page=1&page_size=400");
        setData(d.data || []);
      } catch (e) {
        setError(e.message || "Failed loading historical data");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const options = useMemo(() => ({
    countries: [...new Set(data.map((d) => d.country).filter(Boolean))].sort(),
    categories: [...new Set(data.map((d) => d.category).filter(Boolean))].sort(),
    severities: [...new Set(data.map((d) => d.severity).filter(Boolean))]
  }), [data]);

  const filtered = useMemo(() => data.filter((e) => {
    if (filters.country && e.country !== filters.country) return false;
    if (filters.category && e.category !== filters.category) return false;
    if (filters.severity && e.severity !== filters.severity) return false;
    if (filters.yearFrom && (e.year || 0) < Number(filters.yearFrom)) return false;
    if (filters.yearTo && (e.year || 0) > Number(filters.yearTo)) return false;
    if (filters.q && !`${e.title} ${e.description} ${e.country}`.toLowerCase().includes(filters.q.toLowerCase())) return false;
    return true;
  }), [data, filters]);

  if (loading) return <div className="panel p-4 text-sm">Loading historical intelligence from <span className="text-lime">{api.base}</span> ...</div>;
  if (error) return <div className="panel p-4 text-sm text-red-300">Historical load error: {error}</div>;

  return <div className="space-y-4">
    <div className="panel p-4">
      <h3 className="mb-3 text-sm font-semibold">Historical Intelligence Filters</h3>
      <div className="grid gap-2 md:grid-cols-6">
        <select value={filters.country} onChange={(e) => setFilters({ ...filters, country: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm"><option value="">Country</option>{options.countries.map((x) => <option key={x} className="bg-bg">{x}</option>)}</select>
        <select value={filters.category} onChange={(e) => setFilters({ ...filters, category: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm"><option value="">Category</option>{options.categories.map((x) => <option key={x} className="bg-bg">{x}</option>)}</select>
        <select value={filters.severity} onChange={(e) => setFilters({ ...filters, severity: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm"><option value="">Severity</option>{options.severities.map((x) => <option key={x} className="bg-bg">{x}</option>)}</select>
        <input placeholder="Year from" value={filters.yearFrom} onChange={(e) => setFilters({ ...filters, yearFrom: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm" />
        <input placeholder="Year to" value={filters.yearTo} onChange={(e) => setFilters({ ...filters, yearTo: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm" />
        <input placeholder="Search intelligence" value={filters.q} onChange={(e) => setFilters({ ...filters, q: e.target.value })} className="rounded-xl bg-white/10 p-2 text-sm" />
      </div>
    </div>

    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {filtered.slice(0, 60).map((e) => <button key={e.event_id} onClick={() => setSelected(e)} className="panel p-4 text-left hover:border-lime/40">
        <p className="text-xs text-lime">{e.category} | {e.country} | {e.source_api || e.data_source || "historical"} | {(e.event_date || "").toString().slice(0, 10)}</p>
        <p className="mt-1 font-medium line-clamp-2">{e.title}</p>
        <p className="mt-2 text-xs text-bone/70">Severity: {e.severity} | Casualties: {(e.estimated_casualties || 0).toLocaleString()} | Population: {(e.estimated_population || 0).toLocaleString()}</p>
        <p className="mt-2 text-xs text-bone/60 line-clamp-2">{e.executive_summary || e.description}</p>
      </button>)}
    </div>

    {selected && <Modal title="Historical Full Operational Report" onClose={() => setSelected(null)}>
      <div className="space-y-4">
        <Section title="Executive Summary" body={selected.executive_summary || selected.description} />
        <div className="grid gap-3 md:grid-cols-3">
          <Section title="Severity Analysis" body={`Severity: ${selected.severity}\nClassification: ${selected.priority_level}\nSource: ${selected.source_api || selected.data_source || "historical"}`} />
          <Section title="Humanitarian Impact" body={`Population: ${(selected.estimated_population || 0).toLocaleString()}\nCasualties: ${(selected.estimated_casualties || 0).toLocaleString()}\nInfrastructure Risk: ${selected.priority_level}`} />
          <Section title="Operational Intelligence" body={selected.response_plan || "Emergency response assessment and escalation monitoring active."} />
        </div>
        <div className="grid gap-3 md:grid-cols-2">
          <Section title="Resource Allocation" body={`15 Rescue Teams\n8 Medical Units\n3 Helicopters`} />
          <Section title="Response Timeline" body={`Event occurrence -> Response activation -> Humanitarian deployment`} />
        </div>
        <div>
          <h4 className="mb-2 text-sm font-semibold">Geospatial Section</h4>
          <div className="h-64 overflow-hidden rounded-2xl border border-white/10">
            <MapContainer center={[selected.latitude || 20, selected.longitude || 0]} zoom={selected.latitude ? 5 : 2} className="h-full w-full">
              <TileLayer attribution='&copy; OpenStreetMap' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
              {selected.latitude && selected.longitude && <Marker position={[selected.latitude, selected.longitude]} icon={pin}><Tooltip>{selected.title}</Tooltip></Marker>}
            </MapContainer>
          </div>
        </div>
      </div>
    </Modal>}
  </div>;
}

function Section({ title, body }) {
  return <div className="rounded-2xl bg-white/5 p-3"><p className="text-xs text-bone/60">{title}</p><p className="mt-1 whitespace-pre-line text-sm text-bone/85">{body}</p></div>;
}

function Modal({ title, onClose, children }) {
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
    <div className="panel max-h-[90vh] w-full max-w-5xl overflow-auto p-5">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-lg font-semibold">{title}</h3>
        <button onClick={onClose} className="rounded-xl bg-white/10 p-2"><X className="h-4 w-4" /></button>
      </div>
      {children}
    </div>
  </div>;
}
