"""Put the report together from whatever inputs there are."""
from pathlib import Path

from matplotlib.backends.backend_pdf import PdfPages

from .crosstalk import Victim, victims
from .layout import Layout
from .pages import cover, findings, matching, overview, victim
from .runs import Run
from .settings import Settings
from .style import short


def notes(layouts: list[Layout], runs: list[Run], settings: Settings | None) -> list[str]:
    """Reasons to trust the results less than they look."""
    out = []
    dated = [run for run in runs if run.boards]
    if checked := {layout.data["board_sha256"] for layout in layouts}:
        others = sorted({f"{run.key[0]}, {run.key[1]}" for run in dated if not checked <= run.boards})
        if others:
            out.append(f"These simulations are of another version of the board than the layout check: {'; '.join(others)}. Run "
                       "kicad-openems check on the board: it accepts those that the change does not affect. Repeat the others.")
    elif dated and not frozenset.intersection(*(run.boards for run in dated)):
        out.append("The simulations are of different versions of the board. Run kicad-openems check, and repeat what is outdated.")
    if any("board_sha256" not in run.info for run in runs):
        out.append("Some simulations do not say which board they are of, so this report cannot tell whether they are up to date.")
    if settings:
        limits = [run.info["fmax_ghz"] for run in runs if "fmax_ghz" in run.info]
        needs = 885 / settings.edge_ps                           # GHz, where the spectrum of the edge first reaches zero
        if limits and min(limits) < 0.99 * needs:
            out.append(f"Edges of {settings.edge_ps:g} ps have content up to {needs:.1f} GHz, but the simulations stop at "
                       f"{min(limits):g} GHz. The waveforms are smoother than the real ones.")
    if runs and not layouts:
        out.append("There is no layout check, so address and command signals cannot be told apart. All eyes are at the full data rate, "
                   "which is too strict for address and command.")
    for (group, scenario), nets in missing(runs).items():
        out.append(f"{group}, {scenario}: not all runs are finished. What these nets add to the crosstalk is missing: "
                   f"{', '.join(sorted(map(short, nets)))}.")
    return out


def missing(runs: list[Run]) -> dict[tuple[str, str], set[str]]:
    """Nets that were modelled but that no run drives, by group and scenario."""
    out = {}
    for key in sorted({run.key[:2] for run in runs}):
        members = [run for run in runs if run.key[:2] == key]
        if left := {port["net"] for run in members for port in run.info["ports"]} - {net for run in members for net in run.nets}:
            out[key] = left
    return out


def write(path: Path, layouts: list[Layout], runs: list[Run], settings: Settings | None) \
        -> tuple[bool | None, list[Victim], list[str]]:
    """Returns whether everything passed, the simulated nets, and the notes on the cover.

    Nothing has failed so far, but runs are missing: that is None."""
    judged: list[Victim] = []
    owner: dict[int, Layout | None] = {}
    if settings:
        for key in dict.fromkeys(run.key[:2] for run in runs):
            group = [run for run in runs if run.key[:2] == key]
            layout = next((found for found in layouts if any(found.group(net) for run in group for net in run.nets)), None)
            for one in victims(group, settings, layout):
                owner[id(one)] = layout
                judged.append(one)
    remarks = notes(layouts, runs, settings)
    ok: bool | None = all(layout.data["ok"] for layout in layouts) and (settings is None or all(v.ok(settings) for v in judged))
    left = missing(runs)
    if ok and left:
        ok = None
    path.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(path) as pdf:
        cover.add(pdf, layouts, runs, judged, settings, remarks, set(left), ok)
        for layout in layouts:
            findings.add(pdf, layout)
            matching.add(pdf, layout)
        if settings:
            for key in dict.fromkeys((v.group, v.scenario) for v in judged):
                members = [v for v in judged if (v.group, v.scenario) == key]
                overview.add(pdf, members, settings, key in left)
                for one in members:
                    victim.add(pdf, one, settings, owner[id(one)])
    return ok, judged, remarks
