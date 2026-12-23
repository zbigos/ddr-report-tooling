"""Every driven net as a victim: what its neighbours do to it, and what is left of its eye."""
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from .eye import Eye, build
from .layout import Layout
from .response import step_responses
from .runs import Array, Run
from .settings import Settings


@dataclass
class Victim:
    group: str
    scenario: str
    name: str                                    # of the driven net or pair, from the simulation
    nets: list[str]
    at: str                                      # the receiver with the most noise, as part.pad
    drive: str                                   # the part that drives
    time: Array
    own: Array                                   # its own step at that receiver, V
    noise: dict[str, Array]                      # {neighbour: V at that receiver when it switches}, worst first
    neighbour_nets: dict[str, list[str]]
    eye: Eye
    need_mv: float                               # around VREF; twice as much for a pair

    @property
    def together(self) -> Array:
        """All neighbours at once, each switching in the direction that hurts most."""
        return np.sum([np.abs(v) for v in self.noise.values()], axis=0) if self.noise else np.zeros_like(self.time)

    @property
    def worst_mv(self) -> float:
        return float(self.together.max()) * 1e3

    @property
    def swing_mv(self) -> float:
        return float(self.own[-1]) * 1e3

    def ok(self, settings: Settings) -> bool:
        return self.worst_mv <= settings.crosstalk_mv and self.eye.margin_mv >= self.need_mv


def receivers(run: Run, nets: list[str]) -> list[str]:
    """The parts that listen: not the one that drives, and not terminations, which have no input capacitance."""
    others = [port for port in run.info["ports"] if port["net"] in nets and port["ref"] != run.drive]
    listening = [port for port in others if port["pf"] > 0] or others
    return sorted({str(port["ref"]) for port in listening})


def victims(runs: list[Run], settings: Settings, layout: Layout | None = None) -> list[Victim]:
    sets: dict[tuple[str, str], list[Run]] = defaultdict(list)
    for run in runs:
        sets[run.key[:2]].append(run)
    out = []
    for together in sets.values():
        steps = {run.info["driver"]: step_responses(run, settings.vddq, settings.edge_ps) for run in together}
        for run in together:
            out.append(_victim(run, together, steps, settings, layout))
    return out


def _victim(run: Run, runs: list[Run], steps: dict[str, tuple[Array, dict[str, Array]]], settings: Settings,
            layout: Layout | None) -> Victim:
    name, nets = run.info["driver"], run.nets
    time = steps[name][0]
    best: tuple[str, dict[str, Array]] | None = None
    for ref in receivers(run, nets):
        noise = {other.info["driver"]: _at(run, nets, ref, steps[other.info["driver"]], time) for other in runs if other is not run}
        if best is None or _peak(noise) > _peak(best[1]):
            best = ref, noise
    if best is None:
        raise ValueError(f"{name}: no part listens to it")
    ref, noise = best
    noise = dict(sorted(noise.items(), key=lambda item: -float(np.abs(item[1]).max())))
    own = _at(run, nets, ref, steps[name], time)
    shared = layout is not None and layout.group(nets[0]) == "address" and len(nets) == 1
    need = settings.vih_ac_mv * len(nets)
    eye = build(time, own, list(noise.values()), settings.ui_ps(shared), need, settings.bits)
    pad = next(port["pad"] for port in run.info["ports"] if port["net"] == nets[0] and port["ref"] == ref)
    return Victim(run.info["group"], run.info["scenario"], name, nets, f"{ref}.{pad}", run.drive, time, own, noise,
                  {other.info["driver"]: other.nets for other in runs if other is not run}, eye, need)


def _peak(noise: dict[str, Array]) -> float:
    return float(np.sum([np.abs(v) for v in noise.values()], axis=0).max()) if noise else 0.0


def _at(run: Run, nets: list[str], ref: str, step: tuple[Array, dict[str, Array]], time: Array) -> Array:
    """The voltage at a part, P minus N for a pair, on the victim's time axis."""
    names = [next(port["name"] for port in run.info["ports"] if port["net"] == net and port["ref"] == ref) for net in nets]
    values = [np.interp(time, step[0], step[1][name]) for name in names]
    return values[0] if len(values) == 1 else values[0] - values[1]
