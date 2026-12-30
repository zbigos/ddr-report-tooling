"""docs/textbook.md: an example worked out by hand, through the whole chain from the simulator's files to the results."""
import itertools
import json

import numpy as np
import pytest
from helpers import pulse

from ddrreport import runs
from ddrreport.crosstalk import envelope, victims
from ddrreport.settings import Settings

RULES = Settings(vddq=1.35, rate_mts=800, vih_ac_mv=135, vih_dc_mv=90, crosstalk_mv=50, crosstalk_peak_mv=150,
                 sampling_data_ps=200, sampling_address_ps=400, bits=2000)
EVEN, ODD, ECHO = 210e-12, 190e-12, 1875e-12
LENGTH = 100 / 0.59                                                      # ps, 0 to 100 % of the edge
FAR_END = 675 / 2 * np.sin(np.pi * 20 / (2 * LENGTH))                    # mV, 62.2
ARRIVAL = 200 + LENGTH / 2                                               # ps, 285


def far_end(t, echo=0.0):
    """Half of the even minus the odd mode, at a matched receiver that gets half of the source."""
    return (pulse(t - EVEN) - pulse(t - ODD)) / 4 + (echo * far_end(t - ECHO) if echo else 0)


def example(folder):
    t = np.arange(0, 3.6e-9, 1e-12)
    victim = {"V": pulse(t - 200e-12) / 2}
    for net, seen in (("V", victim), ("N1", {"V": far_end(t)}), ("N2", {"V": far_end(t, 0.1)})):
        where = folder / "byte0" / "write" / net
        where.mkdir(parents=True)
        ports = []
        for name in ("V", "N1", "N2"):
            for ref, pf in (("U1", 0.0), ("U2", 1.5)):
                driven = ref == "U1" and name == net
                volts = pulse(t) / 2 if driven else seen.get(name, 0 * t) if ref == "U2" else 0 * t
                for kind, values in (("ut", volts), ("it", volts / 50 if driven else 0 * t)):
                    np.savetxt(where / f"port_{kind}_{len(ports)}", np.column_stack([t, values]), header="t v", comments="% ")
                ports.append(dict(number=len(ports), name=f"{name}.{ref}.1", net=name, ref=ref, pad="1", ohm=50, pf=pf, excite=int(driven)))
        (where / "run.json").write_text(json.dumps(dict(group="byte0", scenario="write", driver=net, time_ns=3.6, ports=ports, format=1,
                                                        board="hand", board_sha256="0", fmax_ghz=20.0, not_simulated=[])))
    return next(v for v in victims(runs.load(folder), RULES) if v.name == "V").receivers[0]


def test_the_example_worked_out_by_hand(tmp_path):
    seen = example(tmp_path)
    assert FAR_END == pytest.approx(62.2, abs=0.05)
    assert seen.swing_mv == pytest.approx(675, rel=0.002)
    assert seen.sample_ps == pytest.approx(ARRIVAL + 625, abs=3)
    assert seen.peak_mv == pytest.approx(2 * FAR_END, rel=0.02)
    assert seen.peak_to_peak_mv == pytest.approx(4 * FAR_END, rel=0.02)
    assert seen.sampling_mv == pytest.approx(0.1 * FAR_END, rel=0.03)
    assert seen.eye.margin_mv == pytest.approx(675 / 2 - 0.1 * FAR_END, abs=2)      # random bits find the worst case here


def test_the_envelope_is_the_worst_of_all_bit_patterns():
    """Tried one by one, for a response that nobody designed."""
    time = np.arange(0, 5e-9, 5e-12)
    step = sum(a * np.exp(-(((time * 1e9 - m) / w) ** 2)) for a, m, w in ((40, .4, .1), (-25, .9, .2), (12, 1.8, .3), (-9, 3.1, .4)))
    phase, high, low = envelope(time, [step], 1250)
    at = [np.interp(phase * 1e-12 + k * 1.25e-9, time, step) for k in range(4)]
    tried = []
    for bits in itertools.product((0, 1), repeat=5):                     # the newest one first; 0 before all of them
        changes = [a - b for a, b in zip(bits, (*bits[1:], 0))]
        tried.append(sum(change * one for change, one in zip(changes, at)) + changes[4] * step[-1])
    assert high == pytest.approx(np.max(tried, 0), abs=0.05) and low == pytest.approx(np.min(tried, 0), abs=0.05)


def test_a_neighbour_that_only_leaks_counts_once():
    time = np.arange(0, 5e-9, 5e-12)
    _, high, low = envelope(time, [np.full_like(time, 5.0)], 1250)
    assert high.max() == pytest.approx(5) and low.min() == pytest.approx(0)
