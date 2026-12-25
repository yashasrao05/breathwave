"""Streamlit GUI for peak-based and autocorrelation breathing-rate estimates."""

from hashlib import sha256

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
from scipy.signal import spectrogram

from dsp import AUDIO_CONFIG, InsufficientSignalError, analyze_audio, prepare_audio, read_wav
from evaluation_view import show_evaluation, style_figure
from synthetic import CARRIER_HZ, SNR_RANGE_DB, SYNTHETIC_SEED, make_synthetic_wav


APP_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

.stApp {
    --bw-page: #F8FAFC;
    --bw-surface: #FFFFFF;
    --bw-border: #E2E8F0;
    --bw-text: #0F172A;
    --bw-muted: #475569;
    --bw-accent: #0F766E;
    --bw-accent-hover: #115E59;
    --bw-sans: Inter, system-ui, sans-serif;
    --bw-mono: "JetBrains Mono", ui-monospace, monospace;
    --bw-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}
.stApp .block-container {
    max-width: 64rem;
    padding: 4.25rem 2rem 4rem;
    font-family: var(--bw-sans);
}
.stApp .block-container :is(h1, h2, h3, p, button, input) {
    font-family: var(--bw-sans);
}
.stApp .block-container :is(h1, h2, h3) { color: var(--bw-text); }
.stApp .bw-header {
    padding: clamp(1.4rem, 4vw, 2.65rem);
    border: 1px solid var(--bw-border);
    border-radius: 12px;
    background: linear-gradient(112deg, var(--bw-surface) 55%, #ECFDFB);
    box-shadow: var(--bw-shadow);
}
.stApp .bw-header h1 {
    margin: 0 0 0.55rem;
    padding: 0;
    font-size: clamp(2.45rem, 7vw, 4rem);
    line-height: 1.05;
    font-weight: 800;
    letter-spacing: -0.06em;
}
.stApp .bw-header .bw-subtitle {
    margin: 0 0 0.65rem;
    color: var(--bw-text);
    font-size: clamp(1rem, 3vw, 1.25rem);
    font-weight: 600;
}
.stApp .bw-header .bw-caption {
    margin: 0;
    color: var(--bw-muted);
    font-size: 0.83rem;
    line-height: 1.55;
}
.stApp .block-container [role="tablist"] {
    gap: clamp(0.35rem, 2vw, 1rem);
    border-bottom: 1px solid var(--bw-border);
}
.stApp .block-container [role="tab"] {
    padding: 0.65rem 0.65rem;
    min-height: 2.65rem;
    color: var(--bw-muted);
    font-weight: 600;
}
.stApp .block-container [role="tab"][aria-selected="true"] { color: var(--bw-accent); }
.stApp .block-container [data-baseweb="tab-highlight"] { background: var(--bw-accent); }
.stApp .block-container [data-testid="stVerticalBlock"][class*="st-key-bw-card-"],
.stApp .block-container [data-testid="stVerticalBlockBorderWrapper"]:has(
    > [class*="st-key-bw-card-"], > div > [class*="st-key-bw-card-"]
) {
    background: var(--bw-surface);
    border-color: var(--bw-border);
    border-radius: 12px;
    box-shadow: var(--bw-shadow);
}
.stApp .block-container [class*="st-key-bw-card-"] {
    padding: clamp(0.8rem, 2vw, 1.25rem);
}
.stApp .block-container [class*="st-key-bw-card-"] h3 {
    padding-top: 0;
    padding-bottom: 0.2rem;
    font-size: 1.18rem;
    letter-spacing: -0.025em;
}
.stApp .block-container .st-key-bw-analyze-note :is([data-testid="stAlertContainer"], [data-baseweb="notification"]) {
    background: #F0FDFA;
    border: 1px solid #99F6E4;
    border-radius: 8px;
    color: #134E4A;
}
.stApp .block-container .st-key-bw-analyze-note [data-testid="stAlert"] p { color: #134E4A; }
.stApp .block-container [data-testid="stCaptionContainer"] { color: var(--bw-muted); }
.stApp .block-container [data-testid="stExpander"] details {
    border: 1px solid var(--bw-border);
    border-radius: 9px;
    background: var(--bw-surface);
}
.stApp .block-container [data-testid="stExpander"] summary {
    padding: 0.65rem 0.8rem;
    color: var(--bw-text);
}
.stApp .block-container [data-testid="stExpander"] summary:hover { background: #F0FDFA; }
.stApp .block-container [data-testid="stExpanderDetails"] { padding: 0.5rem 0.8rem 0.8rem; }
.stApp .block-container button[kind="primary"] {
    border-radius: 8px;
    padding: 0.55rem 1.1rem;
    font-weight: 600;
}
.stApp .block-container button[kind="primary"]:not(:disabled) {
    background: var(--bw-accent);
    border-color: var(--bw-accent);
    color: white;
}
.stApp .block-container button[kind="primary"]:not(:disabled):hover {
    background: var(--bw-accent-hover);
    border-color: var(--bw-accent-hover);
}
.stApp .block-container :is([role="tab"], summary, button):focus-visible {
    outline: 2px solid var(--bw-accent);
    outline-offset: 3px;
}
.stApp .block-container [data-testid="stMetricValue"],
.stApp .block-container .bw-timestamps {
    font-family: var(--bw-mono);
    font-variant-numeric: tabular-nums;
}
.stApp .block-container [class*="st-key-bw-card-rate-"] [data-testid="stMetric"] {
    box-sizing: border-box;
    min-height: 5.4rem;
    padding: 0.7rem 0.85rem;
    background: var(--bw-page);
    border: 1px solid var(--bw-border);
    border-radius: 9px;
}
.stApp .block-container [class*="st-key-bw-card-rate-"] [data-testid="stMetricLabel"] p {
    color: var(--bw-muted);
    font-weight: 600;
}
.stApp .block-container [class*="st-key-bw-card-rate-"] [data-testid="stMetricValue"] {
    font-size: clamp(1.03rem, 3vw, 1.65rem);
    font-weight: 600;
    letter-spacing: -0.04em;
}
.stApp .block-container [class*="st-key-bw-quality-"] [data-testid="stMetricValue"] {
    display: inline-flex;
    width: fit-content;
    padding: 0.16rem 0.6rem;
    border: 1px solid var(--bw-status);
    border-radius: 999px;
    background: var(--bw-status-bg);
    color: var(--bw-status-text);
    font-family: var(--bw-sans);
    font-size: 0.9rem;
    letter-spacing: normal;
}
.stApp [class*="st-key-bw-quality-"][class*="-high"] {
    --bw-status: #059669; --bw-status-bg: #ECFDF5; --bw-status-text: #047857;
}
.stApp [class*="st-key-bw-quality-"][class*="-medium"] {
    --bw-status: #D97706; --bw-status-bg: #FFFBEB; --bw-status-text: #92400E;
}
.stApp [class*="st-key-bw-quality-"][class*="-low"] {
    --bw-status: #E11D48; --bw-status-bg: #FFF1F2; --bw-status-text: #BE123C;
}
@media (max-width: 640px) {
    .stApp .block-container { padding: 3.3rem 1rem 2.5rem; }
    .stApp .block-container [role="tab"] { padding-inline: 0.5rem; }
}
</style>
"""


def draw_waveform(axis, samples, sample_rate, title, color):
    """Keep min/max amplitudes in display bins; never downsample analysis audio."""
    bin_size = max(1, int(np.ceil(len(samples) / 3000)))
    starts = np.arange(0, len(samples), bin_size)
    lower = np.minimum.reduceat(samples, starts)
    upper = np.maximum.reduceat(samples, starts)
    times = (starts + np.minimum(bin_size, len(samples) - starts) / 2) / sample_rate
    axis.fill_between(times, lower, upper, color=color, alpha=0.75)
    axis.set(title=title, ylabel="Amplitude (input units)", xlim=(0, len(samples) / sample_rate))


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
    style_figure(figure, *axes)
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
    style_figure(figure)
    st.pyplot(figure)
    plt.close(figure)
    st.caption("The spectrogram uses DC-removed, resampled audio before the analysis band-pass.")

    st.subheader(f"{prefix}RMS envelope and filtered rhythm")
    figure, axes = plt.subplots(2, 1, figsize=(9, 4.8), sharex=True, layout="constrained")
    axes[0].plot(analysis["envelope_time_s"], analysis["rms"], color="#52667a", linewidth=1.2)
    axes[0].set(title="Short-time RMS of filtered audio", ylabel="RMS (input units)")
    axes[1].plot(analysis["envelope_time_s"], analysis["rhythm"], color="#0F766E", linewidth=1.3)
    axes[1].axhline(0, color="gray", linewidth=0.5)
    axes[1].set(title=f"Filtered envelope ({envelope_band})", xlabel="Time (s)", ylabel="Amplitude (input units)")
    peaks = analysis["peak_indices"]
    if len(peaks):
        for axis, values in zip(axes, (analysis["rms"], analysis["rhythm"])):
            axis.scatter(analysis["peak_times_s"], values[peaks], color="#E11D48", s=24,
                         label="Candidate cycle", zorder=3)
        axes[1].legend(loc="upper right", fontsize=8)
    for axis in axes:
        axis.set_xlim(0, duration)
        axis.axvspan(0, start, color="gray", alpha=0.12)
        axis.axvspan(end, duration, color="gray", alpha=0.12)
    style_figure(figure, *axes)
    st.pyplot(figure)
    plt.close(figure)
    st.caption(
        "Markers are detected on the signed filtered envelope and projected onto RMS for comparison. "
        "They are candidate events, not verified full breathing cycles."
    )


def show_rate_summary(analysis, *, prefix=""):
    """Compare the provisional rates and explain the quality rating."""
    peak_bpm, acf_bpm = analysis["peak_bpm"], analysis["acf_bpm"]
    quality = analysis["quality_level"]
    difference = analysis["method_difference_bpm"]
    scope = "synthetic" if prefix else "analyze"
    with st.container(border=True, key=f"bw-card-rate-{scope}"):
        st.subheader(f"{prefix}Candidate breathing rate")
        peak_column, acf_column, quality_column = st.columns(3)
        peak_column.metric("Peak BPM (provisional)", "Unavailable" if peak_bpm is None else f"{peak_bpm:.1f}")
        acf_column.metric("ACF BPM (provisional)", "Unavailable" if acf_bpm is None else f"{acf_bpm:.1f}")
        with quality_column, st.container(key=f"bw-quality-{scope}-{quality.lower()}"):
            st.metric("Signal quality", quality)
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
            times = ", ".join(f"{time:.3f}" for time in analysis["peak_times_s"])
            st.markdown(f'Candidate times (s): <span class="bw-timestamps">{times}</span>', unsafe_allow_html=True)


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
        axis.scatter(lag, analysis["acf_strength"], color="#E11D48", zorder=3, label=f"Selected lag: {lag:.2f} s")
    axis.set(xlabel="Lag (s)", ylabel="Normalized autocorrelation", xlim=(0, lags[-1]), ylim=(-1.05, 1.05))
    axis.legend(loc="lower right", fontsize=8)
    style_figure(figure, axis)
    st.pyplot(figure)
    plt.close(figure)
    st.caption("The ACF compares the central filtered envelope with shifted copies of itself. BPM is 60 divided by the selected lag in seconds.")


def show_analysis():
    with st.container(border=True, key="bw-card-source"):
        st.subheader("Audio source")
        with st.container(key="bw-analyze-note"):
            st.info("Record or upload 30–120 seconds of breathing audio. The two estimates are provisional. Check candidate markers against full breathing cycles.")

        input_method = st.radio("Audio source", ["Upload WAV", "Record audio"], horizontal=True,
                                label_visibility="collapsed")
        if input_method == "Upload WAV":
            uploaded = st.file_uploader("Choose a breathing recording", type=["wav"], key="uploaded_audio")
        else:
            st.caption("Allow microphone access if your browser asks, then stop recording when finished.")
            uploaded = st.audio_input("Record a breathing sample", key="recorded_audio")

        with st.expander("Recording tips and supported files"):
            st.write(
                "Use a quiet room and keep your microphone position steady. "
                "Record 30 to 120 seconds of comfortable breathing; aim for about 60 seconds. "
                "Avoid talking or touching the microphone during the recording."
            )
            st.write("Supported: mono or stereo WAV, at least 8000 Hz, up to 50 MB.")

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
        st.button("Analyze audio", type="primary", disabled=True)
        st.caption("Your recording will appear here with playback and file details.")
        return

    try:
        recording = read_wav(audio_bytes)
    except ValueError as error:
        st.session_state.pop("prepared_audio", None)
        st.session_state.pop("analysis", None)
        st.error(str(error))
        st.button("Analyze audio", type="primary", disabled=True)
        return

    with st.container(border=True, key="bw-card-recording"):
        st.subheader("Your recording")
        st.caption(uploaded.name)
        st.audio(audio_bytes, format="audio/wav")
        duration_column, rate_column, channel_column = st.columns(3)
        duration_column.metric("Duration", f"{recording['duration_s']:.1f} s")
        rate_column.metric("Sample rate", f"{recording['source_sample_rate']:,} Hz")
        channel_column.metric("Channels", "Mono" if recording["channels"] == 1 else "Stereo")
        st.download_button(
            "Save original WAV", data=audio_bytes, file_name="breathing-recording.wav", mime="audio/wav"
        )
        st.caption("Save and rename each take before recording another one. This downloads the original, unprocessed audio.")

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
    st.set_page_config(
        page_title="Breathwave | Contactless Respiration-Rate Estimation",
        page_icon="🫁",
        layout="wide",
    )
    st.markdown(APP_CSS, unsafe_allow_html=True)
    st.markdown(
        """
        <header class="bw-header">
            <h1>Breathwave</h1>
            <p class="bw-subtitle">Contactless Respiration-Rate Estimation from Audio</p>
            <p class="bw-caption">Interactive Digital Signal Processing (DSP) Application • Peak Detection &amp; Autocorrelation</p>
        </header>
        """,
        unsafe_allow_html=True,
    )
    analysis_tab, evaluation_tab, synthetic_tab = st.tabs(["Analyze", "Evaluation", "Synthetic"])
    with analysis_tab:
        show_analysis()
    with evaluation_tab:
        show_evaluation()
    with synthetic_tab:
        show_synthetic()


if __name__ == "__main__":
    main()
