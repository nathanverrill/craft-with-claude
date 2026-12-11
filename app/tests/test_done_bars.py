"""Outcome bars carry their request's id, so one left behind can always be taken down."""
import json
import time

from bridge.status import clear_stale_done, done_bar


class Server:
    def __init__(self, names):
        self.names, self.sent = names, []

    def command(self, text):
        self.sent.append(text)
        if text == "bossbar list":
            return f"There are {len(self.names)} custom bossbar(s) active: " + ", ".join(f"[{n}]" for n in self.names)
        return ""


def test_the_bar_id_is_the_request_id():
    assert done_bar("2b6e") == "craft:done_2b6e"


def test_stale_outcome_bars_are_swept(tmp_path):
    linger = tmp_path / "markers.json"
    linger.write_text(json.dumps({"123": {"cells": [], "bar": "beef", "until": time.time() + 30}}))
    server = Server(["Claude: a large realistic walk-through heart #2b6e - done",
                     "Claude: a castle #beef - done",          # still showing: left alone
                     "Claude: a bridge #0a1c - failed",
                     "Claude: build a tower #77aa",            # a request under way: not an outcome
                     "Gallivanting..."])
    assert clear_stale_done(server, linger) == ["2b6e", "0a1c"]
    assert "bossbar remove craft:done_2b6e" in server.sent
    assert "bossbar remove craft:done_0a1c" in server.sent
    assert not any("beef" in s or "77aa" in s for s in server.sent if s.startswith("bossbar remove"))


def test_an_expired_record_does_not_protect_its_bar(tmp_path):
    linger = tmp_path / "markers.json"
    linger.write_text(json.dumps({"9": {"cells": [], "bar": "2b6e", "until": time.time() - 5}}))
    assert clear_stale_done(Server(["Claude: heart #2b6e - done"]), linger) == ["2b6e"]
