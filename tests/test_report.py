"""Reading the inputs, the command line, and what the cover says about doubtful ones."""
import json
import re
from pathlib import Path

import numpy as np
import pytest
from helpers import bus, write_check, write_run, write_settings, zipped

from ddrreport import runs
from ddrreport.cli import main


def pages(path):
    return len(re.findall(rb"/Type /Page\b", path.read_bytes()))


@pytest.fixture
def inputs(tmp_path):
    return ["--check", str(write_check(tmp_path / "check")), "--runs", str(bus(tmp_path / "runs")),
            "--settings", str(write_settings(tmp_path / "s.yaml", bits=200)), "-o", str(tmp_path / "out/r.pdf"), "--json"]


def result(capsys, args):
    code = main(args)
    return code, json.loads(capsys.readouterr().out)


def test_full_report(tmp_path, capsys, inputs):
    code, said = result(capsys, inputs)
    assert code == 0 and said["ok"] and said["complete"] and said["notes"] == []
    assert [net["net"] for net in said["nets"]] == ["DQ0", "DQ1", "DQ2"]
    assert pages(tmp_path / "out/r.pdf") == 1 + 1 + 1 + 1 + 3            # cover, findings, matching, overview, nets


def test_the_example(tmp_path, capsys):
    folder = Path(__file__).parent.parent / "examples/two_chips"
    code, said = result(capsys, ["--check", str(folder / "check"), "--runs", str(folder / "runs"), "--settings",
                                 str(folder / "settings.yaml"), "-o", str(tmp_path / "r.pdf"), "--json"])
    assert code == 1 and said["complete"] and said["layouts"][0]["errors"] == 2
    assert max((net["crosstalk_mv"], net["net"]) for net in said["nets"]) == (pytest.approx(5.98, abs=0.05), "ddr3_dq[4]")
    assert len(said["notes"]) == 1 and "5 GHz" in said["notes"][0]       # and not that the inputs are of different boards


def test_only_a_layout_check(tmp_path, capsys):
    code, said = result(capsys, ["--check", str(write_check(tmp_path / "c")), "-o", str(tmp_path / "r.pdf"), "--json"])
    assert code == 0 and said["nets"] == [] and pages(tmp_path / "r.pdf") == 3


def test_only_simulations(tmp_path, capsys, inputs):
    code, said = result(capsys, inputs[2:])
    assert code == 0 and said["layouts"] == [] and "no layout check" in said["notes"][0]


def test_failures_set_the_exit_code(tmp_path, capsys, inputs):
    inputs[1] = str(write_check(tmp_path / "bad", ok=False, errors=1))
    assert result(capsys, inputs)[0] == 1
    inputs[3] = str(bus(tmp_path / "loud", couple=0.1))
    code, said = result(capsys, inputs[2:])
    assert code == 1 and not any(net["ok"] for net in said["nets"])


def test_missing_runs_are_not_a_pass(tmp_path, capsys, inputs):
    write_run(tmp_path / "part", "DQ0")
    inputs[3] = str(tmp_path / "part")
    code, said = result(capsys, inputs)
    assert code == 1 and not said["complete"] and "DQ1, DQ2" in said["notes"][0]


@pytest.mark.parametrize("extra, words", [(dict(board_sha256="other"), "another version of the board than the layout check: byte0, write"), (dict(board_sha256=None), "do not say which board"),
                                          (dict(fmax_ghz=5.0), "stop at 5 GHz")])
def test_doubts_are_on_the_cover(tmp_path, capsys, inputs, extra, words):
    inputs[3] = str(bus(tmp_path / "x", **extra))
    code, said = result(capsys, inputs)
    assert code == 0 and len(said["notes"]) == 1 and words in said["notes"][0]


def test_signals_next_to_a_group_are_not_a_pass(tmp_path, capsys, inputs):
    close = dict(net="/ddr/CKE", next_to="/ddr/DQ1", layer="F.Cu", gap_mm=0.152, length_mm=6.04)
    inputs[3] = str(bus(tmp_path / "x", not_simulated=[close]))
    code, said = result(capsys, inputs)
    assert code == 1 and not said["complete"] and all(net["ok"] for net in said["nets"])
    assert len(said["notes"]) == 1 and "CKE, 6.0 mm next to DQ1 at 0.15 mm" in said["notes"][0]


def test_runs_from_before_the_check_for_neighbours(tmp_path, capsys, inputs):
    inputs[3] = str(bus(tmp_path / "x", not_simulated=None))
    code, said = result(capsys, inputs)
    assert code == 0 and "do not say whether other signals run close" in said["notes"][0]


def test_runs_that_still_hold_after_a_change_of_the_board(tmp_path, capsys, inputs):
    """kicad-openems check adds the new board to the runs whose model is still the same."""
    inputs[3] = str(bus(tmp_path / "x", board_sha256="older", also_boards=["old", "abc"]))
    assert result(capsys, inputs)[1]["notes"] == []


def test_versions_of_the_board_without_a_layout_check(tmp_path, capsys, inputs):
    bus(tmp_path / "x", board_sha256="old", also_boards=["new"])
    bus(tmp_path / "x", board_sha256="new", scenario="read", drive="U2")
    inputs[3] = str(tmp_path / "x")
    assert len(result(capsys, inputs[2:])[1]["notes"]) == 1              # only that there is no layout check
    bus(tmp_path / "x", board_sha256="newest", scenario="idle")
    assert "different versions" in result(capsys, inputs[2:])[1]["notes"][0]


def test_outdated_runs_are_not_read(tmp_path):
    write_run(tmp_path / "work/runs", "DQ0")
    write_run(tmp_path / "work/outdated", "DQ1")
    assert [run.key[2] for run in runs.load(tmp_path / "work")] == ["DQ0"]


def test_archives_read_like_folders(tmp_path):
    folder = bus(tmp_path / "runs")
    raw, packed = runs.load(folder), runs.load(zipped(folder, tmp_path / "archive"))
    assert [run.key for run in raw] == [run.key for run in packed]
    assert all(np.array_equal(a.source, b.source) for a, b in zip(raw, packed))


@pytest.mark.parametrize("args, words", [
    ([], "nothing to report on"), (["--runs", "x"], "--settings"), (["--check", "nowhere"], "nowhere"),
    (["--check", "{old}"], "format 0"), (["--runs", "{empty}", "--settings", "{good}"], "no finished runs"),
    (["--check", "{check}", "--settings", "{typo}"], "unknown key vdq"), (["--check", "{check}", "--settings", "{short}"], "needs vddq"),
    (["--check", "{check}", "--settings", "{zero}"], "above 0")])
def test_bad_input(tmp_path, capsys, args, words):
    (tmp_path / "empty").mkdir()
    (tmp_path / "short").write_text("rate_mts: 800")
    known = dict(check=write_check(tmp_path / "check"), old=write_check(tmp_path / "old", format=0), empty=tmp_path / "empty",
                 good=write_settings(tmp_path / "good"), typo=write_settings(tmp_path / "typo", vdq=1), short=tmp_path / "short",
                 zero=write_settings(tmp_path / "zero", vddq=0))
    code, said = result(capsys, [arg.format(**known) for arg in args] + ["-o", str(tmp_path / "r.pdf"), "--json"])
    assert code == 2 and words in said["error"] and not (tmp_path / "r.pdf").exists()
