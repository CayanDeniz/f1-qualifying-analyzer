from src.cli import format_time, run


def test_format_time():
    assert format_time(81.802) == "1:21.802"
    assert format_time(90.0) == "1:30.000"
    assert format_time(None) == "--:--.---"


def test_run_known_driver(capsys, fixture_path):
    code = run(["AAA", "-f", fixture_path])
    out = capsys.readouterr().out
    assert code == 0
    assert "Driver: AAA" in out
    assert "Classified position: 1" in out
    assert "note: faster lap 1:28.000" in out  # deleted lap explained
    assert "Loaded" in out  # summary present


def test_quiet_suppresses_notes_and_summary(capsys, fixture_path):
    code = run(["AAA", "-f", fixture_path, "--quiet"])
    out = capsys.readouterr().out
    assert code == 0
    assert "note:" not in out
    assert "Loaded" not in out


def test_lowercase_and_whitespace_input(capsys, fixture_path):
    code = run(["  aaa  ", "-f", fixture_path])
    assert code == 0
    assert "Driver: AAA" in capsys.readouterr().out


def test_unknown_driver_lists_and_exits_nonzero(capsys, fixture_path):
    code = run(["ZZZ", "-f", fixture_path])
    err = capsys.readouterr().err
    assert code == 1
    assert "unknown driver" in err
    assert "AAA" in err  # available drivers listed


def test_missing_file_exit_code(capsys):
    code = run(["AAA", "-f", "no/such/file.json"])
    assert code == 2
    assert "not found" in capsys.readouterr().err


def test_list_drivers(capsys, fixture_path):
    code = run(["--list-drivers", "-f", fixture_path])
    out = capsys.readouterr().out
    assert code == 0
    assert "AAA" in out and "DDD" in out
