import pytest


@pytest.fixture(autouse=True)
def no_cadence(monkeypatch):
    """Tests never wait for the reply ladder (bridge/cadence.py); its own tests set it."""
    monkeypatch.setenv("BRIDGE_CADENCE", "0")
