"""Nets that nobody drives, such as VREF: how far all others together move them at every part that listens."""
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from .crosstalk import all_together, is_shared
from .layout import Layout
from .response import shortest_edge, step_responses
from .runs import Array, Run
from .settings import Settings
from .style import short


@dataclass
class Quiet:
    group: str
    scenario: str
    net: str
    at: str                                      # part.pad
    phase: Array                                 # ps, one command
    high: Array                                  # the most that all others can add at that moment, V
    low: Array                                   # and take away
    time: Array                                  # s, of the noise
    noise: dict[str, Array]                      # {driver: V when it switches}, worst first
    limit_mv: float | None                       # from the settings

    @property
    def peak_mv(self) -> float:
        return float(max(self.high.max(), -self.low.min())) * 1e3

    @property
    def ok(self) -> bool:
        return self.limit_mv is None or self.peak_mv <= self.limit_mv


def quiet_nets(runs: list[Run], settings: Settings, layout: Layout | None = None) -> list[Quiet]:
    """Every driver sends its worst bits: address and command at half the rate of the data."""
    sets: dict[tuple[str, str], list[Run]] = defaultdict(list)
    for run in runs:
        if run.info.get("quiet"):
            sets[run.key[:2]].append(run)
    out = []
    for (group, scenario), together in sets.items():
        edge = max(settings.edge_ps, *map(shortest_edge, together))
        steps = {run.info["driver"]: step_responses(run, settings.vddq, edge) for run in together}
        bits = {run.info["driver"]: settings.ui_ps(is_shared(run, layout)) for run in together}
        clock = next(iter(steps.values()))[0]
        for port in together[0].info["ports"]:
            if port["net"] not in together[0].info["quiet"] or port["pf"] <= 0:       # capacitors and regulators do not listen
                continue
            noise = {name: np.interp(clock, time, volts[port["name"]]) for name, (time, volts) in steps.items()}
            noise = dict(sorted(noise.items(), key=lambda item: -float(np.abs(item[1]).max())))
            phase, high, low = all_together(clock, noise, bits, settings.ui_ps(True))
            net = short(port["net"])
            out.append(Quiet(group, scenario, net, f"{port['ref']}.{port['pad']}", phase, high, low, clock, noise,
                              settings.quiet_mv.get(net)))
    return out
