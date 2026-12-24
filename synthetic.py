"""Generate repeatable acoustic examples for analysis and evaluation."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from dsp import AUDIO_CONFIG
from evaluation import mix_added_noise, run_experiment, white_noise


SYNTHETIC_SEED = 11
CARRIER_HZ = 700
SNR_RANGE_DB = (-5, 30)


def make_synthetic_wav(known_bpm, duration_s, added_snr_db=None, *, double_burst=False):
    """Return a playable float WAV and its achieved added SNR, if noise was added."""
    rate = AUDIO_CONFIG["sample_rate"]
    low_hz, high_hz = AUDIO_CONFIG["envelope_band_hz"]
    if not 60 * low_hz <= known_bpm <= 60 * high_hz:
        raise ValueError("Choose a known rate inside the app's BPM search range.")
    if not AUDIO_CONFIG["min_duration_s"] <= duration_s <= AUDIO_CONFIG["max_duration_s"]:
        raise ValueError("Choose a duration inside the app's supported range.")
    if added_snr_db is not None and not SNR_RANGE_DB[0] <= added_snr_db <= SNR_RANGE_DB[1]:
        raise ValueError("Choose an added SNR inside the supported range.")

    time = np.arange(round(duration_s * rate)) / rate
    phase = 2 * np.pi * (known_bpm / 60) * time
    if double_burst:
        envelope = 1 + 0.1 * np.sin(phase) + 0.65 * np.sin(2 * phase)
    else:
        envelope = 1 + 0.65 * np.sin(phase)
    samples = 0.08 * envelope * np.sin(2 * np.pi * CARRIER_HZ * time)

    achieved_snr_db = None
    if added_snr_db is not None:
        samples -= samples.mean()
        margin = round(AUDIO_CONFIG["edge_margin_s"] * rate)
        noise = white_noise(len(samples), "synthetic-demo", SYNTHETIC_SEED)
        samples, achieved_snr_db = mix_added_noise(samples, noise, slice(margin, len(samples) - margin),
                                                    added_snr_db, 1e-6)

    # Reserve playback headroom without clipping. Common gain preserves the SNR.
    peak = float(np.max(np.abs(samples)))
    if peak > 0.95:
        samples *= 0.95 / peak
    with BytesIO() as wav:
        sf.write(wav, samples, rate, format="WAV", subtype="FLOAT")
        return wav.getvalue(), achieved_snr_db


def run_synthetic_experiment(frozen, fixtures):
    """Run the regular evaluation pipeline on fixtures with known cycle counts."""
    margin = frozen["dsp"]["edge_margin_s"]
    with TemporaryDirectory(prefix="respiration-synthetic-") as folder:
        recordings = []
        for fixture in fixtures:
            duration = fixture["duration_s"]
            end = duration - margin
            window = end - margin
            cycles = fixture["bpm"] * window / 60
            if not cycles.is_integer():
                raise ValueError("Synthetic fixtures need a whole number of cycles in the analysis window.")
            wav, _ = make_synthetic_wav(fixture["bpm"], duration, double_burst=fixture["double_burst"])
            path = Path(folder) / f"clip-{len(recordings) + 1}.wav"
            path.write_bytes(wav)
            recordings.append({
                "recording_id": fixture["recording_id"], "dataset_role": "development", "source_type": "synthetic",
                "wav_path": path, "duration_s": duration, "analysis_start_s": margin, "analysis_end_s": end,
                "reference_method": "timed_count", "manual_complete_cycles": int(cycles),
                "reference_window_duration_s": window, "event_labels_scorable": False,
                "notes": "Known full-pattern cycles from generated modulation.",
            })
        return run_experiment(recordings, {}, frozen)
