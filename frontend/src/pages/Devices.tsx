import { useState } from "react";
import { Link } from "react-router-dom";
import { DEVICE_TYPES, DeviceForm } from "../components/DeviceForm";
import { Async, Badge, Button, Card, Empty, ErrorBox, label, PageHeader, useAction } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useIsAdmin } from "../hooks/useRole";
import { api } from "../services/api";
import type { Device } from "../types";

export function Devices() {
  const [filters, setFilters] = useState({ search: "", device_type: "", is_active: "" });
  const [editing, setEditing] = useState<Device | "new">();
  const isAdmin = useIsAdmin();
  const action = useAction();
  const state = useApi(() => api.devices(filters), [filters.search, filters.device_type, filters.is_active]);
  const filtered = Boolean(filters.search || filters.device_type || filters.is_active);

  const remove = async (device: Device) => {
    if (!window.confirm(`Delete "${device.name}" and all of its monitoring history?`)) return;
    if (await action.run(() => api.deleteDevice(device.id))) void state.reload();
  };

  return (
    <>
      <PageHeader title="Devices" subtitle="Only registered targets are monitored. FaultLens does not scan the network.">
        {isAdmin && <Button variant="primary" onClick={() => setEditing("new")}>Register device</Button>}
      </PageHeader>
      <div className="mb-3 grid gap-2 sm:grid-cols-3">
        <input aria-label="Search devices" placeholder="Search name or host" value={filters.search} onChange={(e) => setFilters({ ...filters, search: e.target.value })} />
        <select aria-label="Filter by type" value={filters.device_type} onChange={(e) => setFilters({ ...filters, device_type: e.target.value })}>
          <option value="">All types</option>{DEVICE_TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}
        </select>
        <select aria-label="Filter by status" value={filters.is_active} onChange={(e) => setFilters({ ...filters, is_active: e.target.value })}>
          <option value="">Active and inactive</option><option value="true">Active only</option><option value="false">Inactive only</option>
        </select>
      </div>
      <ErrorBox message={action.error} />
      <Async state={state}>{(devices) => (
        <Card flush>
          {devices.length === 0 ? <Empty title={filtered ? "No devices match these filters" : "No devices registered yet"} /> : (
            <table>
              <thead><tr><th>Name</th><th>Host</th><th>Type</th><th>Health</th><th>Checks</th><th>Monitoring</th><th /></tr></thead>
              <tbody>
                {devices.map((d) => (
                  <tr key={d.id}>
                    <td><Link className="font-medium text-accent hover:underline" to={`/devices/${d.id}`}>{d.name}</Link></td>
                    <td className="break-all">{d.host}</td><td>{label(d.device_type)}</td><td><Badge value={d.health} /></td>
                    <td>{d.checks.length}</td><td>{d.is_active ? "Active" : "Inactive"}</td>
                    <td className="whitespace-nowrap text-right">
                      {isAdmin && <><Button onClick={() => setEditing(d)}>Edit</Button> <Button variant="danger" disabled={action.busy} onClick={() => void remove(d)}>Delete</Button></>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      )}</Async>
      {editing && <DeviceForm device={editing === "new" ? undefined : editing} onClose={() => setEditing(undefined)} onSaved={() => void state.reload()} />}
    </>
  );
}
