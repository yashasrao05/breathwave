# Final demo and viva notes

Use the [README launch instructions](../README.md#run-locally) and open the three tabs before presenting. The sequence below works with the current empty real-recording inventory.

## Five-minute software demo

1. **Show the input path.** In Analyze, upload the generated 18 BPM WAV from the [midterm inputs](13_MIDTERM_DEMO.md) or download the clean 18 BPM WAV from Synthetic. Point out the duration, sample rate, player, and **Save original WAV**. Run the analysis. On the verified generated sample, both methods display approximately 17.9 BPM.
2. **Explain the two filters.** The acoustic 100–2,000 Hz band applies to audio. The 0.1–0.8 Hz band applies to the 20 Hz RMS envelope. Show the waveform, spectrogram, envelope and candidate markers. Explain why the app uses the central part of a completed clip.
3. **Compare the methods.** Peak BPM comes from a median interval. ACF BPM comes from the lag of a positive autocorrelation maximum. Use the ACF plot to show the 3.35-second lag for the clean example. Show how both methods agree under the quality rule.
4. **Show a difficult case.** In Synthetic, choose **Double burst per cycle**, 12 BPM, 60 seconds, no added noise. Both estimators can report 24 BPM because the stronger acoustic pattern repeats twice per full cycle. Explain why High quality can coexist with the wrong rate. A silent WAV demonstrates the unavailable-input path if there is time.
5. **Show Evaluation.** Explain how it compares original recordings with five levels of added white noise and displays error alongside valid-estimate coverage. With the inventory empty, show the pending message. Use the [generated engineering chart and tables](final-audit/engineering-tables.md) to illustrate the output structure and identify the two signals as generated.

For a live microphone demonstration, first confirm capture and audible playback on the intended machine. Keep the generated WAV available as a fallback. The local browser audit exercised playback loading. It could not establish how the sound comes through the intended speakers or microphone.

## When real recordings arrive

Fill the [recording table](../data/recordings.csv) and [annotation table](../data/annotations.csv) using the [labeling protocol](04_FINAL_EVALUATION_PLAN.md#f2-label-protocol). Record manual counts before comparing them with the predicted markers. Select the held-out clips in **Evaluation** and run the sweep. Save the four downloads from the same run. Confirm that the report tables use those exports and show how many clips and trials provided usable estimates. For the live demo, choose one representative real clip with a known reference and have a difficult case available to explain the limits.

## Viva points

- Be ready to explain how a 250 ms RMS window with a 50 ms hop gives 20 envelope samples per second.
- The Butterworth design parameter N=2 gives a fourth-order band-pass per pass. Forward-backward filtering gives zero phase and squares the single-pass magnitude response.
- The peak and ACF methods share the same envelope and can follow the same wrong harmonic. A high quality rating describes the evidence for a repeating rhythm.
- The SNR experiment scales added noise relative to the source recording. The source may already contain background noise.
- MAE scores the estimates that can be compared with a reference. Coverage shows how often a result was available. Both numbers are needed.
- For individual questions, each member should show one task they performed, a check they ran, and the corresponding result. Use the [verified contribution log](templates/contributions.csv) once it is filled.
