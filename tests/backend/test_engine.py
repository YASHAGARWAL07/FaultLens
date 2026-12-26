from datetime import datetime, timezone

from backend.app.engine.rules import Observation, diagnose

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
_ids = iter(range(1, 10_000))


def obs(device, kind, state="ok", dtype="server", code=None, resolver=None, **extra):
    check_id = next(_ids)
    return Observation(check_id, device, f"d{device}", dtype, f"10.0.0.{device}", kind, extra.pop("target", "x.test"),
                       resolver, state, NOW, code if state == "failed" else None, **extra)


def one(findings):
    assert len(findings) == 1, [f.title for f in findings]
    return findings[0]


def test_dns_failure_correlates_lookup_and_web():
    finding = one(diagnose([
        obs(1, "icmp", dtype="gateway"),
        obs(2, "dns", "failed", "dns_server", "timeout"),
        obs(3, "http", "failed", code="dns_resolution_failed", dns_error="timeout", uses_hostname=True),
        obs(4, "http"),
    ], []))
    assert (finding.rule_id, finding.confidence) == ("dns_failure", "strong")
    assert len(finding.failures) == 2 and not finding.contradicting


def test_contradiction_lowers_confidence_and_is_reported():
    finding = one(diagnose([
        obs(1, "icmp", dtype="gateway"), obs(2, "dns", "failed", code="timeout"), obs(3, "dns"),
    ], []))
    assert finding.confidence == "limited" and finding.contradicting


def test_missing_record_is_not_called_a_resolver_outage():
    assert one(diagnose([obs(1, "dns", "failed", code="nxdomain")], [])).rule_id == "name_not_found"


def test_configured_dependency_identifies_upstream_device():
    items = [obs(1, "icmp", "failed", "switch"), obs(2, "icmp", "failed"), obs(3, "http", "failed", code="connect_timeout"),
             obs(4, "icmp")]
    finding = one(diagnose(items, [(2, 1), (3, 2)]))
    assert finding.rule_id == "upstream_failure" and finding.device_id == 1 and len(finding.failures) == 3
    # Without configured relationships nothing is invented.
    assert [f.rule_id for f in diagnose(items, [])] == ["host_unreachable", "host_unreachable", "service_failure"]


def test_gateway_without_dependencies_stays_uncertain():
    finding = one(diagnose([obs(1, "icmp", "failed", "gateway"), obs(2, "icmp", "failed")], []))
    assert finding.rule_id == "gateway_unreachable" and finding.confidence == "moderate" and finding.missing


def test_everything_failing_suspects_the_monitoring_host():
    finding = one(diagnose([obs(1, "icmp", "failed"), obs(2, "icmp", "failed")], []))
    assert finding.rule_id == "monitoring_path" and finding.confidence == "limited"


def test_service_fault_and_filtered_ping():
    service = one(diagnose([obs(1, "icmp"), obs(1, "http", "failed", code="connection_refused")], []))
    assert service.rule_id == "service_failure" and service.confidence == "strong"
    filtered = one(diagnose([obs(1, "icmp", "failed"), obs(1, "http")], []))
    assert filtered.rule_id == "icmp_filtered"


def test_same_input_gives_same_output_and_no_failures_no_findings():
    items = [obs(1, "icmp", dtype="gateway"), obs(2, "dns", "failed", code="timeout")]
    assert diagnose(items, []) == diagnose(list(reversed(items)), [])
    assert diagnose([obs(1, "icmp")], []) == []


def test_dns_is_not_blamed_when_the_gateway_or_everything_is_down():
    dns = obs(2, "dns", "failed", "dns_server", "timeout")
    assert one(diagnose([obs(1, "icmp", "failed", "gateway"), dns], [])).rule_id == "gateway_unreachable"
    assert one(diagnose([obs(3, "icmp", "failed"), dns], [])).rule_id == "monitoring_path"


def test_dns_server_that_answers_is_not_called_unreachable():
    items = [obs(1, "dns", "failed", "dns_server", "servfail", resolver="10.0.0.1"),
             obs(2, "http", "failed", code="dns_resolution_failed", dns_error="servfail",
                 uses_hostname=True, resolver="10.0.0.1")]
    assert one(diagnose(items, [(2, 1)])).rule_id == "dns_failure"
