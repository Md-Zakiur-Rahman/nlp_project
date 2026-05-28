import { useEffect, useMemo, useState, useRef } from "react";
import { Activity, AlertTriangle, Globe2, Radar, ShieldAlert, Siren } from "lucide-react";
import { Area, AreaChart, Legend, PolarAngleAxis, PolarGrid, Radar as RRadar, RadarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { MapContainer, Marker, TileLayer, Tooltip as MapTip, Circle } from "react-leaflet";
import L from "leaflet";
import { api } from "../lib/api";

const severityWeight = { Low: 0.3, Medium: 0.6, High: 1, Unknown: 0.4 };
const catOrder = ["Earthquake", "Flood", "Wildfire", "Cyclone", "Volcano", "Drought"];

const miniIcon = (severity) =>
  L.divIcon({
    className: "",
    html: `<span style="display:block;width:10px;height:10px;border-radius:9999px;background:${severity === "High" ? "#ef4444" : severity === "Medium" ? "#f59e0b" : "#C6EF4E"};box-shadow:0 0 10px rgba(198,239,78,.8)"></span>`
  });

const criticalIcon = (severity, pulsing = false) =>
  L.divIcon({
    className: pulsing ? "pulse-ring" : "",
    html: `<span class="pulse-dot" style="background:${severity === "High" ? "#ef4444" : "#f59e0b"}; width:14px; height:14px; display:block; border-radius:9999px;"></span>`,
    iconSize: [14, 14],
  });

export default function DashboardPage() {
  const [summary, setSummary] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [live, setLive] = useState([]);
  const [historical, setHistorical] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      setLoading(true);
      setError("");
      try {
        const [s, a, l, h] = await Promise.all([
          api.historicalSummary(),
          api.historicalAnalytics(),
          api.live(),
          api.historical("?page=1&page_size=60")
        ]);
        setSummary(s);
        setAnalytics(a);
        setLive(l.data || []);
        setHistorical(h.data || []);
      } catch (e) {
        setError(e.message || "Failed loading dashboard data");
      } finally {
        setLoading(false);
      }
    })();
    // Poll live feed every 30s to keep critical alerts current
    const iv = setInterval(async () => {
      try {
        const l = await api.live();
        setLive(l.data || []);
      } catch (e) {
        // ignore transient poll errors
      }
    }, 30000);

    return () => clearInterval(iv);
  }, []);

  const criticalCount = useMemo(() => live.filter((x) => x.priority_level === "Critical" || x.severity === "High").length, [live]);
  const severityAlerts = useMemo(() => live.filter((x) => x.severity === "High").length, [live]);
  const riskIndex = useMemo(() => {
    if (!live.length) return 0;
    const score = live.reduce((acc, row) => acc + (severityWeight[row.severity] || 0.4), 0) / live.length;
    return Math.round(score * 100);
  }, [live]);

  const radarData = useMemo(() => {
    return catOrder.map((cat) => {
      const subset = live.filter((x) => (x.category || "").toLowerCase().includes(cat.toLowerCase().replace("wildfire", "wild")) || x.category === cat);
      const avg = subset.length ? subset.reduce((a, b) => a + (severityWeight[b.severity] || 0.4), 0) / subset.length : 0.2;
      return { subject: cat, severity: Math.round(avg * 100), risk: Math.min(100, Math.round(avg * 120)) };
    });
  }, [live]);

  const timelineData = useMemo(() => (analytics?.events_by_year || []).map((d) => ({ year: d.year, historical: d.event_count || 0 })), [analytics]);

  const alertFeed = useMemo(() => {
    const histFeed = historical.slice(0, 8).map((x) => ({ ...x, sourceTag: "HISTORICAL", operational_status: "Archived intelligence" }));
    const liveFeed = live.slice(0, 12).map((x) => ({ ...x, sourceTag: "LIVE", operational_status: x.severity === "High" ? "Escalating" : "Monitoring" }));
    return [...liveFeed, ...histFeed].slice(0, 16);
  }, [live, historical]);

  const criticalList = useMemo(() => live.filter((x) => x.priority_level === "Critical" || x.severity === "High"), [live]);
  const critical = criticalList[0] || live[0];
  const miniPoints = live.filter((p) => p.latitude && p.longitude).slice(0, 40);
  const [pulsingIds, setPulsingIds] = useState(new Set());
  const [focusedIndex, setFocusedIndex] = useState(0);
  const mapRef = useRef(null);

  // Detect newly added critical alerts and pulse them briefly
  useEffect(() => {
    const ids = new Set(criticalList.map((c) => c.event_id || c.id || c.title));
    // find new ones
    const newOnes = [...ids].filter((id) => !pulsingIds.has(id));
    if (newOnes.length) {
      const next = new Set(pulsingIds);
      newOnes.forEach((id) => next.add(id));
      setPulsingIds(next);
      // clear pulses after 8 seconds
      setTimeout(() => {
        setPulsingIds((prev) => {
          const copy = new Set(prev);
          newOnes.forEach((id) => copy.delete(id));
          return copy;
        });
      }, 8000);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [criticalList]);

  // Gesture function: focus next critical on map
  function focusNextCritical() {
    if (!criticalList.length) return;
    const idx = (focusedIndex + 1) % criticalList.length;
    setFocusedIndex(idx);
    const c = criticalList[idx];
    if (c && c.latitude && c.longitude && mapRef.current?.flyTo) {
      mapRef.current.flyTo([c.latitude, c.longitude], 6, { duration: 1.2 });
    }
  }

  if (loading) return <div className="panel p-4 text-sm">Loading dashboard intelligence from <span className="text-lime">{api.base}</span> ...</div>;
  if (error) return <div className="panel p-4 text-sm text-red-300">Dashboard load error: {error}</div>;

  return (
    <div className="space-y-5">
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-6">
        <Metric title="Total Historical Events" value={summary?.total_events ?? "-"} icon={Globe2} />
        <Metric title="Active Live Events" value={live.length} icon={Activity} />
        <Metric title="Critical Emergencies" value={criticalCount} icon={ShieldAlert} />
        <Metric title="Countries Impacted" value={summary?.unique_countries ?? "-"} icon={Globe2} />
        <Metric title="AI Severity Alerts" value={severityAlerts} icon={Siren} />
        <Metric title="Humanitarian Risk Index" value={`${riskIndex}%`} icon={AlertTriangle} />
      </div>

      <div className="grid gap-5 xl:grid-cols-12">
        <div className="panel xl:col-span-4 p-4">
          <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold"><Radar className="h-4 w-4 text-lime" /> Global Severity Radar</h3>
          <p className="mb-2 text-xs text-bone/60">Severity distribution and operational risk by category.</p>
          <div className="h-80">
            <ResponsiveContainer>
              <RadarChart data={radarData} outerRadius={110}>
                <PolarGrid stroke="rgba(255,255,255,.2)" />
                <PolarAngleAxis dataKey="subject" tick={{ fill: "#F4F5EF", fontSize: 11 }} />
                <RRadar dataKey="severity" stroke="#C6EF4E" fill="#C6EF4E" fillOpacity={0.35} />
                <RRadar dataKey="risk" stroke="#5E8B63" fill="#5E8B63" fillOpacity={0.2} />
                <Tooltip />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel xl:col-span-5 p-4">
          <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold"><Globe2 className="h-4 w-4 text-lime" /> Timeline Intelligence Graph</h3>
          <p className="mb-2 text-xs text-bone/60">Historical disaster trend over time.</p>
          <div className="h-80">
            <ResponsiveContainer>
              <AreaChart data={timelineData}>
                <defs>
                  <linearGradient id="histGrad" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor="#5E8B63" stopOpacity="0.65"/><stop offset="100%" stopColor="#5E8B63" stopOpacity="0.05"/></linearGradient>
                  <linearGradient id="liveGrad" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor="#C6EF4E" stopOpacity="0.7"/><stop offset="100%" stopColor="#C6EF4E" stopOpacity="0.06"/></linearGradient>
                </defs>
                <XAxis dataKey="year" stroke="#dbe5d3" />
                <YAxis stroke="#dbe5d3" />
                <Tooltip />
                <Legend /><Area dataKey="historical" type="monotone" stroke="#5E8B63" fill="url(#histGrad)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel xl:col-span-3 p-4">
          <h3 className="mb-2 text-sm font-semibold">Critical Intelligence Panel</h3>
          <div className="space-y-2">
            {criticalList.length === 0 && (
              <div className="rounded-2xl border border-white/10 bg-white/5 p-3 text-xs">No live critical alerts at this time.</div>
            )}
            {criticalList.slice(0, 3).map((c, i) => (
              <div key={c.event_id || i} className="rounded-2xl border border-lime/30 bg-gradient-to-br from-forest/30 to-bg p-3 shadow-glow">
                <p className="text-xs text-lime">{(c.category || "CRITICAL").toUpperCase()}</p>
                <p className="text-base font-semibold">{c.country || c.title || "Unknown"}</p>
                <p className="mt-2 text-xs text-bone/80">Population at Risk: {(c.estimated_population || 0).toLocaleString()}</p>
                <p className="text-xs text-bone/80">Priority: {(c.priority_level || (c.severity === "High" ? "Critical" : "Important")).toUpperCase()}</p>
                <p className="mt-1 text-xs text-bone/60">Reported: {(c.event_date || c.reported_at || "").toString().slice(0, 10) || "n/a"}</p>
              </div>
            ))}
          </div>
          {/* Mini map moved below to span full width intentionally */}
        </div>
      </div>

      {/* Full-width mini map placed intentionally below the three panels */}
      <div className="panel p-4">
        <h3 className="mb-2 text-sm font-semibold">Mini Global Map</h3>
          <div className="h-72 overflow-hidden rounded-2xl border border-white/10">
          <MapContainer
            center={[20, 0]}
            zoom={1.5}
            scrollWheelZoom={false}
            touchZoom={true}
            tap={true}
            className="h-full w-full map-container"
            whenCreated={(map) => { /* store ref for gesture focus */ mapRef.current = map; }}
          >
            <TileLayer attribution='&copy; OpenStreetMap' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            {miniPoints.map((m, i) => (
              <Marker key={`${m.event_id}-${i}`} position={[m.latitude, m.longitude]} icon={miniIcon(m.severity)}>
                <MapTip>{m.category}</MapTip>
              </Marker>
            ))}
            {criticalList.filter((p) => p.latitude && p.longitude).map((m, i) => {
              const marker = (
                <Marker
                  key={`crit-${m.event_id || i}`}
                  position={[m.latitude, m.longitude]}
                  icon={criticalIcon(m.severity, pulsingIds.has(m.event_id || m.id || m.title))}
                >
                  <MapTip>{m.title || m.category} — { (m.source_norm || m.source_api || 'LIVE').toString().toUpperCase() }</MapTip>
                </Marker>
              );
              const circle = (
                <Circle
                  key={`circle-${m.event_id || i}`}
                  center={[m.latitude, m.longitude]}
                  radius={(() => {
                    const sev = m.normalized_unified_severity_value || m.normalized_severity || 0;
                    if (sev && !isNaN(sev) && sev > 0) return Math.min(600000, sev * 300000);
                    const pop = m.estimated_population || m.estimated_population_affected || 0;
                    if (pop && !isNaN(pop) && pop > 0) return Math.min(600000, Math.sqrt(pop) * 50);
                    return 40000;
                  })()}
                  pathOptions={{ color: '#ef4444', weight: 1, fillOpacity: 0.06 }}
                />
              );
              return [marker, circle];
            })}
          </MapContainer>
          <div className="map-legend">
            <div className="legend-item"><span className="legend-swatch" style={{ background: '#C6EF4E' }}></span> Live event</div>
            <div className="legend-item"><span className="legend-swatch" style={{ background: '#ef4444' }}></span> Critical alert</div>
            <div className="legend-item"><span className="legend-circle" style={{ background: 'rgba(239,68,68,0.2)', border: '1px solid #ef4444' }}></span> Approx. affected area</div>
            <div className="ml-auto"><button onClick={focusNextCritical} className="rounded px-2 py-1 bg-lime/10 text-lime text-xs">Focus Next Critical</button></div>
          </div>
        </div>
      </div>

      <div className="panel p-4">
        <h3 className="mb-2 text-sm font-semibold">Recent Disaster Alerts Feed</h3>
        <div className="max-h-72 space-y-2 overflow-auto pr-1">
          {alertFeed.map((e, idx) => (
            <div key={`${e.event_id || idx}-${idx}`} className="grid grid-cols-12 items-center gap-2 rounded-2xl bg-white/5 p-3 text-xs">
              <p className="col-span-4 font-medium text-bone">{e.title}</p>
              <p className="col-span-2 text-bone/80">{e.country || "Unknown"}</p>
              <p className="col-span-1"><span className="rounded-full bg-white/10 px-2 py-1">{e.severity || "Medium"}</span></p>
              <p className="col-span-1"><span className={`${e.sourceTag === "LIVE" ? "bg-lime/20 text-lime" : "bg-white/10 text-bone/70"} rounded-full px-2 py-1`}>{e.sourceTag}</span></p>
              <p className="col-span-2 text-bone/60">{(e.event_date || "").toString().slice(0, 10) || "n/a"}</p>
              <p className="col-span-2 text-right text-lime">{e.operational_status || "Monitoring"}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function Metric({ title, value, icon: Icon }) {
  return <div className="kpi">
    <div className="flex items-center justify-between"><p className="text-xs text-bone/60">{title}</p><Icon className="h-4 w-4 text-lime" /></div>
    <p className="mt-2 text-2xl font-semibold">{value}</p>
  </div>;
}


