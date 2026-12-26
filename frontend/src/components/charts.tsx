import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Point } from "../types";
import { Empty } from "./ui";

const tick = (hours: number) => (value: string) =>
  new Date(value).toLocaleString(undefined, hours > 48 ? { month: "short", day: "numeric" } : { hour: "2-digit", minute: "2-digit" });

function TimeChart({ series, hours, lines, unit, domain }: {
  series: Point[]; hours: number; unit: string; domain?: [number, number];
  lines: { key: keyof Point; name: string; color: string }[];
}) {
  if (!series.some((p) => lines.some((l) => p[l.key] !== null)))
    return <Empty title="No observations in this period">Charts fill in once checks have run.</Empty>;
  return (
    <div className="h-60">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={series} margin={{ top: 8, right: 12, bottom: 0, left: -8 }}>
          <CartesianGrid stroke="#eef2f7" vertical={false} />
          <XAxis dataKey="time" tickFormatter={tick(hours)} fontSize={11} minTickGap={40} />
          <YAxis fontSize={11} unit={unit} domain={domain} width={56} />
          <Tooltip labelFormatter={(v) => new Date(String(v)).toLocaleString()} />
          {lines.length > 1 && <Legend iconType="plainline" wrapperStyle={{ fontSize: 12 }} />}
          {/* Dots keep isolated buckets visible; gaps mean no data and are not interpolated. */}
          {lines.map((l) => <Line key={l.key} dataKey={l.key} name={l.name} stroke={l.color} strokeWidth={2} dot={{ r: 2 }} isAnimationActive={false} />)}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export const AvailabilityChart = ({ series, hours }: { series: Point[]; hours: number }) => (
  <TimeChart series={series} hours={hours} unit="%" domain={[0, 100]} lines={[{ key: "availability", name: "Availability", color: "#0f2a4a" }]} />
);
export const LatencyChart = ({ series, hours }: { series: Point[]; hours: number }) => (
  <TimeChart series={series} hours={hours} unit=" ms" lines={[
    { key: "icmp", name: "ICMP", color: "#0f2a4a" }, { key: "dns", name: "DNS", color: "#0891b2" }, { key: "http", name: "HTTP", color: "#b45309" },
  ]} />
);
