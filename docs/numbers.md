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

`check.json` and `run.json` both hold the checksum of the board file. If they differ, the cover says so.

## What is done with it

**Matching** pages repeat what `ddrcheck` measured. Nothing is worked out again.

**Response.** A run of kicad-openEMS-tools has one driver switched with a short pulse. The voltage at every pad, divided by the
voltage behind the driver's resistance, both as spectra, is the transfer function between them. The model is linear, so this
also gives the response to an edge from 0 to `vddq` with the rise time `edge_ps`.

**Crosstalk** of a net is what the other nets of its group add at its receiver. Their responses are added as absolute values,
which means that each neighbour switches in the direction that hurts most, all at the same time. With several receivers the
worst one counts. A pair counts as P minus N.

**Eye.** Random bits on the net, and different random bits on every neighbour, all with the same clock. VREF is half of the net's
own swing. `Eye above / below` is the lowest one above VREF and the highest zero below it at the best time to sample, and the
width is how long both stay outside `vih_ac_mv`. For a pair, the thresholds count twice.

**Receivers** are the parts on the net that do not drive and that have an input capacitance in the simulation. Terminations have
none.

**Not included:** jitter, supply noise, ringing from the package, the setup and hold times of the DRAM, and nets that were not in
the simulated group. A passed eye is no timing budget.
