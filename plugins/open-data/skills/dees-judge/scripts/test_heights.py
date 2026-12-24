"""Known surfaces with known answers. Run: python test_heights.py (or pytest)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import heights as h  # noqa: E402


def rough(n=700, top=12.0, beta=3.2, seed=1):
    """Hills with shape at every size."""
    rng = np.random.default_rng(seed)
    k = np.hypot(*np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n)))
    k[0, 0] = 1
    z = np.real(np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) * k ** (-beta / 2)))
    return z / z.std() * top + 100


def coarsened(z, k):
    """Keep every k-th cell's average, then bring it back smoothly (band-limited)."""
    n = z.shape[0] // k * k
    small = z[:n, :n].reshape(n // k, k, n // k, k).mean(axis=(1, 3))
    m = small.shape[0]
    f, big = np.fft.fftshift(np.fft.fft2(small)), np.zeros((n, n), complex)
    a = n // 2 - m // 2
    big[a:a + m, a:a + m] = f
    return np.real(np.fft.ifft2(np.fft.ifftshift(big))) * k * k


def test_finest_shape_follows_the_source():
    z = rough()
    got = {}
    for k in (1, 5, 8, 15):
        r = h.look(np.round(coarsened(z, k), 1), 4.0)
        got[k] = r["finest_shape_m"]
        if k == 1:
            assert r["at_limit"]
        else:  # cells of R metres hold bumps no closer than 2R
            assert not r["at_limit"] and 1.5 * k * 4 <= got[k] <= 3 * k * 4, (k, got)
    assert got[1] < got[5] < got[8] < got[15]


def test_flat_ground_has_no_shape():
    assert h.look(np.full((200, 200), 5.0), 4.0)["finest_shape_m"] is None


def test_blocks_from_nearest_neighbour():
    z = np.round(rough(80), 1)
    assert abs(h.look(np.kron(z, np.ones((7, 7))), 4.0)["block_m"] - 28) < 0.5
    assert h.look(rough(200), 4.0)["block_m"] is None


def test_rounding():
    z = rough(100)
    for q in (1.0, 0.1, 1 / 256):
        assert h.rounding(np.round(z / q) * q) == q


def test_spike_and_step_are_found_and_a_hillside_is_not():
    z = np.round(rough(300, top=3) + np.arange(300) * 0.4, 1)
    r = h.look(z, 4.0)
    assert not r["spikes"] and not r["steps"]
    z[50, 60] = -300
    z[:, 120:] += 7
    r = h.look(z, 4.0)
    assert r["clean_low"] > 80 and r["spikes"] >= 1
    assert any(s[0] == "column" and s[1] == 120 and abs(s[2] - 7) < 0.3 for s in r["steps"]), r["steps"]


def test_repeating_ripple_is_not_an_edge():
    z = np.round(rough(300, top=3) + 1.0 * (np.arange(300)[:, None] % 3 == 0), 1)
    assert not h.look(z, 4.0)["steps"]


def test_slope_doubt_matches_a_trial():
    rng = np.random.default_rng(3)
    a, b = rng.normal(0, 2.0, 100000), rng.normal(0, 2.0, 100000)
    seen = np.percentile(np.abs(a - b) / 100 * 100, 95)
    assert abs(h.slope_doubt(100, 2.0, 30)[0] - seen) < 0.1
    assert h.slope_doubt(12, 2.0, 30)[1] is False


def test_compare_finds_a_shift_and_a_tilt():
    better = rough(400)
    box = [0.0, 0.0, 400 / h.M_PER_DEG, 400 / h.M_PER_DEG]
    mine = better.reshape(100, 4, 100, 4).mean(axis=(1, 3)) + 2 + np.arange(100) * 4 * 0.03
    r = h.compare(mine, 4.0, box, better, 1.0, box)
    assert abs(r["mean"] - (2 + 99 * 2 * 0.03)) < 0.05
    assert any(abs(high - 3.0) < 0.1 for _, _, high in r["slopes"])


def test_tile():
    # by hand: asinh(tan 45) = 0.88137, and (1 - 0.88137 / pi) / 2 * 32768 = 11787.4
    x, y, _, _, m = h.tile(45.0, 0.0, 15)
    assert (x, y) == (16384, 11787) and abs(m - 3.378) < 0.01


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
