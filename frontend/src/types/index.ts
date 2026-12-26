export type Health = "healthy" | "unhealthy" | "degraded" | "unknown" | "inactive";
export type CheckType = "icmp" | "dns" | "http";
export type DeviceType =
  | "gateway" | "router" | "switch" | "firewall" | "server" | "dns_server" | "web_service" | "other";
export type Role = "admin" | "viewer";

export interface Check {
  id: number; device_id: number; check_type: CheckType; target: string; resolver: string | null;
  expected_status: number | null; runner: "local" | "agent"; enabled: boolean;
  interval_seconds: number; timeout_seconds: number; retries: number;
  last_status: "up" | "down" | "unknown" | null; last_run_at: string | null; consecutive_failures: number;
}
export type CheckInput = Partial<Omit<Check, "id" | "device_id" | "last_status" | "last_run_at" | "consecutive_failures">> & { check_type: CheckType };

export interface Device {
  id: number; name: string; host: string; device_type: DeviceType; description: string | null;
  is_active: boolean; created_at: string; updated_at: string; health: Health; checks: Check[];
}
export interface DeviceInput {
  name: string; host: string; device_type: DeviceType; description: string | null;
  is_active: boolean; authorized: boolean; checks?: CheckInput[];
}
export interface Result {
  id: number; check_id: number; device_id: number; timestamp: string; status: "up" | "down" | "unknown";
  latency_ms: number | null; error_code: string | null; error_message: string | null;
  details: Record<string, unknown>; check_type: CheckType; target: string; device_name: string;
}
export interface Incident {
  id: number; device_id: number; check_id: number; title: string; severity: "critical" | "high" | "medium";
  status: "open" | "resolved"; started_at: string; last_failure_at: string; resolved_at: string | null;
  resolution: string | null; failure_count: number; device_name: string;
}
export interface Evidence { text: string; check_id: number | null; observed_at: string | null }
export interface Finding {
  id: number; rule_id: string; title: string; device_id: number | null;
  confidence: "strong" | "moderate" | "limited"; status: "active" | "cleared";
  first_seen_at: string; last_seen_at: string; cleared_at: string | null;
  body: {
    reasoning: string[]; supporting: Evidence[]; contradicting: Evidence[]; missing: string[];
    recommendations: string[]; affected_devices: { id: number; name: string }[]; incident_ids: number[];
  };
}
export interface Point { time: string; availability: number | null; icmp: number | null; dns: number | null; http: number | null }
export interface Metrics { availability: number | null; series: Point[] }
export interface Dashboard extends Metrics {
  total_devices: number; health: Record<Health, number>; active_incidents: number;
  active_findings: number; recent: Result[];
}
export interface Topology {
  nodes: Pick<Device, "id" | "name" | "host" | "device_type" | "health">[];
  edges: { device_id: number; depends_on_id: number; source: "configured" }[];
}
