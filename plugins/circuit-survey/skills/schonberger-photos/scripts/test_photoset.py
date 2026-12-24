"""Known answers for photoset.py. Run: python -m unittest test_photoset (or pytest)."""
import contextlib
import io
import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

import photoset as ps


def ground(h=300, w=2400, seed=1):
    """A random surface with detail at several sizes."""
    rng, out = np.random.default_rng(seed), np.zeros((h, w))
    for step in (4, 16, 64):
        im = Image.fromarray((rng.random((h // step + 2, w // step + 2)) * 255).astype("uint8"))
        out += np.asarray(im.resize((w, h), Image.Resampling.BICUBIC), dtype=float)
    return Image.fromarray((out / 3).astype("uint8"))


def run(*args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ps.main([str(a) for a in args])
    return buf.getvalue()


class Photoset(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.src = self.dir / "in"
        self.src.mkdir()

    def test_overlap_known_shift(self):
        g = np.asarray(ground(), dtype=np.float32)
        for shift in (0, 26, 64, 128, -90):
            a, b = g[20:212, 200:456], g[20:212, 200 + shift:456 + shift]
            self.assertAlmostEqual(ps.overlap(a, b), 1 - abs(shift) / 256, delta=0.01)

    def test_overlap_unrelated_is_none(self):
        a = np.asarray(ground(seed=2), dtype=np.float32)[:192, :256]
        b = np.asarray(ground(seed=3), dtype=np.float32)[:192, :256]
        self.assertIsNone(ps.overlap(a, b))

    def test_frames_spacing_and_sharpness(self):
        g = ground()
        for i in range(60):  # 8 px a frame on a 256 px picture: 3.1% each
            im = g.crop((i * 8, 0, i * 8 + 256, 192))
            if i % 2:
                im = im.filter(ImageFilter.GaussianBlur(2))
            im.save(self.src / f"f{i:03}.png")
        run("frames", self.src, self.dir / "list.txt")
        kept = [int(n[1:4]) for n in (self.dir / "list.txt").read_text().split()]
        self.assertTrue(all(k % 2 == 0 for k in kept), kept)
        steps = np.diff(kept)
        self.assertTrue(((steps >= 3) & (steps <= 8)).all(), kept)

    def test_mask_finds_logo(self):
        g = ground()
        logo = ground(40, 60, 9)
        for i in range(20):
            im = g.crop((i * 90, 0, i * 90 + 320, 240))
            im.paste(logo, (10, 10))
            im.save(self.src / f"f{i:03}.png")
        run("mask", self.src, self.dir / "m.png")
        m = np.asarray(Image.open(self.dir / "m.png"))
        self.assertGreater((m[12:48, 12:68] == 0).mean(), 0.9)
        self.assertGreater((m[80:, 100:] == 255).mean(), 0.97)

    def test_plan_numbers(self):
        out = run("plan", "--distance", 20, "--width", 3600, "--focal35", 36, "--overlap", 0.75)
        self.assertIn("covers 5.6 mm", out)  # 20 m / 3600 px
        self.assertIn("one picture covers 20.0 m", out)
        self.assertIn("5.00 m between pictures (75% overlap), 14.3 degrees", out)
        self.assertIn("(5.0 m apart): 2.2 cm", out)  # 400 / (5 * 3600)
        fast = run("plan", "--distance", 20, "--width", 3600, "--focal35", 36,
                   "--speed", 50, "--fps", 25, "--shutter", 0.002)
        self.assertIn("2.00 m between frames; blur sideways 18.0 px", fast)

    def test_strip_keeps_focal_and_pixels_drops_place(self):
        ex = Image.Exif()
        ex[271], ex[272], ex[306], ex[315] = "Maker", "Model", "2020:01:01 00:00:00", "SECRETNAME"
        ex[0x8769] = {37386: 24.0, 41989: 36, 42033: "SECRETSERIAL"}
        ex[0x8825] = {1: "N", 2: (12.0, 34.0, 56.0), 3: "E", 4: (1.0, 2.0, 3.0)}
        for name, extra in (("a.jpg", {}), ("b.jpg", {"progressive": True})):
            ground(240, 360).convert("RGB").save(self.src / name, exif=ex, comment=b"SECRETNOTE", **extra)
            with open(self.src / name, "ab") as f:
                f.write(b"SECRETVIDEO")
        self.assertIn("files holding a location: 2", run("look", self.src))
        run("strip", self.src, self.dir / "out")
        for name in ("a.jpg", "b.jpg"):
            self.assertNotIn(b"SECRET", (self.dir / "out" / name).read_bytes())
            with Image.open(self.src / name) as a, Image.open(self.dir / "out" / name) as b:
                self.assertTrue((np.asarray(a) == np.asarray(b)).all())
                self.assertFalse(b.getexif().get_ifd(0x8825))
                self.assertNotIn(306, b.getexif())
            self.assertAlmostEqual(ps.exif_facts(self.dir / "out" / name)["f_px"], 360, delta=0.5)

    def test_look_flags_soft(self):
        g = ground()
        for i in range(5):
            im = g.crop((i * 60, 0, i * 60 + 256, 192))
            (im.filter(ImageFilter.GaussianBlur(3)) if i == 2 else im).save(self.src / f"{i}.png")
        out = run("look", self.src)
        self.assertIn("2.png: soft", out)
        self.assertNotIn("3.png: soft", out)

    def test_fit_recovers_transform(self):
        rng = np.random.default_rng(4)
        m = rng.random((6, 3)) * 5
        t = math.radians(35)
        rot = np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1]])
        real = 7.5 * m @ rot.T + [580000, 4800000, 50]
        real[5] += [0, 0, 2]  # one bad point
        rows = ["name,mx,my,mz,x,y,z"] + [",".join(map(str, ["p%d" % i, *a, *b]))
                                          for i, (a, b) in enumerate(zip(m, real))]
        (self.dir / "bad.csv").write_text("\n".join(rows))
        (self.dir / "good.csv").write_text("\n".join(rows[:-1]))
        run("fit", self.dir / "good.csv", "--out", self.dir / "m.json")
        got = json.loads((self.dir / "m.json").read_text())
        self.assertAlmostEqual(got["scale"], 7.5, places=5)
        p = np.array(got["matrix_model_to_real"]) @ [*m[5], 1]
        self.assertTrue(np.allclose(p[:3] + [0, 0, 2], real[5], atol=1e-4))
        out = run("fit", self.dir / "bad.csv")
        self.assertIn("p5", out)
        self.assertIn("2.000 m when left out", out)

    def test_fit_refuses_a_line(self):
        rows = ["name,mx,my,mz,x,y,z"] + [f"p{i},{i},0,0,{i},0,0" for i in range(5)]
        (self.dir / "l.csv").write_text("\n".join(rows))
        with self.assertRaises(SystemExit):
            run("fit", self.dir / "l.csv")

    def test_fit_distances(self):
        (self.dir / "d.csv").write_text("name,model,real\na,2,20\nb,3,30\nc,1,10.5\n")
        out = run("fit", self.dir / "d.csv")
        self.assertIn("scale 10.0", out)
        self.assertIn("c: -", out)


if __name__ == "__main__":
    unittest.main()
