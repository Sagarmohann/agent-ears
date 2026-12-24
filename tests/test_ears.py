"""Builds a click track with known answers and checks what the ears report. Run: python tests/test_ears.py"""
import os
import sys
import tempfile
import wave

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "skills", "agent-ears", "scripts"))
import ears  # noqa: E402

SR = 48000


def write(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


rng = np.random.default_rng(1)
with tempfile.TemporaryDirectory() as d:
    x = rng.normal(0, 0.0005, SR * 20)
    beats = 0.25 + np.arange(32) * 0.6                     # 100 BPM
    beats = beats[beats < 19.5]
    for b in beats:
        i = int(b * SR)
        n = int(0.08 * SR)
        t = np.arange(n) / SR
        x[i:i + n] += 0.6 * np.sin(2 * np.pi * 900 * t) * np.exp(-t * 60)
    p = os.path.join(d, "clicks.wav")
    write(p, x)
    r = ears.listen(p)
    got = np.array([h["t"] for h in r["hits"]])
    err = np.array([np.abs(got - b).min() for b in beats])
    assert len(got) == len(beats), (len(got), len(beats))
    assert err.max() < 0.012, err.max()
    assert abs(r["tempo"]["bpm"] - 100) < 0.6 and r["tempo"]["steady"], r["tempo"]

    t = r["tempo"]
    drift = abs(t["first_beat"] + (len(beats) - 1) * t["beat_seconds"] - beats[-1])
    assert drift < 0.025, "the beat grid drifts by %.3f s" % drift

    y = rng.normal(0, 0.2, SR * 6)
    y[SR * 2:SR * 3] = 0
    p = os.path.join(d, "gap.wav")
    write(p, y)
    r = ears.listen(p)
    assert len(r["quiet"]) == 1 and abs(r["quiet"][0][0] - 2) < 0.03 and abs(r["quiet"][0][1] - 3) < 0.03, r["quiet"]
    assert ears.listen(p, start=1.5, dur=3)["quiet"][0][0] == r["quiet"][0][0]

    write(p, np.zeros(SR * 7))
    assert ears.listen(p)["hits"] == []
    ears.picture(os.path.join(d, "clicks.wav"), os.path.join(d, "a.png"))
    assert os.path.getsize(os.path.join(d, "a.png")) > 10000
print("ok: %d hits within %.0f ms, tempo, silence and picture" % (len(beats), err.max() * 1000))
