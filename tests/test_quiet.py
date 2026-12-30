"""Nets that are only listened to, and neighbours that switch twice as often."""
import numpy as np
import pytest
from helpers import write_check, write_run
from test_numbers import RULES

from ddrreport import build, layout, runs
from ddrreport.cli import main
from ddrreport.crosstalk import all_together
from ddrreport.quiet import quiet_nets


def bus_with_vref(folder):
    nets = ("DQ0", "DQ1", "VREF")
    for net in nets[:2]:
        write_run(folder, net, nets, {"VREF": 0.004}, quiet=["/ddr/VREF"])
    return runs.load(folder)


def test_a_quiet_net_gets_the_sum_of_all(tmp_path):
    seen, = quiet_nets(bus_with_vref(tmp_path), RULES)
    assert (seen.net, seen.at) == ("VREF", "U2.F")
    assert seen.peak_mv == pytest.approx(2 * 0.004 * 1350, rel=0.01)         # 10.8
    assert seen.ok and seen.limit_mv is None


def test_a_quiet_net_is_not_missing(tmp_path):
    assert build.missing(bus_with_vref(tmp_path)) == {}


@pytest.mark.parametrize("limit, code", [(13.5, 0), (8, 1)])
def test_its_limit_counts(tmp_path, limit, code):
    bus_with_vref(tmp_path / "runs")
    settings = tmp_path / "s.yaml"
    settings.write_text(f"{{vddq: 1.35, rate_mts: 800, vih_ac_mv: 135, vih_dc_mv: 90, crosstalk_mv: 50, crosstalk_peak_mv: 150, "
                        f"sampling_data_ps: 200, sampling_address_ps: 400, bits: 100, quiet_mv: {{VREF: {limit}}}}}")
    assert main(["--runs", str(tmp_path / "runs"), "--settings", str(settings), "-o", str(tmp_path / "r.pdf")]) == code


def test_a_fast_neighbour_has_two_bits_in_one_of_the_victim():
    time = np.arange(0, 5e-9, 5e-12)
    bump = 0.01 * np.exp(-(((time * 1e9 - 0.4) / 0.05) ** 2))
    phase, high, _ = all_together(time, {"DQ": bump}, {"DQ": 1250}, 2500)
    at = [high[np.argmin(abs(phase - ps))] for ps in (400, 1000, 1650, 2300)]
    assert at == pytest.approx([0.01, 0, 0.01, 0], abs=1e-4)
    _, high, _ = all_together(time, {"A": bump}, {"A": 2500}, 2500)
    assert high[np.argmin(abs(phase - 1650))] == pytest.approx(0, abs=1e-4)


def test_vref_is_judged_with_a_layout(tmp_path):
    check = layout.load(write_check(tmp_path / "check"))[0]
    assert quiet_nets(bus_with_vref(tmp_path / "runs"), RULES, check)[0].peak_mv == pytest.approx(10.8, rel=0.02)
