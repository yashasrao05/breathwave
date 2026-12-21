# Final evaluation plan

Compare peak detection and autocorrelation quantitatively on a small real-recording pilot, then measure how controlled added noise affects both methods. Keep the configuration fixed during testing and report failed estimates.

## Dataset and development split

Target 6 evaluation clips: 2 participants at 3 comfortable breathing paces, preferably about 60 seconds per clip. Use the 2 or 3 midterm development clips separately where possible. Record new evaluation takes after tuning. If any development clips are reused, label those results as development or descriptive results and state the overlap.

Do not infer achieved BPM from the requested pace. Derive the reference from manual full-cycle labels. These recordings are a small convenience sample of two participants; noise realizations do not increase participant count.

Preserve original files and document the analyzed time interval. Use the common central interval for both methods and the reference. Keep an inventory in recordings.csv and annotations in annotations.csv, using the supplied schemas.

## F2 label protocol

The evaluation baseline is `f2-baseline-v1`, saved on 21 December 2026 with the F1 DSP settings and the label protocol. Scoring checks that a run used those settings and the declared interval. If pilot evidence later supports a change, record a new configuration ID before running the evaluation and retain this snapshot. [Frozen configuration](final-evaluation-config.json)

1. Add a row per original WAV in [recordings.csv](../data/recordings.csv). Use unique IDs and paths. Mark the earlier pilot takes `development` and held-out takes `evaluation`. Set `source_type` to `real` for participant recordings.
2. Record times in seconds from the original WAV start. The scoring window includes 5.00 s and excludes `duration_s - 5.00` s. Write the duration and interval to at least millisecond precision. The validator allows 0.001 s for rounding or resampling. For a 60 s clip, use `[5, 55)`.
3. For `event_timestamps`, put one event per full cycle in [annotations.csv](../data/annotations.csv) before viewing predicted peaks. Use one event type for the clip and positive increasing indices. At least three consecutive events in the interval are needed for a timestamp-based BPM. If a gap is known, preserve it in the indices and use a reliable timed count if available.
4. For `timed_count`, count full cycles over the entire declared window and enter both the positive whole-cycle count and that window's duration. Example arithmetic for a 60 s clip with 15 complete cycles in its 50 s window gives `60 × 15 ÷ 50 = 18 BPM`. Leave both fields blank while waiting for the reference.
5. Enter `false` for `event_labels_scorable` when you have only a timed count or no comparable burst-maximum series. With `inhale_start`, consistent full-cycle timestamps may still support BPM. Mark individual uncertain burst maxima `scorable=false`. The scorer leaves peak-event metrics blank for a clip with an uncertain in-window burst maximum or gaps in its event series. This avoids counting peaks in incompletely labeled regions as false positives. Use timestamps for rate only if full-cycle counting is still reliable.
6. Run `python evaluation.py` in the project environment to validate the two CSVs. This checks inventory and event fields. The F3 Evaluation tab reads the WAVs and produces per-trial results. The working CSVs currently have headers only.

## Reference events and rate

The default timestamp event for event-scoring is cycle_burst_maximum: the amplitude maximum of the dominant inhale-related burst, identified once per full inhale-exhale cycle from replay and the unfiltered RMS display. Use a partner's full-cycle notes when helpful. The labeler should not see automatic peak markers while assigning reference events.

If inhale and exhale cannot be distinguished reliably, mark event labels unscorable and explain why. Do not force an event F1 result. A clear manual cycle count can still support a descriptive rate comparison when its interval is documented.

Use at least three reference events within the common interval. Reference BPM = 60 times (K minus 1) divided by the difference between the last and first reference event times. This is an average cycle rate, while the peak estimator uses a median interval; irregular breathing can make the statistics differ.

Inhale-onset timestamps may be retained for rate evaluation, but do not score them directly against envelope maxima. Reference labels are manual audio-based measurements, not a physiological gold standard.

## Event matching

Declare a tolerance of plus or minus 0.5 seconds before final testing. This is a project choice that must be stated in the report.

Match only scorable cycle_burst_maximum labels to predicted cycle peaks. Use one-to-one matching that maximizes the number of matches within tolerance and then minimizes total timing error. With regular, well-separated events this can be implemented clearly; confirm duplicate detections cannot match the same reference event.

- TP: matched reference-prediction pairs.
- FP: unmatched predicted markers.
- FN: unmatched scorable reference markers.
- Precision = TP / (TP + FP).
- Recall = TP / (TP + FN).
- F1 = 2 TP / (2 TP + FP + FN).

With valid reference events and zero predictions, set recall and F1 to zero; precision is undefined and should be blank with a reason. With no scorable reference labels, mark event metrics unavailable. Missing labels are not zero detection accuracy.

Autocorrelation provides a period estimate, not cycle timestamps, so assign event precision/recall/F1 only to peak detection.

## Rate metrics

For each valid method estimate, absolute error = abs(estimated BPM minus reference BPM). MAE is the mean absolute error across the stated set of recordings.

Report:
- number of recordings and valid manual references;
- each method's MAE on its valid estimates;
- each method's valid-estimate coverage: valid estimates divided by eligible recordings or trials;
- paired MAE comparison on clips/trials where both methods return a valid estimate;
- individual clip results, including failures.

F2 coverage counts available estimates over all attempted clips in one cohort and condition. MAE uses only clips with both a manual reference and a numeric method estimate. Paired MAE uses the same clips for both methods and requires a reference and two estimates. An empty denominator leaves the corresponding metric blank. `summarize_rates` expects both method rows for every attempted clip and rejects combining development, evaluation, real, and synthetic groups in one summary.

An unavailable estimate has a blank BPM and error plus a status/reason. Do not substitute zero BPM or silently remove the row. Always state the denominator of MAE and coverage. Error among only surviving estimates can improve while the method is failing more often.

For event metrics, provide per-clip values and optionally pooled TP/FP/FN totals for each condition. State which aggregation is used; do not average counts and call them pooled metrics.

## Added noise

Evaluate the original-recording condition separately, then add white Gaussian noise at SNR values 20, 10, 5, 0, and minus 5 dB.

Use seeds 11, 22, and 33. The app combines each seed with the recording ID to create an independent deterministic PCG64 sequence per clip and seed. It reuses each sequence across SNR levels by scaling it, and analyzes the same mixture once for both estimators. Levels, seeds, and achieved SNR tolerance are in the [frozen settings](final-evaluation-config.json).

Mix noise into mono, DC-removed source audio at its source sample rate before resampling and filtering. Calculate reference signal power over the central evaluation interval and scale the noise using that same interval:

- Ps = mean(source samples squared).
- Pn = mean(noise samples squared).
- target noise power = Ps / (10 raised to SNR_dB / 10).
- scale factor = sqrt(target noise power / Pn).
- mixture = source + scale factor times noise.

The runner rejects zero or nonfinite power and verifies achieved SNR within 0.000001 dB. It measures the added component as the floating-point mixture minus the source over the same interval, before resampling and filtering. The mixture goes directly into DSP as floating-point samples, preserving samples above full scale. The original WAV stays available for playback.

Real recordings already contain unknown noise. Therefore this is added-noise SNR relative to the original recording, not a known true clean-breathing SNR. White-noise results also do not establish robustness to speech, fan noise, or microphone handling.

## Trial counts and reproducibility

With 6 eligible evaluation clips:
- Original condition: 6 clips processed by both methods.
- Added-noise conditions: 6 clips times 5 SNRs times 3 seeds = 90 mixtures.
- Two estimators produce 180 noisy method-result rows, plus 12 original-condition rows.

These are planned counts. Actual counts must reflect the available data and exclusions. Preserve all attempted trials and reasons for ineligibility.

Save the configuration snapshot, source recording IDs, analysis intervals, seeds, package versions, per-trial rows, summaries, and figures. Per-trial rows should include both the target and achieved added-noise SNR. The original condition has no seed and no numeric added-noise SNR; do not encode it as 0 dB.

## Run and save the study

Open the Streamlit **Evaluation** tab. Select the real **Evaluation** recording set and choose the held-out clips, then click **Run original and noise sweep**. The **Development** recording set runs independently for pilot checks. Synthetic entries stay out of the real-recording tab. Each selected clip produces 32 method rows from one original and 15 noisy signals.

The result view shows original rates and errors, the added-SNR MAE and coverage chart, and a condition table with trial and recording denominators. Open **Attempted trials and event scores** to inspect individual estimates, peak-event scores, and failure reasons. Download the trial CSV, summary CSV, chart PNG, and settings JSON together. They share a run ID. The settings JSON records recording IDs, analysis intervals, seeds, DSP settings, and actual package versions.

## Aggregation and figures

For each method and SNR, average errors over valid seeds within each recording, then summarize across recordings with equal recording weight. Report the count of valid trials and recordings. Coverage is available estimates divided by selected attempts for that method and condition. Failed reads and unusable signals stay visible in this denominator with a reason. Paired MAE uses trials with a manual reference and an available estimate from both methods.

Produce:
1. An original-recording table with reference and both estimates/errors.
2. A method summary table with MAE, coverage, and denominators.
3. An MAE-versus-added-noise-SNR plot with one line per method.
4. A coverage-versus-SNR plot or accompanying table.
5. Peak-event metrics where labels support them.

Show the original-condition baseline separately or as clearly labeled horizontal reference lines. Do not pretend it is another finite-SNR point. With this small pilot, per-recording values or ranges are more useful than claims of population-level statistical significance.

## Synthetic mode

The **Synthetic** tab generates a 700 Hz carrier with amplitude modulation at a known rate of 6–48 BPM. For the double-burst pattern, the full pattern repeats at the selected BPM and the stronger amplitude component repeats twice per cycle. The tab shows the known rate, both estimates and their absolute errors, quality, and the signal plots.

Optional white noise uses seed 11 and a target from −5 to 30 dB. The achieved SNR is measured after forming the float mixture, over the central interval. The generator applies common gain if playback needs headroom. The same generated FLOAT WAV is decoded, analyzed, played, and offered for download. The Synthetic tab does not add entries to the real dataset or evaluation summaries. Use its examples to demonstrate estimator behavior. Real-recording performance still requires the study above.

## Evaluation completion

The study is complete only when actual recordings, manual references, the frozen protocol, all attempted result rows, and reproducible summaries exist. Implementing the sweep button does not complete the experiment.
