import { useEffect, useState } from "react";
import { BrowserRouter, Link, NavLink, Route, Routes } from "react-router-dom";
import { Empty, ErrorBox, Loading } from "./components/ui";
import { RoleContext } from "./hooks/useRole";
import { DeviceDetail } from "./pages/DeviceDetail";
import { Devices } from "./pages/Devices";
import { Diagnostics } from "./pages/Diagnostics";
import { Incidents } from "./pages/Incidents";
import { Login } from "./pages/Login";
import { Monitoring } from "./pages/Monitoring";
import { Overview } from "./pages/Overview";
import { Topology } from "./pages/Topology";
import { api, ApiError, token } from "./services/api";
import type { Role } from "./types";

const NAV = [["/", "Overview"], ["/devices", "Devices"], ["/monitoring", "Monitoring"], ["/incidents", "Incidents"], ["/diagnostics", "Root cause"], ["/topology", "Topology"]];

export function Shell({ role, onLogout }: { role: Role; onLogout: () => void }) {
  return (
    <RoleContext.Provider value={role}>
      <div className="min-h-screen md:flex">
        <aside className="bg-navy text-slate-200 md:sticky md:top-0 md:flex md:h-screen md:w-52 md:shrink-0 md:flex-col">
          <div className="px-4 py-3 text-lg font-semibold text-white">FaultLens</div>
          <nav aria-label="Main" className="flex overflow-x-auto px-2 pb-2 md:block md:space-y-1">
            {NAV.map(([to, text]) => (
              <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => `block whitespace-nowrap rounded-md px-3 py-2 text-sm ${isActive ? "bg-white/10 font-medium text-white" : "hover:bg-white/5"}`}>{text}</NavLink>
            ))}
          </nav>
          <div className="hidden px-4 py-3 text-xs md:mt-auto md:block">
            Signed in as {role}<button type="button" className="mt-1 block underline" onClick={onLogout}>Sign out</button>
          </div>
        </aside>
        <main className="min-w-0 flex-1 p-4 md:p-6">
          <Routes>
            <Route path="/" element={<Overview />} />
            <Route path="/devices" element={<Devices />} />
            <Route path="/devices/:id" element={<DeviceDetail />} />
            <Route path="/monitoring" element={<Monitoring />} />
            <Route path="/incidents" element={<Incidents />} />
            <Route path="/diagnostics" element={<Diagnostics />} />
            <Route path="/topology" element={<Topology />} />
            <Route path="*" element={<Empty title="Page not found"><Link className="text-accent underline" to="/">Go to overview</Link></Empty>} />
          </Routes>
          <button type="button" className="mt-6 text-sm underline md:hidden" onClick={onLogout}>Sign out ({role})</button>
        </main>
      </div>
    </RoleContext.Provider>
  );
}

export function App() {
  const [role, setRole] = useState<Role>();
  const [checking, setChecking] = useState(Boolean(token.get()));
  const [error, setError] = useState("");
  const logout = () => { token.set(""); setRole(undefined); };

  useEffect(() => {
    window.addEventListener("faultlens:logout", logout);
    if (token.get())
      api.session().then((s) => setRole(s.role))
        .catch((e: ApiError) => (e.status === 401 ? token.set("") : setError(e.message)))
        .finally(() => setChecking(false));
    return () => window.removeEventListener("faultlens:logout", logout);
  }, []);

  if (checking) return <Loading />;
  if (!role) return <><div className="mx-auto max-w-sm pt-4"><ErrorBox message={error} /></div><Login onLogin={(r) => { setError(""); setRole(r); }} /></>;
  return <BrowserRouter><Shell role={role} onLogout={logout} /></BrowserRouter>;
}
