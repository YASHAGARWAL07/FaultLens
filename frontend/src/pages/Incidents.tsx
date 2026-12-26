import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ResultsTable } from "../components/ResultsTable";
import { Async, Badge, Button, Card, Empty, formatTime, Modal, PageHeader } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";

function IncidentEvents({ id, onClose }: { id: number; onClose: () => void }) {
  const state = useApi(() => api.incident(id), [id]);
  return (
    <Modal title={`Incident #${id}`} onClose={onClose}>
      <Async state={state}>{({ incident, events }) => (
        <>
          <p className="text-sm font-medium">{incident.title}</p>
          <p className="mb-3 text-sm text-slate-500">{incident.failure_count} failed observations. {incident.resolution ?? "Still open."}</p>
          <div className="max-h-96 overflow-auto"><ResultsTable results={events} /></div>
        </>
      )}</Async>
    </Modal>
  );
}

export function Incidents() {
  const [status, setStatus] = useState("");
  const [params, setParams] = useSearchParams();
  const selected = Number(params.get("open")) || 0;
  const state = useApi(() => api.incidents({ status }), [status]);
  return (
    <>
      <PageHeader title="Incidents" subtitle="An incident opens after consecutive failures and resolves when the check recovers.">
        <select aria-label="Incident status" className="!w-auto" value={status} onChange={(e) => setStatus(e.target.value)}><option value="">All</option><option value="open">Open</option><option value="resolved">Resolved</option></select>
      </PageHeader>
      <Async state={state}>{(list) => (
        <Card flush>
          {list.length === 0 ? <Empty title="No incidents" /> : (
            <table>
              <thead><tr><th>Incident</th><th>Severity</th><th>Affected device</th><th>Started</th><th>Status</th><th /></tr></thead>
              <tbody>{list.map((i) => (
                <tr key={i.id}>
                  <td className="min-w-56">{i.title}</td><td><Badge value={i.severity} /></td>
                  <td><Link className="text-accent hover:underline" to={`/devices/${i.device_id}`}>{i.device_name}</Link></td>
                  <td className="whitespace-nowrap">{formatTime(i.started_at)}</td>
                  <td><Badge value={i.status} />{i.resolved_at && <span className="block text-xs text-slate-400">{formatTime(i.resolved_at)}</span>}</td>
                  <td className="text-right"><Button onClick={() => setParams({ open: String(i.id) })}>Events</Button></td>
                </tr>
              ))}</tbody>
            </table>
          )}
        </Card>
      )}</Async>
      {selected > 0 && <IncidentEvents id={selected} onClose={() => setParams({})} />}
    </>
  );
}
