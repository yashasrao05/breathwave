"""Verify F3 with temporary generated audio and arithmetic fixtures."""

import csv
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from streamlit.testing.v1 import AppTest

from evaluation import (RESULT_FIELDS, csv_text, experiment_manifest, load_frozen_config,
                        mix_added_noise, run_experiment, summarize_experiment, white_noise)
from test_audio import wav_bytes
from test_processing import modulated_tone


def fixture_recording(path):
    return {
        "recording_id": "generated-fixture", "dataset_role": "evaluation", "source_type": "synthetic",
        "wav_path": path, "duration_s": 30.0, "analysis_start_s": 5.0, "analysis_end_s": 25.0,
        "reference_method": "timed_count", "manual_complete_cycles": 6, "reference_window_duration_s": 20.0,
        "event_labels_scorable": False,
    }


def trial_row(clip, seed, method, error):
    return {
        "run_id": "arithmetic-test", "config_id": "f2-baseline-v1", "recording_id": clip,
        "dataset_role": "evaluation", "source_type": "synthetic", "condition": "added_white_noise",
        "target_added_snr_db": 5, "noise_seed": seed, "method": method, "reference_bpm": 18.0,
        "estimated_bpm": None if error is None else 18.0 + error, "absolute_error_bpm": error,
    }


class ExperimentTests(unittest.TestCase):
    def test_source_window_snr_and_unclipped_deterministic_noise(self):
        source = np.sin(np.arange(2400) * 0.3)
        source_before = source.copy()
        window = slice(500, 1800)
        direction = white_noise(len(source), "one", 11)
        np.testing.assert_array_equal(direction, white_noise(len(source), "one", 11))
        self.assertFalse(np.array_equal(direction, white_noise(len(source), "one", 22)))
        self.assertFalse(np.array_equal(direction, white_noise(len(source), "two", 11)))

        for target in (20, 10, 5, 0, -5):
            mixture, achieved = mix_added_noise(source, direction, window, target, 1e-6)
            delta = mixture - source
            self.assertAlmostEqual(achieved, target, places=9)
            central_ratio = np.mean(source[window] ** 2) / np.mean(delta[window] ** 2)
            self.assertAlmostEqual(10 * np.log10(central_ratio), target, places=9)
            self.assertAlmostEqual(float(np.corrcoef(delta, direction)[0, 1]), 1.0)
        self.assertGreater(float(np.max(np.abs(mixture))), 1.0)
        np.testing.assert_array_equal(source, source_before)

    def test_full_schedule_and_exports_for_generated_stereo_wav(self):
        frozen = load_frozen_config()
        audio = modulated_tone(0.3, duration=30, sample_rate=8000)
        encoded = wav_bytes(np.column_stack((audio + 0.02, 0.5 * audio)), 8000)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "generated.wav"
            path.write_bytes(encoded)
            recording = fixture_recording(path)
            rows = run_experiment([recording], {}, frozen)
            repeat = run_experiment([recording], {}, frozen)
            self.assertEqual(path.read_bytes(), encoded)
        self.assertEqual(len(rows), 32)
        self.assertTrue(all((row | {"run_id": repeated["run_id"]}) == repeated for row, repeated in zip(rows, repeat)))
        self.assertEqual({row["source_type"] for row in rows}, {"synthetic"})
        self.assertEqual({row["reference_bpm"] for row in rows}, {18.0})
        original, noisy = rows[:2], rows[2:]
        self.assertTrue(all(row["condition"] == "original" and row["noise_seed"] is None
                            and row["target_added_snr_db"] is None and row["achieved_added_snr_db"] is None for row in original))
        self.assertTrue(all(abs(row["estimated_bpm"] - 18) < 0.5 for row in original))
        schedule = {(row["noise_seed"], row["target_added_snr_db"], row["method"]) for row in noisy}
        self.assertEqual(schedule, {(seed, snr, method) for seed in (11, 22, 33)
                                   for snr in (20, 10, 5, 0, -5) for method in ("peak", "acf")})
        for first, second in zip(noisy[::2], noisy[1::2]):
            self.assertAlmostEqual(first["achieved_added_snr_db"], first["target_added_snr_db"], places=9)
            self.assertEqual(first["achieved_added_snr_db"], second["achieved_added_snr_db"])
        exported = list(csv.DictReader(StringIO(csv_text(rows, RESULT_FIELDS))))
        self.assertEqual(len(exported), 32)
        self.assertEqual(exported[0]["noise_seed"], "")
        self.assertEqual(exported[0]["achieved_added_snr_db"], "")
        self.assertEqual(exported[0]["tp"], "")
        manifest = experiment_manifest(rows, frozen)
        self.assertEqual(manifest["configuration"]["noise"]["seeds"], [11, 22, 33])
        self.assertEqual(manifest["recordings"], [dict(recording_id="generated-fixture",
                                                      analysis_start_s=5.0, analysis_end_s=25.0)])

        app = AppTest.from_string("""
import streamlit as st
from evaluation_view import show_experiment_results
show_experiment_results(st.session_state.rows, st.session_state.manifest)
""")
        app.session_state["rows"] = rows
        app.session_state["manifest"] = manifest
        app.run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.dataframe), 3)
        self.assertEqual(len(app.get("image")), 1)
        self.assertEqual(len(app.download_button), 4)

    def test_zero_power_and_missing_file_keep_all_trial_rows(self):
        frozen = load_frozen_config()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "unusable.wav"
            recording = fixture_recording(path)
            missing_rows = run_experiment([recording], {}, frozen)
            path.write_bytes(wav_bytes(np.zeros(8000 * 30), 8000))
            silent_rows = run_experiment([recording], {}, frozen)
        self.assertIn("Could not use the WAV", missing_rows[0]["reason"])
        self.assertIn("nonzero", silent_rows[2]["reason"])
        for rows in (missing_rows, silent_rows):
            self.assertEqual(len(rows), 32)
            self.assertTrue(all(row["status"] == "input_error" and row["estimated_bpm"] is None
                                and row["achieved_added_snr_db"] is None for row in rows))
            self.assertTrue(all(row["coverage"] == 0 and row["mae_bpm"] is None for row in summarize_experiment(rows)))
            exported = list(csv.DictReader(StringIO(csv_text(rows, RESULT_FIELDS))))
            self.assertEqual(exported[-1]["estimated_bpm"], "")
            self.assertEqual(exported[-1]["status"], "input_error")

    def test_equal_recording_weight_and_same_valid_trials(self):
        rows = [trial_row(clip, seed, method, error)
                for clip, seed, peak, acf in (("A", 11, 2, 6), ("A", 22, 4, None),
                                              ("B", 11, 9, 1), ("B", 22, None, 3))
                for method, error in (("peak", peak), ("acf", acf))]
        peak, acf = summarize_experiment(rows)
        self.assertEqual((peak["mae_bpm"], acf["mae_bpm"]), (6.0, 4.0))
        self.assertEqual((peak["paired_mae_bpm"], acf["paired_mae_bpm"]), (5.5, 3.5))
        self.assertEqual(peak["coverage"], 0.75)
        self.assertEqual(peak["paired_trials"], 2)
        self.assertEqual(peak["recordings_with_error"], 2)

    def test_synthetic_sweep_works_without_real_recordings(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
        with patch("evaluation_view.load_dataset", return_value=({}, {})):
            app.run(timeout=30)
            self.assertFalse(app.exception)
            self.assertTrue(any("No real recordings" in item.value for item in app.info))
            sweep = next(button for button in app.button if button.label == "Run synthetic SNR sweep")
            sweep.click().run(timeout=45)
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            result = app.session_state["synthetic_evaluation_result"]
            rows = result["rows"]
            self.assertEqual({row["source_type"] for row in rows}, {"synthetic"})
            self.assertEqual({row["reference_bpm"] for row in rows}, {18})
            self.assertEqual(len(rows), 32)
            self.assertEqual({row["target_added_snr_db"] for row in rows}, {None, 20, 10, 5, 0, -5})
            self.assertEqual({row["noise_seed"] for row in rows}, {None, 11, 22, 33})
            self.assertTrue(all(row["estimated_bpm"] is not None for row in rows))
            self.assertEqual(len(app.dataframe), 3)
            self.assertEqual(len(app.download_button), 4)
            self.assertNotIn("evaluation_result", app.session_state)

            signal = next(radio for radio in app.radio if radio.label == "Demo signal")
            signal.set_value(signal.options[1]).run(timeout=30)
            self.assertNotIn("synthetic_evaluation_result", app.session_state)
