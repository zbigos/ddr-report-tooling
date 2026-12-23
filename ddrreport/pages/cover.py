"""The first page: what was judged, the results in short, and anything that makes them doubtful."""
import datetime
import textwrap
from collections import defaultdict

from matplotlib.backends.backend_pdf import PdfPages

from ..crosstalk import Victim
from ..layout import Layout
from ..runs import Run
from ..settings import Settings
from ..style import AMBER, GREY, page, passed, save, table


def add(pdf: PdfPages, layouts: list[Layout], runs: list[Run], victims: list[Victim], settings: Settings | None,
        notes: list[str], unfinished: set[tuple[str, str]], ok: bool | None) -> None:
    boards = sorted({layout.data["board"] for layout in layouts} | {run.info["board"] for run in runs if "board" in run.info})
    title = settings.title if settings and settings.title else "DRAM routing"
    fig = page(title, ", ".join(boards) or "board not named", "INCOMPLETE" if ok is None else passed(ok), f"{datetime.date.today():%d %B %Y}", ok)
    top = 0.85
    if layouts:
        fig.text(0.06, top, "Layout", fontsize=12, weight="bold")
        rows = []
        for layout in layouts:
            judged = [s for s in layout.signals if s["skew_ps"] is not None]
            inside = sum(abs(s["skew_ps"]) <= s["limit_ps"] for s in judged)
            rows.append([layout.name, layout.data["type"].upper(), str(len(layout.data["chips"])), str(layout.data["errors"]),
                         str(layout.data["warnings"]), f"{inside} / {len(judged)}", passed(bool(layout.data["ok"]))])
        top = table(fig, 0.06, top - 0.015, 0.88, [("Interface", 2, "l"), ("Type", 1, "l"), ("Chips", 1, "r"), ("Errors", 1, "r"),
                    ("Warnings", 1, "r"), ("Skew within limits", 1.6, "r"), ("Result", 1, "c")], rows) - 0.05
    if settings and victims:
        fig.text(0.06, top, "Simulated crosstalk and eyes", fontsize=12, weight="bold")
        sets: dict[tuple[str, str], list[Victim]] = defaultdict(list)
        for victim in victims:
            sets[victim.group, victim.scenario].append(victim)
        rows = []
        for (group, scenario), members in sets.items():
            noise = max(members, key=lambda v: v.worst_mv)
            eye = min(members, key=lambda v: v.eye.margin_mv - v.need_mv)
            rows.append([group, scenario, str(len(members)), f"{noise.worst_mv:.1f} mV", noise.name,
                         f"{eye.eye.margin_mv - eye.need_mv:+.0f} mV", eye.name,
                         "FAIL" if not all(v.ok(settings) for v in members) else "unfinished" if (group, scenario) in unfinished else "PASS"])
        top = table(fig, 0.06, top - 0.015, 0.88, [("Group", 1.2, "l"), ("Scenario", 1.2, "l"), ("Nets", 0.6, "r"),
                    ("Most crosstalk", 1.2, "r"), ("on", 1.2, "l"), ("Least eye margin", 1.2, "r"), ("on", 1.2, "l"),
                    ("Result", 0.8, "c")], rows) - 0.05
        limits = (f"{settings.rate_mts:g} MT/s, {settings.vddq:g} V, edges of {settings.edge_ps:g} ps (10 to 90 %).  Pass: all neighbours "
                  f"together at most {settings.crosstalk_mv:g} mV, and the eye at least {settings.vih_ac_mv:g} mV on both sides of VREF "
                  "(twice that for pairs).")
        fig.text(0.06, top + 0.02, limits, fontsize=8, color=GREY)
        top -= 0.03
    if notes:
        fig.text(0.06, top, "Read this first", fontsize=12, weight="bold", color=AMBER)
        text = "\n".join(textwrap.fill(note, 140, initial_indent="•  ", subsequent_indent="    ") for note in notes)
        fig.text(0.06, top - 0.015, text, fontsize=8.5, va="top", linespacing=1.5)
    save(pdf, fig)
