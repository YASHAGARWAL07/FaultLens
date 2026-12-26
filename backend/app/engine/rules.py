"""Deterministic, explainable root-cause rules.

Pure functions: observations + configured dependencies in, findings out. No I/O,
no randomness, no learned model. "Observed" evidence is always a monitoring result
or configuration fact; the title and reasoning are the inference drawn from it.

Confidence is a qualitative label, not a probability:
  strong   - several independent observations agree and nothing contradicts
  moderate - the pattern fits, but a confirming observation is absent
  limited  - one weak signal, or contradictory observations exist
"""
from dataclasses import dataclass, field
from datetime import datetime

import networkx as nx

RECORD_ERRORS = {"nxdomain", "no_answer"}
# Errors that prove something at the other end replied, so "unreachable" would be false.
ANSWERED_ERRORS = RECORD_ERRORS | {"servfail", "refused", "connection_refused", "unexpected_status", "tls_error"}


@dataclass(frozen=True)
class Observation:
    check_id: int
    device_id: int
    device_name: str
    device_type: str
    host: str
    check_type: str
    target: str
    resolver: str | None
    state: str  # "ok" (fresh success) | "failed" (confirmed, open incident)
    observed_at: datetime
    error_code: str | None = None
    error_message: str | None = None
    dns_error: str | None = None
    uses_hostname: bool = False
    failing_since: datetime | None = None
    stale: bool = False
    incident_id: int | None = None

    @property
    def failed(self) -> bool:
        return self.state == "failed"

    def fact(self) -> dict:
        label = {"icmp": "Ping", "dns": "DNS lookup", "http": "HTTP check"}[self.check_type]
        via = f" via resolver {self.resolver}" if self.resolver else ""
        outcome = "succeeded" if not self.failed else f"failed ({self.error_message or self.error_code})"
        return {"text": f"{label} of {self.target}{via} on {self.device_name} {outcome}",
                "check_id": self.check_id, "observed_at": self.observed_at.isoformat()}


@dataclass
class Finding:
    rule_id: str
    key: str
    title: str
    device_id: int | None
    confidence: str
    reasoning: list[str]
    supporting: list[dict]
    contradicting: list[dict] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    failures: list[Observation] = field(default_factory=list)

    @property
    def fingerprint(self) -> str:
        return f"{self.rule_id}:{self.key}"


def note(text: str) -> dict:
    return {"text": text, "check_id": None, "observed_at": None}


def facts(observations) -> list[dict]:
    return [o.fact() for o in observations]


class Context:
    def __init__(self, observations: list[Observation], dependencies: list[tuple[int, int]]):
        self.all = sorted(observations, key=lambda o: o.check_id)
        self.remaining = [o for o in self.all if o.failed]
        self.ok = [o for o in self.all if not o.failed]
        # edge: upstream -> dependent
        self.graph = nx.DiGraph((upstream, dependent) for dependent, upstream in dependencies)

    def of(self, device_id: int) -> list[Observation]:
        return [o for o in self.all if o.device_id == device_id]

    def unreachable(self, device_id: int) -> bool:
        items = self.of(device_id)
        return bool(items) and all(o.failed for o in items)

    def gateway_ok(self) -> list[Observation]:
        return [o for o in self.ok if o.device_type == "gateway"]

    def consume(self, items) -> None:
        taken = {o.check_id for o in items}
        self.remaining = [o for o in self.remaining if o.check_id not in taken]


def upstream_failures(ctx: Context) -> list[Finding]:
    """Topmost unreachable device in the configured dependency graph explains what is below it."""
    findings = []
    down = {o.device_id for o in ctx.all if ctx.unreachable(o.device_id)}
    for root in sorted(down):
        if root not in ctx.graph or nx.ancestors(ctx.graph, root) & down:
            continue
        below = nx.descendants(ctx.graph, root)
        affected = [o for o in ctx.remaining if o.device_id in below]
        if not affected:
            continue
        own = [o for o in ctx.remaining if o.device_id == root]
        if not own:
            continue
        pinged = any(o.check_type == "icmp" for o in own)
        if not pinged and (own[0].device_type == "dns_server" or any(o.error_code in ANSWERED_ERRORS for o in own)):
            continue  # it replied, or only DNS is known to fail: the more specific rules explain it better
        healthy_below = [o for o in ctx.ok if o.device_id in below]
        sample = own[0]
        gateway = sample.device_type == "gateway"
        missing = []
        if len({o.check_type for o in own}) == 1:
            missing.append(f"Only one kind of check targets {sample.device_name}; add a second to rule out filtering")
        confidence = "limited" if healthy_below else ("strong" if not missing and len(affected) > 1 else "moderate")
        findings.append(Finding(
            "gateway_unreachable" if gateway else "upstream_failure", str(root),
            f"{sample.device_name} is the probable cause: it is unreachable and others depend on it", root,
            confidence,
            [f"Every check against {sample.device_name} is failing.",
             "The failing devices below are configured as depending on it, directly or indirectly.",
             "A single upstream fault explains these failures with fewer assumptions than separate faults."],
            facts(own + affected)
            + [note(f"Configured dependency: {o} depends on {sample.device_name}")
               for o in sorted({x.device_name for x in affected})],
            facts(healthy_below), missing,
            [f"Check power, link lights and interface status on {sample.device_name}",
             f"From a second host, try to ping {sample.host}",
             "Confirm the configured dependencies still match the real network"],
            own + affected,
        ))
        ctx.consume(own + affected)
    return findings


def gateway_without_dependencies(ctx: Context) -> list[Finding]:
    findings = []
    for device_id in sorted({o.device_id for o in ctx.remaining if o.device_type == "gateway"}):
        if not ctx.unreachable(device_id):
            continue
        own = [o for o in ctx.remaining if o.device_id == device_id]
        others = [o for o in ctx.remaining if o.device_id != device_id]
        healthy = [o for o in ctx.ok if o.device_id != device_id]
        if not others:
            continue  # handled as an isolated host
        consumed = own if healthy else own + others
        findings.append(Finding(
            "gateway_unreachable", str(device_id),
            f"Possible gateway failure at {own[0].device_name}", device_id,
            "limited" if healthy else "moderate",
            ["The gateway fails its checks while other targets are also failing.",
             "No dependency is configured, so the link between these failures is not established."],
            facts(own + others), facts(healthy),
            ["No dependencies are configured for this gateway (add them on the Topology page)",
             "The monitoring host's own network connection has not been independently verified"],
            ["Check the monitoring host's network link and default route",
             f"Check interface status on {own[0].device_name}",
             "Ping the gateway from a second host on the same segment"],
            consumed,
        ))
        ctx.consume(consumed)
    return findings


def dns_failures(ctx: Context) -> list[Finding]:
    def resolver_problem(o: Observation) -> bool:
        if o.check_type == "dns":
            return o.error_code not in RECORD_ERRORS
        return o.error_code == "dns_resolution_failed" and o.dns_error not in RECORD_ERRORS

    broken = [o for o in ctx.remaining if resolver_problem(o)]
    findings = []
    for resolver in sorted({o.resolver for o in broken}, key=str):
        group = [o for o in broken if o.resolver == resolver]
        label = f"resolver {resolver}" if resolver else "the system resolver"
        lookups = [o for o in group if o.check_type == "dns"]
        web = [o for o in group if o.check_type != "dns"]
        same_ok = [o for o in ctx.ok if o.resolver == resolver
                   and (o.check_type == "dns" or (o.check_type == "http" and o.uses_hostname))]
        other_ok = [o for o in ctx.ok if o.check_type == "dns" and o.resolver != resolver]
        direct_ok = [o for o in ctx.ok if o.check_type == "http" and not o.uses_hostname]
        gateway = ctx.gateway_ok()
        supporting = facts(group + gateway + direct_ok + other_ok)
        missing = []
        if not gateway:
            missing.append("No successful gateway check, so a wider connectivity fault is not ruled out")
        if not lookups:
            missing.append(f"No DNS check queries {label} directly")
        if not web:
            missing.append("No failing name-based HTTP check shows user impact through this resolver")
        if not other_ok:
            missing.append("No second resolver is being checked for comparison")

        # Is the resolver's own host a monitored device that is also failing?
        address = resolver.rsplit(":", 1)[0].strip("[]") if resolver else None
        host_pings = [o for o in ctx.remaining if o.check_type == "icmp" and o.host == address]
        host_ok = [o for o in ctx.ok if o.check_type == "icmp" and o.host == address]
        reasoning = [f"Name resolution through {label} is failing."]
        if web:
            reasoning.append("Name-based HTTP checks fail at the resolution step, before any connection is attempted.")
        if gateway:
            reasoning.append("The gateway check succeeds, so a total loss of local connectivity is unlikely.")
        if direct_ok:
            reasoning.append("Checks addressed by IP succeed, which points at name resolution rather than transport.")
        if host_pings:
            reasoning.append("The resolver's host also fails ping, so the host or its path may be down, not just DNS.")
            supporting += facts(host_pings)
        elif host_ok:
            reasoning.append("The resolver's host answers ping, which narrows the fault to the DNS service or its port.")
            supporting += facts(host_ok)

        if same_ok:
            confidence = "limited"
        elif lookups and web and gateway:
            confidence = "strong"
        elif len(group) > 1 or gateway:
            confidence = "moderate"
        else:
            confidence = "limited"
        server = next((o.device_id for o in ctx.all if o.device_type == "dns_server"
                       and (o.host == address or o.resolver == resolver)), None)
        dig = f"dig @{address} {group[0].target}" if address and lookups else "scutil --dns  (macOS) or resolvectl status (Linux)"
        findings.append(Finding(
            "dns_failure", resolver or "system",
            f"DNS resolution failure at {label} is the probable common cause", server, confidence,
            reasoning, supporting, facts(same_ok), missing,
            [f"Verify from a terminal: {dig}",
             "Query a second known-good resolver for the same name and compare",
             "On the DNS server, check the service is running and listening on the expected port",
             "Check that UDP and TCP port 53 (or the configured port) are permitted between the hosts"],
            group + host_pings,
        ))
        ctx.consume(group + host_pings)
    return findings


def missing_names(ctx: Context) -> list[Finding]:
    bad = [o for o in ctx.remaining
           if (o.check_type == "dns" and o.error_code in RECORD_ERRORS)
           or (o.error_code == "dns_resolution_failed" and o.dns_error in RECORD_ERRORS)]
    findings = []
    for device_id in sorted({o.device_id for o in bad}):
        group = [o for o in bad if o.device_id == device_id]
        findings.append(Finding(
            "name_not_found", str(device_id),
            f"A DNS record needed by {group[0].device_name} appears to be missing", device_id, "moderate",
            ["The resolver answered, but reported that the name or address record does not exist.",
             "That indicates a record, zone or spelling problem rather than an unreachable resolver."],
            facts(group), [], ["The authoritative server for the zone has not been queried"],
            ["Check the spelling of the monitored name", "Inspect the record on the authoritative DNS server"],
            group,
        ))
        ctx.consume(group)
    return findings


def nothing_succeeds(ctx: Context) -> list[Finding]:
    """With no success anywhere, a narrower cause such as DNS cannot be justified."""
    transport = [o for o in ctx.remaining if o.check_type != "dns" and o.error_code != "dns_resolution_failed"]
    if ctx.ok or not transport or len({o.device_id for o in ctx.remaining}) < 2:
        return []
    group = list(ctx.remaining)
    ctx.consume(group)
    return [Finding(
        "monitoring_path", "all", "Every check is failing: the monitoring host's own connectivity is suspect",
        None, "limited",
        ["No monitored target succeeds.",
         "Simultaneous independent failures are less likely than one fault near the monitoring host."],
        facts(group), [],
        ["No successful observation exists to separate a local fault from a wider outage",
         "No gateway or dependency data explains the failures"],
        ["Check this computer's Wi-Fi or Ethernet link, IP address and default route",
         "Check whether a VPN or local firewall changed recently"],
        group,
    )]


def per_device(ctx: Context) -> list[Finding]:
    findings = []
    for device_id in sorted({o.device_id for o in ctx.remaining}):
        own = [o for o in ctx.remaining if o.device_id == device_id]
        healthy = [o for o in ctx.ok if o.device_id == device_id]
        name, host = own[0].device_name, own[0].host
        pings = [o for o in own if o.check_type == "icmp"]
        services = [o for o in own if o.check_type != "icmp"]
        ping_ok = [o for o in healthy if o.check_type == "icmp"]
        service_ok = [o for o in healthy if o.check_type != "icmp"]
        gateway = [o for o in ctx.gateway_ok() if o.device_id != device_id]
        if pings and not services and service_ok:
            finding = Finding(
                "icmp_filtered", str(device_id), f"{name} is probably filtering ping rather than being down",
                device_id, "moderate",
                ["Ping fails, but a service on the same device responds.", "A host that is down cannot serve requests."],
                facts(pings + service_ok), [], ["Firewall rules on the target have not been inspected"],
                ["Check whether ICMP echo is blocked by a firewall", "Disable the ping check if blocking is intended"])
        elif pings:
            finding = Finding(
                "host_unreachable", str(device_id), f"{name} or the path to it is probably down", device_id,
                "limited" if healthy or not services else "moderate",
                ["Ping to the device fails."]
                + (["Its service checks fail too."] if services else [])
                + (["The gateway is reachable, so the fault is likely nearer the device."] if gateway else []),
                facts(own + gateway), facts(healthy),
                ([] if services else ["No service check exists; ping alone can be blocked by a firewall"])
                + ([] if gateway else ["No successful gateway check for comparison"]),
                [f"Verify {name} is powered and connected", f"Run: traceroute {host}",
                 "Check switch port and VLAN configuration on the path"])
        else:
            codes = {o.error_code for o in services}
            hint = {
                frozenset({"connection_refused"}): ("nothing is accepting connections on the port",
                                                    "Check the service is running and listening on the port"),
                frozenset({"tls_error"}): ("the TLS handshake is failing",
                                           "Inspect the certificate's expiry, name and chain"),
                frozenset({"unexpected_status"}): ("the application is returning an error status",
                                                   "Review the application's logs around the failure time"),
            }.get(frozenset(codes), ("the service is not responding correctly",
                                     "Check the service process, its logs and resource usage"))
            finding = Finding(
                "service_failure", str(device_id), f"Service fault on {name}: {hint[0]}", device_id,
                "strong" if ping_ok and len(codes) == 1 else ("moderate" if ping_ok or healthy else "limited"),
                [f"The failing checks on {name} are at the service layer: {', '.join(sorted(map(str, codes)))}."]
                + (["The host answers ping, so basic network reachability is intact."] if ping_ok else []),
                facts(services + ping_ok), facts(service_ok),
                [] if ping_ok else ["No successful ping of this host, so a network fault is not ruled out"],
                [hint[1], "Request the URL or name manually and compare the result",
                 "Review recent deployments or configuration changes"])
        finding.failures = own
        findings.append(finding)
        ctx.consume(own)
    return findings


RULES = (upstream_failures, gateway_without_dependencies, nothing_succeeds,
         dns_failures, missing_names, per_device)


def diagnose(observations: list[Observation], dependencies: list[tuple[int, int]]) -> list[Finding]:
    """Apply rules in priority order; each failure is explained by at most one finding."""
    ctx = Context(observations, dependencies)
    findings: list[Finding] = []
    for rule in RULES:
        findings.extend(rule(ctx))
    for finding in findings:
        times = sorted(o.failing_since for o in finding.failures if o.failing_since)
        if len(times) > 1:
            spread = int((times[-1] - times[0]).total_seconds())
            finding.reasoning.append(f"Timing: the related failures began within {spread} seconds of each other.")
        stale = sum(o.stale for o in finding.failures)
        if stale:
            finding.missing.append(f"{stale} failing check(s) have no recent observation; the state may have changed")
    return findings
