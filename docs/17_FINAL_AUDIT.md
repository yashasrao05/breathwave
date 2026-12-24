# F5 final audit and handoff

**Software and handoff scope.** The app and the reproducible generated-audio audit are ready. Project acceptance remains partial until the real-recording study, demo-device audio checks, and individual contribution record are complete.

## Checks on 21–22 December 2026

- The final browser audit exercised all three tabs. The generated 18 BPM WAV returned 17.9 BPM for both methods with a 3.35-second ACF lag. A silent WAV displayed a Low-quality error and cleared the previous result. Evaluation showed that the real inventory was empty.
- Created a fresh Windows venv with Python 3.12.10, installed `requirements.txt`, and ran `pip check`. The clean install resolved Streamlit 1.68.0, NumPy 2.5.5, SciPy 1.18.1, Matplotlib 3.11.2, and SoundFile 0.14.0. The local app root and health endpoint both returned HTTP 200. The app server was stopped after checking.
- In the fresh environment, **51 tests passed in 31.722 seconds** and the replay reproduced **64 engineering trial rows and 12 summary rows** plus the report tables. The exports were generated in the project environment with Streamlit 1.67.0 and the same listed DSP package versions. Both environments reproduced the saved results.
- Adjusted the SNR chart to use distinct markers and line styles so both estimates are visible when the curves coincide. Exported the actual combined filter responses with frequency and magnitude units.

| Requirement | Status | Evidence or follow-up |
| --- | --- | --- |
| Browser GUI with upload, recording controls, playback, and WAV saving | Implemented | Upload and WAV round trip were checked earlier in the browser. Staged microphone inputs are covered by the GUI tests. |
| Waveforms, spectrogram, RMS and filtered envelope, candidate events, and ACF plot | Verified on generated audio | Browser and GUI tests show all four plot figures. The report includes the actual forward-backward filter response. |
| Peak BPM, independent ACF BPM, and signal quality | Verified on engineering cases | Clean known-rate tests, missing-estimate checks, and the double-burst example. |
| Quantitative comparison and added-noise workflow | Implemented and replayable | The generated audit includes trial and summary exports, saved configuration, report tables, and a chart. |
| Real-recording pilot, quantitative method comparison, and error versus SNR | Pending | The recording and annotation CSVs have no data rows. Collect original WAVs and references, run Evaluation, and use the matching CSVs and chart in the report. |
| Live microphone and audible playback | Pending on intended hardware | Record a take and confirm capture, sound, and save/re-upload on the machine used for the demonstration. |
| Real individual contribution summary | Pending | The contribution log has no verified entries. Each member adds the work they personally performed. |
| Midterm record | Preserved | The earlier presentation, audit, screenshots, and settings snapshot remain available. [M5 audit](14_M5_AUDIT.md) |

## User-supplied recording and upload check

The user reported a local record-and-upload test. The supplied PDF shows Analyze in upload mode with `P1_take1.wav`, its audio player, and the analysis plots. Reprocessing the matching local WAV reproduced the displayed result.

| Check | Observed |
| --- | --- |
| Input | 32.7 s, 16 kHz, mono |
| Analyzed window | 5.00–27.70 s |
| Peak estimate | 30.4 BPM from 11 candidate markers |
| Autocorrelation estimate | 23.1 BPM, selected lag 2.60 s |
| Quality | Low, with a 7.3 BPM difference between methods |

This is an upload and analysis check. The PDF shows the player but cannot establish that playback was audible. The recording inventory still has no measurement rows or manual reference counts, so the test does not establish the clip's true rate or either method's error.

## Saved deliverables

- [Report draft](15_FINAL_REPORT_DRAFT.md) covers the DSP design, methods, quality rules, evaluation protocol and limitations.
- [Demo and viva notes](16_FINAL_DEMO.md) give a sequence that works now and the changes to make when real results arrive.
- [Generated-audio tables](final-audit/engineering-tables.md) are traceable to the [trial CSV](final-audit/engineering-trials.csv) and [summary CSV](final-audit/engineering-summary.csv). The [manifest](final-audit/engineering-manifest.json) records the generator inputs, fixed seeds, DSP values, and versions.
- The two figures are the [forward-backward filter response](final-audit/filter-response.png) and the [generated-audio SNR and coverage chart](final-audit/engineering-snr.png).

## Cloud deployment

The live app opened in a signed-out browser. On the hosted Synthetic tab, both methods displayed 17.9 BPM for the default 18 BPM example. The hosted Evaluation tab showed an empty real-recording inventory. Use the live link for the demo and the local app for the real-recording study. [Breathwave on Streamlit Community Cloud](https://breathwave.streamlit.app/)

## Reproduce the engineering check

From the repository root, use the installed project environment.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe evaluation.py
.\.venv\Scripts\python.exe tools/final_audit.py --verify docs/final-audit
```

The replay reads the saved manifest, regenerates two temporary WAVs, runs the frozen study, and compares the trial and summary rows. Numeric metrics use a tolerance of 1e-9. It checks the report tables at their published precision. The per-run identifier is newly generated. Use `tools/final_audit.py --output .cache/f5-audit` to create a separate set of engineering exports.

## Close the remaining evidence

1. Add development and held-out real WAVs and independent counts or timestamps using the [evaluation protocol](04_FINAL_EVALUATION_PLAN.md#f2-label-protocol). Compare at least two pilot clips with manual references and inspect a real recording for double counting or missed cycles.
2. Use the **Evaluation** recording set for held-out clips. Keep the source files, trial CSV, summary CSV, chart and settings from the same run. Use the observed original comparison, MAE, coverage, and supported peak-event metrics to finish the real-results section of the report.
3. Verify the microphone workflow and audible playback on the final demo machine. Fill the [contribution log](templates/contributions.csv) with actual tasks and evidence, then update the contribution section of the report.

Use this prompt in a new chat after collection.

> Resume the real-recording study from the F5 audit. The WAV paths and manual references are available. Validate them, run the frozen comparison, and update the report and handoff with the actual exports.
