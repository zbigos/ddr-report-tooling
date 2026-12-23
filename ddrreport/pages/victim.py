"""One page for one net: where its neighbours run next to it, what each of them adds, and the eye that is left."""
from typing import Any

import cmocean
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.collections import LineCollection

from ..coupling import Span, spans
from ..crosstalk import Victim
from ..layout import Layout
from ..settings import Settings
from ..style import layer_colours, layer_name, page, passed, save, table

LISTED = 10                          # neighbours in the table and the bars
DRAWN = 500                          # traces in the eye


def add(pdf: PdfPages, victim: Victim, settings: Settings, layout: Layout | None) -> None:
    port = layout.port(victim.nets[0]) if layout else None
    eye = victim.eye
    fig = page(victim.name + (f" · {port}" if port and port not in victim.name else ""),
               f"{victim.group}, {victim.scenario}   ·   {victim.drive} drives, seen at {victim.at}", passed(victim.ok(settings)),
               f"crosstalk {victim.worst_mv:.1f} of {settings.crosstalk_mv:g} mV   ·   eye {eye.high_mv:.0f} / {eye.low_mv:.0f} mV, "
               f"needs {victim.need_mv:g}", victim.ok(settings))
    near = {name: spans(layout, victim.nets, nets) for name, nets in victim.neighbour_nets.items()} if layout else {}
    if layout:
        _map(fig.add_axes((0.06, 0.5, 0.36, 0.36)), layout, victim, near)
    names = list(victim.noise)[:LISTED]
    rows = []
    for name in names:
        close = near.get(name, [])
        rows.append([name, f"{np.abs(victim.noise[name]).max() * 1e3:.1f}", ", ".join(layer_name(span.layer) for span in close),
                     f"{sum(span.length_mm for span in close):.1f}" if close else "", f"{min(span.gap_mm for span in close):.3f}" if close else ""])
    fig.text(0.5, 0.875, "Neighbours, most crosstalk first", fontsize=9)
    table(fig, 0.5, 0.865, 0.44, [("Net", 1.3, "l"), ("Alone mV", 0.9, "r"), ("Next to it on", 1.1, "l"), ("for mm", 0.7, "r"),
          ("Gap mm", 0.7, "r")], rows, size=7.5)
    _bars(fig.add_axes((0.12, 0.07, 0.2, 0.34)), victim, names)
    _waves(fig.add_axes((0.38, 0.07, 0.22, 0.34)), victim, names, settings)
    _eye(fig, fig.add_axes((0.66, 0.07, 0.3, 0.34)), victim, settings)
    save(pdf, fig)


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
    ax.legend(fontsize=6.5, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 0), borderaxespad=4)


def _bars(ax: Any, victim: Victim, names: list[str]) -> None:
    values = [float(np.abs(victim.noise[name]).max()) * 1e3 for name in names]
    ax.barh(names[::-1], values[::-1], color="white", edgecolor="k", lw=0.8, height=0.6)
    ax.set_ylim(len(names) - max(len(names), 8) - 0.5, len(names) - 0.4)
    ax.set_xlabel("mV at the receiver")
    ax.set_title("Each neighbour alone", loc="left")
    ax.grid(axis="x", alpha=0.25, lw=0.5)
    ax.set_axisbelow(True)


def _waves(ax: Any, victim: Victim, names: list[str], settings: Settings) -> None:
    ns = victim.time * 1e9
    for name, shade in zip(names, np.linspace(0.45, 0.85, max(len(names), 1))):
        ax.plot(ns, victim.noise[name] * 1e3, color=str(shade), lw=0.7)
    ax.plot([], [], color="0.6", lw=0.7, label="each neighbour")
    ax.plot(ns, victim.together * 1e3, color="k", lw=1.2, label="together, worst case")
    for sign in (1, -1):
        ax.axhline(sign * settings.crosstalk_mv, color="k", lw=0.7, ls=":")
    ax.set_xlim(0, ns[-1])
    ax.set_xlabel("ns after the edge")
    ax.set_ylabel("mV")
    ax.set_title("Crosstalk at the receiver", loc="left")
    ax.legend(fontsize=6.5, loc="upper right", bbox_to_anchor=(1, 0.93))


def _eye(fig: Any, ax: Any, victim: Victim, settings: Settings) -> None:
    eye = victim.eye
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
            ax.text(right, y, f"{side}({name}) ", color="w", fontsize=6, ha="right", va="bottom" if sign > 0 else "top")
    ax.set_xlabel("ps")
    ax.set_ylabel("mV")
    ax.set_title(f"Eye, {settings.bits} random bits, all neighbours switching", loc="left")
    bar = fig.colorbar(drawn, ax=ax, pad=0.02)
    bar.set_ticks([])
    bar.set_label("trace density")
    bar.solids.set_alpha(1)
