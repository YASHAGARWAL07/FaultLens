import { useState, type ButtonHTMLAttributes, type ReactNode } from "react";

export const formatTime = (value: string | null) =>
  value ? new Date(value).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "Never";
export const formatMs = (value: number | null) => (value === null ? "—" : `${value < 10 ? value.toFixed(2) : Math.round(value)} ms`);
export const formatPercent = (value: number | null | undefined) => (value === null || value === undefined ? "—" : `${value}%`);
export const label = (value: string) => value.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase()).replace(/^(Dns|Icmp|Http)\b/, (w) => w.toUpperCase());

const tones: Record<string, string> = {
  green: "bg-emerald-50 text-emerald-800 ring-emerald-200", red: "bg-red-50 text-red-800 ring-red-200",
  amber: "bg-amber-50 text-amber-800 ring-amber-200", gray: "bg-slate-100 text-slate-600 ring-slate-200",
  blue: "bg-sky-50 text-sky-800 ring-sky-200",
};
const toneFor: Record<string, keyof typeof tones> = {
  healthy: "green", up: "green", resolved: "green", strong: "blue", moderate: "amber", limited: "gray",
  unhealthy: "red", down: "red", critical: "red", open: "red", active: "red",
  degraded: "amber", high: "amber", medium: "blue", unknown: "gray", inactive: "gray", cleared: "gray",
};

export function Badge({ value, text }: { value: string; text?: string }) {
  return <span className={`inline-block whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${tones[toneFor[value] ?? "gray"]}`}>{text ?? label(value)}</span>;
}

export function Card({ title, actions, children, flush }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; flush?: boolean }) {
  return (
    <section className="min-w-0 rounded-lg border border-slate-200 bg-white">
      {title && (
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
          <h2 className="text-sm font-semibold text-navy">{title}</h2>{actions}
        </header>
      )}
      <div className={flush ? "overflow-x-auto" : "p-4"}>{children}</div>
    </section>
  );
}

export function PageHeader({ title, subtitle, children }: { title: string; subtitle?: ReactNode; children?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div><h1 className="text-xl font-semibold text-navy">{title}</h1>{subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}</div>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  );
}

export function Button({ variant = "secondary", className = "", ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger" }) {
  const style = {
    primary: "bg-navy text-white hover:bg-navy-700 border-navy",
    secondary: "bg-white text-navy border-slate-300 hover:bg-slate-50",
    danger: "bg-white text-red-700 border-red-200 hover:bg-red-50",
  }[variant];
  return <button type="button" className={`rounded-md border px-3 py-1.5 text-sm font-medium disabled:opacity-50 ${style} ${className}`} {...props} />;
}

export const ErrorBox = ({ message }: { message: string }) =>
  message ? <div role="alert" className="mb-3 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">{message}</div> : null;

export const Empty = ({ title, children }: { title: string; children?: ReactNode }) => (
  <div className="px-4 py-8 text-center"><p className="text-sm font-medium text-slate-700">{title}</p>{children && <div className="mt-1 text-sm text-slate-500">{children}</div>}</div>
);

export function Loading() {
  return <p role="status" className="p-4 text-sm text-slate-500">Loading…</p>;
}

/** Shows loading / error around data; stale data stays visible if a refresh fails. */
export function Async<T>({ state, children }: { state: { data?: T; error: string; loading: boolean }; children: (data: T) => ReactNode }) {
  return (
    <>
      <ErrorBox message={state.error} />
      {state.data !== undefined ? children(state.data) : state.loading ? <Loading /> : null}
    </>
  );
}

/** Run a mutation with busy and error state. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = async (action: () => Promise<unknown>) => {
    setBusy(true); setError("");
    try { await action(); return true; }
    catch (problem) { setError((problem as Error).message); return false; }
    finally { setBusy(false); }
  };
  return { busy, error, run };
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-slate-900/40 p-4" onKeyDown={(e) => e.key === "Escape" && onClose()}>
      <div role="dialog" aria-modal="true" aria-label={title} className="my-8 w-full max-w-xl rounded-lg bg-white p-5 shadow-xl">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-base font-semibold text-navy">{title}</h2>
          <button type="button" aria-label="Close" className="text-xl leading-none text-slate-500" onClick={onClose}>×</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Field({ text, hint, children }: { text: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-slate-700">{text}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  );
}
