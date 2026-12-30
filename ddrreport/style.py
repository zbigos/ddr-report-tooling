"""The look of the report: page size, colours, header and tables."""
from collections.abc import Callable, Sequence
from pathlib import PurePosixPath
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

A4 = (11.69, 8.27)
GREEN, RED, AMBER, GREY, BLUE = "#2e7d32", "#c62828", "#b26a00", "0.45", "#1f5fa8"
SAMPLING = "#00897b"                 # when a receiver looks at its signal
LAYERS = ["#c0392b", "#e67e22", "#16a085", "#8e44ad", "#2e86de", "#b8860b", "#d81b60", "#546e7a"]
ROW = 0.026                          # height of a table row, of the page
Colour = Callable[[int, int, str], dict[str, Any]]

plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False, "xtick.labelsize": 7, "ytick.labelsize": 7})


def short(net: str) -> str:
    """A net without its sheets: /ch0/DQ3 becomes DQ3."""
    return PurePosixPath(net).name or net


def layer_name(layer: str) -> str:
    return layer.removesuffix(".Cu")


def layer_colours(layers: Sequence[str]) -> dict[str, str]:
    return {layer: LAYERS[i % len(LAYERS)] for i, layer in enumerate(layers)}


def page(title: str, sub: str, verdict: str, right: str, ok: bool | None) -> Any:
    """A new page with its header. `ok` colours the verdict; None means that nobody can tell yet."""
    fig = plt.figure(figsize=A4)
    fig.text(0.06, 0.93, title, fontsize=17, weight="bold")
    fig.text(0.06, 0.905, sub, fontsize=9, color=GREY)
    colour = AMBER if ok is None else GREEN if ok else RED
    fig.text(0.94, 0.93, verdict, fontsize=17, weight="bold", ha="right", color=colour)
    fig.text(0.94, 0.905, right, fontsize=9, color=GREY, ha="right")
    return fig


def save(pdf: Any, fig: Any) -> None:
    pdf.savefig(fig, dpi=200)
    plt.close(fig)


def passed(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def verdicts(i: int, j: int, text: str) -> dict[str, Any]:
    """Colour for the cells that give a result."""
    colour = {"PASS": GREEN, "FAIL": RED, "error": RED, "warning": AMBER, "incomplete": AMBER, "noisy": AMBER}.get(text)
    return {"color": colour, "weight": "bold"} if colour else {}


def table(fig: Any, left: float, top: float, width: float, columns: Sequence[tuple[str, float, str]],
          rows: Sequence[Sequence[str]], colour: Colour = verdicts, size: float = 8, row: float = ROW) -> float:
    """Draw a table with its corner at (left, top) of the page. A column is (title, share of the width, l, r or c).

    Returns where the table ends."""
    count = len(rows) + 1
    ax = fig.add_axes((left, top - row * count, width, row * count))
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(count, 0)
    total = sum(share for _, share, _ in columns)
    edges = [0.0]
    for _, share, _ in columns:
        edges.append(edges[-1] + share / total)
    for i, cells in enumerate([[name for name, _, _ in columns], *rows]):
        if i and i % 2 == 0:
            ax.add_patch(Rectangle((0, i), 1, 1, color="0.96", lw=0))
        for j, text in enumerate(cells):
            side = columns[j][2]
            x = {"l": edges[j] + 0.006, "r": edges[j + 1] - 0.006, "c": (edges[j] + edges[j + 1]) / 2}[side]
            look = {"weight": "bold"} if i == 0 else colour(i - 1, j, text)
            ax.text(x, i + 0.5, text, ha={"l": "left", "r": "right", "c": "center"}[side], va="center", fontsize=size,
                    **look)
    for y, thick in ((0, 1.2), (1, 0.6), (count, 1.2)):
        ax.plot([0, 1], [y, y], color="k", lw=thick, clip_on=False)
    return float(top - row * count)
