import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { checkError, CheckFields, newDraft, toInput, type CheckDraft } from "../components/CheckFields";
import { AvailabilityChart, LatencyChart } from "../components/charts";
import { DeviceForm } from "../components/DeviceForm";
import { ResultsTable } from "../components/ResultsTable";
import { Async, Badge, Button, Card, Empty, ErrorBox, formatPercent, formatTime, label, Modal, PageHeader, useAction } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useIsAdmin } from "../hooks/useRole";
import { api } from "../services/api";
import type { Check } from "../types";
import { HoursSelect } from "./Overview";

const draftFrom = (c: Check): CheckDraft => ({
  check_type: c.check_type, target: c.target, resolver: c.resolver ?? "", expected_status: c.expected_status?.toString() ?? "",
  interval_seconds: String(c.interval_seconds), timeout_seconds: String(c.timeout_seconds), retries: String(c.retries),
  runner: c.runner, enabled: c.enabled,
});

function CheckModal({ deviceId, check, onClose, onSaved }: { deviceId: number; check?: Check; onClose: () => void; onSaved: () => void }) {
  const [draft, setDraft] = useState(check ? draftFrom(check) : newDraft());
  const [invalid, setInvalid] = useState("");
  const action = useAction();
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const problem = checkError(draft);
    setInvalid(problem);
    if (problem) return;
    if (await action.run(() => check ? api.saveCheck(check.id, toInput(draft)) : api.addCheck(deviceId, toInput(draft)))) { onSaved(); onClose(); }
  };
  return (
    <Modal title={check ? "Edit check" : "Add check"} onClose={onClose}>
      <form onSubmit={submit} noValidate className="space-y-3">
        <ErrorBox message={invalid || action.error} />
        <CheckFields draft={draft} onChange={setDraft} lockType={Boolean(check)} />
        <div className="flex justify-end gap-2"><Button onClick={onClose}>Cancel</Button><Button type="submit" variant="primary" disabled={action.busy}>Save check</Button></div>
      </form>
    </Modal>
  );
}

export function DeviceDetail() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const isAdmin = useIsAdmin();
  const action = useAction();
  const [hours, setHours] = useState(24);
  const [editDevice, setEditDevice] = useState(false);
  const [editCheck, setEditCheck] = useState<Check | "new">();
  const device = useApi(() => api.device(id), [id]);
  const metrics = useApi(() => api.metrics({ device_id: id, hours }), [id, hours]);
  const results = useApi(() => api.results({ device_id: id, hours, limit: 50 }), [id, hours]);
  const failures = useApi(() => api.results({ device_id: id, hours, status: "down", limit: 50 }), [id, hours]);
  const incidents = useApi(() => api.incidents({ device_id: id }), [id]);
  const refresh = () => [device, metrics, results, failures, incidents].forEach((s) => void s.reload());

  return (
    <Async state={device}>{(d) => (
      <>
        <PageHeader title={d.name} subtitle={<><Link className="text-accent" to="/devices">Devices</Link> / {d.host}</>}>
          <HoursSelect value={hours} onChange={setHours} />
          {isAdmin && <>
            <Button variant="primary" disabled={action.busy} onClick={() => void action.run(async () => { await api.runDevice(id); refresh(); })}>{action.busy ? "Running…" : "Run checks now"}</Button>
            <Button onClick={() => setEditDevice(true)}>Edit</Button>
            <Button variant="danger" onClick={() => window.confirm(`Delete "${d.name}" and all of its monitoring history?`) && void action.run(async () => { await api.deleteDevice(id); navigate("/devices"); })}>Delete</Button>
          </>}
        </PageHeader>
        <ErrorBox message={action.error} />
        <div className="space-y-4">
          <Card title="Device information">
            <dl className="grid gap-3 text-sm sm:grid-cols-4">
              <div><dt className="text-slate-500">Current health</dt><dd><Badge value={d.health} /></dd></div>
              <div><dt className="text-slate-500">Type</dt><dd>{label(d.device_type)}</dd></div>
              <div><dt className="text-slate-500">Availability</dt><dd>{formatPercent(metrics.data?.availability)}</dd></div>
              <div><dt className="text-slate-500">Registered</dt><dd>{formatTime(d.created_at)}</dd></div>
            </dl>
            {d.description && <p className="mt-3 text-sm text-slate-600">{d.description}</p>}
          </Card>
          <Card title="Checks and latest state" flush actions={isAdmin && <Button onClick={() => setEditCheck("new")}>Add check</Button>}>
            {d.checks.length === 0 ? <Empty title="No checks configured">This device's health stays unknown until it has a check.</Empty> : (
              <table>
                <thead><tr><th>Type</th><th>Target</th><th>Latest</th><th>Last run</th><th>Every</th><th /></tr></thead>
                <tbody>{d.checks.map((c) => (
                  <tr key={c.id}>
                    <td className="font-medium">{label(c.check_type)}</td>
                    <td className="break-all">{c.target}{c.resolver && <span className="block text-xs text-slate-500">via {c.resolver}</span>}</td>
                    <td>{!c.enabled ? <Badge value="inactive" text="Disabled" /> : <Badge value={c.last_status ?? "unknown"} text={c.last_status ? undefined : "Not run"} />}
                      {c.consecutive_failures > 0 && <span className="ml-1 text-xs text-slate-500">{c.consecutive_failures} in a row</span>}</td>
                    <td className="whitespace-nowrap text-slate-500">{formatTime(c.last_run_at)}</td>
                    <td className="whitespace-nowrap">{c.interval_seconds}s{c.runner === "agent" && " (agent)"}</td>
                    <td className="whitespace-nowrap text-right">{isAdmin && <>
                      <Button onClick={() => setEditCheck(c)}>Edit</Button>{" "}
                      <Button variant="danger" onClick={() => window.confirm("Delete this check and its history?") && void action.run(async () => { await api.deleteCheck(c.id); refresh(); })}>Delete</Button>
                    </>}</td>
                  </tr>
                ))}</tbody>
              </table>
            )}
          </Card>
          <div className="grid gap-4 xl:grid-cols-2">
            <Card title="Response time history"><Async state={metrics}>{(m) => <LatencyChart series={m.series} hours={hours} />}</Async></Card>
            <Card title="Availability history"><Async state={metrics}>{(m) => <AvailabilityChart series={m.series} hours={hours} />}</Async></Card>
          </div>
          <Card title="Related incidents" flush><Async state={incidents}>{(list) => list.length === 0 ? <Empty title="No incidents for this device" /> : (
            <table><thead><tr><th>Incident</th><th>Severity</th><th>Status</th><th>Started</th></tr></thead>
              <tbody>{list.map((i) => <tr key={i.id}><td><Link className="text-accent hover:underline" to={`/incidents?open=${i.id}`}>{i.title}</Link></td><td><Badge value={i.severity} /></td><td><Badge value={i.status} /></td><td>{formatTime(i.started_at)}</td></tr>)}</tbody>
            </table>
          )}</Async></Card>
          <Card title="Failed checks" flush><Async state={failures}>{(r) => <ResultsTable results={r} empty="No failed checks in this period" />}</Async></Card>
          <Card title="Latest monitoring results" flush><Async state={results}>{(r) => <ResultsTable results={r} />}</Async></Card>
        </div>
        {editDevice && <DeviceForm device={d} onClose={() => setEditDevice(false)} onSaved={refresh} />}
        {editCheck && <CheckModal deviceId={id} check={editCheck === "new" ? undefined : editCheck} onClose={() => setEditCheck(undefined)} onSaved={refresh} />}
      </>
    )}</Async>
  );
}
