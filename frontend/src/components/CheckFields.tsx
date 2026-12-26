import type { CheckInput, CheckType } from "../types";
import { Field } from "./ui";

export interface CheckDraft {
  check_type: CheckType; target: string; resolver: string; expected_status: string;
  interval_seconds: string; timeout_seconds: string; retries: string; runner: "local" | "agent"; enabled: boolean;
}

export const newDraft = (check_type: CheckType = "icmp"): CheckDraft => ({
  check_type, target: "", resolver: "", expected_status: "",
  interval_seconds: "60", timeout_seconds: "3", retries: "1", runner: "local", enabled: true,
});

export const toInput = (d: CheckDraft): CheckInput => ({
  check_type: d.check_type, target: d.target.trim() || null as unknown as string,
  resolver: d.check_type === "icmp" ? null : d.resolver.trim() || null,
  expected_status: d.check_type === "http" && d.expected_status ? Number(d.expected_status) : null,
  interval_seconds: Number(d.interval_seconds), timeout_seconds: Number(d.timeout_seconds),
  retries: Number(d.retries), runner: d.runner, enabled: d.enabled,
});

export function checkError(d: CheckDraft): string {
  if (d.check_type === "http" && !/^https?:\/\/[^\s/]+/i.test(d.target.trim())) return "Enter a URL starting with http:// or https://";
  if (d.check_type === "dns" && !d.target.trim()) return "Enter the domain name to resolve";
  if (!(Number(d.interval_seconds) >= 10)) return "Interval must be at least 10 seconds";
  if (!(Number(d.timeout_seconds) >= 0.5 && Number(d.timeout_seconds) <= 30)) return "Timeout must be between 0.5 and 30 seconds";
  if (!(Number(d.retries) >= 0 && Number(d.retries) <= 5)) return "Retries must be between 0 and 5";
  return "";
}

export function CheckFields({ draft, onChange, lockType }: { draft: CheckDraft; onChange: (d: CheckDraft) => void; lockType?: boolean }) {
  const set = (patch: Partial<CheckDraft>) => onChange({ ...draft, ...patch });
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Field text="Check type">
        <select value={draft.check_type} disabled={lockType} onChange={(e) => set({ check_type: e.target.value as CheckType, target: "" })}>
          <option value="icmp">ICMP ping</option><option value="dns">DNS resolution</option><option value="http">HTTP / HTTPS</option>
        </select>
      </Field>
      <Field text={{ icmp: "Target (optional)", dns: "Domain to resolve", http: "URL" }[draft.check_type]}>
        <input value={draft.target} onChange={(e) => set({ target: e.target.value })}
          placeholder={{ icmp: "Defaults to the device host", dns: "intranet.example.com", http: "https://intranet.example.com/health" }[draft.check_type]} />
      </Field>
      {draft.check_type !== "icmp" && (
        <Field text="DNS resolver (optional)" hint="IP or IP:port. Empty uses this computer's resolver.">
          <input value={draft.resolver} onChange={(e) => set({ resolver: e.target.value })} placeholder="192.168.1.1" />
        </Field>
      )}
      {draft.check_type === "http" && (
        <Field text="Expected status (optional)" hint="Empty accepts any status below 400.">
          <input type="number" value={draft.expected_status} onChange={(e) => set({ expected_status: e.target.value })} />
        </Field>
      )}
      <Field text="Interval (seconds)"><input type="number" value={draft.interval_seconds} onChange={(e) => set({ interval_seconds: e.target.value })} /></Field>
      <Field text="Timeout (seconds)"><input type="number" step="0.5" value={draft.timeout_seconds} onChange={(e) => set({ timeout_seconds: e.target.value })} /></Field>
      <Field text="Retries"><input type="number" value={draft.retries} onChange={(e) => set({ retries: e.target.value })} /></Field>
      <Field text="Runs on">
        <select value={draft.runner} onChange={(e) => set({ runner: e.target.value as "local" | "agent" })}>
          <option value="local">This FaultLens server</option><option value="agent">Remote agent</option>
        </select>
      </Field>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={draft.enabled} onChange={(e) => set({ enabled: e.target.checked })} /> Check enabled</label>
    </div>
  );
}
