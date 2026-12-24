# Progress and handoff

Use this file as the state record between chats. Update it after each implementation stage. Planned requirements elsewhere are not evidence of completed work.

## Current state

| Field | State |
| --- | --- |
| Last updated | 22 December 2026 |
| Active milestone | Final project |
| Active stage | F5 software audit and handoff complete for the agreed scope. Real-recording evaluation and contribution evidence are pending. |
| Documentation pack | Created |
| Application code | Original audio analysis and saving, both rate estimators, a real Evaluation tab, and a separate Synthetic tab with known rates and seeded noise. |
| Real recordings | No real clips or populated inventory rows at F5. |
| Live demo | [Breathwave](https://breathwave.streamlit.app/) opened without signing in. Both hosted estimators returned 17.9 BPM for the 18 BPM synthetic example. |
| Manual labels | Working recording and annotation CSVs contain headers only. The label protocol is frozen with `f2-baseline-v1`. |
| GUI verification | F5 browser audit checked a generated WAV, a silence error, and all three tabs. Physical microphone capture and audible playback are pending. |
| Verification | Fresh Python 3.12.10 install and launch passed. All 51 tests passed in 31.722 s. Both environments replayed 64 trial rows, 12 summary rows, and the generated-audio tables. |
| Experimental results | Engineering sanity checks only; real-recording evaluation pending |
| Next action | Add the real WAVs and manual references, run Evaluation, and finish the real-results and contributions sections of the report. See docs/17_FINAL_AUDIT.md. |
| Final-project phase | F1–F5 software and handoff are ready. Full acceptance awaits real-data evaluation, device checks, and contribution evidence. |

## Stage tracker

| Stage | Scope | Status | Evidence |
| --- | --- | --- | --- |
| P0 | Read reference documents and inspect workspace | Complete | Context audit below; no implementation started |
| M1 | App shell and audio input | Implemented and verified; physical capture pending | 13 tests pass, HTTP checks pass, browser upload/preparation checked; docs/07_M1_VERIFICATION.md |
| M2 | Filters, envelope, plots | Implemented and verified | 21 tests pass; browser plot screenshots and engineering measurements in docs/08_M2_VERIFICATION.md |
| M3 | Peak estimate and markers | Implemented and verified on engineering inputs | 31 tests pass; known-rate and stress results plus browser screenshots in docs/09_M3_VERIFICATION.md |
| M4 | Pilot support and real-recording checks | Software/preparation complete under revised scope; real-data validation deferred | User authorized recordings later; save control, guide, and worksheet ready; no real pilot results |
| M5 | Midterm checkpoint | Software/demo preparation complete and reverified; overall validation checkpoint partial | Six-slide content, demo runbook, acceptance audit, preserved snapshot; latest 31-test and launch checks pass |
| F1 | ACF and quality | Implemented and verified on engineering inputs | 35 tests pass, browser verified, engineering results below |
| F2 | Labels, metrics, frozen protocol | Implemented and verified with test fixtures | CSV validation, both rate scores, peak-event metrics, and baseline `f2-baseline-v1` |
| F3 | Method comparison and SNR study | Implemented and verified on test fixtures. Real-data study pending. | 48 tests pass, browser tab verified, deterministic SNR trials and exports checked |
| F4 | Optional synthetic mode | Implemented and verified | Separate tab with known rates, noise, double-burst example, four plots, and WAV download |
| F5 | Final audit and report | Software audit and handoff complete. Real results deferred. | Clean-environment launch, 51 tests, deterministic replay, report draft, demo notes and final audit |

## Context audit on 24 November 2026

- Read README.md and docs/00_START_HERE.md through docs/06_PROGRESS_AND_HANDOFF.md.
- Inspected the workspace inventory: reference documents, header-only CSV templates, and the reference ZIP are present. No application code, requirements file, real recordings, or measured results are present.
- Checked for AGENTS.md in the project and its parent directories; none were found.
- Confirmed that the immediate milestone is the midterm prototype, with sequential stages M1 through M5. Final-project features remain deferred.
- M1 scope: create requirements and a simple Streamlit GUI for WAV upload, microphone recording, playback, metadata, and an Analyze action; add audio validation, mono conversion, DC removal, and resampling to 16000 Hz. Filtering, envelope extraction, and rate estimation start in later stages.
- No dependencies were installed, application code written, or runtime checks performed during P0.
- Next authorized step: wait for the user's M1 instruction, as specified by Prompt 0.

## Actual configuration

Shared AUDIO_CONFIG in dsp.py implements a 16000 Hz processing rate, minimum 8000 Hz source rate, 30 to 120 second duration, 50 MiB upload limit, and 0.000001 RMS silence guard. The reader accepts mono or stereo WAV-family files and retains the original decoded amplitudes. Channel averaging and DC removal precede polyphase FIR resampling.

M2 adds the 100–2000 Hz audio band-pass and 0.1–0.8 Hz envelope band-pass, both Butterworth design N=2 using SOS forward-backward filtering. Each band-pass is fourth order per pass with effective response order eight. RMS uses 250 ms windows and a 50 ms hop, center timestamps, and a 20 Hz envelope rate. The full clip is filtered before a mask selects frame centers in [5 seconds, duration minus 5 seconds). Spectrogram display uses 512-sample Hann windows with 256-sample overlap.

M3 adds find_peaks on the central filtered envelope with a default prominence fraction of 0.15 and minimum spacing of 1.25 seconds (25 samples). At least three markers are required; BPM is 60/median(intervals). Flat RMS, negligible rhythm variation, too few markers, or an out-of-range result produce unavailable BPM. Available results are provisional. The flat-envelope fraction is 0.01; interval CV above 0.2 adds a warning. Per-run configuration, marker times/prominences, intervals, and interval variability are retained.

F1 uses the strongest positive peak of the normalized, mean-removed envelope ACF at 1.25–10 s. Quality uses three periods, ACF thresholds of 0.3 and 0.5, method-difference thresholds of 2 and 4 BPM, interval CV of 0.2, and a possible clipping threshold of 1% of PCM samples at or above 0.99 full scale. The [blueprint](01_PROJECT_BLUEPRINT.md#signal-quality-indicator) records how the rules combine. F2 froze these defaults and the [label protocol](04_FINAL_EVALUATION_PLAN.md#f2-label-protocol) in [the final evaluation snapshot](final-evaluation-config.json).

Tested environment: Windows, Python 3.12.10, Streamlit 1.67.0, NumPy 2.5.5, SciPy 1.18.1, Matplotlib 3.11.2, and SoundFile 0.14.0. A project-local .venv is installed; py launcher discovery failed, so Python 3.12 was invoked using its existing executable path during setup.

When code exists, record: audio band and N; filtering procedure; processing sample rate; RMS window/hop; envelope band and N; analysis margins; peak rules; ACF rules; quality thresholds; tested versions; configuration snapshot path; freeze date.

## M1 update on 24 November 2026

- Implemented: app.py, dsp.py, requirements.txt, .streamlit/config.toml, .gitignore, tests/test_audio.py, and tests/test_app.py. Updated README launch/use instructions and synchronized the input limits in the blueprint.
- Checks: Python syntax compilation passed; unittest discover ran 13 tests successfully; pip check found no broken requirements; local health endpoint and app root both returned HTTP 200.
- Browser evidence: a generated 30-second, 44100 Hz WAV uploaded, displayed correct metadata, loaded in the audio player with no media error, and prepared successfully at 16000 Hz mono. Switching to Record audio cleared the old result and showed the Record control.
- GUI screenshots: docs/screenshots/m1-upload-prepared.png and docs/screenshots/m1-recording-mode.png. The uploaded tone is an engineering fixture, not breathing data.
- Environment note: restricted-shell runtime checks stalled and the loopback request was denied. Those runs were interrupted. Dependency installation, successful tests, and local server checks ran with approved execution outside that restriction. No app logic was changed to bypass the restriction.
- Pending manual checks: actual browser microphone permission/capture, audible speaker playback, and real breathing clips. A staged WAV verified the recording-widget code path, not microphone hardware.
- Student contributions: none inferred or entered. Implementation assistance and automated checks do not establish either member's individual contribution.
- Next stage: M2 only. Filtering, plots, envelope extraction, peak BPM, ACF, quality scoring, and noise experiments remain unimplemented.

## M2 update on 25 November 2026

- Implemented: bandpass_filter, rms_envelope, and analyze_audio in dsp.py; waveform, spectrogram, and RMS/rhythm displays in app.py; shared M2 configuration; stale-analysis clearing; flat-envelope warnings.
- Tests: 21 unittest cases passed in 27.590 seconds after correcting the GUI test's image-element lookup. Syntax checks and pip check passed. The health endpoint returned HTTP 200 with body ok.
- Engineering checks: 0.2, 0.3, and 0.4 Hz amplitude modulation of a 700 Hz carrier survived the WAV pipeline. Correlations with the expected rhythm were 0.999939, 0.999945, and 0.999962. Test-only spectral checks found the same known frequencies. No rate estimator was added to the app.
- Timing: a 60-second case produces 1196 RMS frames, from 0.125 to 59.875 seconds; 1000 frame centers lie in the central 5–55 second interval. The full filtered audio and envelope remain available for display.
- Browser verification: uploaded the generated 60-second, 44100 Hz .cache/m2-am-engineering.wav; confirmed successful analysis, the 5–55 second interval, three plot figures, their axes/units, the 700 Hz spectrogram carrier, and aligned raw RMS/filtered rhythm. Saved screenshots under docs/screenshots/m2-*.png.
- Files: tests/test_processing.py adds eight engineering tests. README and blueprint reflect implemented behavior. Details and numerical results are in docs/08_M2_VERIFICATION.md.
- Pending: real breathing recordings, microphone hardware capture, audible playback, and pilot-based filter validation. No performance conclusions or individual student contributions were invented.
- Next authorized stage: M3 only. No peak detection, candidate count, BPM, ACF, final quality score, or noise experiment is implemented.

## M3 update on 27 November 2026

- Implemented: detect_cycles in dsp.py, provisional/unavailable BPM fields, candidate marker times and properties, intervals and variability, GUI rate/count/duration summary, prominence tuning with stale-result clearing, and marker overlays on the RMS/rhythm plots.
- Checks: 31 tests passed in 15.754 seconds; syntax compilation and pip check passed. Local health and root endpoints both returned HTTP 200.
- Known-rate engineering results: 12 BPM returned 12.00 with 10 markers; 18 BPM returned 17.910448 with 15 markers; 24 BPM returned 24.00 with 20 markers. Absolute errors were 0, 0.089552, and 0 BPM, within the planned 2 BPM sanity threshold.
- Failure cases: constant-carrier audio returned unavailable with zero candidates; silence was rejected with a readable input message. Two markers and out-of-range interval cases return no BPM. A two-burst stress pattern with a 12 BPM full-pattern rate returned 24 BPM, confirming an unresolved harmonic/double-counting limitation. No automatic halving was applied.
- Browser check: uploaded .cache/m3-known-18bpm-engineering.wav, a generated 60-second PCM WAV. Verified 17.9 provisional BPM, 15 candidates, a 50-second analyzed interval, warnings, and aligned marker overlays. Screenshots: docs/screenshots/m3-rate-summary.png and docs/screenshots/m3-cycle-markers.png.
- Documentation: README, blueprint, and docs/09_M3_VERIFICATION.md describe current settings, checks, and limitations. No real breathing clips were found outside the ignored engineering cache; real-data validation remains pending.
- Next stage: M4 only. Obtain 2–3 real recordings and manual full-cycle references, inspect duplicate/missed events, and make evidence-based pilot fixes. The midterm checkpoint is not complete yet; M4 and M5 remain.

## M4 update on 27 November 2026

- Data audit: no real WAV/FLAC/MP3/M4A clips or populated manual-reference files were found in the project. The user confirmed that no recordings or manual counts/timestamps are available elsewhere. Generated .cache fixtures remain engineering inputs, not pilot data.
- Implemented collection support: app.py now offers Save original WAV for both uploaded and recorded inputs, using the original audio bytes and a downloadable WAV filename. Files are not automatically written into the project; save and rename each take into data/pilot.
- Prepared: data/pilot/README.md, docs/10_M4_PILOT_GUIDE.md, and docs/11_M4_PILOT_WORKSHEET.md. They define collection, common analysis intervals, manual timestamp/count references, rate error, duplicate/missed-cycle review, documented tuning, and demo selection. Worksheet records are empty.
- Verification: six GUI tests passed in 15.323 seconds, including saving after analysis without losing its rate. Python syntax compilation passed. Actual browser download completion, physical capture, and audible playback remain manual checks. The DSP code was unchanged; the 31-case M3 baseline remains the latest full-suite result.
- Pilot outcome: no real-recording estimates, manual reference rates, errors, inspected cycles, accepted tuning decisions, reliable demo clip, or difficult real example can be reported yet. Existing filter and detection defaults remain unchanged; no individual student contributions were invented.
- Status: M4 partial. Real-data completion requires at least two real clips with manual references and documented app results/observations. The midterm checkpoint remains incomplete.
- Next action: collect 2–3 recordings using Save original WAV and fill the pilot worksheet, then resume M4. No M5 presentation or final-project features were added.

## M5 update on 27 November 2026

- Scope revision: the user explicitly requested completing M5 now and provisioning real recordings later. M5 packaging is complete; M4 real-recording work remains deferred and the overall midterm validation checkpoint remains partial. Missing data was not treated as permission to invent results.
- Prepared: six-slide Markdown presentation with speaker notes and actual M2/M3 screenshots; demo runbook with generated-input sequence, fallback, device checks, and deferred-M4 resume prompt; item-by-item acceptance audit; tools/prepare_midterm_demo.py; six generated WAVs in data/midterm_engineering; docs/midterm-engineering-snapshot.json with actual settings/results. WAVs are ignored by Git and can be regenerated. The script preserves the original snapshot on reruns and writes current results into latest-run.json.
- Checks: all 31 existing tests passed in 16.231 seconds; app.py/dsp.py compilation and pip check passed. The local launch succeeded; health and home page returned HTTP 200. The audit server was stopped. A restricted test attempt stalled and was interrupted; the successful run used the approved execution context from earlier stages.
- Generated-file outputs: 12, 18, 24 BPM returned 12.00, 17.910448, 24.00; the 12 BPM full-pattern double-burst stress returned 24.00; constant carrier unavailable; silence rejected. These are engineering checks only. No real results, manual labels, noise experiments, or ACF comparisons were created.
- Baseline DSP and GUI code unchanged in M5. No new browser capture was performed; existing screenshots retain their M2/M3 provenance. Microphone hardware capture, audible playback, browser download completion, real-data pilot, and actual individual contributions remain pending.
- Next action: present/rehearse the documented prototype; use the deferred-M4 resume prompt when recordings become available. Stop at the midterm. Do not start F1 until explicitly instructed.

## M4 scope closure on 27 November 2026

- User instruction: complete the work possible now and supply recordings later. M4 software/preparation is complete under this revised scope; this supersedes the earlier partial stage label, without completing its real-data acceptance items.
- Ready now: original-WAV saving, recording/labeling instructions, an empty pilot worksheet, the pilot folder, engineering verification, and the deferred-validation resume prompt in docs/13_MIDTERM_DEMO.md. M5 presentation/demo packaging already exists.
- Deferred: provide 2–3 real WAVs with manual full-cycle references, compare the current baseline over the same interval, inspect duplicate/missed cycles, and document actual results and any supported fixes. Update the worksheet, presentation, and acceptance audit when that evidence exists.
- No source code or DSP defaults changed during this scope update; no tests were rerun for documentation-only changes. The existing verification records retain their dates and limits. The overall validation checkpoint remains partial, and final-project implementation remains unstarted.

## M5 confirmation after M4 scope closure on 27 November 2026

- User instruction: implement M5 now, retaining the agreed deferral of real recordings. Inspected the existing M5 materials and acceptance checklist; the six-slide content, demo runbook, screenshots, baseline snapshot, and continuation prompt are already present and consistent with implemented features.
- Full suite: 31 tests passed in 15.850 seconds, including six GUI tests. Dependency checks found no broken requirements; compilation of app.py, dsp.py, and tools/prepare_midterm_demo.py passed.
- Regenerated the six explicitly labeled engineering WAVs and compared latest-run.json against the original milestone snapshot: all settings and results match. The original snapshot's SHA-256 remained unchanged. Clean 12/18/24 BPM inputs return 12.00/17.910448/24.00; the double-burst failure remains 12-to-24 BPM, constant carrier unavailable, silence rejected.
- Launch verification: the documented project environment started Streamlit at 127.0.0.1:8501; health returned HTTP 200 with body ok and the home page returned HTTP 200. The owned server was stopped after checking. A status-check command needed a variable-name correction; the app did not require a fix.
- Visually reviewed the saved M3 rate-summary and cycle-marker screenshots. They remain readable and retain their original generated-input provenance; no new browser or physical-device verification is claimed. All 65 local links across 19 Markdown files resolve.
- Scope outcome: M5 software/demo preparation is complete. Source code and DSP settings did not need changes. Real-data pilot results, physical microphone capture, audible playback, browser download completion, and individual contribution entries remain deferred or manual. The overall validation checkpoint stays partial. Rehearse using docs/13_MIDTERM_DEMO.md; resume its deferred-M4 prompt when recordings arrive. Stop here before F1.

## Pre-final review on 21 December 2026

- The midterm prototype launches and passes all 31 tests, and the six engineering cases reproduce the saved milestone results. The browser showed 17.9 BPM, 15 candidate markers, a 50-second analyzed interval, and all three figures for the generated 18 BPM input.
- Browser WAV download and re-upload are verified. The downloaded WAV matched the uploaded bytes. The browser loaded the audio without a media error. Actual microphone capture and audible playback on the intended device still need a live check.
- No real clips or populated reference, results, or contribution rows were found. The remaining pilot work includes manual references, app-versus-reference errors, and real-cycle inspection for duplicate or missed markers. Full acceptance remains partial. The pre-final review did not start F1. See [the evidence and remaining checks](14_M5_AUDIT.md#pre-final-review-21-december-2026).

## F1 implementation on 21 December 2026

- Added independent envelope autocorrelation with lags, strength, and BPM. The GUI shows both rates, their absolute difference, the selected lag and plot, and a heuristic quality rating with an explanation. Original peak results match the six saved M5 cases.
- All 35 tests passed in 32.783 seconds. Python compilation and dependency checks passed. In the local browser the generated 18 BPM WAV showed 17.9 BPM for both methods, a 0.0 BPM difference, a 3.35-second selected lag with peak 0.93, High quality, and four plot figures.

| Generated engineering case | Peak BPM | ACF BPM | Selected lag (s) | ACF peak | Quality |
| --- | ---: | ---: | ---: | ---: | --- |
| 12 BPM | 12.00 | 12.00 | 5.00 | 0.901 | High |
| 18 BPM | 17.91 | 17.91 | 3.35 | 0.931 | High |
| 24 BPM | 24.00 | 24.00 | 2.50 | 0.951 | High |
| Double burst with a 12 BPM full pattern | 24.00 | 24.00 | 2.50 | 0.907 | High |
| Constant carrier | Unavailable | Unavailable | — | — | Low |
| Silence | Unavailable | Unavailable | — | — | Low, rejected as insufficient sound |
| White noise, seed 0 | 32.43 | 6.03 | 9.95 | 0.230 | Low |

The double-burst case shows that agreement and strong periodicity can describe the wrong cycle. The white-noise case has no known periodic rate. Its candidate values remain visible with a Low rating. A short, slow generated case returned 7.59 BPM from ACF while the peak method was unavailable. A clipped PCM case returned two close estimates and received Low quality.

Real recordings and manual counts are deferred as requested. The midterm reference files still hold the historical milestone, and labeled evaluation begins in F2.

## F2 implementation on 21 December 2026

- `evaluation.py` loads and validates the working recording and annotation tables. It keeps cohort labels, checks paths and shared intervals, and supports manual references from consistent full-cycle timestamps or timed counts. The `evaluation.py` command validated zero recording rows and zero annotation rows, as expected while collection is deferred.
- `score_recording` takes one frozen analysis and produces a row for each method. `summarize_rates` reports MAE, valid-estimate coverage, their denominators, and paired MAE for a single cohort and condition. An absent estimate stays blank. A run with no predicted peaks has zero event recall and F1 when a complete scorable reference series exists. An input failure preserves both method rows and leaves event scores blank.
- Peak event scoring uses burst maxima and inclusive ±0.5 s one-to-one matching. It maximizes match count and then minimizes total absolute timing error. Onset-only or uncertain timestamp series can support rate comparisons when full cycles are clear. Their peak-event metrics stay blank. ACF receives rate metrics because its output is a period instead of an event sequence.
- The frozen configuration is `f2-baseline-v1`. The test suite checks agreement with the running DSP defaults and verifies that scoring rejects a changed prominence setting or an incompatible analysis window. The full suite passed **43 tests in 33.523 seconds**. Eight F2 tests cover CSV validation, interval edges, duplicate predictions, match tie-breaking, missing estimates, ambiguous and onset-only labels, denominator handling, and scoring the actual DSP output. Python compilation and the dependency check passed.
- Next stage is F3. The real recordings, manual counts, and real-data comparison remain deferred. No real error or SNR result has been entered.

## F3 implementation on 21 December 2026

- Added the **Evaluation** tab. It loads real WAV selections from the recording inventory, keeps development and evaluation runs separate, shows original and added-noise results, and offers trial CSV, summary CSV, chart PNG, and run settings JSON downloads.
- The frozen DSP and label settings remain the F2 baseline. The noise schedule now records five levels, 20, 10, 5, 0, and −5 dB, with seeds 11, 22, and 33. The runner adds scaled float noise to the DC-removed source-rate mono audio, verifies achieved SNR on the declared interval, and processes each mixture once through the F1 pipeline. Both methods share that signal. Original rows keep blank SNR and seed fields.
- The summary averages errors within recordings and then weights recordings equally. It includes coverage over attempted trials, error denominators, and paired MAE over trials with both rates and a reference. Missing files and zero-power inputs keep their result rows and reasons. One run uses one recording role and source type.
- All 48 tests passed in 43.312 seconds. The generated stereo WAV produced 32 method rows across one original and 15 noisy signals, with identical results on rerun apart from the run ID. Every measured SNR matched its target within tolerance. Tests also checked the missing-file and zero-power exports, equal-weight aggregation, paired denominators, and results tables, plot, and download controls. The local Evaluation tab showed the empty real dataset in the browser. Dependency and compilation checks passed.
- The real inventory and label table still contain zero data rows. The recorded trial checks are engineering tests. Real comparison tables and error-versus-SNR conclusions are pending until the labeled WAVs are supplied. The [study workflow](04_FINAL_EVALUATION_PLAN.md#run-and-save-the-study) records how to run and save results then. Work stops at F3 pending the next instruction.

## F4 implementation on 21 December 2026

- Added the **Synthetic** tab with known rate, clip duration, single- and double-burst patterns, and optional −5 to 30 dB white noise with a fixed seed of 11. It shows both provisional rates and their errors, quality, four diagnostic figures, and an audio player and synthetic WAV download.
- `synthetic.py` generates an amplitude-modulated 700 Hz tone as a mono FLOAT WAV. The generated bytes go through the same loader, preprocessing, filters, and estimators as uploaded audio. Synthetic results use their own session state. The frozen real evaluation settings and inventory are preserved.
- For full 60-second clean single-burst test clips at 12, 18, and 24 BPM, both methods returned 12.00, 17.91, and 24.00 BPM. The clean double-burst 12 BPM clip returned 24.00 BPM from both methods and High quality. A 45-second single-burst example at 18 BPM and −5 dB also returned 17.91 BPM from both methods. These are controlled demonstration cases.
- All 51 tests passed in 64.794 seconds. Tests verified deterministic WAV bytes, achieved SNR using decoded samples, output labels and plots, and stale-result clearing. Browser verification showed 17.9 BPM from both methods for the default clean sample with audio loaded and four plots, then showed 10.0 dB achieved for the noisy run. Python compilation and dependency checks passed.
- Real recordings and counts are still deferred. The validator reports zero recording and annotation rows. The real-data method comparison and SNR conclusions stay pending. F5 is the next stage.

## F5 implementation and audit on 21–22 December 2026

- Prepared the [report draft](15_FINAL_REPORT_DRAFT.md), [demo and viva notes](16_FINAL_DEMO.md), and [final audit](17_FINAL_AUDIT.md). The report includes the two Butterworth designs and the computed combined response, both independent methods, the quality heuristic, and the full reference and added-noise protocol.
- The repeatable engineering audit saved 64 trial rows and 12 summary rows, two charts, the manifest, and linked report tables under `docs/final-audit`. Both the original and fresh environments reproduced the exports and tables from the saved fixture, settings, and seed definitions. The original generated clips yielded 17.91 BPM for 18 BPM single-burst modulation and 24 BPM for the 12 BPM double-burst pattern. Those cases contain zero participants.
- In the browser, the uploaded 18 BPM clip produced 17.9 from both estimators and a 3.35 s ACF lag. The silence example gave an input error and cleared the old result. The Evaluation tab showed no real recordings, and the Synthetic controls opened. The MAE and coverage figure now distinguishes overlapping curves.
- Fresh install from `requirements.txt` on Windows and Python 3.12.10 resolved Streamlit 1.68.0, NumPy 2.5.5, SciPy 1.18.1, Matplotlib 3.11.2, and SoundFile 0.14.0. Dependency checks, local HTTP launch checks, and all 51 tests passed. The test suite took 31.722 seconds in that environment. See the final audit for commands and evidence.
- The working recording, annotation, and contribution tables are still empty. The frozen real-study configuration and original midterm snapshot remain preserved. The final real-recording comparisons, device audio checks, and actual individual contributions remain open as agreed.

## Stage update template

Copy this section for each completed or attempted stage:
- Date and stage:
- Implemented files and behavior:
- Commands or checks actually run:
- Measured outputs and evidence paths:
- Manual checks completed:
- Pending checks or missing data:
- Design changes and reason:
- Actual member contributions:
- Next authorized stage:

Use Complete, Partial, Pending, or Failed with a reason. An implemented microphone widget is not the same as verified capture. A result table template is not an experiment.

## Midterm snapshot

- Checkpoint status: M5 preparation COMPLETE under revised scope; overall validation checkpoint PARTIAL; see docs/14_M5_AUDIT.md for all acceptance statuses.
- Launch command: `.\.venv\Scripts\python.exe -m streamlit run app.py` from the project root. Existing Windows Python 3.12.10 environment and library versions above verified; health/root HTTP 200.
- Demo inputs: generated 12/18/24 BPM, double-burst, constant-carrier, and silence WAVs in data/midterm_engineering. No real demo recording selected. Regenerate using tools/prepare_midterm_demo.py.
- Actual filter/envelope/detection settings: docs/midterm-engineering-snapshot.json; no M5 change or final-evaluation freeze.
- Pilot reference/output table: pending; empty worksheet remains docs/11_M4_PILOT_WORKSHEET.md. Generated-signal results are separately labeled in the snapshot and presentation.
- Screenshots: docs/screenshots/m3-rate-summary.png, m3-cycle-markers.png, m2-waveforms.png, m2-spectrogram.png; actual M2/M3 browser runs on generated inputs.
- Known limitations: possible inhale/exhale double counting, unresolved harmonic stress failure, initial filter/margin choices, no real-data accuracy established, no ACF/quality/SNR evaluation yet.
- Unverified acceptance items: physical microphone capture, audible playback, actual downloaded-file round trip, real references/outputs and cycle inspection, individual contribution log.
- Presentation content: docs/12_MIDTERM_PRESENTATION.md. Demo and later-recording procedure: docs/13_MIDTERM_DEMO.md.
- User instruction to continue to final project: none; remain stopped at midterm.

Do not remove this snapshot during session 2.

## Final evaluation snapshot

To be filled during F2 to F5:
- Development and evaluation recording IDs:
- Reference label protocol and matching tolerance:
- Frozen configuration path:
- Seeds and SNR levels:
- Per-trial results and summaries:
- MAE and coverage denominators:
- Exclusions and failed estimates:
- Reproduction command:
- Report and contribution records:

## Open matters

- Confirm the actual final submission date. The old pasted deadline and the working midterm date differ.
- Collect real audio and manual labels.
- Verify microphone capture on the intended demo machine.
- Inspect whether inhale/exhale bursts cause duplicate cycle detections.
- Validate starting filter and peak settings on development recordings.
