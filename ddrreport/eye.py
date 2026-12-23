"""The eye at a receiver: random bits on the victim and, independently, on all its neighbours."""
from dataclasses import dataclass

import numpy as np

from .runs import Array

SAMPLES = 64                         # per bit


@dataclass
class Eye:
    traces: Array                    # [n, 2 * SAMPLES], V, two bits wide with the opening in the middle of each
    ui_ps: float
    vref: float
    high_mv: float                   # lowest one above VREF, at the best time to sample
    low_mv: float                    # highest zero below VREF, there
    width_ps: float                  # for how long both clear the threshold

    @property
    def margin_mv(self) -> float:
        return min(self.high_mv, self.low_mv)


def build(time: Array, own: Array, neighbours: list[Array], ui_ps: float, need_mv: float, bits: int, seed: int = 1) -> Eye:
    """`own` and `neighbours` are step responses at the receiver. Everything is linear, so bits are sums of steps."""
    rng = np.random.default_rng(seed)
    dt = ui_ps * 1e-12 / SAMPLES
    grid = np.arange(0, time[-1], dt)
    settle = int(np.ceil(len(grid) / SAMPLES))                   # bits until the start no longer matters
    total = np.zeros((bits + settle) * SAMPLES)
    for step in (own, *neighbours):
        levels = rng.integers(0, 2, bits + settle)
        changes = np.zeros(len(total))
        changes[::SAMPLES] = np.diff(np.concatenate([[0], levels]))
        response = np.interp(grid, time, step)
        slope = np.diff(np.concatenate([[0.0], response]))
        total += np.cumsum(np.convolve(changes, slope)[:len(total)])
    folded = total[settle * SAMPLES:].reshape(bits, SAMPLES)
    vref = float(own[-1]) / 2
    ones = np.where(folded > vref, folded, np.inf).min(0) - vref
    zeros = vref - np.where(folded <= vref, folded, -np.inf).max(0)
    opening = np.minimum(ones, zeros)
    best = int(opening.argmax())
    clear = opening >= need_mv * 1e-3
    before, after = _around(clear, best)
    shift = (best + (after - before) // 2 - SAMPLES // 2) % SAMPLES
    line = total[settle * SAMPLES + shift:]
    count = len(line) // (2 * SAMPLES)
    return Eye(line[:count * 2 * SAMPLES].reshape(count, 2 * SAMPLES), ui_ps, vref, float(ones[best]) * 1e3,
               float(zeros[best]) * 1e3, float(min(before + after, SAMPLES)) * dt * 1e12)


def _around(clear: "np.ndarray[tuple[int, ...], np.dtype[np.bool_]]", best: int) -> tuple[int, int]:
    """How many samples in a row are clear before the best one, and from it on. The bit repeats, so the ends meet."""
    if not clear[best]:
        return 0, 0
    if clear.all():
        return len(clear) // 2, len(clear) // 2
    rolled = np.roll(clear, -best)
    return int(np.argmin(rolled[::-1])), int(np.argmin(rolled))
