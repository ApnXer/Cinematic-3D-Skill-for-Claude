"""Compare candidate music tracks at a glance: tempo + ASCII energy curves (full mix and bass) per second.
Drops show up as a jump in the bass line; pick a track whose drop lands where the trailer needs it.

    python music_scan.py <folder or files...>
Needs: numpy, librosa
"""
import glob, os, sys
import numpy as np
import librosa

files = []
for a in sys.argv[1:] or ["."]:
    files += sorted(glob.glob(os.path.join(a, "*.mp3")) + glob.glob(os.path.join(a, "*.wav"))) if os.path.isdir(a) else [a]
bars = " .:-=+*#%@"


def line(v):
    v = np.clip((v - v.max() + 30) / 30, 0, 0.999)
    return "".join(bars[int(x * len(bars))] for x in v)


for f in files:
    y, sr = librosa.load(f, sr=22050, mono=True, duration=120)
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512))
    fr = librosa.fft_frequencies(sr=sr, n_fft=2048)
    t = librosa.frames_to_time(np.arange(S.shape[1]), sr=sr, hop_length=512)
    per = lambda x: np.array([x[(t >= i) & (t < i + 1)].mean() for i in range(int(t[-1]))])
    L = 20 * np.log10(per(S[fr < 150].sum(0)) + 1e-6)
    F = 20 * np.log10(per(S.sum(0)) + 1e-6)
    jumps = np.diff(L)
    drops = sorted(int(i + 1) for i in np.argsort(jumps)[-3:] if jumps[i] > 5)
    print(f"{os.path.basename(f)}  {float(np.atleast_1d(tempo)[0]):.1f} bpm  {t[-1]:.0f}s  drops~ {drops}")
    print("  full |" + line(F)[:120])
    print("  bass |" + line(L)[:120])
print("  sec  |" + "".join(str(i // 10 % 10) if i % 10 == 0 else " " for i in range(120)))
