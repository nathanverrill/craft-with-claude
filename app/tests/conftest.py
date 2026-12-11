import pytest


@pytest.fixture(autouse=True)
def no_cadence(monkeypatch):
    """Tests never wait for the reply ladder (bridge/cadence.py); its own tests set it."""
    monkeypatch.setenv("BRIDGE_CADENCE", "0")
    # One shared run, whatever process runs the tests (bridge/status.py: run_key).
    monkeypatch.setenv("CRAFT_RUN_ID", "shared")
    monkeypatch.delenv("CRAFT_REPLY_ID", raising=False)


@pytest.fixture(autouse=True)
def outcome_bars_on_record(monkeypatch, tmp_path):
    """Outcome bars a test puts up are recorded in its own folder, not app/out."""
    from bridge import status
    monkeypatch.setattr(status, "SHOWN", tmp_path / "done_bars.json")
