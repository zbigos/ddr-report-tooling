# An example worked out by hand

`tests/test_textbook.py` builds this from made-up simulation files and compares the results with the numbers here.

## The set-up

All lines and drivers are 50 Ω and all receivers terminate in 50 Ω, so nothing reflects and a receiver gets half of 1.35 V: a swing of
**675 mV**. Data runs at 800 MT/s, so a bit lasts 1250 ps. The edges take 100 ps from 10 to 90 % and are half a cosine, which is
169.5 ps from 0 to 100 %. The victim is 200 ps long, so the middle of its edge arrives after 200 + 169.5 / 2 = **285 ps**. The
receiver samples half a bit later, at **910 ps**.

**Neighbour 1** is coupled to the victim. Such a pair carries an even mode, here 210 ps long, and an odd mode of 190 ps. Matched, the
crosstalk at the far end is half of the difference between the two:

    ½ · (even − odd)   largest at   ½ · 675 mV · sin(π · 20 ps / (2 · 169.5 ps)) = 62.2 mV

It is there only while the edge passes, around 285 ps.

**Neighbour 2** is the same, but 10 % of its crosstalk comes back as an echo 1875 ps later. That is one and a half bits: exactly
when the receiver samples the next bit.

## The results

| | By hand | Report |
|---|---|---|
| Highest, both neighbours switching the same way | 2 · 62.2 = 124.4 mV | 122.8 mV |
| Lowest to highest, as they can also both switch the other way | 2 · 124.4 = 248.8 mV | 245.5 mV |
| While sampling: only the echo is left | 0.1 · 62.2 = 6.2 mV | 6.2 mV |
| Eye while sampling: half of the swing without the echo | 337.5 − 6.2 = 331.3 mV | 331.4 mV |

The peak is 1.3 % low, because the simulated pulse has no content above 15 GHz.

A second test takes a response that nobody designed, tries all 32 patterns of five bits one by one, and compares the worst of them
with peak distortion analysis.
