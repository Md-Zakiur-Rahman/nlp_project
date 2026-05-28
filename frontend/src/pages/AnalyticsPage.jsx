import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../lib/api";

const pieColors = ["#C6EF4E", "#5E8B63", "#3F6B4B", "#8fb891", "#d8ef9a", "#b3cf64"];

export default function AnalyticsPage() {
  const [a, setA] = useState(null);
  const [live, setLive] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        setError("");
        const [ha, l] = await Promise.all([api.historicalAnalytics(), api.live()]);
        setA(ha);
        setLive(l.data || []);
      } catch (e) {
        setError(e.message || "Failed loading analytics");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const seasonal = useMemo(() => {
    const arr = a?.events_by_month || [];
    return arr.map((m) => ({ ...m, season: m.month <= 2 || m.month === 12 ? "Winter" : m.month <= 5 ? "Spring" : m.month <= 8 ? "Summer" : "Autumn" }));
  }, [a]);

  const liveVsHistorical = useMemo(() => {
    const histAvg = Math.round(((a?.events_by_year || []).reduce((acc, y) => acc + y.event_count, 0) || 0) / Math.max(1, (a?.events_by_year || []).length));
    return [{ metric: "Historical Avg/Year", value: histAvg }, { metric: "Current Live", value: live.length }];
  }, [a, live]);

  if (loading) return <div className="panel p-4 text-sm">Loading analytics from <span className="text-lime">{api.base}</span> ...</div>;
  if (error) return <div className="panel p-4 text-sm text-red-300">Analytics load error: {error}</div>;

  return <div className="grid gap-5 xl:grid-cols-12">
    <Card title="Category Distribution" className="xl:col-span-4"><Chart h="h-72"><PieChart><Pie data={a?.category_distribution || []} dataKey="count" nameKey="category" outerRadius={95}>{(a?.category_distribution || []).map((_, i) => <Cell key={i} fill={pieColors[i % pieColors.length]} />)}</Pie><Tooltip /></PieChart></Chart></Card>
    <Card title="Severity Trends" className="xl:col-span-8"><Chart h="h-72"><ComposedChart data={a?.events_by_year || []}><CartesianGrid stroke="#294336" strokeDasharray="3 3" /><XAxis dataKey="year" stroke="#dae4d2" /><YAxis stroke="#dae4d2" /><Tooltip /><Legend /><Bar dataKey="event_count" fill="#5E8B63" /><Line type="monotone" dataKey="total_casualties" stroke="#C6EF4E" strokeWidth={2} /></ComposedChart></Chart></Card>
    <Card title="Country Analysis" className="xl:col-span-6"><Chart h="h-72"><BarChart data={a?.top_countries?.slice(0, 10) || []}><CartesianGrid stroke="#294336" strokeDasharray="3 3" /><XAxis dataKey="country" angle={-20} textAnchor="end" height={60} stroke="#dae4d2" /><YAxis stroke="#dae4d2" /><Tooltip /><Bar dataKey="event_count" fill="#C6EF4E" radius={8} /></BarChart></Chart></Card>
    <Card title="Seasonal Analysis" className="xl:col-span-6"><Chart h="h-72"><BarChart data={seasonal}><CartesianGrid stroke="#294336" strokeDasharray="3 3" /><XAxis dataKey="month" stroke="#dae4d2" /><YAxis stroke="#dae4d2" /><Tooltip /><Bar dataKey="event_count" fill="#5E8B63" radius={8} /></BarChart></Chart></Card>
    <Card title="Humanitarian Impact Analytics" className="xl:col-span-8"><Chart h="h-72"><ComposedChart data={a?.humanitarian_impact || []}><CartesianGrid stroke="#294336" strokeDasharray="3 3" /><XAxis dataKey="category" stroke="#dae4d2" /><YAxis stroke="#dae4d2" /><Tooltip /><Legend /><Bar dataKey="total_casualties" fill="#f97316" /><Bar dataKey="total_population" fill="#5E8B63" /></ComposedChart></Chart></Card>
    <Card title="Live vs Historical Comparison" className="xl:col-span-4"><Chart h="h-72"><BarChart data={liveVsHistorical}><CartesianGrid stroke="#294336" strokeDasharray="3 3" /><XAxis dataKey="metric" stroke="#dae4d2" /><YAxis stroke="#dae4d2" /><Tooltip /><Bar dataKey="value" fill="#C6EF4E" radius={8} /></BarChart></Chart></Card>
  </div>;
}

function Card({ title, children, className = "" }) { return <div className={`panel p-4 ${className}`}><h3 className="mb-2 text-sm font-semibold">{title}</h3>{children}</div>; }
function Chart({ children, h }) { return <div className={h}><ResponsiveContainer>{children}</ResponsiveContainer></div>; }
