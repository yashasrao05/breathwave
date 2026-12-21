# Contactless respiration-rate estimation from audio using DSP

## Abstract

This project implements a Streamlit app that estimates breathing rate from a completed microphone recording. An acoustic band-pass filter isolates part of the recorded sound, and a short-time RMS envelope describes how the sound level changes. A peak interval method and an autocorrelation method independently estimate repetition rate from the same filtered envelope. The GUI shows the intermediate signals, candidate events, estimates, and a heuristic quality rating. It also supports a controlled added-noise comparison and a generated-audio demo. Verification on generated signals shows that the implementation reproduces known rhythms and can detect a stronger second harmonic instead of the intended full cycle. The real-recording evaluation and individual contribution statements are pending. This is an educational demonstration.

## System and signal processing

The Analyze tab accepts mono or stereo WAV-family audio from upload or browser recording. Supported clips are 30–120 seconds, with a sample rate of at least 8,000 Hz and a maximum file size of 50 MiB. The original bytes are available for playback and saving. Analysis averages the channels, removes the mean, checks for silence, and uses polyphase FIR resampling to prepare a 16,000 Hz mono signal. The pipeline retains the decoded amplitudes for quality checks.

| Operation | Setting | Purpose |
| --- | --- | --- |
| Acoustic band-pass | 100–2,000 Hz at 16,000 Hz sampling | Reduce low-frequency rumble and higher-frequency components before envelope extraction. |
| Short-time RMS | 250 ms window and 50 ms hop | Measure sound level over 4,000 samples at a time, yielding an envelope at 20 Hz. |
| Envelope band-pass | 0.1–0.8 Hz at 20 Hz sampling | Limit the rhythm search to a band corresponding to 6–48 BPM. |
| Central interval | First and last 5 s excluded | Reduce the effect of recording boundaries. Both filters still process the full clip. |

For each acoustic frame, RMS is the square root of the mean of the squared filtered samples. Frame times mark window centers. The envelope band-pass produces a signed rhythm signal around zero. This separation lets the app search for changes in sound level over seconds while preserving the audible signal for the waveform and spectrogram. The spectrogram uses 512-sample Hann windows with 256-sample overlap and displays power spectral density in dB relative to one input unit squared per Hz.

Both band-passes are Butterworth IIR filters, chosen for a flat passband and a compact design. Each call to `butter` uses design parameter `N=2` and returns two second-order sections for a fourth-order band-pass per pass. `sosfiltfilt` applies the filter forward and backward on the completed signal, giving zero phase and an effective order of eight for each band-pass. Its magnitude response is the single-pass magnitude squared. A single-pass −3.01 dB cutoff therefore becomes about −6.02 dB in the combined response. The settings define the project search range. [SciPy Butterworth design](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.butter.html) and [SciPy forward-backward filtering](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.filtfilt.html)

![Combined magnitude responses of the acoustic and envelope band-pass filters](final-audit/filter-response.png)

## Rate estimators and signal quality

**Peak intervals.** Candidate envelope peaks must be at least 1.25 seconds apart. The default prominence threshold is 0.15 times the central rhythm's 95th-to-5th percentile span. With at least three peaks, the estimate is 60 divided by the median interval in seconds. The median limits the influence of an unusually long interval. The app keeps candidate timestamps and marks them on the envelope. Flat envelopes, insufficient markers, and out-of-range rates can produce an unavailable result.

**Autocorrelation.** The app removes the mean of the same central rhythm. At lag k, it sums the products of the overlapping shifted samples and divides by the zero-lag sum of squares. It searches lags from 1.25 to 10 seconds and selects the strongest positive local maximum. The estimate is 60 divided by the chosen lag in seconds. The ACF method chooses its lag independently of the peak estimate and manual reference. Both methods can follow a harmonic when an inhale and an exhale create similar bursts.

**Signal quality.** Low covers unusable sound, an unavailable estimate, fewer than three periods at the chosen lag, ACF peak strength below 0.3, an inter-method difference over 4 BPM, or possible PCM clipping. The clipping check flags a clip when at least 1% of its original PCM samples reach an absolute amplitude of 0.99 or higher. High requires the Low checks to pass, interval coefficient of variation at most 0.2, ACF peak strength of at least 0.5, and a difference at most 2 BPM. Remaining cases with two available estimates are Medium. High means the signals and estimators agree under these rules. The generated double-burst example shows that this can happen even when both estimates double the known rate.

## Evaluation protocol

The planned held-out sample is six takes from two members at three comfortable breathing paces. Development recordings used for tuning or inspecting the prototype form a separate set. At handoff, the real inventory and annotations contain zero data rows. Participant count, room conditions, distance, actual errors, and event outcomes can be reported after the study is run. [Evaluation plan](04_FINAL_EVALUATION_PLAN.md)

The manual reference covers the same central interval as the app, including 5 seconds and excluding duration minus 5 seconds. For N consistent timestamps marking one event per full cycle, reference BPM is `60 × (N − 1) / (last time − first time)`. At least three consecutive marks are required. A timed-count reference is `60 × full cycles / window seconds`. Counts and onset timestamps can support rate comparison. Peak-event scoring uses independently annotated burst maxima comparable to the predicted event, with one-to-one matching within ±0.5 seconds. It maximizes the number of matches and then minimizes timing error. Ambiguous or incomplete event labels leave the event metrics blank. Autocorrelation yields a period and receives rate scores.

Absolute error is the difference in BPM from the reference, without sign. MAE averages available absolute errors, first over available seeds within each recording and then equally across recordings. Coverage divides available estimates by attempted trials. Paired MAE evaluates both methods on the same trials with a manual reference and two available estimates. Peak-event precision, recall, and F1 measure how many candidate peaks correspond to the manual events. Failed or unavailable estimates retain their status and reason in the exports. These denominators matter because a method can have small errors on the subset it estimates successfully.

For each source clip, the study processes the original separately, then mixes white Gaussian noise into the source-rate mono waveform at 20, 10, 5, 0, and −5 dB. The three trial seeds are 11, 22, and 33. The noise is scaled in the central interval using `target noise power = source power / 10^(SNR/10)`, and achieved SNR is measured from the floating-point mixture minus the source before resampling and filtering. Both methods see the same mixture. The specified SNR measures added noise relative to the original recording, whose existing background noise is unknown. [Frozen settings](final-evaluation-config.json)

## Results and limits

The software verification used two generated 60-second clips whose references come from the modulation pattern. Both methods estimated 17.91 BPM for the 18 BPM single-burst clip and 24.00 BPM for the 12 BPM double-burst clip in the original condition. The latter illustrates an error that agreement and high coverage can hide. The complete export contains 64 method rows and 12 summary rows. It is an engineering check of the pipeline and reporting, with two generated signals and zero participants. [Verified tables](final-audit/engineering-tables.md)

![Generated-audio check showing mean absolute error and estimate coverage versus added SNR](final-audit/engineering-snr.png)

Real original-recording comparisons, error versus SNR, and peak-event metrics are pending. Add the measured tables and chart from the final evaluation run here, with the actual number of clips, references, participants, and valid attempts. Discuss missed cycles or separate inhale/exhale markers and the test conditions. Two participants will provide a small exploratory sample. The white-noise sweep evaluates one noise type, and the estimator works on completed clips because it uses forward-backward filtering.

## Contributions and reproducibility

The individual contribution log currently has zero verified entries. Each member should enter the tasks they personally performed, how they checked them, and the corresponding evidence. Assign credit in the submitted report using those entries. The ownership plan provides the original division of work. [Contribution log](templates/contributions.csv) and [viva guide](05_REPORT_AND_VIVA.md)

The [final audit](17_FINAL_AUDIT.md) records setup, tested versions, and outstanding work. The [engineering run manifest](final-audit/engineering-manifest.json) contains the exact DSP settings, seed schedule, package versions, and fixture definitions. Run the replay from the project folder to compare every saved numeric trial and summary result and the report tables.

```powershell
.\.venv\Scripts\python.exe tools/final_audit.py --verify docs/final-audit
```
