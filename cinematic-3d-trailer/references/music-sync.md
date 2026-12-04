# Finding music, editing it, and putting the picture on the beat

## 1. Sources and licence

- **Pixabay Music** (pixabay.com/music): the Pixabay Content License allows commercial use without attribution. Still note title and artist and mention them in the wrap-up. Search terms: "phonk trailer", "cyberpunk", "aggressive bass drop", "technology trailer", "epic hybrid". MP3 links look like `https://cdn.pixabay.com/download/audio/<yyyy>/<mm>/<dd>/audio_<id>.mp3`. Find them in the browser on the track page (network tab / download button), then download with `curl -L -A "Mozilla/5.0" -o name.mp3 <url>`.
- Other sources: YouTube Audio Library, Uppbeat, Mixkit. Read each licence. No commercial chart songs, no YouTube rips of other people's music.
- Download 5–15 candidates to `src/music/`.

## 2. Choosing

```bash
python <skill>/scripts/tools/music_scan.py src/music
```
Shows tempo, energy (full/bass) per second and drop positions. You want:
- a clear **drop** (bass jump ≥ 8 dB), ideally with a short build before it;
- 90–150 BPM. Phonk and trap around 100–110 BPM give 2.3 s bars, ideal feature-shot lengths;
- a part that works as an **intro** (atmosphere, riser, a single hit) and a distinctive **final hit**.
For the two or three best tracks, look at a mel spectrogram if unsure.

## 3. Measuring

```bash
python <skill>/scripts/tools/beats.py src/music/track.mp3 --dur 70 [--bpm 103] --json work/beats.json
```
Returns beats, downbeats (bar starts), the strongest hits (multiples of the median) and drops. If the tempo is
detected halved or doubled, pass `--bpm` as a hint. Bar length = 240/BPM s. At 102 BPM ≈ 2.353 s ≈ 70.6 frames
at 30 fps.

## 4. Cutting to length (ffmpeg)

Pattern from a 32 s trailer:
- Segment A = intro (track 0.046–4.760 s) up to the drop.
- Segment B = from the track's drop (21.258 s), delayed by 4.714 s, so the drop lands exactly at 4.714 s in the trailer.
- Segment C = the same intro hit once more as the final hit at 29.966 s.
- Then fade out, trim to 32 s, limiter.
```bash
ffmpeg -y -v error -i src/music/track.mp3 -filter_complex "\
[0:a]atrim=0.046:4.760,asetpts=PTS-STARTPTS,afade=t=out:st=4.684:d=0.03[a];\
[0:a]atrim=21.258:47.8,asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st=25.70:d=0.85,adelay=4714|4714[b];\
[0:a]atrim=0.046:3.6,asetpts=PTS-STARTPTS,afade=t=out:st=2.4:d=1.15,volume=0.95,adelay=29966|29966[c];\
[a][b][c]amix=inputs=3:normalize=0:duration=longest,afade=t=out:st=31.35:d=0.65,atrim=0:32,alimiter=limit=0.95:level=false[o]" \
-map "[o]" -ar 48000 -ac 2 audio/trailer_music.wav
```
Rules:
- Cut the audio **on transients** (just before a kick). Mini fades (10–30 ms) prevent clicks.
- `amix normalize=0`, otherwise everything gets quieter. `alimiter` at the end against clipping.
- Then run `beats.py` again on the **finished** WAV. Its hit times are the final beat grid.
- Check levels: `ffmpeg -i audio/trailer_music.wav -af volumedetect -f null -` (max ≈ −1…0 dB, mean ≈ −10…−14 dB).

## 5. Beat grid → shot list

1. List the hits of the finished WAV and convert them to frames: `frame = round(t * 30)`.
2. Put cuts on bar or half-bar starts. A feature shot = 1 bar. Hero shots = 1.5–2 bars.
3. Special hits (drop, snare fills, single hits) get visual accents: flash, punch, slam text, glitch.
4. Keep the shot list as a table with start/end frames. The same numbers go into the Blender shot lengths
   (`n = end - start`) and the EffectCraft placement: one source of truth for everything.

Example (102 BPM, 30 fps):

| Shot | Trailer time | Frames | Length | Accent |
|---|---|---|---|---|
| logo_reveal | 0 – 4.714 | 0–141 | 141 | flicker on intro hits, rush into the drop |
| tunnel | 4.714 – 7.059 | 141–212 | 71 | flash 70 %, claim line 1 / line 2 on the half bar |
| ui_slam | 7.059 – 9.381 | 212–281 | 69 | flash 100 %, punch 110 %, shake |
| … | | | | |
| end_slam | 29.966 – 32.0 | 899–960 | 61 | final hit: logo slam, flash, punch 112 % |

## 6. Common mistakes

- Picture placed on beats from the **original** file instead of the edited one: everything is shifted by the offset.
- A cut 1–2 frames **after** the hit feels sluggish. The cut belongs exactly on the hit's frame, and so do flash peaks.
- Music too quiet against the effects: a trailer lives on pressure. Mean ≈ −10 dB is fine.
