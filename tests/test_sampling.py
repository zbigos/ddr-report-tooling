"""When a receiver looks at its signal, and what counts as missing."""
import pytest
from helpers import write_check, write_run
from test_numbers import RULES

from ddrreport import build, layout, runs
from ddrreport.crosstalk import victims


def test_dqs_samples_at_its_own_edge_in_a_read(tmp_path):
    nets = ("DQ0", "DQSP", "DQSN")
    write_run(tmp_path / "runs", "DQS", nets, pair=["DQSP", "DQSN"])
    write_run(tmp_path / "runs", "DQS", nets, pair=["DQSP", "DQSN"], scenario="read", drive="U2")
    check = layout.load(write_check(tmp_path / "check"))[0]
    found = {v.scenario: v.receivers[0].sample_ps for v in victims(runs.load(tmp_path / "runs"), RULES, check)}
    assert found["write"] - found["read"] == pytest.approx(625, abs=4)


def test_a_mask_in_a_read_is_not_missing(tmp_path):
    nets = ("DQ0", "DQ1", "DM0")
    for net in nets:
        write_run(tmp_path, net, nets)
    write_run(tmp_path, "DQ0", nets, scenario="read", drive="U2")
    assert build.missing(runs.load(tmp_path)) == {("byte0", "read"): {"/ddr/DQ1"}}


def test_a_coarse_simulation_gets_slower_edges(tmp_path):
    write_run(tmp_path, "DQ0", fmax_ghz=5.0)
    assert victims(runs.load(tmp_path), RULES)[0].edge_ps == pytest.approx(177, abs=1)
