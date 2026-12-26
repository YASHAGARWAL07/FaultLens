import { useState } from "react";
import { FindingCard } from "../components/FindingCard";
import { Async, Button, Card, Empty, ErrorBox, PageHeader, useAction } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useIsAdmin } from "../hooks/useRole";
import { api } from "../services/api";

export function Diagnostics() {
  const [status, setStatus] = useState("active");
  const action = useAction();
  const isAdmin = useIsAdmin();
  const state = useApi(() => api.findings(status), [status]);
  return (
    <>
      <PageHeader title="Root-cause analysis" subtitle="Deterministic rules applied to confirmed failures. A diagnosis is a hypothesis until you verify it.">
        <select aria-label="Finding status" className="!w-auto" value={status} onChange={(e) => setStatus(e.target.value)}><option value="active">Active</option><option value="cleared">Cleared</option><option value="">All</option></select>
        {isAdmin && <Button disabled={action.busy} onClick={() => void action.run(async () => { await api.diagnose(); await state.reload(); })}>Re-evaluate evidence</Button>}
      </PageHeader>
      <ErrorBox message={action.error} />
      <Async state={state}>{(findings) => findings.length === 0 ? (
        <Card><Empty title={status === "active" ? "No active findings" : "No findings"}>A finding appears once a check has failed often enough to open an incident.</Empty></Card>
      ) : <div className="space-y-4">{findings.map((f) => <FindingCard key={f.id} finding={f} />)}</div>}</Async>
    </>
  );
}
