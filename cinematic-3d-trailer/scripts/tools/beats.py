"""Beat / hit analysis of a music file -> the timing grid every cut and effect is placed on.

    python beats.py <audio> [--start 0] [--dur 90] [--bpm 100] [--json out.json]

Prints tempo, beat times, downbeats (every 4th beat, phase picked by bass energy), the strongest hits
(onset strength x median), bass-energy jumps (= drops) and a loudness curve. Times in seconds of the FILE.
Needs: numpy, librosa  (pip install librosa)
"""
import argparse, json
import numpy as np
import librosa

ap = argparse.ArgumentParser()
ap.add_argument("audio")
ap.add_argument("--start", type=float, default=0.0)
ap.add_argument("--dur", type=float, default=None)
ap.add_argument("--bpm", type=float, default=None, help="tempo hint if detection doubles/halves")
ap.add_argument("--json", default=None)
a = ap.parse_args()

y, sr = librosa.load(a.audio, sr=44100, mono=True, offset=a.start, duration=a.dur)
hop = 512
oenv = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
kw = {"start_bpm": a.bpm} if a.bpm else {}
tempo, beats = librosa.beat.beat_track(onset_envelope=oenv, sr=sr, hop_length=hop, units="time", **kw)
tempo = float(np.atleast_1d(tempo)[0])
beats = beats + a.start

# bass energy (kick/808) per frame
S = np.abs(librosa.stft(y, n_fft=4096, hop_length=hop))
fr = librosa.fft_frequencies(sr=sr, n_fft=4096)
t = librosa.frames_to_time(np.arange(S.shape[1]), sr=sr, hop_length=hop) + a.start
bass = S[fr < 120].sum(0)


def bass_at(x):
    i = np.searchsorted(t, x)
    return float(bass[max(0, i - 2):i + 4].mean()) if i < len(bass) else 0.0


# downbeat phase = the beat phase (0..3) with the most bass
phase = int(np.argmax([np.mean([bass_at(b) for b in beats[p::4]] or [0]) for p in range(4)])) if len(beats) >= 8 else 0
downbeats = beats[phase::4]

on = librosa.onset.onset_detect(onset_envelope=oenv, sr=sr, hop_length=hop, units="time")
st = oenv[librosa.time_to_frames(on, sr=sr, hop_length=hop)]
med = float(np.median(st)) if len(st) else 1.0
hits = [(float(o + a.start), float(s / med)) for o, s in zip(on, st) if s > 2.5 * med]

# drops: biggest rises of bass loudness between consecutive half-seconds
step = 0.5
nseg = int((t[-1] - a.start) / step)
lb = np.array([20 * np.log10(bass[(t >= a.start + i * step) & (t < a.start + (i + 1) * step)].mean() + 1e-6)
               for i in range(nseg)])
jumps = np.diff(lb)
drops = sorted([(a.start + (i + 1) * step, float(jumps[i])) for i in np.argsort(jumps)[-5:] if jumps[i] > 4])
rms = librosa.feature.rms(y=y, hop_length=hop)[0]
tr = librosa.times_like(rms, sr=sr, hop_length=hop) + a.start
loud = [(a.start + i * step, float(20 * np.log10(rms[(tr >= a.start + i * step) & (tr < a.start + (i + 1) * step)].mean() + 1e-9)))
        for i in range(nseg)]

print(f"file {a.audio}  {len(y) / sr:.2f}s analysed from {a.start:.2f}s")
print(f"tempo {tempo:.2f} BPM  -> beat {60 / tempo:.3f}s, bar {240 / tempo:.3f}s, 30fps frames/beat {1800 / tempo:.2f}")
print("beats:     ", " ".join(f"{b:.3f}" for b in beats))
print("downbeats: ", " ".join(f"{b:.3f}" for b in downbeats))
print("hits (x median strength):", " ".join(f"{o:.2f}({s:.0f})" for o, s in hits))
print("drops (bass +dB):", " ".join(f"{d:.1f}s(+{j:.0f})" for d, j in drops))
print("loudness dB / 0.5s:", " ".join(f"{x:.1f}:{v:.0f}" for x, v in loud))
if a.json:
    json.dump({"tempo": tempo, "beats": [float(b) for b in beats], "downbeats": [float(b) for b in downbeats],
               "hits": hits, "drops": drops, "loudness": loud}, open(a.json, "w"), indent=1)
    print("json ->", a.json)
