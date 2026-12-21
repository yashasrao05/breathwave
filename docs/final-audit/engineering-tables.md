# Generated-audio verification tables

Two generated 60-second clips. The known references come from the generator. Real-recording results are pending.

| Original generated clip | Known BPM | Peak BPM | Peak error | ACF BPM | ACF error |
| --- | ---: | ---: | ---: | ---: | ---: |
| audit-single-18 | 18.00 | 17.91 | 0.09 | 17.91 | 0.09 |
| audit-double-12 | 12.00 | 24.00 | 12.00 | 24.00 | 12.00 |

| Condition | Method | MAE (BPM) | Valid / attempted | Paired MAE (BPM) |
| --- | --- | ---: | ---: | ---: |
| Original | Peak | 6.04 | 2 / 2 | 6.04 |
| Original | ACF | 6.04 | 2 / 2 | 6.04 |
| 20 dB added SNR | Peak | 6.04 | 6 / 6 | 6.04 |
| 20 dB added SNR | ACF | 6.04 | 6 / 6 | 6.04 |
| 10 dB added SNR | Peak | 6.04 | 6 / 6 | 6.04 |
| 10 dB added SNR | ACF | 6.04 | 6 / 6 | 6.04 |
| 5 dB added SNR | Peak | 6.04 | 6 / 6 | 6.04 |
| 5 dB added SNR | ACF | 6.04 | 6 / 6 | 6.04 |
| 0 dB added SNR | Peak | 6.04 | 6 / 6 | 6.04 |
| 0 dB added SNR | ACF | 6.04 | 6 / 6 | 6.04 |
| -5 dB added SNR | Peak | 6.04 | 6 / 6 | 6.04 |
| -5 dB added SNR | ACF | 6.04 | 6 / 6 | 6.04 |

Source exports are [trial CSV](engineering-trials.csv) and [summary CSV](engineering-summary.csv).
The [run settings](engineering-manifest.json) include the fixture definitions and environment.
