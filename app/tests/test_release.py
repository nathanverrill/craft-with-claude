import io
import json
import tarfile
import zipfile

from bridge import release


def make_tar(path, files):
    with tarfile.open(path, "w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))


def test_full_then_update_zips_only_changes(tmp_path):
    a = tmp_path / "a.tar.gz"
    make_tar(a, {"w/level.dat": b"L", "w/region/r.0.0.mca": b"one", "w/region/r.1.0.mca": b"two",
                 "w/session.lock": b"x", "w/players/data/u.dat": b"p", "w/._r.0.0.mca": b"mac", ".undo/x": b"u"})
    full = release.build(a, "f1", "v1", None, "w", out=tmp_path)
    assert set(full["files"]) == {"w/level.dat", "w/region/r.0.0.mca", "w/region/r.1.0.mca"}
    with zipfile.ZipFile(tmp_path / "f1-v1.zip") as z:
        assert sorted(n for n in z.namelist() if "RELEASE" not in n) == sorted(full["files"])

    b = tmp_path / "b.tar.gz"
    make_tar(b, {"w/level.dat": b"L", "w/region/r.0.0.mca": b"ONE", "w/region/r.2.0.mca": b"new"})
    upd = release.build(b, "f1", "v1.1", full["files"], "w", out=tmp_path)
    assert upd["changed"] == 2 and upd["removed"] == ["w/region/r.1.0.mca"]
    with zipfile.ZipFile(tmp_path / "f1-v1.1.zip") as z:
        names = z.namelist()
        assert "w/region/r.0.0.mca" in names and "w/region/r.2.0.mca" in names
        assert "w/level.dat" not in names
        note = z.read("w/RELEASE-f1-v1.1.txt").decode()
        assert "delete  w/region/r.1.0.mca" in note


def test_previous_picks_newest_older_version(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "RELEASES", tmp_path)
    for v in ("v1", "v1.1", "v1.10", "v1.2"):
        (tmp_path / f"f1-{v}.json").write_text(json.dumps({"files": {}}))
    assert release.previous("f1", "v1.3").stem == "f1-v1.2"
    assert release.previous("f1", "v1.11").stem == "f1-v1.10"
    assert release.previous("f1", "v1") is None


def test_parts_split_large_zip(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "PART", 10)
    z = tmp_path / "f1-v1.zip"
    z.write_bytes(bytes(range(25)))
    got = release.parts(z)
    assert [p.name for p in got] == ["f1-v1.zip.part1", "f1-v1.zip.part2", "f1-v1.zip.part3"]
    assert b"".join(p.read_bytes() for p in got) == bytes(range(25))


# ---- the credit record's Merkle root ---------------------------------------------------------

import gzip
import hashlib


def leaves_of(n):
    return release.sort_leaves([{"v": 1, "ts": f"2026-12-12T00:00:{i:02d}.000Z", "entry": i, "words": f"tile {i}",
                                 "by": ["scar-spa"], "kind": "placed"} for i in range(n)])


def test_root_matches_hand_computed_tree():
    leaves = leaves_of(3)
    h = [hashlib.sha256(b"\x00" + json.dumps(x, sort_keys=True, separators=(",", ":")).encode()).digest() for x in leaves]
    n01 = hashlib.sha256(b"\x01" + h[0] + h[1]).digest()
    assert release.merkle_root(leaves) == hashlib.sha256(b"\x01" + n01 + h[2]).hexdigest()  # odd node carried up
    assert release.merkle_root(leaves[:1]) == h[0].hex()
    assert release.merkle_root([]) == hashlib.sha256(b"").hexdigest()


def test_root_changes_with_any_leaf_and_ignores_key_order():
    leaves = leaves_of(5)
    root = release.merkle_root(leaves)
    shuffled = [dict(reversed(list(x.items()))) for x in leaves]
    assert release.merkle_root(shuffled) == root
    changed = [dict(x) for x in leaves]
    changed[3]["by"] = ["rage-spa"]
    assert release.merkle_root(changed) != root


def test_every_proof_checks_and_a_wrong_one_fails():
    for n in (1, 2, 3, 7, 8, 13):
        leaves = leaves_of(n)
        root = release.merkle_root(leaves)
        for i in range(n):
            path = release.proof(leaves, i)
            assert release.check_proof(leaves[i], path, root)
        if n > 1:
            other = dict(leaves[0], words="not this")
            assert not release.check_proof(other, release.proof(leaves, 0), root)


def test_verify_reads_back_and_catches_tampering(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "RELEASES", tmp_path)
    leaves = leaves_of(6)
    jpath, lpath = release.credit_paths("f1", "v1")
    with gzip.open(lpath, "wb") as gz:
        gz.write(b"".join(release.canonical(x) + b"\n" for x in leaves))
    jpath.write_text(json.dumps({"root": release.merkle_root(leaves), "leaves": 6}))
    assert release.verify("f1", "v1")[0]
    leaves[2]["words"] = "changed"
    with gzip.open(lpath, "wb") as gz:
        gz.write(b"".join(release.canonical(x) + b"\n" for x in leaves))
    ok, why = release.verify("f1", "v1")
    assert not ok and "root" in why


def test_cutoff_is_the_backup_time_in_utc():
    got = release.cutoff({"from": "world-v10-20261213-121622.tar.gz", "made": "2026-12-13"})
    assert got.endswith(".999Z") and got[:10] in ("2026-12-13", "2026-12-14", "2026-12-12")
    assert release.cutoff({"made": "2026-12-13"}) == "2026-12-13T23:59:59.999Z"


def test_leak_finds_personal_details_without_echoing_them():
    clean = leaves_of(2)
    assert release.leak(clean, names=["SomePlayer"]) == []
    bad = [dict(clean[0], words="for someplayer"), dict(clean[1], words="mail a@b.com"), {"prompt": "x"}]
    found = release.leak(bad, names=["SomePlayer"])
    assert any("player name" in f for f in found) and any("email" in f for f in found)
    assert any("prompt" in f for f in found)
    assert not any("someplayer" in f.lower() or "a@b.com" in f for f in found)


def test_leaf_has_no_prompt(monkeypatch):
    item = {"ts": "2026-12-12T00:00:00.000Z", "world": "w", "entry": 4, "say": "Spa: tile 1,2", "label": "x",
            "scripted": False, "lo": [0, 0, 0], "hi": [1, 1, 1], "circuit": "spa"}
    turn = {"start": 0, "end": 2e9, "prompt": "secret words", "models": {"claude-opus-5-5": {}}, "agents": [], "says": ["Spa: tile #,#"]}
    leaf = release.leaf_of({"credits": {"w#4": ["scar-spa"]}, "items": []}, item, release.Runs([turn]))
    assert leaf["by"] == ["scar-spa"] and leaf["coordinator"] == ["claude-opus-5-5"]
    assert "secret words" not in json.dumps(leaf) and leaf["kind"] == "box"


def test_first_release_of_a_name_may_be_a_point_version(tmp_path, monkeypatch):
    """`monaco v0.9` is a new line's full release; a point version below an existing line's first is refused."""
    monkeypatch.setattr(release, "RELEASES", tmp_path)
    assert not release.needs_base("monaco", "v0.9", None)
    (tmp_path / "f1-v1.json").write_text("{}")
    assert release.needs_base("f1", "v0.5", release.previous("f1", "v0.5"))
    assert not release.needs_base("f1", "v1.1", release.previous("f1", "v1.1"))
