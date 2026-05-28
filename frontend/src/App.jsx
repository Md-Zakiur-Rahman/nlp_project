import { NavLink, Route, Routes } from "react-router-dom";
import { Activity, Bell, BookOpenText, BrainCircuit, ChartNoAxesCombined, Globe, LayoutDashboard, MapPinned, Settings, ShieldAlert, Siren } from "lucide-react";
import { motion } from "framer-motion";
import DashboardPage from "./pages/DashboardPage";
import HistoricalPage from "./pages/HistoricalPage";
import LivePage from "./pages/LivePage";
import OperationsPage from "./pages/OperationsPage";
import AnalyticsPage from "./pages/AnalyticsPage";
import MapPage from "./pages/MapPage";
import SettingsPage from "./pages/SettingsPage";
import AboutPage from "./pages/AboutPage";

const nav = [
  ["/", "Dashboard", LayoutDashboard],
  ["/historical", "Historical Intelligence", ShieldAlert],
  ["/live", "Live Monitoring", Activity],
  ["/ops", "AI Operations Center", BrainCircuit],
  ["/analytics", "Analytics", ChartNoAxesCombined],
  ["/map", "Global Intelligence Map", MapPinned],
  ["/about", "What Is This?", BookOpenText],
  ["/settings", "Settings", Settings]
];

export default function App() {
  return (
    <div className="min-h-screen bg-bg text-bone">
      <div className="pointer-events-none fixed inset-0 bg-[radial-gradient(circle_at_20%_15%,rgba(198,239,78,.12),transparent_35%),radial-gradient(circle_at_80%_80%,rgba(94,139,99,.18),transparent_40%)]" />
      <div className="relative mx-auto grid max-w-[1600px] grid-cols-12 gap-5 p-4 md:p-6">
        <aside className="col-span-12 rounded-3xl border border-white/10 bg-card/80 p-4 shadow-glow backdrop-blur-xl md:col-span-3 lg:col-span-2">
          <div className="mb-5 flex items-center gap-3 rounded-2xl bg-white/5 p-3">
            <div className="rounded-xl bg-lime/20 p-2"><Siren className="h-5 w-5 text-lime" /></div>
            <div>
              <p className="text-xs text-bone/60">Disaster Command</p>
              <p className="text-sm font-semibold">AI Intelligence</p>
            </div>
          </div>
          <nav className="space-y-1.5">
            {nav.map(([to, label, Icon]) => (
              <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => `group flex items-center gap-3 rounded-2xl px-3 py-2.5 text-sm transition ${isActive ? "bg-lime/20 text-lime shadow-glow" : "text-bone/70 hover:bg-white/10 hover:text-bone"}`}>
                <Icon className="h-4 w-4" /> {label}
              </NavLink>
            ))}
          </nav>
        </aside>

        <main className="col-span-12 space-y-5 md:col-span-9 lg:col-span-10">
          <header className="flex flex-wrap items-center justify-end gap-3 rounded-3xl border border-white/10 bg-card/70 p-4 shadow-soft backdrop-blur-xl">
            <div className="flex items-center gap-3 text-sm">
              <div className="flex items-center gap-2 rounded-full bg-lime/20 px-3 py-1 text-lime"><span className="h-2 w-2 animate-pulse rounded-full bg-lime" /> LIVE</div>
              <div className="flex items-center gap-2 rounded-full bg-white/10 px-3 py-1"><Globe className="h-4 w-4" /> Global Sync</div>
              <div className="rounded-full bg-white/10 p-2"><Bell className="h-4 w-4" /></div>
            </div>
          </header>

          <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }}>
            <Routes>
              <Route path="/" element={<DashboardPage />} />
              <Route path="/historical" element={<HistoricalPage />} />
              <Route path="/live" element={<LivePage />} />
              <Route path="/ops" element={<OperationsPage />} />
              <Route path="/analytics" element={<AnalyticsPage />} />
              <Route path="/map" element={<MapPage />} />
              <Route path="/about" element={<AboutPage />} />
              <Route path="/settings" element={<SettingsPage />} />
            </Routes>
          </motion.div>
        </main>
      </div>
    </div>
  );
}
