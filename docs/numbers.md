# How the numbers are made

## Where the data comes from

| On the page | Read from | Written by | Which has it from |
|---|---|---|---|
| Findings, pass or fail of the layout | `check.json`: `findings`, `ok` | `ddrcheck` | the `.kicad_pcb` and ballout's `pinout.csv` |
| Package delay | `check.json`: `package_ps` | `ddrcheck` | ballout's `delays.csv`, which is Vivado's package export |
| Lengths, vias | `check.json`: `length_mm`, `vias` | `ddrcheck` | the tracks in the `.kicad_pcb` |
| Board delay | `check.json`: `board_ps` | `ddrcheck` | those lengths, and speeds worked out from the board's stackup |
| Skew and its limit | `check.json`: `skew_ps`, `limit_ps` | `ddrcheck` | the delays above; AMD's limits or the user's rules file |
| Maps, `Next to it on`, `for mm`, `Gap mm` | `check.json`: `copper` | `ddrcheck` | the tracks and pads in the `.kicad_pcb`; `ddrreport` measures the gaps |
| Crosstalk, waveforms, eye | `port_ut_N`, `port_it_N`, `run.json` | `kicad-openems` | an openEMS field simulation of the same `.kicad_pcb` |
| Who drives, resistance, capacitance | `run.json`: `ports` | `kicad-openems` | the `loads` in its config, typed in by the user from data sheets |
| Data rate, supply, edge, thresholds, crosstalk limit | `settings.yaml` | the user | the DRAM's data sheet, and the user's own budget |

### Do they belong together?

`check.json` holds the checksum of the board file. `run.json` holds the one of the board that was simulated (`board_sha256`), and
those of later versions of the board for which nothing in the simulated model has changed (`also_boards`). If the board of the
layout check is not among them, the cover names the group.

### Is anything missing?

A result says `INCOMPLETE`, and never `PASS`, if some crosstalk is known to be missing:

- nets of the group that were never driven, because their runs are not finished. DM in a read does not count, nobody drives it;
- other signals close to the group that are not in it. `kicad-openems check` finds them on the current board and notes them in
  `run.json` (`not_simulated`). Say an address trace was moved next to DQ3: the cover names it, with its distance and length.

If such a signal does not matter, put it into `neighbours.ignore` in the config of `kicad-openems` and run its `check` again.

### After a change to the board

So after a change to the board: run `ddrcheck check` and `kicad-openems check` again, both take seconds, and then make the report.
Only groups that `kicad-openems check` calls outdated have to be simulated again. What counts as a change is in
[its docs](https://github.com/zbigos/kicad-openEMS-tools/blob/main/docs/up_to_date.md). Runs in `work/outdated` are never read.

## What is done with it

**Matching** pages repeat what `ddrcheck` measured. Nothing is worked out again.

[An example worked out by hand](textbook.md) shows all of this on numbers that you can check. A test runs it.

**Response.** A run of kicad-openEMS-tools has one driver switched with a short pulse. The voltage at every pad, divided by the
voltage behind the driver's resistance, both as spectra, is the transfer function between them. The model is linear, so this
also gives the response to an edge from 0 to `vddq` with the rise time `edge_ps`. A simulation that stops at 5 GHz cannot carry
edges faster than 177 ps: cutting their spectrum there would make them ring. Then all edges are that slow, and the cover says so.

**Crosstalk** of a net is what the other nets of its group add, at every receiver on its own. A pair counts as P minus N. The black
lines in the chart are the highest and the lowest that all neighbours together can reach at each moment of a bit, with the worst
bits that they could send. That is peak distortion analysis: take the response to a single 1 between zeros, and add up all that is
positive, or all that is negative, over all neighbours and all bits sent so far. Two numbers come from it:

- **While sampling**, judged against `crosstalk_mv`: the furthest from zero within the sampling period, green in the charts. The
  receiver looks half a bit after the net's own edge arrives, give or take `sampling_data_ps` or `sampling_address_ps`. DQS switches
  together with DQ in a read, so there it is around its own edge.
- **Peak to peak**, compared with `crosstalk_peak_mv`: from the lowest to the highest at any moment. If it has settled before the
  receiver looks, it does no harm there, so more is `noisy` and not a FAIL. Overshoot beyond the supplies is not checked.

Address, command and clock change once in a clock, data twice. So for an address, data neighbours have two bits in every one of
its own.

**Quiet nets** are in the simulation, but nobody drives them (`quiet` in the config of `kicad-openems`), such as VREF. Each gets a page
with the same highest and lowest lines at every part that listens, judged at any time against `quiet_mv`. Without a limit there, the page
only shows them.

**Eye.** Random bits on the net, and different random bits on every neighbour, all with the same clock. VREF is half of the net's
own swing. `Eye above / below` is the lowest one above VREF and the highest zero below it within the sampling period, and the
width is how long both stay outside `vih_ac_mv`. For a pair, the thresholds count twice.

**Receivers** are the parts on the net that do not drive and that have an input capacitance in the simulation. Terminations have
none.

**Not included:** jitter, supply noise, ringing from the package, a budget for setup and hold, and nets that were not in
the simulated group. A passed eye is no timing budget.
