"""Read manual references and score one condition with the frozen F2 protocol."""

import argparse
import csv
import json
from math import isclose, isfinite
from pathlib import Path, PureWindowsPath
from statistics import fmean

from dsp import AUDIO_CONFIG


PROJECT_ROOT = Path(__file__).resolve().parent
FROZEN_CONFIG = PROJECT_ROOT / "docs" / "final-evaluation-config.json"
RECORDING_FIELDS = (
    "recording_id", "participant_id", "file_path", "dataset_role", "source_type", "duration_s",
    "analysis_start_s", "analysis_end_s", "reference_method", "manual_complete_cycles",
    "reference_window_duration_s", "event_labels_scorable",
)
ANNOTATION_FIELDS = ("recording_id", "event_index", "event_time_s", "event_type", "labeler_id", "scorable")
METHODS = ("peak", "acf")


def _json_config(settings):
    """Normalize tuples to match the arrays loaded from JSON."""
    return json.loads(json.dumps(settings))


def load_frozen_config(path=FROZEN_CONFIG):
    """Fail early if the running DSP defaults differ from the saved baseline."""
    with Path(path).open(encoding="utf-8") as handle:
        frozen = json.load(handle)
    if frozen["dsp"] != _json_config(AUDIO_CONFIG):
        raise ValueError("Current DSP defaults differ from the frozen evaluation configuration.")
    return frozen


def _csv_rows(path, required):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        columns = reader.fieldnames or []
        missing = set(required) - set(columns)
        if missing:
            raise ValueError(f"{path} is missing CSV columns: {', '.join(sorted(missing))}.")
        if len(set(columns)) != len(columns) or "" in columns:
            raise ValueError(f"{path} has repeated or blank CSV column names.")
        for row in reader:
            location = f"{path}:{reader.line_num}"
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{location}: the row does not match the CSV header.")
            yield location, {key: value.strip() for key, value in row.items()}


def _number(value, field):
    try:
        number = float(value)
    except (ValueError, TypeError) as error:
        raise ValueError(f"{field} needs a finite number.") from error
    if not isfinite(number):
        raise ValueError(f"{field} needs a finite number.")
    return number


def _boolean(value, field):
    if value.lower() not in {"true", "false"}:
        raise ValueError(f"{field} must be true or false.")
    return value.lower() == "true"


def _recording_row(row, root, frozen):
    if not row["recording_id"] or not row["participant_id"]:
        raise ValueError("recording_id and participant_id are required.")
    if (row["dataset_role"] not in {"development", "evaluation"}
            or row["source_type"] not in {"real", "synthetic"}):
        raise ValueError("Use development/evaluation for dataset_role and real/synthetic for source_type.")
    path = Path(row["file_path"])
    if path.suffix.lower() != ".wav" or path.is_absolute() or PureWindowsPath(row["file_path"]).anchor:
        raise ValueError("file_path must be a project-relative WAV path.")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError("file_path must stay within the project folder.")

    for field in ("duration_s", "analysis_start_s", "analysis_end_s"):
        row[field] = _number(row[field], field)
    duration, start, end = (row[field] for field in ("duration_s", "analysis_start_s", "analysis_end_s"))
    settings, protocol = frozen["dsp"], frozen["labels"]
    margin, tolerance = settings["edge_margin_s"], protocol["window_rounding_s"]
    if not settings["min_duration_s"] <= duration <= settings["max_duration_s"]:
        raise ValueError("duration_s is outside the supported recording range.")
    if not (0 <= start < end <= duration and abs(start - margin) <= tolerance
            and abs(end - (duration - margin)) <= tolerance):
        raise ValueError("The analysis interval must match the frozen start and end margins.")
    row["event_labels_scorable"] = _boolean(row["event_labels_scorable"], "event_labels_scorable")
    method = row["reference_method"]
    count, window = row["manual_complete_cycles"], row["reference_window_duration_s"]
    if method == "timed_count":
        if count or window:
            count = _number(count, "manual_complete_cycles")
            window = _number(window, "reference_window_duration_s")
            if not count.is_integer() or count <= 0 or abs(window - (end - start)) > tolerance:
                raise ValueError("Use a positive whole cycle count and the full analysis-window duration.")
            row.update(manual_complete_cycles=int(count), reference_window_duration_s=window)
        else:
            row.update(manual_complete_cycles=None, reference_window_duration_s=None)
    elif method == "event_timestamps" and not (count or window):
        row.update(manual_complete_cycles=None, reference_window_duration_s=None)
    else:
        raise ValueError("Use event_timestamps with blank count fields, or timed_count.")
    row["wav_path"] = resolved
    return row


def load_dataset(recordings_csv, annotations_csv, *, project_root=PROJECT_ROOT, frozen=None):
    """Return validated recording rows and event rows keyed by recording ID.

    WAV bytes are read later so an absent or unreadable recording can be reported as a failed trial.
    """
    frozen = load_frozen_config() if frozen is None else frozen
    root = Path(project_root).resolve()
    recordings, annotations, paths = {}, {}, set()
    for location, row in _csv_rows(recordings_csv, RECORDING_FIELDS):
        try:
            record = _recording_row(row, root, frozen)
            recording_id = record["recording_id"]
            if recording_id in recordings or record["wav_path"] in paths:
                raise ValueError("Recording IDs and WAV paths must be unique across dataset roles.")
        except ValueError as error:
            raise ValueError(f"{location}: {error}") from error
        recordings[recording_id] = record
        annotations[recording_id] = []
        paths.add(record["wav_path"])

    for location, row in _csv_rows(annotations_csv, ANNOTATION_FIELDS):
        try:
            record = recordings.get(row["recording_id"])
            if record is None:
                raise ValueError("The annotation has an unknown recording_id.")
            index = _number(row["event_index"], "event_index")
            time = _number(row["event_time_s"], "event_time_s")
            if not index.is_integer() or index < 1 or not 0 <= time < record["duration_s"]:
                raise ValueError("Use a positive event index and an event time inside the original clip.")
            if row["event_type"] not in {"cycle_burst_maximum", "inhale_start"} or not row["labeler_id"]:
                raise ValueError("Use cycle_burst_maximum or inhale_start and supply a labeler_id.")
            scorable = _boolean(row["scorable"], "scorable")
        except ValueError as error:
            raise ValueError(f"{location}: {error}") from error
        row.update(event_index=int(index), event_time_s=time, scorable=scorable)
        annotations[row["recording_id"]].append(row)

    for recording_id, events in annotations.items():
        events.sort(key=lambda event: event["event_index"])
        if len({event["event_type"] for event in events}) > 1 or any(
            a["event_index"] >= b["event_index"] or a["event_time_s"] >= b["event_time_s"]
            for a, b in zip(events, events[1:])
        ):
            raise ValueError(f"{annotations_csv}: {recording_id} needs one event type and unique increasing indices and times.")
    return recordings, annotations


def _consecutive(events):
    return all(b["event_index"] == a["event_index"] + 1 for a, b in zip(events, events[1:]))


def reference_rate(recording, central_events, protocol):
    """Return manual BPM and a reason, using events already within the scoring window."""
    if recording["reference_method"] == "timed_count":
        count = recording["manual_complete_cycles"]
        if count is None:
            return None, "Timed count has not been supplied."
        return 60 * count / recording["reference_window_duration_s"], "Complete cycles over the timed window."
    if len(central_events) < protocol["min_reference_events"]:
        return None, "Too few manual timestamps in the analysis interval."
    if not _consecutive(central_events):
        return None, "Manual event indices skip cycles inside the analysis interval."
    elapsed = central_events[-1]["event_time_s"] - central_events[0]["event_time_s"]
    return 60 * (len(central_events) - 1) / elapsed, "Consecutive full-cycle timestamps."


def _event_times(times):
    times = sorted(_number(time, "event time") for time in times)
    if times and times[0] < 0:
        raise ValueError("Event times cannot be negative.")
    return times


def match_events(reference_times, predicted_times, tolerance_s):
    """Return (match count, total timing error) for the optimal ordered pairing."""
    reference, predicted = _event_times(reference_times), _event_times(predicted_times)
    if not isfinite(tolerance_s) or tolerance_s < 0:
        raise ValueError("Event tolerance must be finite and nonnegative.")
    # Among sorted times an optimal matching can be chosen without crossings.
    # Each cell stores (matches, negative timing error) for two prefixes.
    previous = [(0, 0.0)] * (len(predicted) + 1)
    for expected in reference:
        current = [(0, 0.0)]
        for j, observed in enumerate(predicted, start=1):
            best = max(previous[j], current[-1])
            error = abs(expected - observed)
            if error <= tolerance_s or isclose(error, tolerance_s, rel_tol=0, abs_tol=1e-9):
                count, negative_error = previous[j - 1]
                best = max(best, (count + 1, negative_error - error))
            current.append(best)
        previous = current
    count, negative_error = previous[-1]
    return count, -negative_error


def event_metrics(reference_times, predicted_times, tolerance_s):
    """Score scorable peak events. A missing reference or prediction run stays blank."""
    if reference_times is None or len(reference_times) == 0 or predicted_times is None:
        return dict.fromkeys(("tp", "fp", "fn", "precision", "recall", "f1"))
    tp, _ = match_events(reference_times, predicted_times, tolerance_s)
    fp, fn = len(predicted_times) - tp, len(reference_times) - tp
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn),
        "f1": 2 * tp / (2 * tp + fp + fn),
    }


def absolute_error_bpm(reference_bpm, estimated_bpm):
    """Return a rate error only when both values are available."""
    reference, estimate = (_number(bpm, "BPM") if bpm is not None else None for bpm in (reference_bpm, estimated_bpm))
    if any(bpm is not None and bpm <= 0 for bpm in (reference, estimate)):
        raise ValueError("Available BPM values must be positive.")
    return abs(reference - estimate) if reference is not None and estimate is not None else None


def score_recording(recording, annotations, analysis, frozen, *, input_error=None):
    """Score both methods from one analysis or retain both rows for an input failure."""
    if (analysis is None) != bool(input_error):
        raise ValueError("Supply an analysis result or an input failure reason.")
    protocol = frozen["labels"]
    start, end = recording["analysis_start_s"], recording["analysis_end_s"]
    central = [event for event in annotations if start <= event["event_time_s"] < end]
    reference, reference_reason = reference_rate(recording, central, protocol)
    scorable = (recording["event_labels_scorable"] and bool(central) and _consecutive(central)
                and all(event["event_type"] == protocol["peak_event_type"] for event in central)
                and (not protocol["exclude_uncertain_event_series"] or all(event["scorable"] for event in central)))
    actual = []
    predictions = None
    if analysis is not None:
        if _json_config(analysis["config"]) != frozen["dsp"]:
            raise ValueError("This analysis did not use the frozen DSP settings.")
        tolerance = protocol["window_rounding_s"]
        if abs(analysis["analysis_start_s"] - start) > tolerance or abs(analysis["analysis_end_s"] - end) > tolerance:
            raise ValueError("The recording and analysis intervals differ. Check the WAV duration and reference window.")
        predictions = [float(time) for time in analysis["peak_times_s"] if start <= time < end]
    if scorable:
        actual = [event["event_time_s"] for event in central if event["scorable"]]
    peak_scores = event_metrics(actual, predictions, protocol["peak_match_tolerance_s"])
    event_note = ""
    if not actual:
        event_note = "Peak-event scoring unavailable: no complete scorable burst-maximum series."
    elif predictions is None:
        event_note = "Peak-event scoring unavailable: analysis failed."
    elif not predictions:
        event_note = "Precision undefined: no candidate markers in the interval."

    rows = []
    for method in METHODS:
        estimated = analysis[f"{method}_bpm"] if analysis is not None else None
        if analysis is None:
            status, reason = "input_error", str(input_error)
        else:
            status = "provisional" if estimated is not None else "unavailable"
            reason = analysis["rate_reason" if method == "peak" else "acf_reason"]
        notes = [recording.get("notes", ""), reference_reason if reference is None else ""]
        row = {key: recording[key] for key in ("recording_id", "dataset_role", "source_type")}
        row.update(method=method, analysis_start_s=start, analysis_end_s=end, reference_bpm=reference,
                   estimated_bpm=estimated, absolute_error_bpm=absolute_error_bpm(reference, estimated),
                   status=status, reason=reason, config_id=frozen["config_id"], candidate_count=None)
        if method == "peak":
            row.update(peak_scores, candidate_count=len(predictions) if predictions is not None else None)
            notes.append(event_note)
        else:
            row.update(dict.fromkeys(peak_scores))
        row["notes"] = " ".join(note for note in notes if note)
        rows.append(row)
    return rows


def summarize_rates(rows):
    """Summarize one condition, one cohort, and one pair of result rows per clip."""
    clips = {}
    groups = set()
    for row in rows:
        methods = clips.setdefault(row["recording_id"], {})
        if row["method"] not in METHODS or row["method"] in methods:
            raise ValueError("Use one peak row and one ACF row per clip in the same condition.")
        methods[row["method"]] = row
        groups.add((row["dataset_role"], row["source_type"], row.get("condition"), row.get("target_added_snr_db")))
    if len(groups) > 1 or any(set(methods) != set(METHODS) for methods in clips.values()):
        raise ValueError("Summarize one cohort and condition with both method rows for every clip.")
    if any(methods["peak"]["reference_bpm"] != methods["acf"]["reference_bpm"] for methods in clips.values()):
        raise ValueError("Both method rows for a clip must use the same reference.")

    paired = [methods for methods in clips.values()
              if all(methods[method]["absolute_error_bpm"] is not None for method in METHODS)]
    summaries = {}
    for method in METHODS:
        estimates = [methods[method] for methods in clips.values()]
        errors = [row["absolute_error_bpm"] for row in estimates if row["absolute_error_bpm"] is not None]
        n_valid = sum(row["estimated_bpm"] is not None for row in estimates)
        summaries[method] = {
            "valid_estimates": n_valid,
            "coverage": n_valid / len(clips) if clips else None,
            "n_errors": len(errors),
            "mae_bpm": fmean(errors) if errors else None,
            "paired_mae_bpm": fmean(methods[method]["absolute_error_bpm"] for methods in paired) if paired else None,
        }
    return {"recording_count": len(clips), "paired_count": len(paired), "methods": summaries,
            "valid_reference_count": sum(methods["peak"]["reference_bpm"] is not None for methods in clips.values())}


def main():
    parser = argparse.ArgumentParser(description="Validate recording and annotation CSVs for F2.")
    parser.add_argument("--recordings", type=Path, default=PROJECT_ROOT / "data" / "recordings.csv")
    parser.add_argument("--annotations", type=Path, default=PROJECT_ROOT / "data" / "annotations.csv")
    args = parser.parse_args()
    try:
        frozen = load_frozen_config()
        recordings, annotations = load_dataset(args.recordings, args.annotations, frozen=frozen)
    except (OSError, csv.Error, ValueError) as error:
        parser.error(str(error))
    print(f"Validated {len(recordings)} recording rows and {sum(map(len, annotations.values()))} annotation rows.")
    for role in ("development", "evaluation"):
        count = sum(row["dataset_role"] == role and row["source_type"] == "real" for row in recordings.values())
        print(f"{role.capitalize()} real recordings: {count}")
    print(f"Frozen settings: {frozen['config_id']}")


if __name__ == "__main__":
    main()
