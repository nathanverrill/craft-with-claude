import threading
import time

from bridge import common


class SlowRcon:
    def __init__(self):
        self.flushes = 0

    def command(self, c):
        if c == "save-all flush":
            self.flushes += 1
            time.sleep(0.2)
        return ""


def test_callers_asking_together_share_flushes(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "FLUSHED", tmp_path / ".world-flushed")
    r = SlowRcon()
    threads = [threading.Thread(target=common.flush, args=(r,)) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert 1 <= r.flushes <= 2  # one flush, plus at most one for those who asked during it


def test_a_later_call_flushes_again(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "FLUSHED", tmp_path / ".world-flushed")
    r = SlowRcon()
    assert common.flush(r) and common.flush(r)
    assert r.flushes == 2
