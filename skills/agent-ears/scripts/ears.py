#!/usr/bin/env python3
"""Let an agent hear a sound file: turn audio into numbers and a picture it can read.

  ears.py listen FILE [--png out.png] [--json out.json] [--start S --dur S]
  ears.py sync FILE --cues 1.20,3.45 [--window 0.25]
  ears.py compare A B

Needs ffmpeg on PATH and numpy. Everything runs locally. Video files work too.
"""
import argparse
import json
import re
import subprocess
import sys

import numpy as np

SR = 22050
HOP = 220            # about 10 ms
WIN = 1024
BANDS = [("sub", 20, 80), ("low", 80, 250), ("low-mid", 250, 1000),
         ("mid", 1000, 4000), ("high", 4000, 11025)]


def ffmpeg(args):
    p = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner"] + args, capture_output=True)
    if p.returncode:
        sys.exit("ffmpeg failed: " + p.stderr.decode(errors="replace")[-800:])
    return p


def cut_args(path, start=None, dur=None):
    a = []
    if start:
        a += ["-ss", str(start)]
    if dur:
        a += ["-t", str(dur)]
    return a + ["-i", path]


def load(path, start=None, dur=None):
    raw = ffmpeg(["-v", "error"] + cut_args(path, start, dur) +
                 ["-map", "0:a:0", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    if x.size < WIN:
        sys.exit("no usable audio in " + path)
    return x


def loudness(path, start=None, dur=None):
    err = ffmpeg(cut_args(path, start, dur) +
                 ["-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr.decode(errors="replace")
    summary = err[err.rfind("Summary:"):]

    def grab(pattern):
        m = re.search(pattern, summary)
        return float(m.group(1)) if m and "inf" not in m.group(1) else None
    return {"lufs": grab(r"I:\s+(-?[\d.]+|-inf) LUFS"),
            "true_peak_dbtp": grab(r"Peak:\s+(-?[\d.]+|-inf) dBFS"),
            "range_lu": grab(r"LRA:\s+(-?[\d.]+) LU")}


def spectrum(x):
    """Magnitudes, one row per hop. Row i is centred on i * HOP / SR seconds."""
    x = np.pad(x, (WIN // 2, WIN // 2))
    n = 1 + (x.size - WIN) // HOP
    w = np.hanning(WIN).astype(np.float32)
    out = np.empty((n, WIN // 2 + 1), np.float32)
    for a in range(0, n, 4000):
        b = min(n, a + 4000)
        idx = np.arange(a, b)[:, None] * HOP + np.arange(WIN)[None, :]
        out[a:b] = np.abs(np.fft.rfft(x[idx] * w, axis=1)) / (WIN / 4)
    return out


def level_db(x, hop=HOP):
    n = x.size // hop
    return 10 * np.log10((x[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-10)


def band_share(S):
    f = np.fft.rfftfreq(WIN, 1 / SR)
    p = (S ** 2).mean(0)
    total = p.sum() + 1e-20
    return {name: round(float(100 * p[(f >= lo) & (f < hi)].sum() / total), 1) for name, lo, hi in BANDS}


def flux(S):
    L = np.log1p(200 * S)
    d = np.maximum(0, np.diff(L, axis=0, prepend=np.zeros_like(L[:1]))).mean(1)
    return d


def onsets(x, S):
    """Where a listener would tap: peaks of spectral flux, snapped to the steepest rise in level."""
    d = flux(S)
    if d.max() < 1e-4:
        return []
    k = 40
    pad = np.pad(d, k, mode="edge")
    local = np.median(np.lib.stride_tricks.sliding_window_view(pad, 2 * k + 1), axis=1)[:d.size]
    thr = local * 1.6 + 0.08 * np.percentile(d, 99.5)
    f = np.fft.rfftfreq(WIN, 1 / SR)
    fine = 44                                              # 2 ms steps
    e = np.sqrt((x[:x.size // fine * fine].reshape(-1, fine) ** 2).mean(1) + 1e-12)
    hits, last = [], -99
    for i in range(d.size):
        a, b = max(0, i - 4), min(d.size, i + 5)
        if d[i] < thr[i] or d[i] < d[a:b].max() or i - last < 6:
            continue
        last = i
        c = int(i * HOP / fine)
        lo, hi = max(1, c - 15), min(e.size, c + 26)       # 30 ms back, 50 ms on
        t = i * HOP / SR
        if hi - lo > 2:
            t = (lo + int(np.argmax(np.diff(e[lo - 1:hi])))) * fine / SR
        row = S[i:i + 5].mean(0)
        centroid = float((f * row).sum() / (row.sum() + 1e-12))
        seg = e[c:c + 50]
        peak = 20 * np.log10(seg.max() + 1e-9) if seg.size else -99
        hits.append({"t": round(float(t), 3), "strength": float(d[i]), "level_db": round(float(peak), 1),
                     "tone": "dark" if centroid < 700 else "bright" if centroid > 3000 else "mid"})
    top = max((h["strength"] for h in hits), default=1)
    for h in hits:
        h["strength"] = round(h["strength"] / top, 2)
    return hits


def tempo(S):
    d = flux(S)
    fps = SR / HOP
    if d.size < fps * 6:
        return None
    d = d - np.convolve(d, np.ones(41) / 41, "same")
    ac = np.fft.irfft(np.abs(np.fft.rfft(d, 2 * d.size)) ** 2)[:d.size]
    ac /= ac[0] + 1e-12
    bpms = np.arange(60, 190, 0.1)

    def at(lag):
        return np.interp(lag, np.arange(ac.size), ac)
    lag = 60 * fps / bpms
    score = at(lag) + 0.5 * at(2 * lag) + 0.25 * at(4 * lag)
    score *= np.exp(-0.5 * (np.log2(bpms / 115) / 0.8) ** 2)
    i = int(score.argmax())
    rough = float(lag[i])
    # A 0.2% error drifts by a third of a second over a song, so fit period and phase to the whole length.
    beats = max(1, int((d.size - 1) / rough) - 1)
    soft = np.convolve(d, [0.25, 0.5, 0.25], "same")
    best = (-np.inf, rough, 0.0)
    for period in np.arange(rough * 0.99, rough * 1.01, max(0.25 / beats, rough * 2e-5)):
        phases = np.arange(0, period, 0.5)
        total = np.interp(phases[:, None] + np.arange(beats) * period, np.arange(d.size), soft).sum(1)
        k = int(total.argmax())
        if total[k] > best[0]:
            best = (float(total[k]), float(period), float(phases[k]))
    _, period, phase = best
    bpm = 60 * fps / period
    conf = float(np.clip(at(period), 0, 1))
    return {"bpm": round(bpm, 2), "first_beat": round(phase / fps, 3),
            "beat_seconds": round(60 / bpm, 5), "confidence": round(conf, 2),
            "steady": conf >= 0.25}


def quiet_parts(db, floor):
    out, start = [], None
    for i, v in enumerate(np.append(db, 0) < floor):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if (i - start) * HOP / SR >= 0.2:
                out.append([round(start * HOP / SR, 2), round(i * HOP / SR, 2)])
            start = None
    return out


def listen(path, start=None, dur=None):
    x = load(path, start, dur)
    S = spectrum(x)
    db = level_db(x)
    off = start or 0
    floor = max(-60.0, float(np.percentile(db, 95)) - 35)
    step = max(1, int(round(x.size / SR / 60)))            # at most about 60 rows
    per = int(step * SR / HOP)
    curve = [[round(off + i * HOP / SR, 1), round(float(10 * np.log10((10 ** (db[i:i + per] / 10)).mean())), 1)]
             for i in range(0, db.size, per)]
    hits = onsets(x, S)
    r = {"file": path, "seconds": round(x.size / SR, 3), **loudness(path, start, dur),
         "bands_percent": band_share(S), "tempo": tempo(S), "hits": hits,
         "quiet": quiet_parts(db, floor), "level_curve": curve}
    for h in hits:
        h["t"] = round(h["t"] + off, 3)
    r["quiet"] = [[round(a + off, 2), round(b + off, 2)] for a, b in r["quiet"]]
    if r["tempo"]:
        r["tempo"]["first_beat"] = round(r["tempo"]["first_beat"] + off, 3)
    return r


def picture(path, out, start=None, dur=None):
    ffmpeg(["-v", "error", "-y"] + cut_args(path, start, dur) +
           ["-filter_complex", "[0:a:0]aresample=44100,showspectrumpic=s=1400x500:mode=combined:scale=log:fscale=log:legend=1",
            "-frames:v", "1", "-update", "1", out])


def show(r, top):
    print("%s  %.2f s" % (r["file"], r["seconds"]))
    print("loudness %s LUFS, true peak %s dBTP, range %s LU" % (r["lufs"], r["true_peak_dbtp"], r["range_lu"]))
    print("energy   " + "  ".join("%s %.0f%%" % kv for kv in r["bands_percent"].items()))
    t = r["tempo"]
    if t:
        print("tempo    %.2f BPM, first beat %.3f s, confidence %.2f%s" % (
            t["bpm"], t["first_beat"], t["confidence"], "" if t["steady"] else "  (weak: probably no steady beat)"))
    print("quiet    " + (", ".join("%.2f-%.2f" % tuple(q) for q in r["quiet"][:20]) or "none"))
    loud = sorted(sorted(r["hits"], key=lambda h: -h["strength"])[:top], key=lambda h: h["t"])
    print("hits     %d found, strongest %d:" % (len(r["hits"]), len(loud)))
    for h in loud:
        print("  %8.3f s  strength %.2f  %6.1f dB  %s" % (h["t"], h["strength"], h["level_db"], h["tone"]))
    lo = min(v for _, v in r["level_curve"])
    print("level over time (dB):")
    for t0, v in r["level_curve"]:
        print("  %7.1f  %6.1f  %s" % (t0, v, "#" * int((v - max(lo, -70)) / 1.5) if v > -70 else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("listen")
    a.add_argument("file")
    a.add_argument("--png")
    a.add_argument("--json")
    a.add_argument("--start", type=float)
    a.add_argument("--dur", type=float)
    a.add_argument("--top", type=int, default=25)
    b = sub.add_parser("sync")
    b.add_argument("file")
    b.add_argument("--cues", required=True, help="comma-separated seconds")
    b.add_argument("--window", type=float, default=0.25)
    b.add_argument("--tolerance", type=float, default=0.04)
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    o = ap.parse_args()

    if o.cmd == "listen":
        r = listen(o.file, o.start, o.dur)
        show(r, o.top)
        if o.png:
            picture(o.file, o.png, o.start, o.dur)
            print("picture  " + o.png)
        if o.json:
            with open(o.json, "w") as f:
                json.dump(r, f, indent=1)
    elif o.cmd == "sync":
        x = load(o.file)
        hits = onsets(x, spectrum(x))
        bad = 0
        for cue in [float(v) for v in o.cues.split(",")]:
            near = [h for h in hits if abs(h["t"] - cue) <= o.window]
            if not near:
                bad += 1
                print("%8.3f  no hit within %.2f s" % (cue, o.window))
                continue
            h = min(near, key=lambda h: abs(h["t"] - cue))
            d = h["t"] - cue
            ok = abs(d) <= o.tolerance
            bad += not ok
            print("%8.3f  hit %8.3f  %+4.0f ms  %s" % (cue, h["t"], d * 1000, "ok" if ok else "LATE" if d > 0 else "EARLY"))
        sys.exit(1 if bad else 0)
    else:
        A, B = listen(o.a), listen(o.b)
        for k in ("seconds", "lufs", "true_peak_dbtp", "range_lu"):
            d = "" if A[k] is None or B[k] is None else "%+.2f" % (B[k] - A[k])
            print("%-16s %10s %10s  %s" % (k, A[k], B[k], d))
        for name, _, _ in BANDS:
            va, vb = A["bands_percent"][name], B["bands_percent"][name]
            print("%-16s %9.1f%% %9.1f%%  %+.1f" % (name, va, vb, vb - va))
        print("%-16s %10d %10d" % ("hits", len(A["hits"]), len(B["hits"])))


if __name__ == "__main__":
    main()
