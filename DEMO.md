# Breathwave hosted demo

Open [Breathwave on Streamlit Community Cloud](https://breathwave.streamlit.app/). The full walkthrough uses generated audio.

1. In **Synthetic**, generate a clean 60-second single-burst signal at 18 BPM. Show the waveform, spectrogram, breathing envelope, and candidate peaks. To demonstrate upload and playback, download the generated WAV and open it in **Analyze**.
2. Open **Evaluation → Synthetic demo**. Select **18 BPM · Single burst per cycle** and click **Run synthetic SNR sweep**. Both methods estimate 17.91 BPM on the original signal and have 0.09 BPM mean absolute error at each added-noise level.
3. Select **12 BPM · Double burst per cycle** and run the sweep again. Both methods return 24.00 BPM. The envelope repeats twice per full cycle, so the methods agree on the wrong rate.
4. Show the error and coverage chart. The sweep tests the original signal and three trials at each of 20, 10, 5, 0, and −5 dB added SNR. Each method returns all 16 estimates per preset. Coverage measures whether an estimate was returned. Error measures how close it was to the known rate.
5. Show the **trial results CSV**, **summary CSV**, **SNR chart**, and **run settings** downloads.

Describe the hosted results as generated examples. If presenting real-recording results, show the separate pilot results in the report.
