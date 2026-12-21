"""Export or replay a small generated-audio check of the final evaluation workflow."""

import argparse
import csv
from io import StringIO
import json
from math import isclose
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import butter, sosfreqz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation import RESULT_FIELDS, csv_text, experiment_manifest, load_frozen_config, run_experiment, summarize_experiment
from evaluation_view import original_comparison, snr_figure
from synthetic import make_synthetic_wav


FIXTURES = [
    {"recording_id": "audit-single-18", "bpm": 18, "duration_s": 60, "double_burst": False},
    {"recording_id": "audit-double-12", "bpm": 12, "duration_s": 60, "double_burst": True},
]
FLOAT_FIELDS = {
    "achieved_added_snr_db", "reference_bpm", "estimated_bpm", "absolute_error_bpm",
    "precision", "recall", "f1", "coverage", "mae_bpm", "paired_mae_bpm",
}


def generated_run(frozen, fixtures):
    margin = frozen["dsp"]["edge_margin_s"]
    with TemporaryDirectory(prefix="respiration-f5-") as folder:
        recordings = []
        for fixture in fixtures:
            wav, _ = make_synthetic_wav(fixture["bpm"], fixture["duration_s"], double_burst=fixture["double_burst"])
            path = Path(folder) / f"clip-{len(recordings) + 1}.wav"
            path.write_bytes(wav)
            end = fixture["duration_s"] - margin
            window = end - margin
            cycles = fixture["bpm"] * window / 60
            if not cycles.is_integer():
                raise ValueError("Audit fixtures need a whole number of known cycles in the analysis window.")
            recordings.append({
                "recording_id": fixture["recording_id"], "dataset_role": "development", "source_type": "synthetic",
                "wav_path": path, "duration_s": fixture["duration_s"], "analysis_start_s": margin, "analysis_end_s": end,
                "reference_method": "timed_count", "manual_complete_cycles": int(cycles),
                "reference_window_duration_s": window, "event_labels_scorable": False,
                "notes": "Known full-pattern cycles from generated modulation.",
            })
        return run_experiment(recordings, {}, frozen)


def filter_response(config):
    envelope_rate = 1 / config["rms_hop_s"]
    bands = (("Acoustic band", config["audio_band_hz"], config["sample_rate"]),
             ("Envelope band", config["envelope_band_hz"], envelope_rate))
    figure, axes = plt.subplots(1, 2, figsize=(9, 3.4), layout="constrained", sharey=True)
    for axis, (title, band, rate) in zip(axes, bands):
        sos = butter(config["filter_design_order"], band, btype="bandpass", fs=rate, output="sos")
        frequency = np.geomspace(band[0] / 8, 0.499 * rate, 1000)
        _, response = sosfreqz(sos, worN=frequency, fs=rate)
        axis.semilogx(frequency, 40 * np.log10(np.maximum(np.abs(response), 1e-6)), color="#0f766e")
        axis.axvspan(*band, color="#0f766e", alpha=0.12, label="Nominal band")
        axis.axhline(-6.02, color="#b45309", linestyle="--", linewidth=1, label="−6.02 dB")
        axis.set(title=f"{title} · {band[0]:g}–{band[1]:g} Hz at {rate:g} Hz sampling",
                 xlabel="Frequency (Hz)", ylim=(-100, 4))
        axis.grid(alpha=0.2, which="both")
    axes[0].set_ylabel("Combined magnitude (dB)")
    axes[0].legend(loc="lower center", fontsize=8)
    figure.suptitle("Butterworth band-pass response after forward and backward passes")
    return figure


def report_tables(rows, summary):
    def fmt(value):
        return "—" if value is None else f"{value:.2f}"

    lines = ["# Generated-audio verification tables", "",
             "Two generated 60-second clips. The known references come from the generator. Real-recording results are pending.",
             "", "| Original generated clip | Known BPM | Peak BPM | Peak error | ACF BPM | ACF error |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for clip in original_comparison(rows):
        fields = ("Manual BPM", "Peak BPM", "Peak error (BPM)", "ACF BPM", "ACF error (BPM)")
        lines.append(f"| {clip['Recording']} | " + " | ".join(fmt(clip[key]) for key in fields) + " |")
    lines.extend(["", "| Condition | Method | MAE (BPM) | Valid / attempted | Paired MAE (BPM) |",
                  "| --- | --- | ---: | ---: | ---: |"])
    for row in summary:
        label = "Original" if row["condition"] == "original" else f"{row['target_added_snr_db']:g} dB added SNR"
        method = "Peak" if row["method"] == "peak" else "ACF"
        lines.append(f"| {label} | {method} | {fmt(row['mae_bpm'])} | "
                     f"{row['valid_estimates']} / {row['attempted_trials']} | {fmt(row['paired_mae_bpm'])} |")
    lines.extend(["", "Source exports are [trial CSV](engineering-trials.csv) and [summary CSV](engineering-summary.csv).",
                  "The [run settings](engineering-manifest.json) include the fixture definitions and environment.", ""])
    return "\n".join(lines)


def check_export(path, current, fields):
    with path.open(encoding="utf-8", newline="") as handle:
        saved = list(csv.DictReader(handle))
    replayed = list(csv.DictReader(StringIO(csv_text(current, fields))))
    if len(saved) != len(replayed):
        raise ValueError(f"{path.name} row count differs on replay.")
    for index, (expected, actual) in enumerate(zip(saved, replayed), start=2):
        for field in fields:
            if field == "run_id" or expected[field] == actual[field]:
                continue
            if (field in FLOAT_FIELDS and expected[field] and actual[field]
                    and isclose(float(expected[field]), float(actual[field]), rel_tol=1e-9, abs_tol=1e-9)):
                continue
            raise ValueError(f"{path.name}:{index} differs on {field}: saved {expected[field]!r}, replayed {actual[field]!r}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="Destination for the generated-audio audit artifacts.")
    mode.add_argument("--verify", type=Path, help="Replay an existing audit from its saved manifest and compare exports.")
    args = parser.parse_args()
    frozen = load_frozen_config()
    fixtures = FIXTURES
    if args.verify:
        manifest = json.loads((args.verify / "engineering-manifest.json").read_text(encoding="utf-8"))
        if manifest["configuration"] != frozen:
            raise ValueError("The saved run configuration differs from this checkout's frozen configuration.")
        frozen, fixtures = manifest["configuration"], manifest["fixtures"]

    rows = generated_run(frozen, fixtures)
    summary = summarize_experiment(rows)
    tables = report_tables(rows, summary)
    if args.verify:
        check_export(args.verify / "engineering-trials.csv", rows, RESULT_FIELDS)
        check_export(args.verify / "engineering-summary.csv", summary, summary[0].keys())
        if tables != (args.verify / "engineering-tables.md").read_text(encoding="utf-8"):
            raise ValueError("The generated-audio report tables differ on replay.")
        print(f"Reproduced {len(rows)} generated trial rows, {len(summary)} summary rows, and the report tables.")
        return

    output = args.output or ROOT / ".cache" / "f5-audit"
    output.mkdir(parents=True, exist_ok=True)
    (output / "engineering-trials.csv").write_text(csv_text(rows, RESULT_FIELDS), encoding="utf-8", newline="")
    (output / "engineering-summary.csv").write_text(csv_text(summary, summary[0].keys()), encoding="utf-8", newline="")
    manifest = experiment_manifest(rows, frozen) | {"fixtures": fixtures}
    (output / "engineering-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (output / "engineering-tables.md").write_text(tables, encoding="utf-8")
    figure = snr_figure(summary)
    figure.suptitle("Engineering noise check · two generated clips")
    figure.savefig(output / "engineering-snr.png", dpi=160)
    plt.close(figure)
    figure = filter_response(frozen["dsp"])
    figure.savefig(output / "filter-response.png", dpi=160)
    plt.close(figure)
    print(f"Exported {len(rows)} generated trial rows and {len(summary)} summary rows to {output}.")


if __name__ == "__main__":
    main()
