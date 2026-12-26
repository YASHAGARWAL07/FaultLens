import { Link } from "react-router-dom";
import type { Result } from "../types";
import { Badge, Empty, formatMs, formatTime, label } from "./ui";

export function ResultsTable({ results, empty = "No monitoring results yet" }: { results: Result[]; empty?: string }) {
  if (!results.length) return <Empty title={empty} />;
  return (
    <table>
      <thead><tr><th>Time</th><th>Device</th><th>Check</th><th>Status</th><th>Response</th><th>Details</th></tr></thead>
      <tbody>
        {results.map((r) => (
          <tr key={r.id}>
            <td className="whitespace-nowrap text-slate-500">{formatTime(r.timestamp)}</td>
            <td><Link className="text-accent hover:underline" to={`/devices/${r.device_id}`}>{r.device_name}</Link></td>
            <td><span className="font-medium">{label(r.check_type)}</span> <span className="break-all text-slate-500">{r.target}</span></td>
            <td><Badge value={r.status} /></td>
            <td className="whitespace-nowrap">{formatMs(r.latency_ms)}</td>
            <td className="min-w-48 text-slate-600">
              {r.error_message ?? (typeof r.details.status_code === "number" ? `HTTP ${r.details.status_code}` : Array.isArray(r.details.addresses) ? r.details.addresses.join(", ") : "—")}
              {r.error_code && <span className="ml-1 text-xs text-slate-400">({r.error_code})</span>}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
