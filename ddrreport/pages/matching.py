"""Bus matching: for every group at every chip, how each signal gets its delay."""
from typing import Any

from matplotlib.backends.backend_pdf import PdfPages

from ..layout import Layout
from ..style import RED, layer_name, page, save, short, table, verdicts

PER_PAGE = 32


def add(pdf: PdfPages, layout: Layout) -> None:
    order: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for signal in layout.signals:
        order.setdefault((signal["group"], signal["chip"]), []).append(signal)
    for (group, chip), signals in sorted(order.items(), key=lambda item: (item[0][0] == "address", item[0])):
        for start in range(0, len(signals), PER_PAGE):
            _page(pdf, layout, group, chip, signals, signals[start:start + PER_PAGE])


def _page(pdf: PdfPages, layout: Layout, group: str, chip: str, every: list[dict[str, Any]], shown: list[dict[str, Any]]) -> None:
    judged = [s for s in every if s["skew_ps"] is not None]
    inside = sum(_inside(s) for s in judged)
    limits, speed = layout.data["limits"], layout.data["speed"]
    target, limit = ("CK", limits["addr_ck"]) if group == "address" else ("DQS", limits["dq_dqs"])
    layers = [name for name in speed["depth_mm"] if any(s["length_mm"].get(name) for s in every)]
    fig = page(f"Bus matching · {group} at {chip}", f"{layout.name}   ·   to {target}, ±{limit:g} ps; pairs within {limits['pair']:g} ps",
               f"{inside} / {len(judged)} within", f"{len(every)} signals", inside == len(judged))
    rows = [[layout.port(s["net"]) or s["port"], short(s["net"]), s["ball"], _ps(s["package_ps"]),
             *(f"{s['length_mm'][name]:.2f}" if s["length_mm"].get(name) else "" for name in layers), str(s["vias"]), _ps(s["board_ps"]),
             _ps(None if s["board_ps"] is None else (s["package_ps"] or 0) + s["board_ps"]),
             "" if s["skew_ps"] is None else f"{s['skew_ps']:+.1f}", "" if s["skew_ps"] is None else f"±{s['limit_ps']:g}",
             "" if s["skew_ps"] is None else "PASS" if _inside(s) else "FAIL"] for s in shown]
    columns = [("Signal", 1, "l"), ("Net", 1.5, "l"), ("Ball", 0.6, "l"), ("Package ps", 1, "r"),
               *((f"{layer_name(name)} mm", 0.9, "r") for name in layers), ("Vias", 0.5, "r"), ("Board ps", 0.9, "r"),
               ("Total ps", 0.9, "r"), ("Skew ps", 0.8, "r"), ("Limit", 0.6, "r"), ("Result", 0.7, "c")]

    def colour(i: int, j: int, text: str) -> dict[str, Any]:
        if columns[j][0] == "Skew ps" and text and not _inside(shown[i]):
            return {"color": RED, "weight": "bold"}
        return verdicts(i, j, text)

    table(fig, 0.06, 0.87, 0.88, columns, rows, colour, size=7.5, row=0.0235)
    speeds = ",  ".join(f"{layer_name(name)} {speed['ps_per_mm'][name]:.2f}" for name in layers)
    fig.text(0.06, 0.045, f"ps per mm:  {speeds},  through vias {speed['via_ps_per_mm']:.2f}.   For P and N of a pair the skew is half "
             "their distance.", fontsize=7.5, color="0.45")
    save(pdf, fig)


def _inside(signal: dict[str, Any]) -> bool:
    return bool(abs(signal["skew_ps"]) <= signal["limit_ps"])


def _ps(value: float | None) -> str:
    return "" if value is None else f"{value:.1f}"
