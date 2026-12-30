"""One page for one net: where its neighbours run next to it, what each of them adds, and the eye that is left, at every receiver."""
from typing import Any

import cmocean
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.collections import LineCollection

from ..coupling import Span, spans
from ..crosstalk import Seen, Victim
from ..layout import Layout
from ..settings import Settings
from ..style import SAMPLING, layer_colours, layer_name, page, save, table

LISTED = 10                          # neighbours in the table and the charts
DRAWN = 500                          # traces in the eye


def add(pdf: PdfPages, victim: Victim, settings: Settings, layout: Layout | None) -> None:
    port = layout.port(victim.nets[0]) if layout else None
    worst = max(victim.receivers, key=lambda seen: seen.peak_mv)
    parts = " and ".join(seen.at for seen in victim.receivers)
    ok = victim.ok(settings)
    fig = page(victim.name + (f" · {port}" if port and port not in victim.name else ""),
               f"{victim.group}, {victim.scenario}   ·   {victim.drive} drives, seen at {parts}",
               "FAIL" if not ok else "noisy" if victim.noisy(settings) else "PASS",
               f"at most {settings.crosstalk_mv:g} mV of crosstalk while sampling and {settings.crosstalk_peak_mv:g} mV peak to peak   ·   "
               f"eye needs {victim.need_mv:g} mV", None if ok and victim.noisy(settings) else ok)
    near = {name: spans(layout, victim.nets, nets) for name, nets in victim.neighbour_nets.items()} if layout else {}
    if layout:
        _map(fig.add_axes((0.06, 0.53, 0.36, 0.33)), layout, victim, near)
    names = list(worst.noise)[:LISTED]
    rows = []
    for name in names:
        close = near.get(name, [])
        rows.append([name, *(f"{np.abs(seen.noise[name]).max() * 1e3:.1f}" for seen in victim.receivers),
                     ", ".join(layer_name(span.layer) for span in close),
                     f"{sum(span.length_mm for span in close):.1f}" if close else "", f"{min(span.gap_mm for span in close):.3f}" if close else ""])
    fig.text(0.5, 0.875, "Peak of each neighbour alone, mV", fontsize=9)
    table(fig, 0.5, 0.865, 0.44, [("Net", 1.3, "l"), *((f"at {_part(seen)}", 0.8, "r") for seen in victim.receivers),
          ("Next to it on", 1.1, "l"), ("for mm", 0.7, "r"), ("Gap mm", 0.7, "r")], rows, size=7.5)
    height = 0.4 / len(victim.receivers)                                                      # one row of charts for each receiver
    for i, seen in enumerate(victim.receivers):
        bottom = 0.06 + height * (len(victim.receivers) - 1 - i)
        _noise(fig.add_axes((0.08, bottom, 0.38, height - 0.055)), seen, names, settings, i == len(victim.receivers) - 1)
        _eye(fig, fig.add_axes((0.54, bottom, 0.42, height - 0.055)), seen, victim, settings, i == len(victim.receivers) - 1)
    save(pdf, fig)


def _part(seen: Seen) -> str:
    return seen.at.split(".")[0]


def _map(ax: Any, layout: Layout, victim: Victim, near: dict[str, list[Span]]) -> None:
    neighbours = {net for nets in victim.neighbour_nets.values() for net in nets}
    corners = np.array([p for t in layout.tracks if t["net"] in victim.nets for p in t["points"]]).reshape(-1, 2)
    for track in layout.tracks:
        colour, width, level = (("k", 1.5, 4) if track["net"] in victim.nets else ("0.6", 0.7, 2) if track["net"] in neighbours
                                else ("0.88", 0.5, 1))
        ax.plot(*zip(*track["points"]), color=colour, lw=width, zorder=level, solid_capstyle="round")
    found = [span for close in near.values() for span in close]
    colours = layer_colours([name for name in layout.data["speed"]["depth_mm"] if any(t["layer"] == name for t in layout.tracks)])
    for layer in sorted({span.layer for span in found}):
        points = np.concatenate([span.points for span in found if span.layer == layer])
        ax.plot(points[:, 0], points[:, 1], ".", ms=3, color=colours[layer], zorder=5)
        ax.plot([], [], color=colours[layer], lw=3, label=f"neighbour within 0.5 mm on {layer_name(layer)}")
    ax.plot([], [], color="k", lw=1.5, label=victim.name)
    ax.plot([], [], color="0.6", lw=0.7, label="other simulated nets")
    for pad in layout.data["copper"]["pads"]:
        if pad["net"] in victim.nets:
            ax.plot(*pad["at"], "o", ms=4.5, mfc="white", mec="k", mew=1, zorder=6)
    if len(corners):
        (left, high), (right, low) = corners.min(0) - 1, corners.max(0) + 1
        extra = max(0.0, 0.4 * (right - left) - (low - high)) / 2         # a flat strip shows too little around it
        ax.set_xlim(left, right)
        ax.set_ylim(low + extra, high - extra)
    ax.set_aspect("equal", anchor="N")
    ax.set_title("Where the neighbours are close (axes in mm)", loc="left")
    ax.legend(fontsize=6.5, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 0), borderaxespad=3)


def _noise(ax: Any, seen: Seen, names: list[str], settings: Settings, last: bool) -> None:
    ns = seen.phase / 1e3
    for name in names:
        ax.plot(ns, np.interp(seen.phase * 1e-12, seen.time, seen.noise[name]) * 1e3, color="0.65", lw=0.6)
    ax.plot([], [], color="0.65", lw=0.6, label="one neighbour switches")
    ax.fill_between(ns, seen.low * 1e3, seen.high * 1e3, color="0.85", lw=0, zorder=0.6)
    ax.plot(ns, seen.high * 1e3, color="k", lw=1.1, label="all of them, worst bits")
    ax.plot(ns, seen.low * 1e3, color="k", lw=1.1)
    for turn in (-1, 0, 1):                                      # the period may run over the end of the bit
        centre = (seen.sample_ps + turn * (seen.phase[-1] + seen.phase[1])) / 1e3
        left, right = max(centre - seen.around_ps / 1e3, 0), min(centre + seen.around_ps / 1e3, ns[-1])
        if left < right:
            ax.axvspan(left, right, color=SAMPLING, alpha=0.2, lw=0, label=f"{_part(seen)} samples" if not turn else None)
            for sign in (1, -1):
                ax.plot([left, right], [sign * settings.crosstalk_mv] * 2, color=SAMPLING, lw=1.5)
    ax.set_xlim(0, ns[-1])
    room = max(1.15 * seen.peak_mv, 1.2 * settings.crosstalk_mv)
    ax.set_ylim(-room, room)
    ax.set_xlabel("ns after the drivers switch" if last else "")
    ax.set_ylabel("mV")
    ax.set_title(f"Crosstalk at {seen.at}: {seen.sampling_mv:.1f} mV while sampling, {seen.peak_to_peak_mv:.0f} mV peak to peak", loc="left")
    ax.legend(fontsize=6, loc="upper right", ncol=3, borderaxespad=0.1)


def _eye(fig: Any, ax: Any, seen: Seen, victim: Victim, settings: Settings, last: bool) -> None:
    eye = seen.eye
    traces = eye.traces[:DRAWN] * 1e3
    x = np.linspace(0, 2 * eye.ui_ps, traces.shape[1], endpoint=False)
    points = np.stack([np.broadcast_to(x, traces.shape), traces], -1)
    lines = np.stack([points[:, :-1], points[:, 1:]], 2).reshape(-1, 2, 2)
    middle = lines.mean(1)
    count, xs, ys = np.histogram2d(middle[:, 0], middle[:, 1], bins=(len(x) - 1, 160))
    column = np.clip(np.searchsorted(xs, middle[:, 0]) - 1, 0, count.shape[0] - 1)
    level = np.clip(np.searchsorted(ys, middle[:, 1]) - 1, 0, count.shape[1] - 1)
    density = np.log1p(count[column, level])
    ax.set_facecolor("black")
    drawn = LineCollection(list(lines), cmap=cmocean.cm.thermal, linewidths=0.6, alpha=0.55, rasterized=True)
    drawn.set_array(density)
    drawn.set_clim(0, float(density.max()))
    ax.add_collection(drawn)
    ax.set_xlim(0, x[-1])
    ax.set_ylim(traces.min() - 40, traces.max() + 40)
    middle_mv, right = eye.vref * 1e3, x[-1]
    pair = victim.need_mv / settings.vih_ac_mv
    for limit, style, name in ((settings.vih_ac_mv, "-", "AC"), (settings.vih_dc_mv, "--", "DC")):
        for sign, side in ((1, "VIH"), (-1, "VIL")):
            y = middle_mv + sign * limit * pair
            ax.axhline(y, color="w", lw=0.7, ls=style, alpha=0.8)
            ax.text(right if name == "AC" else 0, y, f" {side}({name}) ", color="w", fontsize=6,
                    ha="right" if name == "AC" else "left", va="bottom" if sign > 0 else "top")
    if len(victim.nets) == 1:                                    # a strobe is not sampled itself
        for bit in range(-1, 3):
            centre = (seen.sample_ps - eye.start_ps) % eye.ui_ps + bit * eye.ui_ps
            ax.axvspan(centre - seen.around_ps, centre + seen.around_ps, color=SAMPLING, alpha=0.3, lw=0, zorder=0.5)
            ax.axvline(centre, color=SAMPLING, lw=0.8, ls="--")
        ax.set_xlim(0, x[-1])
    ax.set_xlabel("ps" if last else "")
    ax.set_ylabel("mV")
    ax.set_title(f"Eye at {seen.at}, {settings.bits} random bits: {eye.high_mv:.0f} / {eye.low_mv:.0f} mV, open for "
                 f"{eye.width_ps:.0f} of {eye.ui_ps:.0f} ps", loc="left")
    bar = fig.colorbar(drawn, ax=ax, pad=0.02)
    bar.set_ticks([])
    bar.set_label("trace density")
    bar.solids.set_alpha(1)
