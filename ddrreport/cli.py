"""Command line. Exit codes, like ballout's and ddrcheck's: 0 = all passed, 1 = something failed or is missing, 2 = no report."""
import argparse
import json
import sys
from pathlib import Path

from . import build, layout, runs, settings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ddrreport", description="Write a PDF about the routing of a DRAM interface. "
                                 "Exit codes: 0 everything passed, 1 something failed or some crosstalk is missing, 2 could not write the report.")
    ap.add_argument("--check", type=Path, action="append", default=[], help="what ddrcheck check -o wrote; can be given more than once")
    ap.add_argument("--runs", type=Path, action="append", default=[],
                    help="kicad-openems work folder or archive; can be given more than once. Needs --settings")
    ap.add_argument("--settings", type=Path, help="speed, supply and limits, see docs/settings.md")
    ap.add_argument("-o", "--out", type=Path, default=Path("report.pdf"), help="the PDF to write (default: %(default)s)")
    ap.add_argument("--json", action="store_true", help="print the results for a script")
    args = ap.parse_args(argv)
    try:
        if not args.check and not args.runs:
            raise ValueError("nothing to report on: give --check, --runs or both")
        if args.runs and not args.settings:
            raise ValueError("--runs needs --settings, see docs/settings.md")
        chosen = settings.load(args.settings) if args.settings else None
        layouts = [found for path in args.check for found in layout.load(path)]
        simulated = [run for path in args.runs for run in runs.load(path)]
        ok, victims, silent, notes = build.write(args.out, layouts, simulated, chosen)
    except (ValueError, OSError) as e:
        print(json.dumps(dict(ok=False, error=str(e))) if args.json else f"error: {e}", file=sys.stdout if args.json else sys.stderr)
        return 2
    if args.json:
        print(json.dumps(dict(ok=bool(ok), complete=not (build.missing(simulated) or build.close_by(simulated)), out=str(args.out), notes=notes, layouts=[
            dict(interface=one.name, ok=one.data["ok"], errors=one.data["errors"], warnings=one.data["warnings"]) for one in layouts],
            nets=[dict(group=v.group, scenario=v.scenario, net=v.name, receiver=seen.at, crosstalk_mv=round(seen.sampling_mv, 2),
                       crosstalk_peak_mv=round(seen.peak_mv, 2), crosstalk_peak_to_peak_mv=round(seen.peak_to_peak_mv, 2),
                       eye_high_mv=round(seen.eye.high_mv, 1), eye_low_mv=round(seen.eye.low_mv, 1), need_mv=v.need_mv,
                       eye_width_ps=round(seen.eye.width_ps, 1), ok=chosen is not None and v.passes(seen, chosen),
                       noisy=chosen is not None and v.result(seen, chosen) == "noisy") for v in victims for seen in v.receivers],
            quiet=[dict(group=one.group, scenario=one.scenario, net=one.net, at=one.at, peak_mv=round(one.peak_mv, 2), limit_mv=one.limit_mv,
                        ok=one.ok) for one in silent]), indent=1))
    else:
        for note in notes:
            print(f"note: {note}")
        print(f"wrote {args.out}: {'incomplete, some crosstalk is missing' if ok is None else 'everything passed' if ok else 'something FAILED'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
