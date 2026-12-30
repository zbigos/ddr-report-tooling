"""From a simulated pulse to what the receiver sees when a driver switches."""
import numpy as np

from .runs import Array, Run

STEP = 2e-12                         # s, of all waveforms in the report
NULL = 885                           # GHz ps: the spectrum of an edge of 100 ps, 10 to 90 %, first reaches zero at 8.85 GHz


def transfer(run: Run) -> tuple[Array, dict[str, "np.ndarray[tuple[int, ...], np.dtype[np.complex128]]"]]:
    """(frequencies, {port: H}) with H = port voltage over source voltage, up to where the pulse has energy."""
    n = 2 ** int(np.ceil(np.log2(8 * run.time[-1] / STEP)))
    grid = np.arange(n) * STEP
    frequency = np.fft.rfftfreq(n, STEP).astype(np.float64)

    def spectrum(values: Array) -> "np.ndarray[tuple[int, ...], np.dtype[np.complex128]]":
        return np.fft.rfft(np.interp(grid, run.time, values, right=0.0))

    source = spectrum(run.source)
    band = np.abs(source) > 1e-2 * np.abs(source).max()
    band &= frequency <= 1e9 * run.info.get("fmax_ghz", np.inf)
    out = {}
    for name, values in run.voltage.items():
        h = np.zeros_like(source)
        h[band] = spectrum(values)[band] / source[band]
        out[name] = h
    return frequency, out


def shortest_edge(run: Run) -> float:
    """The fastest edge, 10 to 90 % in ps, that the simulation can carry. Cutting the spectrum of a faster one makes it ring."""
    frequency, h = transfer(run)
    return NULL / (float(frequency[np.any([values != 0 for values in h.values()], axis=0)].max()) / 1e9)


def step_responses(run: Run, volts: float, edge_ps: float) -> tuple[Array, dict[str, Array]]:
    """(time, {port: V}) when the source goes from 0 to `volts` with a smooth edge of this length, 10 to 90 %."""
    frequency, h = transfer(run)
    n = 2 * (len(frequency) - 1)
    grid = np.arange(n) * STEP
    length = edge_ps * 1e-12 / 0.59                              # 0 to 100 % of half a cosine
    slope = np.where(grid < length, np.pi / 2 / length * np.sin(np.pi * grid / length), 0.0) * volts
    drive = np.fft.rfft(slope)
    keep = grid <= run.time[-1]
    return grid[keep], {name: (np.cumsum(np.fft.irfft(values * drive, n)) * STEP)[keep] for name, values in h.items()}
