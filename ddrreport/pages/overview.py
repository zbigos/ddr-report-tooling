"""One table for all nets of a simulated group."""
from matplotlib.backends.backend_pdf import PdfPages

from ..crosstalk import Victim
from ..settings import Settings
from ..style import page, passed, save, table

PER_PAGE = 30


def add(pdf: PdfPages, victims: list[Victim], settings: Settings, incomplete: bool) -> None:
    good = sum(v.ok(settings) for v in victims)
    ranked = sorted(victims, key=lambda v: -v.worst_mv)
    for start in range(0, len(ranked), PER_PAGE):
        fig = page(f"Crosstalk · {victims[0].group}, {victims[0].scenario}", f"driven by {', '.join(sorted({v.drive for v in victims}))}   ·   "
                   f"limit {settings.crosstalk_mv:g} mV with {settings.edge_ps:g} ps edges   ·   most crosstalk first",
                   f"{good} / {len(victims)} pass", "incomplete, see the first page" if incomplete else "",
                   False if good < len(victims) else None if incomplete else True)
        rows = []
        for v in ranked[start:start + PER_PAGE]:
            worst = next(iter(v.noise), "")
            rows.append([v.name, v.at, f"{v.swing_mv:.0f}", f"{v.worst_mv:.1f}", f"{100 * v.worst_mv / v.swing_mv:.1f} %", worst,
                         f"{abs(v.noise[worst]).max() * 1e3:.1f}" if worst else "", f"{v.eye.high_mv:.0f} / {v.eye.low_mv:.0f}",
                         f"{v.need_mv:g}", f"{v.eye.width_ps:.0f} of {v.eye.ui_ps:.0f}", passed(v.ok(settings))])
        table(fig, 0.06, 0.87, 0.88, [("Net", 1.1, "l"), ("Receiver", 0.8, "l"), ("Swing mV", 0.8, "r"), ("Crosstalk mV", 1, "r"),
              ("of swing", 0.8, "r"), ("Worst neighbour", 1.2, "l"), ("alone mV", 0.8, "r"), ("Eye above / below mV", 1.7, "r"),
              ("needs", 0.6, "r"), ("Eye width ps", 1.1, "r"), ("Result", 0.7, "c")], rows)
        save(pdf, fig)
