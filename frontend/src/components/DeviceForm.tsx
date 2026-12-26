import { useState, type FormEvent } from "react";
import { api } from "../services/api";
import type { Device, DeviceType } from "../types";
import { checkError, CheckFields, newDraft, toInput } from "./CheckFields";
import { Button, ErrorBox, Field, label, Modal, useAction } from "./ui";

export const DEVICE_TYPES: DeviceType[] = ["gateway", "router", "switch", "firewall", "server", "dns_server", "web_service", "other"];

export function hostError(host: string): string {
  const value = host.trim();
  if (!value) return "Enter an IP address or hostname";
  if (/[\s/]|^-/.test(value)) return "Enter a single host, without spaces, URL paths or ranges";
  return "";
}

export function DeviceForm({ device, onClose, onSaved }: { device?: Device; onClose: () => void; onSaved: () => void }) {
  const [form, setForm] = useState({
    name: device?.name ?? "", host: device?.host ?? "", device_type: device?.device_type ?? ("server" as DeviceType),
    description: device?.description ?? "", is_active: device?.is_active ?? true, authorized: false,
  });
  const [withCheck, setWithCheck] = useState(!device);
  const [check, setCheck] = useState(newDraft());
  const [invalid, setInvalid] = useState("");
  const action = useAction();
  const needsAuthorization = !device || form.host.trim() !== device.host;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const problem = !form.name.trim() ? "Enter a device name"
      : hostError(form.host)
      || (needsAuthorization && !form.authorized ? "Confirm that you are authorized to monitor this target" : "")
      || (!device && withCheck ? checkError(check) : "");
    setInvalid(problem);
    if (problem) return;
    const body = { ...form, description: form.description.trim() || null };
    const ok = await action.run(() => device
      ? api.updateDevice(device.id, body)
      : api.createDevice({ ...body, checks: withCheck ? [toInput(check)] : [] }));
    if (ok) { onSaved(); onClose(); }
  };

  return (
    <Modal title={device ? "Edit device" : "Register device"} onClose={onClose}>
      <form onSubmit={submit} noValidate className="space-y-3">
        <ErrorBox message={invalid || action.error} />
        <div className="grid gap-3 sm:grid-cols-2">
          <Field text="Name"><input autoFocus maxLength={100} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
          <Field text="IP address or hostname"><input value={form.host} onChange={(e) => setForm({ ...form, host: e.target.value })} placeholder="192.168.1.1" /></Field>
          <Field text="Device type">
            <select value={form.device_type} onChange={(e) => setForm({ ...form, device_type: e.target.value as DeviceType })}>
              {DEVICE_TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}
            </select>
          </Field>
          <Field text="Description (optional)"><input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        </div>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} /> Active (monitoring on)</label>
        {!device && (
          <fieldset className="rounded-md border border-slate-200 p-3">
            <label className="mb-2 flex items-center gap-2 text-sm font-medium"><input type="checkbox" checked={withCheck} onChange={(e) => setWithCheck(e.target.checked)} /> Add a first check</label>
            {withCheck && <CheckFields draft={check} onChange={setCheck} />}
          </fieldset>
        )}
        {needsAuthorization && (
          <label className="flex items-start gap-2 rounded-md bg-slate-50 p-3 text-sm">
            <input type="checkbox" className="mt-1" checked={form.authorized} onChange={(e) => setForm({ ...form, authorized: e.target.checked })} />
            I am authorized to monitor this target.
          </label>
        )}
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="primary" disabled={action.busy}>{action.busy ? "Saving…" : "Save device"}</Button>
        </div>
      </form>
    </Modal>
  );
}
