import { useState, type FormEvent } from "react";
import { Button, ErrorBox, Field, useAction } from "../components/ui";
import { api, token } from "../services/api";
import type { Role } from "../types";

export function Login({ onLogin }: { onLogin: (role: Role) => void }) {
  const [value, setValue] = useState("");
  const action = useAction();
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void action.run(async () => {
      token.set(value.trim());
      try { onLogin((await api.session()).role); } catch (problem) { token.set(""); throw problem; }
    });
  };
  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-lg border border-slate-200 bg-white p-6">
        <div><h1 className="text-xl font-semibold text-navy">FaultLens</h1><p className="text-sm text-slate-500">Understand failures. Find the cause. Restore reliability.</p></div>
        <ErrorBox message={action.error} />
        <Field text="Access token" hint="ADMIN_TOKEN or VIEWER_TOKEN from the server's .env file.">
          <input type="password" autoComplete="current-password" value={value} onChange={(e) => setValue(e.target.value)} />
        </Field>
        <Button type="submit" variant="primary" className="w-full" disabled={!value.trim() || action.busy}>Sign in</Button>
      </form>
    </main>
  );
}
