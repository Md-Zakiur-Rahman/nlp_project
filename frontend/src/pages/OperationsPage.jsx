import { useMemo, useState } from "react";
import { api } from "../lib/api";

const initial = { category: "Cyclone", country: "India", latitude: 22.3, longitude: 91.8, year: 2026, month: 5, day: 22, normalized_severity: 0.81 };

export default function OperationsPage() {
  const [form, setForm] = useState(initial);
  const [prediction, setPrediction] = useState(null);
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);

  const derived = useMemo(() => {
    const i = form.normalized_severity;
    const opsSeverity = i > 0.75 ? "High" : i > 0.4 ? "Medium" : "Low";
    const opsPriority = i > 0.75 ? "Critical" : i > 0.4 ? "Important" : "Normal";
    return {
      pop: Math.round(20000 + i * 180000),
      cas: Math.round(200 + i * 12000),
      narrative: i > 0.75 ? "Extreme operational pressure" : i > 0.5 ? "High operational stress" : i > 0.25 ? "Moderate operational load" : "Contained operational footprint",
      opsSeverity,
      opsPriority
    };
  }, [form.normalized_severity]);

  const resourcePlan = useMemo(() => {
    const level = form.normalized_severity;
    const multiplier = level > 0.75 ? 1.7 : level > 0.4 ? 1.25 : 0.85;
    const byCategory = {
      Earthquake: { "Search & Rescue Teams": 8, "Medical Units": 10, "Field Hospitals": 3, "Shelter Kits": 1500, "Heavy Lift Cranes": 6, "Water Purification Units": 8 },
      Flood: { "Evacuation Boats": 14, "Medical Units": 7, "Temporary Shelters": 18, "Water Purification Units": 14, "Food Supply Packs": 2200, "Road Clearance Crews": 5 },
      Wildfire: { "Fire Engines": 16, "Wildland Crews": 12, "Aerial Tankers": 4, "Medical Units": 5, "Evacuation Buses": 8, "Air Quality Stations": 9 },
      Cyclone: { "Evacuation Teams": 10, "Medical Units": 8, "Emergency Shelters": 14, "Power Restoration Teams": 6, "Food Supply Packs": 2400, "Helicopter Units": 5 },
      Volcano: { "Evacuation Teams": 6, "Respiratory Care Units": 8, "Ash Clearance Crews": 10, "Temporary Shelters": 12, "Water Tankers": 7, "Monitoring Stations": 6 },
      Drought: { "Water Tankers": 20, "Mobile Clinics": 6, "Food Supply Packs": 2600, "Livelihood Support Teams": 7, "Irrigation Repair Crews": 9, "Community Outreach Teams": 12 }
    };
    const base = byCategory[form.category] || byCategory.Cyclone;
    const scaled = Object.fromEntries(
      Object.entries(base).map(([k, v]) => [k, Math.max(1, Math.round(v * multiplier))])
    );

    if (!report?.resources) return scaled;
    const backendAdjusted = {};
    for (const [k, v] of Object.entries(report.resources)) {
      const numeric = Number(v);
      backendAdjusted[k] = Number.isFinite(numeric)
        ? Math.max(1, Math.round(numeric * multiplier))
        : v;
    }
    return { ...scaled, ...backendAdjusted };
  }, [form.category, form.normalized_severity, report?.resources]);

  const run = async () => {
    setLoading(true);
    try {
      const p = await api.predict(form);
      setPrediction(p);
      const intel = await api.intelligence({
        category: form.category,
        // Tactical workflow: use intensity-banded severity so slider changes
        // materially affect AI operational output.
        severity: derived.opsSeverity,
        country: form.country,
        priority_level: derived.opsPriority,
        estimated_population: derived.pop,
        estimated_casualties: derived.cas,
        normalized_unified_severity_value: form.normalized_severity,
        description: `${form.category} tactical assessment for ${form.country} (${derived.narrative})`
      });
      setReport(intel);
    } finally { setLoading(false); }
  };

  const readiness = useMemo(() => {
    if (derived.opsSeverity === "High") return "Escalating";
    if (derived.opsSeverity === "Medium") return "Active";
    if (derived.opsSeverity === "Low") return "Ready";
    return "Monitoring";
  }, [derived.opsSeverity]);

  return <div className="grid gap-5 xl:grid-cols-12">
    <div className="panel xl:col-span-4 p-4 space-y-3">
      <h3 className="font-semibold">AI Operational Assessment Input</h3>
      <select className="w-full rounded-xl bg-white/10 p-2" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>{["Earthquake","Flood","Wildfire","Cyclone","Volcano","Drought"].map((x) => <option key={x} className="bg-bg">{x}</option>)}</select>
      <input className="w-full rounded-xl bg-white/10 p-2" value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} placeholder="Country" />
      <input type="range" min="0" max="1" step="0.01" value={form.normalized_severity} onChange={(e) => setForm({ ...form, normalized_severity: Number(e.target.value) })} />
      <p className="text-xs text-bone/70">Operational intensity: {form.normalized_severity.toFixed(2)} | {derived.narrative}</p>
      <p className="text-xs text-bone/60">Projected impact: {derived.pop.toLocaleString()} population | {derived.cas.toLocaleString()} casualties</p>
      <button className="w-full rounded-xl bg-lime/25 p-2 font-medium text-lime" onClick={run} disabled={loading}>{loading ? "Computing..." : "Generate Tactical Intelligence"}</button>
    </div>

    <div className="xl:col-span-8 space-y-4">
      <div className="panel p-4">
        <h3 className="font-semibold">AI Operations Center</h3>
        <p className="mt-2 whitespace-pre-line text-sm text-bone/80">{report?.executive_summary || "Run an assessment to produce command-grade intelligence."}</p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Panel title="Ethical Prioritization Panel" body={`Normal: stable civilian impact\nImportant: elevated vulnerability\nCritical: life-saving intervention priority`} />
        <Panel title="Response Readiness" body={`Status: ${readiness}\nHumanitarian priority: ${report?.priority_level || derived.opsPriority}\nOperational severity band: ${derived.opsSeverity}`} />
        <Panel title="Infrastructure Risk Analysis" body={(report?.infrastructure_risks || ["roads", "hospitals", "power systems", "communications"]).join("\n")} />
        <Panel title="Containment Intelligence" body={report?.containment_notes || "Containment analysis for wildfire spread, flood escalation, and cyclone movement is pending."} />
      </div>

      <div className="panel p-4">
        <h4 className="mb-2 text-sm font-semibold">Resource Allocation Engine</h4>
        <p className="mb-3 text-xs text-bone/65">
          Calibrated for {form.category} at intensity {form.normalized_severity.toFixed(2)} ({derived.opsSeverity} band).
        </p>
        <div className="grid gap-2 md:grid-cols-3">
          {Object.entries(resourcePlan).map(([k, v]) => <div key={k} className="rounded-xl bg-white/5 p-2 text-sm"><p className="text-bone/70">{k}</p><p className="font-semibold text-lime">{v}</p></div>)}
        </div>
      </div>
    </div>
  </div>;
}

function Panel({ title, body }) { return <div className="panel p-4"><p className="text-xs text-bone/60">{title}</p><p className="mt-2 whitespace-pre-line text-sm">{body}</p></div>; }
