import { useState } from "react";
import { LatencyChart } from "../components/charts";
import { ResultsTable } from "../components/ResultsTable";
import { Async, Button, Card, ErrorBox, PageHeader, useAction } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useIsAdmin } from "../hooks/useRole";
import { api } from "../services/api";
import { HoursSelect } from "./Overview";

export function Monitoring() {
  const [hours, setHours] = useState(24);
  const [check_type, setType] = useState("");
  const [status, setStatus] = useState("");
  const action = useAction();
  const isAdmin = useIsAdmin();
  const results = useApi(() => api.results({ check_type, status, hours, limit: 200 }), [check_type, status, hours]);
  const metrics = useApi(() => api.metrics({ hours }), [hours]);
  return (
    <>
      <PageHeader title="Monitoring" subtitle="ICMP, DNS and HTTP observations. Newest 200 matching results.">
        <HoursSelect value={hours} onChange={setHours} />
        {isAdmin && <Button variant="primary" disabled={action.busy} onClick={() => void action.run(async () => { await api.runAll(); await results.reload(); await metrics.reload(); })}>{action.busy ? "Running…" : "Run all checks now"}</Button>}
      </PageHeader>
      <ErrorBox message={action.error} />
      <div className="space-y-4">
        <Card title="Response time trend"><Async state={metrics}>{(m) => <LatencyChart series={m.series} hours={hours} />}</Async></Card>
        <Card title="Results" flush actions={
          <div className="flex gap-2">
            <select aria-label="Check type" className="!w-auto" value={check_type} onChange={(e) => setType(e.target.value)}><option value="">All types</option><option value="icmp">ICMP</option><option value="dns">DNS</option><option value="http">HTTP</option></select>
            <select aria-label="Result status" className="!w-auto" value={status} onChange={(e) => setStatus(e.target.value)}><option value="">Any status</option><option value="up">Up</option><option value="down">Down</option><option value="unknown">Unknown</option></select>
          </div>}>
          <Async state={results}>{(r) => <ResultsTable results={r} empty="No results match" />}</Async>
        </Card>
      </div>
    </>
  );
}
