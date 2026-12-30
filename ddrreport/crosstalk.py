"""Every driven net as a victim: what its neighbours do to it at every receiver, and what is left of its eye."""
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from .eye import Eye, build
from .layout import Layout
from .response import shortest_edge, step_responses
from .runs import Array, Run
from .settings import Settings

PHASES = 500                                     # points in one bit


@dataclass
class Seen:
    """A net at one of its receivers."""
    at: str                                      # part.pad
    time: Array                                  # s, after the drivers switch
    own: Array                                   # its own step, V
    noise: dict[str, Array]                      # {neighbour: V when it switches}, worst first
    phase: Array                                 # ps, one bit
    high: Array                                  # the most that all neighbours can add at that moment, V
    low: Array                                   # and take away
    eye: Eye
    sample_ps: float                             # when it is sampled, or samples others
    around_ps: float                             # how long before and after that it has to be still

    @property
    def swing_mv(self) -> float:
        return float(self.own[-1]) * 1e3

    @property
    def peak_mv(self) -> float:
        return float(max(self.high.max(), -self.low.min())) * 1e3

    @property
    def peak_to_peak_mv(self) -> float:
        return float(self.high.max() - self.low.min()) * 1e3

    @property
    def sampling_mv(self) -> float:
        """The most that all neighbours do while the receiver samples."""
        bit = self.phase[-1] + self.phase[1]
        away = np.abs((self.phase - self.sample_ps + bit / 2) % bit - bit / 2)
        return float(np.maximum(self.high, -self.low)[away <= self.around_ps].max()) * 1e3


@dataclass
class Victim:
    group: str
    scenario: str
    name: str                                    # of the driven net or pair, from the simulation
    nets: list[str]
    drive: str                                   # the part that drives
    neighbour_nets: dict[str, list[str]]
    need_mv: float                               # around VREF; twice as much for a pair
    receivers: list[Seen]                        # in the order of their names
    edge_ps: float                               # of all drivers, 10 to 90 %

    def passes(self, seen: Seen, settings: Settings) -> bool:
        return seen.sampling_mv <= settings.crosstalk_mv and seen.eye.margin_mv >= self.need_mv

    def result(self, seen: Seen, settings: Settings) -> str:
        """Noisy: it passes, but its neighbours move it more than they should while they switch."""
        return ("FAIL" if not self.passes(seen, settings) else
                "noisy" if seen.peak_to_peak_mv > settings.crosstalk_peak_mv else "PASS")

    def ok(self, settings: Settings) -> bool:
        return all(self.passes(seen, settings) for seen in self.receivers)

    def noisy(self, settings: Settings) -> bool:
        return any(self.result(seen, settings) == "noisy" for seen in self.receivers)


def is_shared(run: Run, layout: Layout | None) -> bool:
    """Address, command and clock, which every DRAM gets and which change once in a clock."""
    return layout is not None and layout.group(run.nets[0]) == "address"


def receivers(run: Run, nets: list[str]) -> list[str]:
    """The parts that listen: not the one that drives, and not terminations, which have no input capacitance."""
    others = [port for port in run.info["ports"] if port["net"] in nets and port["ref"] != run.drive]
    listening = [port for port in others if port["pf"] > 0] or others
    return sorted({str(port["ref"]) for port in listening})


def envelope(time: Array, steps: list[Array], bit_ps: float, points: int = PHASES) -> tuple[Array, Array, Array]:
    """(moment within a bit in ps, highest, lowest) of what these neighbours add up to, over all bits that they can send.

    This is peak distortion analysis. A single 1 between zeros gives the step minus the step one bit later. Every bit that was sent
    adds its own, or nothing if it was a 0. So the highest is the sum of all that are positive, the lowest of all that are negative."""
    phase = np.arange(points) * bit_ps / points
    high, low = np.zeros(points), np.zeros(points)
    for step in steps:
        before = np.zeros(points)
        for sent in range(int(np.ceil(time[-1] * 1e12 / bit_ps)) + 1):   # so many bits ago
            now = np.interp((phase + sent * bit_ps) * 1e-12, time, step)
            single = now - before
            high += np.maximum(single, 0)
            low += np.minimum(single, 0)
            before = now
    return phase, high, low


def all_together(time: Array, noise: dict[str, Array], bits_ps: dict[str, float], bit_ps: float) -> tuple[Array, Array, Array]:
    """The envelope over one bit of the victim, or over a command. A neighbour that is twice as fast has two bits in it."""
    twice = [noise[name] for name in noise if bits_ps[name] < 0.75 * bit_ps]
    phase, high, low = envelope(time, [noise[name] for name in noise if bits_ps[name] >= 0.75 * bit_ps], bit_ps)
    _, up, down = envelope(time, twice, bit_ps / 2, PHASES // 2)
    return phase, high + np.tile(up, 2), low + np.tile(down, 2)


def victims(runs: list[Run], settings: Settings, layout: Layout | None = None) -> list[Victim]:
    sets: dict[tuple[str, str], list[Run]] = defaultdict(list)
    for run in runs:
        sets[run.key[:2]].append(run)
    out = []
    for together in sets.values():
        edge = max(settings.edge_ps, *map(shortest_edge, together))
        steps = {run.info["driver"]: step_responses(run, settings.vddq, edge) for run in together}
        for run in together:
            out.append(_victim(run, together, steps, edge, settings, layout))
    return out


def _victim(run: Run, runs: list[Run], steps: dict[str, tuple[Array, dict[str, Array]]], edge_ps: float,
            settings: Settings, layout: Layout | None) -> Victim:
    name, nets, time = run.info["driver"], run.nets, steps[run.info["driver"]][0]
    bus = is_shared(run, layout)
    # DQS switches together with DQ in a read. Everything else is sampled in the middle of its bit, and so do CK and DQS sample.
    at_edge = len(nets) == 2 and layout is not None and run.drive != layout.data["fpga"]
    bit = settings.ui_ps(bus)
    need = settings.vih_ac_mv * len(nets)
    around = settings.sampling_address_ps if bus else settings.sampling_data_ps
    bits = {other.info["driver"]: settings.ui_ps(is_shared(other, layout)) for other in runs}
    found = []
    for ref in receivers(run, nets):
        noise = {other.info["driver"]: _at(run, nets, ref, steps[other.info["driver"]], time) for other in runs if other is not run}
        noise = dict(sorted(noise.items(), key=lambda item: -float(np.abs(item[1]).max())))
        own = _at(run, nets, ref, steps[name], time)
        arrival, ui = float(time[np.argmax(own > own[-1] / 2)]) * 1e12, settings.ui_ps(bus and len(nets) == 1)
        fast = [values for other, values in noise.items() if bits[other] < 0.75 * ui]          # their second bit comes half a bit later
        later = [np.interp(time - ui / 2 * 1e-12, time, values, left=0.0) for values in fast]
        eye = build(time, own, [*noise.values(), *later], ui, need, settings.bits, arrival + ui / 2, min(around, ui / 4))
        pad = next(port["pad"] for port in run.info["ports"] if port["net"] == nets[0] and port["ref"] == ref)
        found.append(Seen(f"{ref}.{pad}", time, own, noise, *all_together(time, noise, bits, bit), eye,
                          arrival + (0 if at_edge else bit / 2), around))
    if not found:
        raise ValueError(f"{name}: no part listens to it")
    return Victim(run.info["group"], run.info["scenario"], name, nets, run.drive,
                  {other.info["driver"]: other.nets for other in runs if other is not run}, need, found, edge_ps)


def _at(run: Run, nets: list[str], ref: str, step: tuple[Array, dict[str, Array]], time: Array) -> Array:
    """The voltage at a part, P minus N for a pair, on the victim's time axis."""
    names = [next(port["name"] for port in run.info["ports"] if port["net"] == net and port["ref"] == ref) for net in nets]
    values = [np.interp(time, step[0], step[1][name]) for name in names]
    return values[0] if len(values) == 1 else values[0] - values[1]
