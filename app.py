"""Streamlit GUI for peak-based and autocorrelation breathing-rate estimates."""

from hashlib import sha256

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
from scipy.signal import spectrogram

from dsp import AUDIO_CONFIG, InsufficientSignalError, analyze_audio, prepare_audio, read_wav
from evaluation_view import show_evaluation
from synthetic import CARRIER_HZ, SNR_RANGE_DB, SYNTHETIC_SEED, make_synthetic_wav


def draw_waveform(axis, samples, sample_rate, title, color):
    """Keep min/max amplitudes in display bins; never downsample analysis audio."""
    bin_size = max(1, int(np.ceil(len(samples) / 3000)))
    starts = np.arange(0, len(samples), bin_size)
    lower = np.minimum.reduceat(samples, starts)
    upper = np.maximum.reduceat(samples, starts)
    times = (starts + np.minimum(bin_size, len(samples) - starts) / 2) / sample_rate
    axis.fill_between(times, lower, upper, color=color, alpha=0.75)
    axis.set(title=title, ylabel="Amplitude (input units)", xlim=(0, len(samples) / sample_rate))
    axis.grid(alpha=0.2)


def show_signal_plots(recording, prepared, analysis, *, prefix=""):
    """Render acoustic and rhythm plots with separate frequency interpretations."""
    config = analysis["config"]
    audio_band = f"{config['audio_band_hz'][0]:g}–{config['audio_band_hz'][1]:g} Hz"
    envelope_band = f"{config['envelope_band_hz'][0]:g}–{config['envelope_band_hz'][1]:g} Hz"
    start, end = analysis["analysis_start_s"], analysis["analysis_end_s"]
    duration = prepared["duration_s"]
    st.caption(
        f"Cycle-analysis interval: {start:.2f}–{end:.2f} s ({end - start:.2f} s). "
        "Gray margins are excluded from cycle detection; the full clip was filtered first."
    )
    with st.expander("Filter and envelope settings"):
        st.write(
            f"Audio band: {config['audio_band_hz'][0]:g}–{config['audio_band_hz'][1]:g} Hz. "
            f"Envelope band: {config['envelope_band_hz'][0]:g}–{config['envelope_band_hz'][1]:g} Hz."
        )
        st.write(
            f"RMS window: {config['rms_window_s'] * 1000:g} ms; "
            f"hop: {config['rms_hop_s'] * 1000:g} ms; "
            f"envelope sample rate: {analysis['envelope_sample_rate']:g} Hz."
        )
        st.write(
            f"Both bands use Butterworth IIR, design N={config['filter_design_order']}, "
            f"SOS, forward-backward filtering: order {2 * config['filter_design_order']} per pass, "
            f"effective response order {4 * config['filter_design_order']}."
        )
        st.write(
            "The audio band contains audible sound. The much slower envelope band follows "
            "changes in sound energy. The envelope cutoffs define a search range of "
            f"{60 * config['envelope_band_hz'][0]:g}–{60 * config['envelope_band_hz'][1]:g} BPM. "
            "These cutoffs are starting choices for pilot testing."
        )

    st.subheader(f"{prefix}Original and filtered waveforms")
    figure, axes = plt.subplots(2, 1, figsize=(9, 4.8), sharex=True, layout="constrained")
    draw_waveform(axes[0], recording["original_audio"].mean(axis=1), recording["source_sample_rate"],
                  "Original waveform (mono channel average)", "#52667a")
    draw_waveform(axes[1], analysis["filtered_audio"], analysis["sample_rate"],
                  f"Audio after {audio_band} band-pass", "#0f766e")
    axes[1].set_xlabel("Time (s)")
    for axis in axes:
        axis.axvspan(0, start, color="gray", alpha=0.12)
        axis.axvspan(end, duration, color="gray", alpha=0.12)
    st.pyplot(figure)
    plt.close(figure)

    st.subheader(f"{prefix}Audio spectrogram")
    frequencies, times, power = spectrogram(
        prepared["audio"], fs=prepared["sample_rate"], window="hann",
        nperseg=512, noverlap=256, detrend=False, scaling="density", mode="psd"
    )
    power_db = 10 * np.log10(np.maximum(power, 1e-20))
    figure, axis = plt.subplots(figsize=(9, 3.5), layout="constrained")
    image = axis.pcolormesh(times, frequencies, power_db, shading="auto", cmap="magma",
                            vmin=float(power_db.max()) - 80, vmax=float(power_db.max()), rasterized=True)
    axis.set(title="Input audio spectrum before band-pass (16 kHz mono)",
             xlabel="Time (s)", ylabel="Acoustic frequency (Hz)", xlim=(0, duration))
    figure.colorbar(image, ax=axis, label="PSD (dB re 1 unit²/Hz)")
    st.pyplot(figure)
    plt.close(figure)
    st.caption("The spectrogram uses DC-removed, resampled audio before the analysis band-pass.")

    st.subheader(f"{prefix}RMS envelope and filtered rhythm")
    figure, axes = plt.subplots(2, 1, figsize=(9, 4.8), sharex=True, layout="constrained")
    axes[0].plot(analysis["envelope_time_s"], analysis["rms"], color="#52667a", linewidth=1.2)
    axes[0].set(title="Short-time RMS of filtered audio", ylabel="RMS (input units)")
    axes[1].plot(analysis["envelope_time_s"], analysis["rhythm"], color="#0f766e", linewidth=1.3)
    axes[1].axhline(0, color="gray", linewidth=0.5)
    axes[1].set(title=f"Filtered envelope ({envelope_band})", xlabel="Time (s)", ylabel="Amplitude (input units)")
    peaks = analysis["peak_indices"]
    if len(peaks):
        for axis, values in zip(axes, (analysis["rms"], analysis["rhythm"])):
            axis.scatter(analysis["peak_times_s"], values[peaks], color="#c2410c", s=24,
                         label="Candidate cycle", zorder=3)
        axes[1].legend(loc="upper right", fontsize=8)
    for axis in axes:
        axis.set_xlim(0, duration)
        axis.axvspan(0, start, color="gray", alpha=0.12)
        axis.axvspan(end, duration, color="gray", alpha=0.12)
        axis.grid(alpha=0.2)
    st.pyplot(figure)
    plt.close(figure)
    st.caption(
        "Markers are detected on the signed filtered envelope and projected onto RMS for comparison. "
        "They are candidate events, not verified full breathing cycles."
    )


def show_rate_summary(analysis, *, prefix=""):
    """Compare the provisional rates and explain the quality rating."""
    st.subheader(f"{prefix}Candidate breathing rate")
    peak_bpm, acf_bpm = analysis["peak_bpm"], analysis["acf_bpm"]
    peak_column, acf_column, quality_column = st.columns(3)
    peak_column.metric("Peak BPM (provisional)", "Unavailable" if peak_bpm is None else f"{peak_bpm:.1f}")
    acf_column.metric("ACF BPM (provisional)", "Unavailable" if acf_bpm is None else f"{acf_bpm:.1f}")
    quality_column.metric("Signal quality", analysis["quality_level"])
    difference = analysis["method_difference_bpm"]
    count_column, duration_column, difference_column = st.columns(3)
    count_column.metric("Candidate markers", analysis["candidate_count"])
    duration_column.metric("Analyzed duration", f"{analysis['analysis_end_s'] - analysis['analysis_start_s']:.1f} s")
    difference_column.metric("Rate difference", "Unavailable" if difference is None else f"{difference:.1f} BPM")
    st.write(analysis["quality_reason"])
    st.caption("Signal quality uses heuristic rules. Both methods can agree on the same harmonic and still miscount full breaths.")
    if peak_bpm is None:
        st.warning(f"Peak detection: {analysis['rate_reason']}")
    if acf_bpm is None:
        st.warning(f"Autocorrelation: {analysis['acf_reason']}")
    else:
        st.caption(f"Selected ACF lag: {analysis['acf_lag_s']:.2f} s. "
                   f"Normalized peak: {analysis['acf_strength']:.2f}. "
                   f"Periods in window: {analysis['acf_periods']:.1f}.")
    if peak_bpm is not None:
        st.caption("Inhalation and exhalation can create separate peaks. Compare markers with full breathing cycles.")
    with st.expander("Cycle detection details"):
        st.write(f"Status: {analysis['rate_status']}")
        st.write(analysis["rate_reason"])
        st.write(f"Minimum marker spacing: {analysis['min_peak_spacing_s']:g} seconds")
        st.write(f"Prominence fraction: {analysis['config']['peak_prominence_fraction']:.2f}")
        if analysis["prominence_threshold"] is not None:
            st.write(f"Actual prominence threshold: {analysis['prominence_threshold']:.6g} input units")
        if analysis["interval_cv"] is not None:
            st.write(f"Median candidate interval: {np.median(analysis['intervals_s']):.3f} seconds")
            st.write(f"Interval coefficient of variation: {analysis['interval_cv']:.3f}")
        if analysis["candidate_count"]:
            st.write("Candidate times (s): " + ", ".join(f"{time:.3f}" for time in analysis["peak_times_s"]))


def show_autocorrelation(analysis, *, prefix=""):
    """Plot lag against normalized correlation and mark the selected peak."""
    st.subheader(f"{prefix}Envelope autocorrelation (ACF)")
    lags, values = analysis["acf_lags_s"], analysis["acf_values"]
    if not lags.size:
        st.caption(analysis["acf_reason"])
        return

    low_hz, high_hz = analysis["config"]["envelope_band_hz"]
    figure, axis = plt.subplots(figsize=(9, 3.2), layout="constrained")
    axis.axvspan(1 / high_hz, 1 / low_hz, color="#0f766e", alpha=0.1, label="Lag search range")
    axis.axhline(0, color="gray", linewidth=0.7)
    axis.plot(lags, values, color="#0f766e", linewidth=1.5)
    lag = analysis["acf_lag_s"]
    if lag is not None:
        axis.scatter(lag, analysis["acf_strength"], color="#c2410c", zorder=3, label=f"Selected lag: {lag:.2f} s")
    axis.set(xlabel="Lag (s)", ylabel="Normalized autocorrelation", xlim=(0, lags[-1]), ylim=(-1.05, 1.05))
    axis.grid(alpha=0.2)
    axis.legend(loc="lower right", fontsize=8)
    st.pyplot(figure)
    plt.close(figure)
    st.caption("The ACF compares the central filtered envelope with shifted copies of itself. BPM is 60 divided by the selected lag in seconds.")


def show_analysis():
    st.write("Record or upload a breathing sample to begin.")
    st.info("Compare provisional breathing rates from peak detection and autocorrelation. Check candidate markers against full breathing cycles.")

    with st.expander("Recording tips and supported files"):
        st.write(
            "Use a quiet room and keep your microphone position steady. "
            "Record 30 to 120 seconds of comfortable breathing; aim for about 60 seconds. "
            "Avoid talking or touching the microphone during the recording."
        )
        st.write("Supported: mono or stereo WAV, at least 8000 Hz, up to 50 MB.")
        st.caption("Educational demonstration only. Not a medical diagnostic tool.")

    input_method = st.radio("Audio source", ["Upload WAV", "Record audio"], horizontal=True)
    if input_method == "Upload WAV":
        uploaded = st.file_uploader("Choose a breathing recording", type=["wav"], key="uploaded_audio")
    else:
        st.caption("Allow microphone access if your browser asks, then stop recording when finished.")
        uploaded = st.audio_input("Record a breathing sample", key="recorded_audio")

    with st.expander("Detection settings"):
        prominence_fraction = st.slider(
            "Peak prominence fraction", min_value=0.05, max_value=0.80,
            value=AUDIO_CONFIG["peak_prominence_fraction"], step=0.05, key="prominence_fraction",
            help="Fraction of the filtered envelope's 95th-to-5th percentile span. Larger values reject weaker peaks."
        )
        st.caption("Changing this setting clears the previous result. Click Analyze audio to run again.")

    audio_bytes = uploaded.getvalue() if uploaded is not None else None
    token = (input_method, sha256(audio_bytes).hexdigest(), prominence_fraction) if audio_bytes else None
    if st.session_state.get("audio_token") != token:
        st.session_state["audio_token"] = token
        st.session_state.pop("prepared_audio", None)
        st.session_state.pop("analysis", None)

    if uploaded is None:
        st.button("Analyze audio", disabled=True)
        st.caption("Your recording will appear here with playback and file details.")
        return

    try:
        recording = read_wav(audio_bytes)
    except ValueError as error:
        st.session_state.pop("prepared_audio", None)
        st.session_state.pop("analysis", None)
        st.error(str(error))
        st.button("Analyze audio", disabled=True)
        return

    st.subheader("Your recording")
    st.caption(uploaded.name)
    st.audio(audio_bytes, format="audio/wav")
    st.download_button(
        "Save original WAV", data=audio_bytes, file_name="breathing-recording.wav", mime="audio/wav"
    )
    st.caption("Save and rename each take before recording another one. This downloads the original, unprocessed audio.")
    duration_column, rate_column, channel_column = st.columns(3)
    duration_column.metric("Duration", f"{recording['duration_s']:.1f} s")
    rate_column.metric("Sample rate", f"{recording['source_sample_rate']:,} Hz")
    channel_column.metric("Channels", "Mono" if recording["channels"] == 1 else "Stereo")

    if st.button("Analyze audio", type="primary"):
        st.session_state.pop("prepared_audio", None)
        st.session_state.pop("analysis", None)
        try:
            with st.spinner("Filtering audio and extracting its envelope..."):
                prepared = prepare_audio(recording)
                analysis = analyze_audio(prepared, prominence_fraction=prominence_fraction)
                st.session_state["prepared_audio"] = prepared
                st.session_state["analysis"] = analysis
        except InsufficientSignalError as error:
            st.error(f"Signal quality: Low. {error}")
        except ValueError as error:
            st.error(str(error))

    prepared = st.session_state.get("prepared_audio")
    if prepared is not None:
        st.success("Audio filtered and envelope extracted successfully.")
        st.write(
            f"The audio is mono at {prepared['sample_rate']:,} Hz with the DC offset removed. "
            "The original recording is kept without peak normalization."
        )
        with st.expander("Preparation details"):
            st.write(f"Prepared samples: {len(prepared['audio']):,}")
            st.write(f"Prepared duration: {prepared['duration_s']:.2f} seconds")
            st.write(f"Removed DC offset: {prepared['dc_offset']:+.6f}")
            st.write("Resampled: " + ("Yes" if prepared["resampled"] else "Not needed"))
            st.caption(f"Processing sample rate: {AUDIO_CONFIG['sample_rate']:,} Hz")
            fraction = prepared["near_full_scale_fraction"]
            if fraction is not None:
                st.write(f"Original PCM samples near full scale: {fraction:.2%}")
            else:
                st.caption("The clipping check applies to bounded PCM WAV samples.")
        analysis = st.session_state.get("analysis")
        if analysis is not None:
            show_rate_summary(analysis)
            for warning in analysis["warnings"]:
                st.warning(warning)
            show_signal_plots(recording, prepared, analysis)
            show_autocorrelation(analysis)

    st.caption("Educational demonstration only. Not a medical diagnostic tool.")


def show_synthetic():
    st.subheader("Synthetic breathing rhythm")
    st.write(f"Try a {CARRIER_HZ} Hz tone whose volume follows a known breathing rate. "
             "Compare the estimates as you change the pattern or add white noise.")
    pattern = st.selectbox("Synthetic pattern", ("Single burst per cycle", "Double burst per cycle"))
    double_burst = pattern == "Double burst per cycle"
    if double_burst:
        st.caption("Two strong bursts occur within each full cycle. Try 12 BPM without noise to see whether the methods count both bursts.")

    low_hz, high_hz = AUDIO_CONFIG["envelope_band_hz"]
    known_bpm = st.slider("Known synthetic rate (BPM)", int(60 * low_hz), int(60 * high_hz), 18)
    duration = st.slider("Synthetic duration (s)", AUDIO_CONFIG["min_duration_s"],
                         AUDIO_CONFIG["max_duration_s"], 60, step=5)
    added_snr_db = None
    if st.checkbox("Add white noise to synthetic audio"):
        added_snr_db = st.slider("Synthetic added-noise SNR (dB)", *SNR_RANGE_DB, 10, step=5)
        st.caption(f"Fixed noise seed {SYNTHETIC_SEED}. Lower SNR adds more noise.")

    settings = (known_bpm, duration, added_snr_db, double_burst)
    result = st.session_state.get("synthetic_result")
    if result is not None and result["settings"] != settings:
        st.session_state.pop("synthetic_result")
        result = None
    if st.button("Generate and analyze synthetic audio", type="primary"):
        st.session_state.pop("synthetic_result", None)
        result = None
        try:
            with st.spinner("Generating and analyzing the synthetic WAV..."):
                wav, snr = make_synthetic_wav(known_bpm, duration, added_snr_db, double_burst=double_burst)
                recording = read_wav(wav)
                prepared = prepare_audio(recording)
                analysis = analyze_audio(prepared)
                result = {"settings": settings, "wav": wav, "snr": snr, "recording": recording,
                          "prepared": prepared, "analysis": analysis}
                st.session_state["synthetic_result"] = result
        except ValueError as error:
            st.error(f"Synthetic audio could not be analyzed. {error}")
    if result is None:
        return

    st.subheader("Synthetic results")
    st.caption("Generated audio with a known rate. Use Evaluation for the real-recording study.")
    known, noise = st.columns(2)
    known.metric("Known synthetic BPM", known_bpm)
    snr_db = result["snr"]
    noise.metric("Achieved added SNR", "No added noise" if snr_db is None else f"{snr_db:.1f} dB")
    st.audio(result["wav"], format="audio/wav")
    noise_name = "clean" if added_snr_db is None else f"{added_snr_db}db"
    pattern_name = "double-burst" if double_burst else "single-burst"
    st.download_button("Download synthetic WAV", result["wav"],
                       f"synthetic-{pattern_name}-{known_bpm}bpm-{duration}s-{noise_name}.wav", "audio/wav")

    analysis = result["analysis"]
    show_rate_summary(analysis, prefix="Synthetic · ")
    errors = []
    for label, field in (("Peak", "peak_bpm"), ("ACF", "acf_bpm")):
        estimate = analysis[field]
        errors.append(f"{label} {abs(estimate - known_bpm):.2f} BPM" if estimate is not None else f"{label} unavailable")
    st.write("Absolute error against the known synthetic rate · " + " · ".join(errors))
    for warning in analysis["warnings"]:
        st.warning(warning)
    show_signal_plots(result["recording"], result["prepared"], analysis, prefix="Synthetic · ")
    show_autocorrelation(analysis, prefix="Synthetic · ")


def main():
    st.set_page_config(page_title="Respiration Rate Estimator", page_icon="🎙️", layout="centered")
    st.title("Respiration Rate Estimator")
    st.caption("An educational audio and digital signal processing project.")
    analysis_tab, evaluation_tab, synthetic_tab = st.tabs(["Analyze", "Evaluation", "Synthetic"])
    with analysis_tab:
        show_analysis()
    with evaluation_tab:
        show_evaluation()
    with synthetic_tab:
        show_synthetic()


if __name__ == "__main__":
    main()
