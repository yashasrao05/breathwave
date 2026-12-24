"""GUI smoke checks; browser permission and real microphone capture are manual."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from test_audio import tone, wav_bytes
from test_processing import modulated_tone


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


class AppTests(unittest.TestCase):
    def test_evaluation_only_lists_recordings_with_a_local_wav(self):
        with TemporaryDirectory() as folder:
            wav = Path(folder) / "pilot.wav"
            recordings = {
                "pilot": {"source_type": "real", "dataset_role": "development", "wav_path": wav},
                "missing": {
                    "source_type": "real", "dataset_role": "development",
                    "wav_path": Path(folder) / "missing.wav",
                },
            }
            annotations = {"pilot": [], "missing": []}
            with patch("evaluation_view.load_dataset", return_value=(recordings, annotations)):
                app = AppTest.from_string("from evaluation_view import show_evaluation\nshow_evaluation()")
                app.run()
                self.assertFalse(app.exception)
                self.assertIn("available WAV files", app.info[0].value)
                self.assertFalse(app.selectbox)

                wav.write_bytes(wav_bytes(tone(), 16000, subtype="PCM_16"))
                app.run()
                app.selectbox[0].set_value("development").run()
                self.assertFalse(app.exception)
                self.assertEqual(app.multiselect[0].options, ["pilot"])
                self.assertEqual(app.multiselect[0].value, ["pilot"])

    def test_upload_view_starts_without_input(self):
        app = AppTest.from_file(str(APP_PATH)).run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(app.radio[0].value, "Upload WAV")
        self.assertEqual(len(app.get("file_uploader")), 1)
        self.assertTrue(app.button[0].disabled)

    def test_record_view_clears_previous_preparation(self):
        app = AppTest.from_file(str(APP_PATH)).run(timeout=30)
        app.session_state["audio_token"] = ("Upload WAV", "previous-recording")
        app.session_state["prepared_audio"] = {"status": "old result"}
        app.session_state["analysis"] = {"status": "old analysis"}
        app.radio[0].set_value("Record audio").run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.get("audio_input")), 1)
        self.assertNotIn("prepared_audio", app.session_state)
        self.assertNotIn("analysis", app.session_state)
        self.assertTrue(app.button[0].disabled)

    def test_upload_prepare_then_replace_with_corrupt_input(self):
        app = AppTest.from_file(str(APP_PATH)).run(timeout=30)
        audio = wav_bytes(modulated_tone(0.3, duration=30, sample_rate=44100), 44100, subtype="PCM_16")
        app.file_uploader[0].set_value(("test-tone.wav", audio, "audio/wav")).run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.get("audio")), 1)
        self.assertEqual([metric.value for metric in app.metric], ["30.0 s", "44,100 Hz", "Mono"])
        app.button[0].click().run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(app.success[0].value, "Audio filtered and envelope extracted successfully.")
        self.assertEqual(app.session_state["prepared_audio"]["sample_rate"], 16000)
        self.assertEqual(app.session_state["analysis"]["envelope_sample_rate"], 20)
        self.assertEqual(len(app.get("image")), 4)
        self.assertAlmostEqual(app.session_state["analysis"]["peak_bpm"], 18, delta=2)
        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertNotEqual(metrics["Peak BPM (provisional)"], "Unavailable")
        self.assertNotEqual(metrics["ACF BPM (provisional)"], "Unavailable")
        self.assertEqual(metrics["Signal quality"], "High")
        self.assertIn("BPM", metrics["Rate difference"])
        self.assertGreaterEqual(int(metrics["Candidate markers"]), 3)
        previous_rate = app.session_state["analysis"]["peak_bpm"]
        app.download_button[0].click().run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(app.session_state["analysis"]["peak_bpm"], previous_rate)
        app.file_uploader[0].set_value(("broken.wav", b"invalid", "audio/wav")).run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.error), 1)
        self.assertEqual(len(app.success), 0)
        self.assertNotIn("prepared_audio", app.session_state)
        self.assertNotIn("analysis", app.session_state)
        self.assertTrue(app.button[0].disabled)

    def test_silent_upload_reports_error_after_analyze(self):
        app = AppTest.from_file(str(APP_PATH)).run(timeout=30)
        audio = wav_bytes(tone(amplitude=0), 16000)
        app.file_uploader[0].set_value(("silence.wav", audio, "audio/wav")).run(timeout=30)
        app.button[0].click().run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertIn("No usable sound", app.error[0].value)
        self.assertIn("Signal quality: Low", app.error[0].value)
        self.assertEqual(len(app.success), 0)

    def test_recording_widget_accepts_staged_wav(self):
        app = AppTest.from_file(str(APP_PATH)).run(timeout=30)
        app.radio[0].set_value("Record audio").run(timeout=30)
        audio = wav_bytes(tone(), 16000, subtype="PCM_16")
        app.audio_input[0].set_value(("staged-recording.wav", audio, "audio/wav")).run(timeout=30)
        app.button[0].click().run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.get("audio")), 1)
        self.assertEqual(app.success[0].value, "Audio filtered and envelope extracted successfully.")
        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual(metrics["Peak BPM (provisional)"], "Unavailable")
        self.assertEqual(metrics["ACF BPM (provisional)"], "Unavailable")
        self.assertEqual(metrics["Signal quality"], "Low")
        self.assertEqual(metrics["Rate difference"], "Unavailable")
        self.assertEqual(metrics["Candidate markers"], "0")

    def test_detection_setting_change_clears_previous_estimate(self):
        app = AppTest.from_file(str(APP_PATH)).run(timeout=30)
        audio = wav_bytes(modulated_tone(0.3, duration=30), 16000, subtype="PCM_16")
        app.file_uploader[0].set_value(("engineering.wav", audio, "audio/wav")).run(timeout=30)
        app.button[0].click().run(timeout=30)
        self.assertIsNotNone(app.session_state["analysis"]["peak_bpm"])
        app.slider[0].set_value(0.30).run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertNotIn("analysis", app.session_state)
        self.assertNotIn("prepared_audio", app.session_state)
        self.assertNotIn("Peak BPM (provisional)", [metric.label for metric in app.metric])


if __name__ == "__main__":
    unittest.main()
