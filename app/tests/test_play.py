from types import SimpleNamespace

from bridge import play


def runner(docker_ok=True):
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        if cmd == ["docker", "info"]:
            return SimpleNamespace(returncode=0 if docker_ok else 1)
        return SimpleNamespace(returncode=0)
    return run, calls


def test_no_docker_stops_with_the_one_thing_to_do(tmp_path):
    run, calls = runner(docker_ok=False)
    said = []
    code = play.play(lambda: said.append("setup"), lambda: False, run=run, say=said.append,
                     geyser=tmp_path / "config.yml")
    assert code == 1 and "setup" not in said and "Docker" in said[0]


def test_already_running_starts_nothing(tmp_path):
    run, calls = runner()
    code = play.play(lambda: None, lambda: True, run=run, say=lambda s: None,
                     geyser=tmp_path / "config.yml")
    assert code == 0 and ["docker", "compose", "up", "-d"] not in calls


def test_first_start_brings_it_up_then_restarts_once(tmp_path):
    run, calls = runner()
    answers = iter([False, False, True, True])
    code = play.play(lambda: None, lambda: next(answers), run=run, sleep=lambda s: None,
                     say=lambda s: None, geyser=tmp_path / "config.yml")
    assert code == 0
    assert ["docker", "compose", "up", "-d"] in calls and ["docker", "compose", "restart"] in calls


def test_a_later_start_does_not_restart(tmp_path):
    cfg = tmp_path / "config.yml"
    cfg.write_text("")
    run, calls = runner()
    answers = iter([False, True])
    code = play.play(lambda: None, lambda: next(answers), run=run, sleep=lambda s: None,
                     say=lambda s: None, geyser=cfg)
    assert code == 0 and ["docker", "compose", "restart"] not in calls


def test_never_answering_fails_with_a_way_forward(tmp_path):
    run, calls = runner()
    said = []
    code = play.play(lambda: None, lambda: False, run=run, sleep=lambda s: None,
                     say=said.append, geyser=tmp_path / "config.yml")
    assert code == 1 and "logs" in said[-1]
