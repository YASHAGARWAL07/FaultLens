import { Background, Controls, MarkerType, ReactFlow, type Edge, type Node } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Async, Badge, Button, Card, Empty, ErrorBox, label, PageHeader, useAction } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useIsAdmin } from "../hooks/useRole";
import { api } from "../services/api";
import type { Topology as Data } from "../types";

const border = { healthy: "#059669", unhealthy: "#dc2626", degraded: "#d97706", unknown: "#94a3b8", inactive: "#cbd5e1" };

/** Layered layout: a device sits one row below the deepest device it depends on. */
export function layout(data: Data): Node[] {
  const depth = new Map<number, number>();
  const level = (id: number): number => {
    if (!depth.has(id)) {
      depth.set(id, 0); // the API guarantees there are no cycles
      const parents = data.edges.filter((e) => e.device_id === id);
      depth.set(id, parents.length ? 1 + Math.max(...parents.map((e) => level(e.depends_on_id))) : 0);
    }
    return depth.get(id)!;
  };
  const rows = new Map<number, number>();
  return data.nodes.map((n) => {
    const row = level(n.id);
    const column = rows.get(row) ?? 0;
    rows.set(row, column + 1);
    return {
      id: String(n.id),
      position: { x: column * 230, y: row * 130 },
      data: { label: <div><strong>{n.name}</strong><div style={{ color: "#64748b" }}>{label(n.device_type)} · {label(n.health)}</div></div> },
      style: { width: 200, fontSize: 12, border: `2px solid ${border[n.health]}`, borderRadius: 8 },
    };
  });
}

export function Topology() {
  const state = useApi(() => api.topology());
  const action = useAction();
  const isAdmin = useIsAdmin();
  const navigate = useNavigate();
  const [form, setForm] = useState({ device: "", on: "" });
  const change = (work: () => Promise<unknown>) => void action.run(async () => { await work(); await state.reload(); });

  return (
    <>
      <PageHeader title="Network topology" subtitle="Every link is a dependency configured by an administrator. FaultLens does not discover or guess links." />
      <ErrorBox message={action.error} />
      <Async state={state}>{(data) => {
        const name = (id: number) => data.nodes.find((n) => n.id === id)?.name ?? id;
        const edges: Edge[] = data.edges.map((e) => ({
          id: `${e.depends_on_id}-${e.device_id}`, source: String(e.depends_on_id), target: String(e.device_id),
          markerEnd: { type: MarkerType.ArrowClosed },
        }));
        if (!data.nodes.length) return <Card><Empty title="No devices to show">Register devices first.</Empty></Card>;
        return (
          <div className="space-y-4">
            <Card>
              <div className="h-[480px]">
                <ReactFlow nodes={layout(data)} edges={edges} fitView fitViewOptions={{ maxZoom: 1 }} nodesConnectable={false} onNodeClick={(_, n) => navigate(`/devices/${n.id}`)}>
                  <Background color="#e2e8f0" /><Controls showInteractive={false} />
                </ReactFlow>
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                Arrows point from a device to those that depend on it. {(["healthy", "degraded", "unhealthy", "unknown"] as const).map((h) => <Badge key={h} value={h} />)}
              </div>
            </Card>
            <Card title="Configured dependencies">
              {isAdmin && (
                <form className="mb-3 flex flex-wrap items-center gap-2 text-sm" onSubmit={(e) => { e.preventDefault(); change(async () => { await api.addDependency(Number(form.device), Number(form.on)); setForm({ device: "", on: "" }); }); }}>
                  {(["device", "on"] as const).map((key) => (
                    <span key={key} className="contents">
                      {key === "on" && <span>depends on</span>}
                      <select aria-label={key === "device" ? "Device" : "Depends on"} className="!w-56" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })}>
                        <option value="">Choose a device</option>{data.nodes.map((n) => <option key={n.id} value={n.id}>{n.name}</option>)}
                      </select>
                    </span>
                  ))}
                  <Button type="submit" variant="primary" disabled={action.busy || !form.device || !form.on}>Add dependency</Button>
                </form>
              )}
              {data.edges.length === 0 ? <p className="text-sm text-slate-500">None configured. Without them, root-cause analysis cannot attribute failures to an upstream device.</p> : (
                <ul className="divide-y divide-slate-100 text-sm">{data.edges.map((e) => (
                  <li key={`${e.device_id}-${e.depends_on_id}`} className="flex items-center justify-between gap-2 py-2">
                    <span><strong>{name(e.device_id)}</strong> depends on <strong>{name(e.depends_on_id)}</strong></span>
                    {isAdmin && <Button variant="danger" onClick={() => change(() => api.removeDependency(e.device_id, e.depends_on_id))}>Remove</Button>}
                  </li>
                ))}</ul>
              )}
            </Card>
          </div>
        );
      }}</Async>
    </>
  );
}
