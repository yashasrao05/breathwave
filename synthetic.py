"""Generate repeatable acoustic examples for the Synthetic tab."""

from io import BytesIO

import numpy as np
import soundfile as sf

from dsp import AUDIO_CONFIG
from evaluation import mix_added_noise, white_noise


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
