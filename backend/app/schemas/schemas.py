from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from agent.checks.base import parse_resolver, validate_host
from agent.checks.http import validate_url

DeviceType = Literal["gateway", "router", "switch", "firewall", "server", "dns_server", "web_service", "other"]
CheckType = Literal["icmp", "dns", "http"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CheckBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target: str | None = Field(None, max_length=500)
    resolver: str | None = Field(None, max_length=100)
    expected_status: int | None = Field(None, ge=100, le=599)
    runner: Literal["local", "agent"] = "local"
    enabled: bool = True
    interval_seconds: int | None = Field(None, ge=10, le=86400)
    timeout_seconds: float | None = Field(None, ge=0.5, le=30)
    retries: int | None = Field(None, ge=0, le=5)


class CheckCreate(CheckBase):
    check_type: CheckType

    @model_validator(mode="after")
    def valid_target(self):
        self.resolver = (self.resolver or "").strip() or None
        self.target = (self.target or "").strip() or None
        if self.resolver:
            if self.check_type == "icmp":
                raise ValueError("ICMP checks do not take a resolver")
            parse_resolver(self.resolver)
        if self.check_type == "http":
            self.target = validate_url(self.target or "")
        elif self.check_type == "dns":
            if not self.target:
                raise ValueError("DNS checks need a domain name to resolve")
            self.target = validate_host(self.target)
        elif self.target:
            self.target = validate_host(self.target)
        if self.expected_status and self.check_type != "http":
            raise ValueError("expected_status applies to HTTP checks only")
        return self


class CheckOut(ORM):
    id: int
    device_id: int
    check_type: str
    target: str
    resolver: str | None
    expected_status: int | None
    runner: str
    enabled: bool
    interval_seconds: int
    timeout_seconds: float
    retries: int
    last_status: str | None
    last_run_at: datetime | None
    consecutive_failures: int


class DeviceFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class DeviceCreate(DeviceFields):
    name: str = Field(min_length=1, max_length=100)
    host: str = Field(min_length=1, max_length=253)
    device_type: DeviceType
    description: str | None = Field(None, max_length=2000)
    is_active: bool = True
    authorized: bool = Field(description="Confirms you are authorized to monitor this target")
    checks: list[CheckCreate] = Field(default_factory=list, max_length=20)

    _host = field_validator("host")(validate_host)

    @field_validator("authorized")
    @classmethod
    def must_be_authorized(cls, value):
        if not value:
            raise ValueError("You must confirm you are authorized to monitor this target")
        return value


class DeviceUpdate(DeviceFields):
    name: str | None = Field(None, min_length=1, max_length=100)
    host: str | None = Field(None, min_length=1, max_length=253)
    device_type: DeviceType | None = None
    description: str | None = Field(None, max_length=2000)
    is_active: bool | None = None
    authorized: bool | None = None

    @field_validator("host")
    @classmethod
    def valid_host(cls, value):
        return validate_host(value) if value is not None else value

    @model_validator(mode="after")
    def no_nulls(self):
        for name in ("name", "host", "device_type", "is_active"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class DeviceOut(ORM):
    id: int
    name: str
    host: str
    device_type: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    health: str = "unknown"
    checks: list[CheckOut] = []


class ResultOut(ORM):
    id: int
    check_id: int
    device_id: int
    timestamp: datetime
    status: str
    latency_ms: float | None
    error_code: str | None
    error_message: str | None
    details: dict
    check_type: str | None = None
    target: str | None = None
    device_name: str | None = None


class IncidentOut(ORM):
    id: int
    device_id: int
    check_id: int
    title: str
    severity: str
    status: str
    started_at: datetime
    last_failure_at: datetime
    resolved_at: datetime | None
    resolution: str | None
    failure_count: int
    device_name: str | None = None


class FindingOut(ORM):
    id: int
    rule_id: str
    title: str
    device_id: int | None
    confidence: str
    status: str
    body: dict
    first_seen_at: datetime
    last_seen_at: datetime
    cleared_at: datetime | None


class DependencyIn(BaseModel):
    device_id: int
    depends_on_id: int


class TelemetryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    check_id: int
    timestamp: datetime
    status: Literal["up", "down", "unknown"]
    latency_ms: float | None = Field(None, ge=0, le=600_000)
    error_code: str | None = Field(None, max_length=50)
    error_message: str | None = Field(None, max_length=1000)
    details: dict = Field(default_factory=dict)

    @field_validator("timestamp")
    @classmethod
    def plausible(cls, value: datetime):
        now = datetime.now(timezone.utc)
        if value.tzinfo is None:
            raise ValueError("timestamp must include a timezone")
        if not now - timedelta(hours=24) <= value <= now + timedelta(minutes=5):
            raise ValueError("timestamp is outside the accepted window")
        return value

    @field_validator("details")
    @classmethod
    def small(cls, value: dict):
        if len(str(value)) > 4000:
            raise ValueError("details too large")
        return value


class TelemetryIn(BaseModel):
    results: list[TelemetryItem] = Field(min_length=1, max_length=200)
