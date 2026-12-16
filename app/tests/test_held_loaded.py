from bridge.placing import held_loaded


class FakeRcon:
    def __init__(self, forced):
        self.forced, self.sent = set(forced), []

    def command(self, c):
        self.sent.append(c)
        if c == "forceload query":
            return "found at: " + ", ".join(f"[{a}, {b}]" for a, b in sorted(self.forced))
        if c.startswith("execute if loaded"):
            return "Test passed"
        return ""


def test_only_the_chunks_it_added_are_released():
    r = FakeRcon({(0, 0)})  # a builder's loop already holds chunk 0,0
    with held_loaded(r, {(5, 5), (20, 5)}):  # chunks 0,0 and 1,0
        pass
    assert "forceload add 16 0" in r.sent and "forceload remove 16 0" in r.sent
    assert "forceload add 0 0" not in r.sent and "forceload remove 0 0" not in r.sent
