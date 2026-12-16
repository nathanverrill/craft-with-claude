"""Convert between F1 timing positions (OpenF1 `location` x, y, z) and world blocks.

The world keeps real geography: +x east, +z south, 1 block = 1 m, y = 63 + metres above sea
(see geo.Frame). F1's position frame is per circuit: 0.1 m units, +y north (so it flips
against our z), turned a little from true north, with its own origin. One similarity
transform per circuit links them; it lives in the circuit's frame.json as "f1_frame",
written by generators/openf1_align.py.

    "f1_frame": {"a": [re, im], "b": [x, z], "flip_y": true, "height_offset": c, ...}

Horizontal: world (x + i z) = a * (x_f1 - i y_f1) + b   (with flip_y)
Height:     world y = z_f1 * |a| + height_offset
"""
from __future__ import annotations

import json
import math
from pathlib import Path


class F1Frame:
    def __init__(self, a: complex, b: complex, flip_y: bool = True, height_offset: float = 0.0):
        self.a, self.b, self.flip_y, self.height_offset = a, b, flip_y, height_offset

    @classmethod
    def from_dict(cls, d: dict) -> "F1Frame":
        return cls(complex(*d["a"]), complex(*d["b"]), d.get("flip_y", True), d.get("height_offset", 0.0))

    @classmethod
    def load(cls, frame_json: str | Path) -> "F1Frame":
        d = json.loads(Path(frame_json).read_text())
        if "f1_frame" not in d:
            raise KeyError(f"{frame_json} has no f1_frame: run generators/openf1_align.py")
        return cls.from_dict(d["f1_frame"])

    @property
    def units_per_metre(self) -> float:
        return 1 / abs(self.a)

    @property
    def rotation_deg(self) -> float:
        return math.degrees(math.atan2(self.a.imag, self.a.real))

    def to_world(self, x: float, y: float, z: float | None = None) -> tuple[float, float, float | None]:
        """F1 (x, y, z) -> world (x, y, z) as floats; y is None when z is not given."""
        p = complex(x, -y if self.flip_y else y)
        w = self.a * p + self.b
        h = None if z is None else z * abs(self.a) + self.height_offset
        return w.real, h, w.imag

    def to_f1(self, x: float, y: float | None, z: float) -> tuple[float, float, float | None]:
        """World (x, y, z) -> F1 (x, y, z); the F1 z is None when y is not given."""
        p = (complex(x, z) - self.b) / self.a
        fy = -p.imag if self.flip_y else p.imag
        fz = None if y is None else (y - self.height_offset) / abs(self.a)
        return p.real, fy, fz
