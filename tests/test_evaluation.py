"""Hand-checkable evaluation examples. No recordings or result rows are produced."""

import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from dsp import analyze_audio, prepare_audio, read_wav
from evaluation import (
    ANNOTATION_FIELDS,
    RECORDING_FIELDS,
    event_metrics,
    load_dataset,
    load_frozen_config,
    match_events,
    score_recording,
    summarize_rates,
)
from test_audio import wav_bytes
from test_processing import modulated_tone


def recording_row(**changes):
    return dict(
        recording_id="test", participant_id="test-participant", file_path="data/test.wav",
        dataset_role="evaluation", source_type="synthetic", duration_s="60",
        analysis_start_s="5", analysis_end_s="55", reference_method="event_timestamps",
        manual_complete_cycles="", reference_window_duration_s="", event_labels_scorable="true",
    ) | changes


def event_rows(times, *, event_type="cycle_burst_maximum"):
    return [dict(recording_id="test", event_index=index, event_time_s=time, event_type=event_type,
                 labeler_id="test-labeler", scorable="true")
            for index, time in enumerate(times, 1)]


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.frozen = load_frozen_config()

    def load(self, recordings, events=()):
        tables = (self.root / "recordings.csv", self.root / "annotations.csv")
        for path, rows, fields in zip(tables, (recordings, events), (RECORDING_FIELDS, ANNOTATION_FIELDS)):
            with path.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
        return load_dataset(*tables, project_root=self.root, frozen=self.frozen)

    def analysis(self, peak, acf, times=()):
        return {"config": self.frozen["dsp"], "analysis_start_s": 5.0, "analysis_end_s": 55.0,
                "peak_bpm": peak, "acf_bpm": acf, "peak_times_s": times,
                "rate_reason": "peak test", "acf_reason": "ACF test"}

    def test_header_only_tables_and_empty_summary(self):
        self.assertEqual(self.load([]), ({}, {}))
        summary = summarize_rates([])
        self.assertEqual(summary["recording_count"], 0)
        self.assertIsNone(summary["methods"]["peak"]["coverage"])
        self.assertIsNone(summary["methods"]["acf"]["mae_bpm"])

    def test_rejects_bad_metadata_and_annotations(self):
        cases = [
            ([recording_row(analysis_end_s="54")], [], "analysis interval"),
            ([recording_row(duration_s="NaN")], [], "finite number"),
            ([recording_row(file_path="../outside.wav")], [], "project folder"),
            ([recording_row(), recording_row(recording_id="other", dataset_role="development")], [], "unique"),
            ([recording_row()], [event_rows([10])[0] | {"recording_id": "other"}], "unknown recording_id"),
            ([recording_row()], event_rows([15, 15]), "increasing"),
            ([recording_row()], [event_rows([15])[0], event_rows([15, 20], event_type="inhale_start")[1]], "event type"),
            ([recording_row(reference_method="timed_count", manual_complete_cycles="10",
                            reference_window_duration_s="49")], [], "full analysis-window"),
        ]
        for recordings, events, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                self.load(recordings, events)

    def test_timestamp_window_and_peak_event_scores(self):
        rows, events = self.load([recording_row()], event_rows([4, 5, 10, 15, 55]))
        peak, acf = score_recording(rows["test"], events["test"],
                                    self.analysis(13, 12, [4.9, 5.5, 10.2, 10.3, 55]), self.frozen)
        self.assertEqual(peak["reference_bpm"], 12)
        self.assertEqual(peak["absolute_error_bpm"], 1)
        self.assertEqual(acf["absolute_error_bpm"], 0)
        self.assertEqual((peak["tp"], peak["fp"], peak["fn"]), (2, 1, 1))
        self.assertAlmostEqual(peak["f1"], 2 / 3)
        self.assertIsNone(acf["f1"])

    def test_onsets_and_uncertain_event_series_keep_rate_but_skip_event_scores(self):
        cases = [event_rows([6, 11, 16], event_type="inhale_start"), event_rows([6, 11, 16])]
        cases[1][1]["scorable"] = "false"
        for source in cases:
            with self.subTest(source=source):
                recordings, annotations = self.load([recording_row()], source)
                peak, _ = score_recording(recordings["test"], annotations["test"],
                                          self.analysis(12, 12, [6, 11, 16]), self.frozen)
                self.assertEqual(peak["reference_bpm"], 12)
                self.assertIsNone(peak["f1"])
                self.assertIn("scoring unavailable", peak["notes"])

    def test_match_count_first_and_timing_error_second(self):
        count, error = match_events([6, 6.8], [5.55, 6.4], 0.5)
        self.assertEqual(count, 2)
        self.assertAlmostEqual(error, 0.85)
        count, error = match_events([10], [9.55, 10.1], 0.5)
        self.assertEqual(count, 1)
        self.assertAlmostEqual(error, 0.1)

    def test_zero_predictions_and_failed_analysis_are_different(self):
        recordings, annotations = self.load([recording_row()], event_rows([6, 11, 16]))
        peak, _ = score_recording(recordings["test"], annotations["test"], self.analysis(None, 12), self.frozen)
        self.assertEqual((peak["tp"], peak["fp"], peak["fn"]), (0, 0, 3))
        self.assertEqual((peak["recall"], peak["f1"]), (0.0, 0.0))
        self.assertIsNone(peak["precision"])
        self.assertIsNone(peak["absolute_error_bpm"])
        failure = score_recording(recordings["test"], annotations["test"], None, self.frozen, input_error="Missing WAV")
        self.assertTrue(all(row["status"] == "input_error" and row["f1"] is None for row in failure))
        self.assertIsNone(event_metrics([], [], 0.5)["recall"])

    def test_timed_counts_and_summary_denominators(self):
        rows, events = self.load([
            recording_row(reference_method="timed_count", manual_complete_cycles="10", reference_window_duration_s="50"),
            recording_row(recording_id="second", file_path="second.wav", reference_method="timed_count",
                          manual_complete_cycles="15", reference_window_duration_s="50"),
            recording_row(recording_id="third", file_path="third.wav", reference_method="timed_count"),
        ])
        scored = []
        for key, estimates in zip(rows, [(14, 13), (None, 21), (20, None)]):
            scored.extend(score_recording(rows[key], events[key], self.analysis(*estimates), self.frozen))
        summary = summarize_rates(scored)
        self.assertEqual(summary["valid_reference_count"], 2)
        self.assertEqual(summary["paired_count"], 1)
        self.assertEqual(summary["methods"]["peak"],
                         {"valid_estimates": 2, "coverage": 2 / 3, "n_errors": 1, "mae_bpm": 2, "paired_mae_bpm": 2})
        self.assertEqual(summary["methods"]["acf"],
                         {"valid_estimates": 2, "coverage": 2 / 3, "n_errors": 2, "mae_bpm": 2, "paired_mae_bpm": 1})
        with self.assertRaisesRegex(ValueError, "one cohort"):
            summarize_rates([row | {"dataset_role": "development"} if row["recording_id"] == "second" else row
                             for row in scored])

    def test_pipeline_scores_with_frozen_settings_and_rejects_drift(self):
        rows, events = self.load([recording_row(reference_method="timed_count", manual_complete_cycles="15",
                                                reference_window_duration_s="50")])
        prepared = prepare_audio(read_wav(wav_bytes(modulated_tone(0.3), 16000)))
        result = score_recording(rows["test"], events["test"], analyze_audio(prepared), self.frozen)
        self.assertTrue(all(row["absolute_error_bpm"] < 0.2 and row["config_id"] == "f2-baseline-v1" for row in result))
        with self.assertRaisesRegex(ValueError, "frozen DSP settings"):
            score_recording(rows["test"], [], analyze_audio(prepared, prominence_fraction=0.3), self.frozen)
        with self.assertRaisesRegex(ValueError, "intervals differ"):
            score_recording(rows["test"], [], self.analysis(18, 18) | {"analysis_end_s": 54}, self.frozen)
