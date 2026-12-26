import asyncio

from agent.checks.base import is_forbidden_ip
from agent.checks.dns import check_dns
from agent.checks.http import check_http
from agent.checks.icmp import check_icmp, ping_command
from agent.collectors.runner import run_check

run = asyncio.run


def test_dns_success_and_classified_failures(lab):
    resolver = f"127.0.0.1:{lab.dns_port}"
    ok = run(check_dns("app.lab.test", resolver, 1))
    assert ok.status == "up" and ok.details["addresses"] == ["127.0.0.1"] and ok.latency_ms >= 0
    for mode, code in [("servfail", "servfail"), ("nxdomain", "nxdomain"), ("timeout", "timeout")]:
        lab.dns_mode = mode
        result = run(check_dns("app.lab.test", resolver, 0.5))
        assert (result.status, result.error_code, result.latency_ms) == ("down", code, None), mode


def test_http_status_timeout_refused_and_dns_failure(lab):
    base = f"http://127.0.0.1:{lab.http_port}"
    assert run(check_http(base, 1)).status == "up"
    assert run(check_http(base + "/slow", 0.5)).error_code == "read_timeout"
    lab.web_status = 500
    failed = run(check_http(base, 1))
    assert failed.error_code == "unexpected_status" and failed.details["status_code"] == 500
    assert run(check_http(base, 1, expected_status=500)).status == "up"
    assert run(check_http("http://127.0.0.1:1", 1)).error_code == "connection_refused"
    lab.web_status, lab.dns_mode = 200, "servfail"
    by_name = f"http://app.lab.test:{lab.http_port}/"
    broken = run(check_http(by_name, 1, f"127.0.0.1:{lab.dns_port}"))
    assert broken.error_code == "dns_resolution_failed" and broken.details["dns_error"] == "servfail"
    lab.dns_mode = "ok"
    assert run(check_http(by_name, 1, f"127.0.0.1:{lab.dns_port}")).status == "up"


def test_icmp_loopback_and_guards():
    assert run(check_icmp("127.0.0.1", 1)).status in ("up", "unknown")  # unknown only if ping is missing
    assert run(check_icmp("169.254.169.254", 1)).status == "unknown"
    assert is_forbidden_ip("::ffff:169.254.169.254")


def test_icmp_timeout_and_missing_ping(monkeypatch):
    monkeypatch.setattr("agent.checks.icmp.ping_command", lambda *_: ["sleep", "5"])
    assert run(check_icmp("192.0.2.1", 0.2)).error_code == "timeout"
    monkeypatch.setattr("agent.checks.icmp.ping_command", lambda *_: None)
    assert run(check_icmp("192.0.2.1", 0.2)).status == "unknown"


def test_macos_ping_timeout_is_in_milliseconds(monkeypatch):
    monkeypatch.setattr("agent.checks.icmp.sys.platform", "darwin")
    monkeypatch.setattr("agent.checks.icmp.shutil.which", lambda name: f"/sbin/{name}")
    assert ping_command("192.0.2.1", 2)[-3:] == ["-W", "2000", "192.0.2.1"]


def test_retries_are_applied(lab):
    lab.web_status = 503
    result = run(run_check({"check_type": "http", "target": f"http://127.0.0.1:{lab.http_port}",
                            "timeout_seconds": 1, "retries": 2}))
    assert result.status == "down" and result.details["attempts"] == 3
