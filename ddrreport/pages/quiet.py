"""One page for each net that nobody drives: how far the others move it, at every part that listens."""
from matplotlib.backends.backend_pdf import PdfPages

from ..quiet import Quiet
from ..style import page, save, table

LISTED = 8                           # neighbours in the table and the chart
CHARTS = 4


def add(pdf: PdfPages, places: list[Quiet]) -> None:
    ranked = sorted(places, key=lambda one: -one.peak_mv)
    worst, limit = ranked[0], ranked[0].limit_mv
    ok = None if limit is None else worst.ok
    fig = page(worst.net, f"{worst.group}, {worst.scenario}   ·   nobody drives it",
               "no limit" if ok is None else "PASS" if ok else "FAIL", f"at most {limit:g} mV either way" if limit else "none in the settings", ok)
    fig.text(0.06, 0.865, "At every part that listens, all others with their worst bits", fontsize=9)
    table(fig, 0.06, 0.855, 0.4, [("Part", 1, "l"), ("Up mV", 1, "r"), ("Down mV", 1, "r"), ("Result", 1, "c")],
          [[one.at, f"{one.high.max() * 1e3:.1f}", f"{one.low.min() * 1e3:.1f}", "" if one.limit_mv is None else "PASS" if one.ok else "FAIL"]
           for one in ranked[:16]])
    names = list(worst.noise)[:LISTED]
    fig.text(0.54, 0.865, f"Who does it at {worst.at}, alone", fontsize=9)
    table(fig, 0.54, 0.855, 0.4, [("Net", 1, "l"), ("Peak mV", 1, "r")],
          [[name, f"{abs(worst.noise[name]).max() * 1e3:.2f}"] for name in names])
    shown = ranked[:CHARTS]
    room = 1.15 * max(worst.peak_mv, limit or 0)
    for i, one in enumerate(shown):
        ax = fig.add_axes((0.08 + 0.46 * (i % 2), 0.27 - 0.22 * (i // 2), 0.4, 0.15))
        for name in names:
            ax.plot(one.time * 1e9, one.noise[name] * 1e3, color="0.65", lw=0.6)
        ax.fill_between(one.phase / 1e3, one.low * 1e3, one.high * 1e3, color="0.85", lw=0, zorder=0.6)
        for line in (one.high, one.low):
            ax.plot(one.phase / 1e3, line * 1e3, color="k", lw=1.1)
        for sign in (1, -1) if limit else ():
            ax.axhline(sign * (limit or 0), color="#c62828", lw=1)
        ax.set_ylim(-room, room)
        ax.set_xlim(0, one.phase[-1] / 1e3)
        ax.set_ylabel("mV")
        ax.set_xlabel("ns after the drivers switch" if i >= len(shown) - 2 else "")
        ax.set_title(f"At {one.at}", loc="left")
    save(pdf, fig)
