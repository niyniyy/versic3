"""Audio -> constant-Q spectrogram in decibels, scaled to 0..1. Needs librosa."""

import numpy as np

from .labels import HOP, LOW, N_BINS, SR


def load_audio(path: str):
    import librosa
    y, _ = librosa.load(path, sr=SR, mono=True)
    return y


def cqt_db(y):
    import librosa
    C = np.abs(librosa.cqt(y, sr=SR, hop_length=HOP, fmin=librosa.midi_to_hz(LOW),
                           n_bins=N_BINS, bins_per_octave=36))
    return librosa.amplitude_to_db(C, ref=np.max, top_db=80.0)


def normalise(db):
    return ((db + 80.0) / 80.0).astype(np.float32)


def audio_to_features(path: str):
    """Returns (X float32 (N_BINS, T) in 0..1, db for onset strength)."""
    db = cqt_db(load_audio(path))
    return normalise(db), db
