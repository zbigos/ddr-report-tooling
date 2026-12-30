# Settings

A YAML file for `--settings`. It is needed for simulations; for a layout check alone it is not, but it can give the title.
Unknown keys are errors.

| Key | Default | Meaning |
|---|---|---|
| `vddq` | required | supply of the drivers, V |
| `rate_mts` | required | data rate, MT/s. Address and command are sampled once in a clock, so their bits are taken twice as long |
| `vih_ac_mv` | required | how far a signal has to be from VREF when it is sampled, mV. From the DRAM's data sheet, for its speed grade |
| `vih_dc_mv` | required | the DC threshold, mV. Only drawn in the eye |
| `crosstalk_mv` | required | most that all neighbours together may add while the receiver samples, mV. More is a FAIL. Your own budget, no standard gives it; 50 to 75 is common |
| `crosstalk_peak_mv` | required | most that they may move the net at any time, mV from peak to peak. More is `noisy`, a warning. 100 to 150 is common |
| `sampling_data_ps` | required | how long before and after the strobe data has to be still, ps. At least the longer one of setup and hold, tDS and tDH, of the DRAM's data sheet |
| `sampling_address_ps` | required | the same around the clock for address and command, tIS and tIH |
| `edge_ps` | 100 | rise time of the drivers, 10 to 90 %. Shorter means more crosstalk. If the simulations stop too early for it, a slower one is used and the cover says so |
| `bits` | 3000 | random bits in each eye |
| `quiet_mv` | none | for nets that the simulations only listen to: `{CH0_VREF: 13.5}`. The most that all others may move it, in either direction, mV. JEDEC allows 1 % of the supply for VREF |
| `title` | `DRAM routing` | on the cover |

`vih_ac_mv` and `vih_dc_mv` belong to the DRAM. For reads they are used for the FPGA too, so look at its data sheet if it needs
more.
