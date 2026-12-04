import os

import pytest

# Pin the harness name before bridge.status reads it at import, so the
# expected bar labels are stable wherever the tests run.
os.environ.setdefault("CRAFT_HARNESS", "Claude")


@pytest.fixture(autouse=True)
def no_cadence(monkeypatch):
    """Tests never wait for the reply ladder (bridge/cadence.py); its own tests set it."""
    monkeypatch.setenv("BRIDGE_CADENCE", "0")
