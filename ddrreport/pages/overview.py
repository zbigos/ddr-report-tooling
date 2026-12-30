"""One table for all nets of a simulated group, with a row for every receiver."""
from matplotlib.backends.backend_pdf import PdfPages

from ..crosstalk import Victim
from ..settings import Settings
from ..style import page, save, table

PER_PAGE = 30


def add(pdf: PdfPages, victims: list[Victim], settings: Settings, incomplete: bool) -> None:
    good = sum(v.ok(settings) for v in victims)
    ranked = sorted(((v, seen) for v in victims for seen in v.receivers), key=lambda one: -one[1].sampling_mv)
    for start in range(0, len(ranked), PER_PAGE):
        fig = page(f"Crosstalk · {victims[0].group}, {victims[0].scenario}", f"driven by {', '.join(sorted({v.drive for v in victims}))}   ·   "
                   f"at most {settings.crosstalk_mv:g} mV while sampling   ·   noisy above {settings.crosstalk_peak_mv:g} mV peak to peak   ·   "
                   f"{victims[0].edge_ps:.0f} ps edges", f"{good} / {len(victims)} pass", "incomplete, see the first page" if incomplete else "",
                   False if good < len(victims) else None if incomplete or any(v.noisy(settings) for v in victims) else True)
        rows = []
        for v, seen in ranked[start:start + PER_PAGE]:
            worst = next(iter(seen.noise), "")
            rows.append([v.name, seen.at, f"{seen.swing_mv:.0f}", f"{seen.sampling_mv:.1f}", f"{100 * seen.sampling_mv / seen.swing_mv:.1f} %",
                         f"{seen.peak_to_peak_mv:.0f}", worst, f"{abs(seen.noise[worst]).max() * 1e3:.1f}" if worst else "",
                         f"{seen.eye.high_mv:.0f} / {seen.eye.low_mv:.0f}", f"{v.need_mv:g}",
                         f"{seen.eye.width_ps:.0f} of {seen.eye.ui_ps:.0f}", v.result(seen, settings)])
        table(fig, 0.06, 0.87, 0.88, [("Net", 1.1, "l"), ("Receiver", 0.8, "l"), ("Swing mV", 0.8, "r"), ("Sampling mV", 1, "r"),
              ("of swing", 0.7, "r"), ("Peak-peak mV", 1, "r"), ("Worst neighbour", 1.2, "l"), ("alone mV", 0.8, "r"),
              ("Eye above / below mV", 1.7, "r"), ("needs", 0.6, "r"), ("Eye width ps", 1.1, "r"), ("Result", 0.7, "c")], rows)
        save(pdf, fig)
