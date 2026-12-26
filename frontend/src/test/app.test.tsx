import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { token } from "../services/api";

type Call = { method: string; path: string; body?: any; auth: string };

/** Replace fetch with a tiny in-memory API so the real service layer and UI run unchanged. */
function fakeApi(role = "admin") {
  const calls: Call[] = [];
  const devices: any[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit = {}) => {
    const call = { method: init.method ?? "GET", path: url, body: init.body && JSON.parse(String(init.body)), auth: (init.headers as any).Authorization };
    calls.push(call);
    const json = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status });
    if (call.auth !== "Bearer good-token") return json({ detail: "Missing or invalid token" }, 401);
    if (url === "/api/session") return json({ role });
    if (url.startsWith("/api/dashboard")) return json({ total_devices: 0, health: { healthy: 0, unhealthy: 0, degraded: 0, unknown: 0, inactive: 0 }, active_incidents: 0, active_findings: 0, availability: null, series: [], recent: [] });
    if (url.startsWith("/api/diagnostics")) return json([]);
    if (url === "/api/devices" && call.method === "POST") {
      if (call.body.name === "taken") return json({ detail: "A device with this name already exists" }, 409);
      devices.push({ ...call.body, id: 1, health: "unknown", checks: call.body.checks });
      return json(devices[0], 201);
    }
    if (url.startsWith("/api/devices")) return json(devices);
    return json({ detail: "not found" }, 404);
  }));
  return calls;
}

async function signIn(value = "good-token") {
  render(<App />);
  await userEvent.type(screen.getByLabelText(/access token/i), value);
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
}

beforeEach(() => { token.set(""); window.history.pushState({}, "", "/"); });

describe("FaultLens workflows", () => {
  it("rejects a wrong token", async () => {
    fakeApi();
    await signIn("wrong-token");
    expect(await screen.findByRole("alert")).toHaveTextContent("Missing or invalid token");
    expect(token.get()).toBe("");
  });

  it("shows a usable empty state with no devices", async () => {
    fakeApi();
    await signIn();
    expect(await screen.findByText("No devices registered yet")).toBeInTheDocument();
    expect(screen.getByText("No active diagnostic findings.")).toBeInTheDocument();
  });

  it("validates and registers a device through the API", async () => {
    const calls = fakeApi();
    await signIn();
    await userEvent.click(await screen.findByRole("link", { name: "Devices" }));
    await userEvent.click(await screen.findByRole("button", { name: "Register device" }));
    await userEvent.click(screen.getByRole("button", { name: "Save device" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Enter a device name");
    await userEvent.type(screen.getByLabelText("Name"), "taken");
    await userEvent.type(screen.getByLabelText("IP address or hostname"), "192.0.2.10");
    await userEvent.click(screen.getByRole("button", { name: "Save device" }));
    expect(screen.getByRole("alert")).toHaveTextContent("authorized");
    expect(calls.some((c) => c.method === "POST")).toBe(false);
    await userEvent.click(screen.getByLabelText(/i am authorized/i));
    await userEvent.click(screen.getByRole("button", { name: "Save device" }));
    expect(await screen.findByText("A device with this name already exists")).toBeInTheDocument();
    await userEvent.clear(screen.getByLabelText("Name"));
    await userEvent.type(screen.getByLabelText("Name"), "core-router");
    await userEvent.click(screen.getByRole("button", { name: "Save device" }));
    expect(await screen.findByRole("link", { name: "core-router" })).toBeInTheDocument();
    const posted = calls.filter((c) => c.method === "POST").at(-1)!;
    expect(posted.body).toMatchObject({ host: "192.0.2.10", authorized: true, checks: [{ check_type: "icmp" }] });
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("hides administrative controls from viewers", async () => {
    fakeApi("viewer");
    await signIn();
    await userEvent.click(await screen.findByRole("link", { name: "Devices" }));
    expect(await screen.findByText("No devices registered yet")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Register device" })).not.toBeInTheDocument();
  });

  it("explains when the backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
    await signIn();
    expect(await screen.findByRole("alert")).toHaveTextContent("Cannot reach the FaultLens API");
  });
});
