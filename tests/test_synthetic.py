"""Checks for the generated WAVs and their separate analysis tab."""

from pathlib import Path
import unittest

import numpy as np
from streamlit.testing.v1 import AppTest

from dsp import analyze_audio, prepare_audio, read_wav
from synthetic import make_synthetic_wav


class SyntheticTests(unittest.TestCase):
    def test_clean_rates_and_double_burst_use_the_wav_pipeline(self):
        for known_bpm, double_burst, expected in ((12, False, 12), (18, False, 18), (24, False, 24), (12, True, 24)):
            with self.subTest(known_bpm=known_bpm, double_burst=double_burst):
                wav, achieved_snr = make_synthetic_wav(known_bpm, 60, double_burst=double_burst)
                recording = read_wav(wav)
                self.assertIsNone(achieved_snr)
                self.assertEqual((recording["channels"], recording["duration_s"]), (1, 60.0))
                result = analyze_audio(prepare_audio(recording))
                self.assertAlmostEqual(result["peak_bpm"], expected, delta=0.5)
                self.assertAlmostEqual(result["acf_bpm"], expected, delta=0.5)

    def test_fixed_seed_and_snr_on_the_decoded_audio(self):
        clean, _ = make_synthetic_wav(18, 45)
        noisy, snr = make_synthetic_wav(18, 45, -5)
        repeated, repeated_snr = make_synthetic_wav(18, 45, -5)
        self.assertEqual(snr, repeated_snr)
        clean_audio = read_wav(clean)["original_audio"][:, 0]
        noisy_recording = read_wav(noisy)
        repeated_recording = read_wav(repeated)
        self.assertEqual(noisy_recording["source_sample_rate"], repeated_recording["source_sample_rate"])
        np.testing.assert_array_equal(noisy_recording["original_audio"], repeated_recording["original_audio"])
        noisy_audio = noisy_recording["original_audio"][:, 0]
        centered = clean_audio - clean_audio.mean()
        central = slice(5 * 16000, 40 * 16000)
        signal_power = np.mean(centered[central]**2)
        added_power = np.mean((noisy_audio[central] - centered[central])**2)
        self.assertAlmostEqual(float(10 * np.log10(signal_power / added_power)), -5, places=5)
        self.assertAlmostEqual(snr, -5, places=6)
        self.assertLessEqual(float(np.max(np.abs(noisy_audio))), 0.95 + 1e-7)

    def test_synthetic_tab_renders_and_clears_without_creating_real_results(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=30)
        app.checkbox[0].check().run(timeout=30)
        next(button for button in app.button if button.label == "Generate and analyze synthetic audio").click().run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual(metrics["Known synthetic BPM"], "18")
        self.assertEqual(metrics["Achieved added SNR"], "10.0 dB")
        self.assertEqual(len(app.get("image")), 4)
        self.assertEqual(app.download_button[0].label, "Download synthetic WAV")
        self.assertNotIn("analysis", app.session_state)
        self.assertNotIn("evaluation_result", app.session_state)

        next(slider for slider in app.slider if slider.label == "Synthetic duration (s)").set_value(45).run(timeout=30)
        self.assertNotIn("synthetic_result", app.session_state)
        self.assertEqual(len(app.get("image")), 0)
