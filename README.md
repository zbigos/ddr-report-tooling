# ddrreport

Writes a PDF about the routing of a DDR3 or DDR4 interface: length matching, layout findings, crosstalk and eye diagrams.

It collects the results of two other tools and does not read the board itself:

- [ddrcheck](https://github.com/zbigos/kicad-inspection-tools) checks the layout: swaps, topology and length matching.
- [kicad-openems](https://github.com/zbigos/kicad-openEMS-tools) simulates groups of nets.

![One net of the example](docs/img/net.png)

*A page from the [example report](examples/two_chips/report.pdf).*

**Jump to:** [quick start](#quick-start) · [pages](#pages) · [settings](docs/settings.md) · [where the data comes from](docs/numbers.md) ·
[from a board to a report](#from-a-board-to-a-report)

## Quick start

Python 3.10 or newer.

```console
$ pip install -e .
$ cd examples/two_chips
$ ddrreport --check check --runs runs --settings settings.yaml -o report.pdf
note: The simulations stop at 5 GHz, too low for edges of 100 ps, so all drivers have edges of 178 ps here. Faster ones would give higher peaks of crosstalk.
wrote report.pdf: something FAILED
```

The example is meant to fail: its board, the one from `ddrcheck`, has two planted faults. `sim.yaml` there is what made `runs`. Give only `--check` or only `--runs` for a report on that part. Both can
be given several times, for example for two memory interfaces.

Exit codes: 0 everything passed, 1 something failed or runs are missing, 2 could not write the report. `--json` prints the results
for a script.

## Pages

| Page | Shows |
|---|---|
| Cover | the results in short, and reasons to doubt them: unfinished runs, or inputs from different versions of the board |
| Layout findings | what `ddrcheck` found, numbered on a map |
| Bus matching | for every byte and the address group, at every chip: lengths, package and board delay, skew |
| Crosstalk | all nets of a simulated group in one table |
| One per net | where its neighbours are close, and at every receiver the crosstalk, the eye and when it samples |

## From a board to a report

```bash
ddrcheck check board.kicad_pcb pinout/ -o check                # pinout/ comes from ballout
kicad-openems run sim.yaml --archive runs                      # hours for a whole interface
ddrreport --check check --runs runs --settings settings.yaml -o report.pdf
```

After a change to the board, repeat only what it affects:

```bash
ddrcheck check board.kicad_pcb pinout/ -o check                # seconds
kicad-openems check sim.yaml                                   # seconds: which simulations still hold?
kicad-openems run sim.yaml --archive runs                      # only those that do not
```

Without that, the cover warns about every simulation of an older board: see [docs/numbers.md](docs/numbers.md#do-they-belong-together).

`--runs` takes the work folder or the archive. A report on a part of the runs is possible at any time; it says `INCOMPLETE`. So does one where another signal
runs close to a simulated group without being part of it.

How the numbers are made is shown on [an example worked out by hand](docs/textbook.md).

Before trusting it, read what is [not included](docs/numbers.md). In short: it is about crosstalk and matching, and not a
timing sign-off.
