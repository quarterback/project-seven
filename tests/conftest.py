"""Shared test environment: one stack for the whole run.

By default it starts the reference-router stack on ABX_TEST_PORT (8010) with a fresh seed.
With ABX_TEST_BASE it uses a stack that is already running and freshly seeded (for example
the X-Road one); ABX_TEST_EXCHANGE and ABX_TEST_EXCHANGE_LOCAL then point at its state and local
Security Servers.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
PORT = os.environ.get("ABX_TEST_PORT", "8010")   # 8000 is often taken by the X-Road compose stack
EXISTING = os.environ.get("ABX_TEST_BASE")
B = (EXISTING.rstrip("/") if EXISTING else f"http://127.0.0.1:{PORT}") + "/api/v1"
TODAY = "2026-12-08"
# Where the tests call a service directly, as an agency would: the router, or a Security Server.
EXCHANGE = os.environ.get("ABX_TEST_EXCHANGE", "http://127.0.0.1:8100")
# The same for local government, whose Security Server is a different one on X-Road.
EXCHANGE_LOCAL = os.environ.get("ABX_TEST_EXCHANGE_LOCAL", EXCHANGE)


@pytest.fixture(scope="session")
def env():
    if EXISTING:
        yield httpx.Client(base_url=B, timeout=120)
        return
    try:
        httpx.get(f"http://127.0.0.1:{PORT}/", timeout=1)
        pytest.exit(f"Port {PORT} is already in use. Stop what is running there or set ABX_TEST_PORT.", returncode=2)
    except httpx.TransportError:
        pass
    data = tempfile.mkdtemp(prefix="abx-test-")
    e = {"ABX_DATA": data, "ABX_TODAY": TODAY, "ABX_PORT": PORT}
    subprocess.run([sys.executable, "-m", "abx.seed"], cwd=ROOT, env={**os.environ, **e}, check=True, capture_output=True)
    from abx import run
    old = dict(os.environ)
    os.environ.update(e)
    os.chdir(ROOT)
    procs = run.start(e, quiet=True)
    yield httpx.Client(base_url=B, timeout=60)
    run.stop(procs)
    os.environ.clear()
    os.environ.update(old)
