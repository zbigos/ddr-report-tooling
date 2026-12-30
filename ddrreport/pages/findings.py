"""What ddrcheck complained about: a map of the DRAM nets with numbers, and the list that goes with them."""
import textwrap

from matplotlib.backends.backend_pdf import PdfPages

from ..layout import Layout
from ..style import AMBER, GREEN, RED, layer_colours, layer_name, page, passed, save

LINES = 46                           # of text on a page


def add(pdf: PdfPages, layout: Layout) -> None:
    data = layout.data
    blocks = [(i, f, textwrap.wrap(f["message"], 62)) for i, f in enumerate(data["findings"], 1)]
    pages: list[list[tuple[int, dict[str, object], list[str]]]] = [[]]
    used = 0
    for block in blocks:
        need = len(block[2]) + 2
        if used + need > LINES and pages[-1]:
            pages.append([])
            used = 0
        pages[-1].append(block)
        used += need
    for shown in pages:
        fig = page(f"Layout findings · {layout.name}", f"{data['board']}   ·   {data['fpga']} to {', '.join(data['chips'])}",
                   passed(bool(data["ok"])), f"{data['errors']} errors, {data['warnings']} warnings", bool(data["ok"]))
        ax = fig.add_axes((0.05, 0.08, 0.53, 0.79))
        layers = sorted({t["layer"] for t in layout.tracks}, key=lambda name: data["speed"]["depth_mm"][name])
        colours = layer_colours(layers)
        for track in layout.tracks:
            ax.plot(*zip(*track["points"]), color=colours[track["layer"]], lw=0.7, alpha=0.75, solid_capstyle="round")
        for pad in data["copper"]["pads"]:
            ax.plot(*pad["at"], ".", ms=2.5, color="0.35")
        for name in layers:
            ax.plot([], [], color=colours[name], label=layer_name(name))
        for number, finding, _ in shown:
            colour = RED if finding["level"] == "error" else AMBER
            for place in finding["at"]:                                  # type: ignore[attr-defined]
                ax.plot(*place, "o", ms=9, mfc="none", mec=colour, mew=1.1, zorder=5)
                ax.annotate(str(number), place, (5, 5), textcoords="offset points", fontsize=6, color=colour, weight="bold", zorder=6)
        ax.set_aspect("equal")
        ax.invert_yaxis()
        ax.set_xlabel("mm")
        ax.legend(fontsize=7, ncol=len(layers), loc="lower center", bbox_to_anchor=(0.5, 1.0))
        y = 0.86
        for number, finding, lines in shown:
            colour = RED if finding["level"] == "error" else AMBER
            fig.text(0.61, y, f"{number}   {finding['rule']}", fontsize=9, weight="bold", color=colour, va="top")
            fig.text(0.632, y - 0.02, "\n".join(lines), fontsize=8, va="top", linespacing=1.3)
            y -= 0.017 * (len(lines) + 2)
        if not shown:
            fig.text(0.61, y, "No findings", fontsize=11, weight="bold", color=GREEN, va="top")
        save(pdf, fig)
