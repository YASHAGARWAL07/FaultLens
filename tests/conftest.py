import os
import tempfile

# Must be set before the application is imported; isolates tests from your .env and database.
_dir = tempfile.mkdtemp(prefix="faultlens-test-")
os.environ.update(
    DATABASE_URL=f"sqlite:///{_dir}/test.db", ADMIN_TOKEN="admin-token-for-tests-0001",
    VIEWER_TOKEN="viewer-token-for-tests-001", AGENT_TOKEN="agent-token-for-tests-0001",
    SCHEDULER_ENABLED="false", FAILURE_THRESHOLD="2", RECOVERY_THRESHOLD="1",
)

import pytest
from fastapi.testclient import TestClient

from backend.app.core import security
from backend.app.database import Base, engine
from backend.app.main import app
from scripts.lab import Lab

ADMIN = {"Authorization": "Bearer admin-token-for-tests-0001"}
VIEWER = {"Authorization": "Bearer viewer-token-for-tests-001"}
AGENT = {"Authorization": "Bearer agent-token-for-tests-0001"}


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    for limiter in (security.auth_failures, security.manual_runs):
        limiter.hits.clear()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def lab():
    instance = Lab(0, 0).start()
    yield instance
    instance.stop()
