import { useState } from "react";
import { Link } from "react-router-dom";
import { AvailabilityChart, LatencyChart } from "../components/charts";
import { ResultsTable } from "../components/ResultsTable";
import { Async, Badge, Card, Empty, formatPercent, PageHeader } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import type { Health } from "../types";

export const HOUR_OPTIONS = [[1, "Last hour"], [24, "Last 24 hours"], [168, "Last 7 days"]] as const;
export const HoursSelect = ({ value, onChange }: { value: number; onChange: (v: number) => void }) => (
  <select aria-label="Time range" className="!w-auto" value={value} onChange={(e) => onChange(Number(e.target.value))}>
    {HOUR_OPTIONS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
  </select>
);

const Stat = ({ name, value, to }: { name: string; value: string | number; to: string }) => (
  <Link to={to} className="rounded-lg border border-slate-200 bg-white p-4 hover:border-slate-300">
    <p className="text-xs font-medium text-slate-500">{name}</p><p className="mt-1 text-2xl font-semibold text-navy">{value}</p>
  </Link>
);

export function Overview() {
  const [hours, setHours] = useState(24);
  const state = useApi(() => api.dashboard(hours), [hours]);
  const findings = useApi(() => api.findings("active"));
  return (
    <>
      <PageHeader title="Overview" subtitle="Figures are calculated from stored monitoring observations."><HoursSelect value={hours} onChange={setHours} /></PageHeader>
      <Async state={state}>{(d) => (
        <div className="space-y-4">
          {d.total_devices === 0 && <Card><Empty title="No devices registered yet"><Link className="text-accent underline" to="/devices">Register your first device</Link> to start monitoring.</Empty></Card>}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            <Stat name="Registered devices" value={d.total_devices} to="/devices" />
            <Stat name="Healthy" value={d.health.healthy} to="/devices" />
            <Stat name="Unhealthy" value={d.health.unhealthy} to="/devices" />
            <Stat name="Active incidents" value={d.active_incidents} to="/incidents" />
            <Stat name="Availability" value={formatPercent(d.availability)} to="/monitoring" />
          </div>
          <Card title="Network health summary">
            <div className="flex flex-wrap items-center gap-3 text-sm">
              {(Object.keys(d.health) as Health[]).map((h) => <span key={h} className="flex items-center gap-1.5"><Badge value={h} /> {d.health[h]}</span>)}
            </div>
            {findings.data?.length ? (
              <ul className="mt-3 space-y-1 border-t border-slate-100 pt-3 text-sm">
                {findings.data.map((f) => <li key={f.id}><Link className="text-accent hover:underline" to="/diagnostics">{f.title}</Link> <span className="text-slate-500">({f.confidence} evidence)</span></li>)}
              </ul>
            ) : <p className="mt-3 text-sm text-slate-500">No active diagnostic findings.</p>}
          </Card>
          <div className="grid gap-4 xl:grid-cols-2">
            <Card title="Availability"><AvailabilityChart series={d.series} hours={hours} /></Card>
            <Card title="Average response time of successful checks"><LatencyChart series={d.series} hours={hours} /></Card>
          </div>
          <Card title="Recent monitoring activity" flush><ResultsTable results={d.recent} /></Card>
        </div>
      )}</Async>
    </>
  );
}
