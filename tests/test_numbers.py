"""The numbers in the report, against what the made-up runs were built with."""
import numpy as np
import pytest
from helpers import DELAY, SWING, bus, write_check, write_run

from ddrreport import coupling, eye, layout, response, runs
from ddrreport.crosstalk import receivers, victims
from ddrreport.settings import Settings

RULES = Settings(vddq=1.35, rate_mts=800, vih_ac_mv=135, vih_dc_mv=90, crosstalk_mv=60, crosstalk_peak_mv=150, sampling_data_ps=200, sampling_address_ps=400, bits=400)


def test_step_has_the_right_height_delay_and_edge(tmp_path):
    write_run(tmp_path, "DQ0")
    time, steps = response.step_responses(runs.load(tmp_path)[0], 1.35, 100)
    step = steps["DQ0.U2.0"]
    assert step[-1] == pytest.approx(1.35 * SWING, rel=0.005)
    low, middle, high = (time[np.argmax(step > part * step[-1])] for part in (0.1, 0.5, 0.9))
    assert high - low == pytest.approx(100e-12, abs=5e-12)
    assert middle == pytest.approx(DELAY + 100e-12 / 0.59 / 2, abs=4e-12)
    assert abs(step[time < DELAY - 20e-12]).max() < 0.01


def test_neighbours_add_up(tmp_path):
    found = victims(runs.load(bus(tmp_path, couple=0.02)), RULES)
    assert [v.name for v in found] == ["DQ0", "DQ1", "DQ2"]
    for victim in found:
        seen, = victim.receivers
        assert seen.peak_mv == pytest.approx(2 * 0.02 * 1350, rel=0.01)
        assert seen.at == f"U2.{victim.name[-1]}"
        assert seen.eye.high_mv == pytest.approx(1350 * SWING / 2 - 0, abs=2 * 0.02 * 1350 + 10)
        assert victim.ok(RULES)


def test_opposite_neighbours_do_not_cancel(tmp_path):
    write_run(tmp_path, "DQ0")
    write_run(tmp_path, "DQ1", couple={"DQ0": 0.03})
    write_run(tmp_path, "DQ2", couple={"DQ0": -0.03})
    assert victims(runs.load(tmp_path), RULES)[0].receivers[0].peak_to_peak_mv == pytest.approx(81, rel=0.01)


def test_too_much_crosstalk_fails(tmp_path):
    assert not any(v.ok(RULES) for v in victims(runs.load(bus(tmp_path, couple=0.04)), RULES))


def test_a_pair_is_judged_as_the_difference(tmp_path):
    nets = ("DQ0", "DQSP", "DQSN")
    write_run(tmp_path, "DQ0", nets, {"DQSP": 0.05, "DQSN": 0.04})
    write_run(tmp_path, "DQS", nets, {"DQ0": 0.01}, pair=["DQSP", "DQSN"])
    pair = next(v for v in victims(runs.load(tmp_path), RULES) if v.name == "DQS")
    assert pair.nets == ["/ddr/DQSP", "/ddr/DQSN"]
    assert pair.receivers[0].swing_mv == pytest.approx(2 * 1350 * SWING, rel=0.005)
    assert pair.receivers[0].peak_mv == pytest.approx(0.01 * 1350, rel=0.02)
    assert pair.need_mv == 270


def test_the_part_that_drives_does_not_listen(tmp_path):
    write_run(tmp_path / "a", "DQ0")
    write_run(tmp_path / "b", "DQ0", scenario="read", drive="U2")
    found = {run.info["scenario"]: receivers(run, run.nets) for run in runs.load(tmp_path)}
    assert found == {"write": ["U2"], "read": ["U1"]}


def test_scenarios_are_kept_apart(tmp_path):
    bus(tmp_path)
    bus(tmp_path, couple=0.1, scenario="read", drive="U2")
    worst = {(v.scenario, v.name): v.receivers[0].peak_mv for v in victims(runs.load(tmp_path), RULES)}
    assert worst["write", "DQ0"] == pytest.approx(54, rel=0.01) and worst["read", "DQ0"] == pytest.approx(270, rel=0.01)


def test_address_has_two_bits_of_time(tmp_path):
    write_run(tmp_path / "runs", "DQ0")
    folder = write_check(tmp_path / "check")
    found = layout.load(folder)[0]
    loaded = runs.load(tmp_path / "runs")
    assert victims(loaded, RULES, found)[0].receivers[0].eye.ui_ps == 1250
    for one in found.data["signals"]:
        one["group"] = "address"
    assert victims(loaded, RULES, found)[0].receivers[0].eye.ui_ps == 2500


def test_eye_of_a_clean_step():
    time = np.arange(0, 2.5e-9, 1e-12)
    own = 0.8 / (1 + np.exp(-(time - 500e-12) / 20e-12))
    clean = eye.build(time, own, [], 1000, 135, 500, 1000, 100)
    assert clean.vref == pytest.approx(0.4, abs=1e-3)
    assert clean.high_mv == pytest.approx(400, abs=2) and clean.low_mv == pytest.approx(400, abs=2)
    crossing = 2 * 20 * np.log((0.4 + 0.135) / (0.4 - 0.135))            # how long the edge is inside the threshold
    assert clean.width_ps == pytest.approx(1000 - crossing, abs=32)
    middle = clean.traces[:, eye.SAMPLES // 2]
    assert (abs(middle - 0.4) > 0.39).all()                              # open in the middle of the picture
    noisy = eye.build(time, own, [0.1 * own / 0.8], 1000, 135, 500, 1000, 100)
    assert noisy.high_mv == pytest.approx(400, abs=2) and noisy.low_mv == pytest.approx(300, abs=2)


def test_a_closed_eye_has_no_width():
    time = np.arange(0, 5e-9, 1e-12)
    slow = 0.8 * (1 - np.exp(-time / 2e-9))
    assert eye.build(time, slow, [], 300, 135, 500, 150, 50).width_ps == 0


def test_spans(tmp_path):
    found = layout.load(write_check(tmp_path))[0]
    near = coupling.spans(found, ["/ddr/DQ0"], ["/ddr/DQ1"])
    assert len(near) == 1 and near[0].layer == "F.Cu"
    assert near[0].length_mm == pytest.approx(10, abs=0.1) and near[0].gap_mm == pytest.approx(0.2, abs=1e-6)
    assert coupling.spans(found, ["/ddr/DQ0"], ["/ddr/DQ1"], within_mm=0.15) == []
    found.tracks[1]["layer"] = "B.Cu"
    assert coupling.spans(found, ["/ddr/DQ0"], ["/ddr/DQ1"]) == []
