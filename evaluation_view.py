"""Streamlit tab for the original-recording comparison and added-noise study."""

import csv
from io import BytesIO
import json

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from evaluation import (
    ANNOTATIONS_CSV, RECORDINGS_CSV, RESULT_FIELDS, csv_text, experiment_manifest,
    load_dataset, load_frozen_config, run_experiment, summarize_experiment,
)
from synthetic import run_synthetic_experiment


METHOD_LABELS = {"peak": "Peak detection", "acf": "Autocorrelation"}
DEMO_SIGNALS = {
    "18 BPM · Single burst per cycle": {
        "recording_id": "demo-single-18", "bpm": 18, "duration_s": 60, "double_burst": False,
    },
    "12 BPM · Double burst per cycle": {
        "recording_id": "demo-double-12", "bpm": 12, "duration_s": 60, "double_burst": True,
    },
}


def original_comparison(rows, reference_label="Manual BPM"):
    clips = {}
    for row in rows:
        if row["condition"] == "original":
            clip = clips.setdefault(row["recording_id"], {
                "Recording": row["recording_id"], reference_label: row["reference_bpm"],
            })
            name = "Peak" if row["method"] == "peak" else "ACF"
            clip[f"{name} BPM"] = row["estimated_bpm"]
            clip[f"{name} error (BPM)"] = row["absolute_error_bpm"]
            clip[f"{name} status"] = row["status"]
            if row["method"] == "peak" and row["source_type"] == "real":
                clip["Peak event F1"] = row["f1"]
    return list(clips.values())


def style_figure(figure, *grid_axes):
    """Match display and exported plots to the app's palette."""
    figure.set_facecolor("#FFFFFF")
    for axis in figure.axes:
        axis.set_facecolor("#FFFFFF")
        axis.spines[["top", "right"]].set_visible(False)
        axis.spines[["bottom", "left"]].set_color("#E2E8F0")
        axis.tick_params(colors="#475569")
        axis.xaxis.label.set_color("#475569")
        axis.yaxis.label.set_color("#475569")
        axis.title.set_color("#0F172A")
    for axis in grid_axes:
        axis.set_axisbelow(True)
        axis.grid(color="#E2E8F0", linewidth=0.7)


def snr_figure(summary):
    """Separate original recordings from the numeric added-SNR axis."""
    noisy = [row for row in summary if row["condition"] == "added_white_noise"]
    figure, (error_axis, coverage_axis) = plt.subplots(2, 1, figsize=(8, 5.2), sharex=True, layout="constrained")
    errors = [row["mae_bpm"] for row in noisy if row["mae_bpm"] is not None]
    styles = {"peak": {"color": "#0F766E", "marker": "o", "markerfacecolor": "none", "markersize": 8},
              "acf": {"color": "#E11D48", "marker": "x", "linestyle": "--", "markersize": 5}}
    for method, label in METHOD_LABELS.items():
        ordered = sorted((row for row in noisy if row["method"] == method), key=lambda row: row["target_added_snr_db"])
        snrs = [row["target_added_snr_db"] for row in ordered]
        if errors:
            error_axis.plot(snrs, [np.nan if row["mae_bpm"] is None else row["mae_bpm"] for row in ordered],
                            label=label, **styles[method])
        coverage_axis.plot(snrs, [100 * row["coverage"] for row in ordered],
                           label=label, **styles[method])

    if not errors:
        error_axis.text(0.5, 0.5, "No paired reference and estimate for MAE", ha="center", va="center",
                        transform=error_axis.transAxes)
        error_axis.set_yticks([])
    else:
        error_axis.set_ylim(0, max(1, 1.15 * max(errors)))
    error_axis.set_ylabel("Mean absolute error (BPM)")
    coverage_axis.set(xlabel="Added white-noise SNR (dB)", ylabel="Valid estimates (%)", ylim=(-5, 105),
                      xticks=sorted({row["target_added_snr_db"] for row in noisy}))
    coverage_axis.legend(loc="lower right", fontsize=8)
    style_figure(figure, error_axis, coverage_axis)
    return figure


def show_experiment_results(rows, manifest):
    summary = summarize_experiment(rows)
    synthetic = manifest["source_type"] == "synthetic"
    reference_label = "Known BPM" if synthetic else "Manual BPM"
    st.caption(f"Run {manifest['run_id']} · {manifest['source_type'].capitalize()} · {manifest['dataset_role'].capitalize()}")
    st.subheader("Original synthetic signal" if synthetic else "Original recordings")
    st.dataframe(original_comparison(rows, reference_label), hide_index=True)
    st.subheader("Error and estimate coverage")
    st.caption("Mean absolute error (MAE) uses available reference rates and estimates. "
               "Each recording has equal weight after averaging its noise trials. Paired MAE uses the same trials for both methods.")
    figure = snr_figure(summary)
    figure.suptitle(f"Added-noise study · {manifest['source_type'].capitalize()} {manifest['dataset_role']} recordings")
    with BytesIO() as buffer:
        figure.savefig(buffer, format="png", dpi=160)
        chart_png = buffer.getvalue()
    plt.close(figure)
    st.image(chart_png)
    st.dataframe([{
        "Condition": "Original" if row["condition"] == "original" else f"{row['target_added_snr_db']:g} dB",
        "Method": METHOD_LABELS[row["method"]], "MAE (BPM)": row["mae_bpm"],
        "Valid / attempted": f"{row['valid_estimates']} / {row['attempted_trials']}",
        "Coverage (%)": round(100 * row["coverage"], 1), "Trials with error": row["n_errors"],
        "Clips with error": row["recordings_with_error"], "Paired MAE (BPM)": row["paired_mae_bpm"],
        "Paired trials": row["paired_trials"],
    } for row in summary], hide_index=True)
    with st.expander("Attempted trials and event scores"):
        st.dataframe(rows, hide_index=True, column_order=("recording_id", "condition", "target_added_snr_db",
                     "achieved_added_snr_db", "noise_seed", "method", "reference_bpm", "estimated_bpm",
                     "absolute_error_bpm", "status", "reason", "precision", "recall", "f1", "notes"))

    run_id = manifest["run_id"]
    st.download_button("Download trial results CSV", csv_text(rows, RESULT_FIELDS), f"{run_id}-trials.csv", "text/csv")
    st.download_button("Download summary CSV", csv_text(summary, summary[0].keys()), f"{run_id}-summary.csv", "text/csv")
    st.download_button("Download SNR chart", chart_png, f"{run_id}-snr.png", "image/png")
    st.download_button("Download run settings", json.dumps(manifest, indent=2), f"{run_id}-settings.json", "application/json")


def show_evaluation():
    try:
        frozen = load_frozen_config()
    except (OSError, ValueError) as error:
        st.error(f"Could not load the evaluation settings. {error}")
        return

    demo_tab, real_tab = st.tabs(["Synthetic demo", "Real recordings"])
    with demo_tab:
        show_synthetic_evaluation(frozen)
    with real_tab:
        show_real_evaluation(frozen)


def show_synthetic_evaluation(frozen):
    st.subheader("Run an SNR sweep on a known breathing rhythm")
    st.write("Compare peak detection and autocorrelation on a generated 60-second signal. No upload is needed.")
    signal = st.radio("Demo signal", list(DEMO_SIGNALS))
    levels = ", ".join(map(str, frozen["noise"]["added_snr_db"]))
    seed_count = len(frozen["noise"]["seeds"])
    st.caption(f"Original signal plus {levels} dB added white noise, with {seed_count} trials per level.")
    fixture = DEMO_SIGNALS[signal]
    result = st.session_state.get("synthetic_evaluation_result")
    if result is not None and result["selection"] != (signal, frozen):
        st.session_state.pop("synthetic_evaluation_result", None)
        result = None

    if st.button("Run synthetic SNR sweep", type="primary"):
        st.session_state.pop("synthetic_evaluation_result", None)
        result = None
        try:
            with st.spinner("Running the synthetic noise sweep..."):
                rows = run_synthetic_experiment(frozen, [fixture])
                manifest = experiment_manifest(rows, frozen)
                manifest["synthetic_fixture"] = fixture
                result = {"selection": (signal, frozen), "rows": rows, "manifest": manifest}
                st.session_state["synthetic_evaluation_result"] = result
        except (OSError, ValueError) as error:
            st.error(f"Could not run the synthetic sweep. {error}")

    if result is not None:
        show_experiment_results(result["rows"], result["manifest"])


def show_real_evaluation(frozen):
    st.subheader("Compare methods on real recordings")
    st.write("Run both estimators on the original WAVs and on copies with controlled added white noise.")
    st.caption("Added SNR is relative to each source recording. Noise already in that recording is unknown.")
    try:
        recordings, annotations = load_dataset(RECORDINGS_CSV, ANNOTATIONS_CSV, frozen=frozen)
    except (OSError, ValueError, csv.Error) as error:
        st.error(f"Could not load the evaluation inputs. {error}")
        return

    real = {
        key: row for key, row in recordings.items()
        if row["source_type"] == "real" and row["wav_path"].is_file()
    }
    if not real:
        st.info("No real recordings with available WAV files were found for evaluation.")
        st.caption("Use data/recordings.csv and data/annotations.csv to prepare the study.")
        return

    role = st.selectbox("Recording set", ("evaluation", "development"), format_func=str.capitalize)
    choices = [key for key, row in real.items() if row["dataset_role"] == role]
    if not choices:
        st.info(f"No real {role} recordings are listed yet.")
        return
    selected = st.multiselect("Recordings", choices, default=choices, key=f"evaluation_selection_{role}")
    if role == "development":
        st.caption("Development recordings can be used to inspect the method before the held-out evaluation.")
    seeds = frozen["noise"]["seeds"]
    snrs = frozen["noise"]["added_snr_db"]
    st.caption(f"Frozen settings {frozen['config_id']} · Levels {', '.join(map(str, snrs))} dB · Seeds {', '.join(map(str, seeds))}")
    selected_rows = [real[key] for key in selected]
    selection = (selected_rows, [annotations[key] for key in selected], frozen)
    result = st.session_state.get("evaluation_result")
    if result is not None and result["selection"] != selection:
        st.session_state.pop("evaluation_result")
        result = None
    if st.button("Run original and noise sweep", disabled=not selected, type="primary"):
        st.session_state.pop("evaluation_result", None)
        result = None
        try:
            count = len(selected) * (1 + len(seeds) * len(snrs))
            with st.spinner(f"Analyzing {count} original and noisy signals..."):
                rows = run_experiment(selected_rows, annotations, frozen)
                result = {"selection": selection, "rows": rows, "manifest": experiment_manifest(rows, frozen)}
                st.session_state["evaluation_result"] = result
        except ValueError as error:
            st.error(str(error))

    if result is not None:
        show_experiment_results(result["rows"], result["manifest"])
