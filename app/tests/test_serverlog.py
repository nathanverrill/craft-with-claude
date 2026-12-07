import gzip

from bridge import serverlog


def test_addresses_are_removed_and_times_kept():
    line = ("[06:52:13 INFO]: Steve[/203.0.113.7:51234] logged in; Bedrock from [2001:db8::1]:19132, "
            "fe80:0:0:0:0:0:0:1%en0 too; Paper 26.3 build 273; Foo::bar")
    out = serverlog.redact(line)
    assert "203.0.113" not in out and "2001:db8" not in out and "fe80" not in out
    assert out.count("<address>") == 3
    assert out.startswith("[06:52:13 INFO]: Steve[/<address>]") and "Paper 26.3 build 273" in out
    assert out.endswith("Foo::bar")


def test_the_log_is_copied_as_it_grows_and_when_it_rolls_over(tmp_path):
    src, dest = tmp_path / "server-logs", tmp_path / "copy"
    src.mkdir()
    (src / "2026-12-06-1.log.gz").write_bytes(gzip.compress(b"[01:00:00 INFO]: from 10.0.0.5\n"))
    latest = src / "latest.log"
    first = "[02:00:00 INFO]: Starting minecraft server version 26.3\n"
    latest.write_text(first + "[02:00:01 INFO]: half")
    assert serverlog.copy(src, dest) == (1, len(first))          # a line still being written waits
    assert gzip.decompress((dest / "2026-12-06-1.log.gz").read_bytes()) == b"[01:00:00 INFO]: from <address>\n"
    latest.write_text(latest.read_text() + " joined from 10.1.2.3\n")
    assert serverlog.copy(src, dest) == (0, len("[02:00:01 INFO]: half joined from 10.1.2.3\n"))  # only what is new
    assert (dest / "latest.log").read_text().endswith("half joined from <address>\n")
    assert serverlog.copy(src, dest) == (0, 0)
    (src / "2026-12-07-1.log.gz").write_bytes(gzip.compress(latest.read_bytes()))  # the day rolls over
    latest.write_text("[00:00:01 INFO]: Starting minecraft server again\n")
    assert serverlog.copy(src, dest) == (1, len(latest.read_text()))
    assert (dest / "latest.log").read_text() == "[00:00:01 INFO]: Starting minecraft server again\n"
    assert b"10.1.2.3" not in gzip.decompress((dest / "2026-12-07-1.log.gz").read_bytes())


def test_nothing_to_copy_without_the_server_folder(tmp_path):
    assert serverlog.copy(tmp_path / "none", tmp_path / "copy") == (0, 0)
