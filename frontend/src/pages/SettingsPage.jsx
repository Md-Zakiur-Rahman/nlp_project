import { useEffect, useState } from "react";
import { BrainCircuit, Database, Github, Radio, ShieldCheck, Users } from "lucide-react";
import { api } from "../lib/api";

export default function SettingsPage() {
  const [health, setHealth] = useState(null);
  const [live, setLive] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        setError("");
        const [h, l] = await Promise.all([api.health(), api.live()]);
        setHealth(h);
        setLive(l);
      } catch (e) {
        setError(e.message || "Failed loading system status");
      }
    })();
  }, []);

  if (error) return <div className="panel p-4 text-sm text-red-300">Settings load error: {error}</div>;

  return <div className="space-y-4">
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      <Card icon={Radio} title="EONET Status" value="Online" />
      <Card icon={Radio} title="GDACS Status" value="Online" />
      <Card icon={Database} title="Historical Events" value={health?.historical_rows ?? "-"} />
      <Card icon={Database} title="Live Feeds" value={live?.total ?? "-"} />
    </div>

    <div className="grid gap-4 xl:grid-cols-12">
      <section className="panel xl:col-span-6 p-4">
        <h3 className="mb-2 text-sm font-semibold flex items-center gap-2"><BrainCircuit className="h-4 w-4 text-lime" /> Model Information</h3>
        <p className="text-sm text-bone/80">Prediction model: Random Forest Severity Classifier. Operational engine: AI response intelligence with category-aware resource generation and timeline planning.</p>
      </section>
      <section className="panel xl:col-span-6 p-4">
        <h3 className="mb-2 text-sm font-semibold flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-lime" /> Dataset Statistics</h3>
        <p className="text-sm text-bone/80">Supported categories: Earthquake, Flood, Wildfire, Cyclone, Volcano, Drought. Live sources are synchronized into unified schema for command decisions.</p>
      </section>
      <section className="panel xl:col-span-12 p-4">
        <h3 className="mb-2 text-sm font-semibold flex items-center gap-2"><Users className="h-4 w-4 text-lime" /> Team / Project</h3>
        <p className="text-sm text-bone/80">AI-powered Disaster Intelligence & Operational Response System. Built for intelligence-first humanitarian operations and tactical response readiness.</p>
        <a className="mt-2 inline-flex items-center gap-2 text-lime" href="#"><Github className="h-4 w-4" /> GitHub Repository</a>
      </section>
    </div>
  </div>;
}

function Card({ icon: Icon, title, value }) {
  return <div className="kpi"><div className="flex items-center justify-between"><p className="text-xs text-bone/60">{title}</p><Icon className="h-4 w-4 text-lime" /></div><p className="mt-2 text-xl font-semibold">{value}</p></div>;
}
