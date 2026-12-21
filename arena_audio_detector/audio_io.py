import wave

import numpy as np


def load_wav(path, target_sr=48000):
    """读取 WAV -> (单声道 float32 波形, 采样率)"""
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        ch = w.getnchannels()
        sw = w.getsampwidth()
        n = w.getnframes()
        raw = w.readframes(n)
    dtype = {1: np.uint8, 2: np.int16, 4: np.int32}[sw]
    x = np.frombuffer(raw, dtype=dtype).astype(np.float64)
    if sw == 1:
        x -= 128
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    scale = {1: 128.0, 2: 32768.0, 4: 2147483648.0}[sw]
    x = x / scale
    if sr != target_sr:
        x = _resample_linear(x, sr, target_sr)
    return x.astype(np.float32), target_sr


def _resample_linear(x, sr_old, sr_new):
    n_out = int(round(len(x) * sr_new / sr_old))
    t_new = np.linspace(0, len(x) - 1, n_out)
    return np.interp(t_new, np.arange(len(x)), x)
