# Agent guide

`ddrreport` turns the results of `ddrcheck` (kicad-inspection-tools) and `kicad-openems` (kicad-openEMS-tools) into a PDF.

## Making a report

1. Run `ddrcheck check ... -o check` on the current board. Fix or explain its errors first: simulating a broken layout is a waste.
2. Simulate with `kicad-openems`; its own `AGENTS.md` says how. If there are runs already, start with `kicad-openems check`: runs
   that a change of the board does not affect need no repeating.
3. Write the settings (`docs/settings.md`). Thresholds come from the DRAM's data sheet and the crosstalk limit from the user. Never
   make them up, and never loosen them to get a pass.
4. Run `ddrreport ... --json`. Tell the user every entry in `notes`, and which nets are not `ok`.
5. Look at the pages before handing over (`pdftoppm -r 90 -png report.pdf page`).

`INCOMPLETE` means that crosstalk is missing even from the nets that show a result: some nets were never driven, or another signal runs
close to the group and is not in it. The notes say which. Only the user can decide that such a signal does not matter.

## The code

In `ddrreport/`:

| File | Holds |
|---|---|
| `cli.py`, `build.py` | the command; which pages there are, and the notes on the cover |
| `layout.py`, `runs.py`, `settings.py` | the three inputs |
| `response.py`, `eye.py`, `crosstalk.py` | from pulses to steps, eyes and results |
| `quiet.py` | nets that nobody drives, such as VREF |
| `coupling.py` | where two nets run next to each other |
| `style.py` | page, header, table and colours |
| `pages/` | one module for every kind of page |

- The formats of the inputs are described in the other repos: `docs/output.md` in each. If a page needs something that is not
  there, add it there; do not read the board here.
- `layout.py` and `runs.py` refuse formats they do not know. Runs from before `format` existed still load.
- Pages only draw. Anything that is a result belongs in `crosstalk.py` or `ddrcheck`, where a test can see it.
- `tests/test_textbook.py` checks the whole chain against [an example worked out by hand](docs/textbook.md). Before changing how a number
  is made, work out there what it has to be. Never loosen it to get a pass.
- `tests/helpers.py` makes runs with a known swing, delay and crosstalk. A new number needs a test against such a run.
- No Python file over 350 lines, tests and examples included: `tests/test_file_length.py` and CI fail on it; aim for 250. `mypy --strict ddrreport` has to pass. Run `pytest` before committing.
- After changing a page, make the example report again and look at it, and redraw `docs/img/net.png`.
