---
name: cinematic-3d-trailer
description: Produces high-end, cinematic product / app / brand trailers and promo videos with real 3D renders from Blender (headless Cycles), compositing, titles and effects in EffectCraft (MCP), and music whose cuts land exactly on beats and drops (ffmpeg + librosa). Use whenever someone wants a video, trailer, teaser, promo, ad, launch video, intro/outro, logo animation, 3D product shot or "realistic animation" for a website, app, software, shop or brand. Also use when Blender or EffectCraft is mentioned for video, when a video should look "not 2D / not like paper / high quality / like trailer X", for 9:16 reels/TikTok cuts of a trailer, or to sync music to cuts. Keywords - make a trailer, generate a video, promo video, product video, Blender animation, EffectCraft, beat sync, cinematic, 3D logo reveal.
---

# Cinematic 3D Trailer (Blender + EffectCraft + Beat Sync)

This skill packages a proven workflow (a real 32 s product trailer with 12 rendered 3D shots) together with its
code. The goal is not "a video" but one that holds up next to professional trailers: real light, depth, gloss,
motion with weight, cuts on the beat. Read the matching reference before starting a phase. They contain the
details and the pitfalls that cost hours the first time.

| File | When to read |
|---|---|
| `references/blender-lookdev.md` | before the first Blender shot: anti-paper rules, light kit, camera and motion recipes, render times, debugging |
| `references/effectcraft.md` | before compositing: comp structure, scripting API, titles, effects, render queue, gotchas |
| `references/music-sync.md` | before picking music: sources/licence, beat analysis, editing with ffmpeg, beat grid → shot list |
| `references/assets.md` | when gathering material: website assets, reference videos, rectifying screenshots, logo → 3D, fonts |

Scripts (use them, don't retype them):
- `scripts/blender/vlib.py`: scene library: studio world, materials, glass UI panels, 3D logo (SVG or polygons), light kit, dust, camera rig, shake, keyframe helpers, CLI.
- `scripts/blender/shots_example.py`: five ready shot recipes (logo_reveal, tunnel, ui_slam, graze, carousel). Copy into the project and adapt.
- `scripts/tools/beats.py`: tempo, beats, downbeats, strongest hits, drops.
- `scripts/tools/music_scan.py`: compare candidate tracks at a glance.
- `scripts/tools/sheet.py`: contact sheet from test stills.
- `scripts/tools/rectify.py`: perspective-correct screenshots / video frames → flat UI textures.
- `scripts/tools/logo_trace.py`: raster logo → polygons for the 3D logo.
- `scripts/tools/render_shots.sh`: render shots one after another in the background, with a log.

## 0. Check the tools (2 minutes that save hours later)

- **Blender** ≥ 4.2. Often not on PATH, e.g. Steam: `C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe`, otherwise `C:\Program Files\Blender Foundation\*`. Check the GPU list via `--python-expr`.
- **ffmpeg/ffprobe**, **yt-dlp**, **Python** with `numpy scipy Pillow librosa`. Install anything missing with `pip install`.
- **EffectCraft MCP**: call `get_project`. If it does not answer, the app must run with its bridge (`--control <port>`); ask the user to open it. Without EffectCraft an ffmpeg-only fallback (overlay, drawtext, fades) works but is clearly weaker. Say so.
- Project layout: `src/` (downloads), `assets/` (`logo.svg` or `logo_polys.json`, `ui/*.png`), `work/` (scripts, tests), `renders/<shot>/`, `audio/`.

## 1. Understand what "special" means

1. **Understand the product:** read the website (features, numbers, prices, claims, colours, fonts) and collect real content. Trailers with real UI screens and real numbers feel credible; placeholders feel cheap.
2. **Analyse the reference** if the user names one (YouTube link): download with yt-dlp, detect scene cuts, build a contact sheet with timecodes, measure the soundtrack's beats. Derive cut rate, shot types, title style, colour world, where the drop sits. Commands are in `references/assets.md`.
3. **Look at the predecessor** (e.g. an old video that "looks bad") and name concretely what feels cheap: flat layers, no light, stock transitions, text without rhythm. That list is the bar you have to beat.
4. If the brief is vague, don't ask 20 questions. Make reasonable assumptions (≈30 s, 1080p30, 16:9, music with a drop) and state them in one sentence.

## 2. Assets

Logo as a 3D source (SVG preferred, otherwise `logo_trace.py`), 6–10 flat UI screens (website screenshots, product images, rectified frames from old videos), brand colours (hex) and fonts. Details in `references/assets.md`. The screens are the raw material of half the shots, so make them sharp and large (≥ 1600 px wide).

## 3. Music first, then picture

The music decides the edit, not the other way round. Find candidates with a clear drop and a licence that allows use (Pixabay or similar; note the licence), compare them with `music_scan.py`, measure with `beats.py` and cut to the target length with ffmpeg: intro → drop at ~4–6 s → middle → final hit exactly on the end logo. The result is a **beat grid**: a list of times in seconds and frames (×30). Recipes in `references/music-sync.md`.

## 4. Put the shot list on the beat grid

Write a table and briefly show it to the user: time from–to, frames, shot type, content/screen, title, accents (flash, punch, glitch). Proven structure for 30 s:

| Section | Time | Content |
|---|---|---|
| Hook | 0 – drop (~4.7 s) | logo reveal in haze, back light, light sweep, a camera move that "dives" into the drop |
| Drop | ~2 s | strongest image + big claim (tunnel / slam / flash) |
| Features | 1 bar each (~2.3 s) | one feature per shot: UI panel slam, grazing dolly, top-down, orbit; kicker + title |
| Break / stutter | 1–1.5 s | glitch, fast number slams (+90 FPS …) on single hits |
| Social proof | 3–4 s | wall/carousel of all screens, ratings/user numbers |
| Offer | ~3 s | price/discount big, calmer (defocused) background |
| End slam | last hit → end | logo slams in, URL, fade |

Rules: every cut sits on a beat (frame = round(t × fps)). The strongest hits get a flash and a scale punch. No shot stands still; something always moves (camera, panel, dust, light). Alternate: close ↔ wide, left ↔ right, calm ↔ fast.

## 5. Build the Blender shots (the part that decides cheap vs. expensive)

1. Copy `shots_example.py` and `vlib.py` to `work/blender/`. One function per shot, frames local from 0, length from the shot list. Brand colours via `VID_BRAND`.
2. **Stills first, never straight to animation:** render 3–4 frames per shot at 35–50 % resolution with `VID_SAMPLES=24`, make a contact sheet with `sheet.py` and look at it. Then critique: does anything look flat? Is the subject too close or cropped? Grey slabs? Is there room for text later? Iterate until every shot works as a still.
3. "Not 2D" checklist (reasoning in `references/blender-lookdev.md`):
   - Thickness instead of surfaces: logo depth ≥ 10 % of its width, panels ≥ 0.1 deep, bevels everywhere.
   - Studio world for reflections (`world_studio`) that stays invisible itself. Light cards only for reflections.
   - Back light + volume fog gives god rays. Add rim lights from the sides and a weak key.
   - Micro detail (`surface_detail`): bump and smudged roughness on every hero material.
   - A real camera: 28–55 mm lens, f/1.8–2.8 with a focus empty, motion blur, dust particles as bokeh.
   - Motion with easing: EXPO ease-out for slams that land on the beat, QUAD ease-in for diving into a cut, a light `cam_shake`.
4. Final render in the background with `render_shots.sh`: only one Blender instance at a time, otherwise GPU memory runs out. Estimate the time first and tell the user (RTX 3060 Ti class, 1080p: ≈5–8 s/frame at 40 samples, ≈10–15 s at 80). 30 s is 900 frames, so 1.5–4 h. Render key shots (intro, drop, end) first and with more samples, filler shots with fewer.
5. While rendering, keep working in EffectCraft. Drop finished shots in immediately so a progress cut can be shown at any time.

## 6. Compositing in EffectCraft

Structure (details and code in `references/effectcraft.md`):
- Comp **"Plates"**: all PNG sequences on their grid frames. Interpret the footage as **straight alpha**, otherwise everything looks milky.
- Comp **"Trailer"** (layers top to bottom): FADE OUT → FLASH (white solid, opacity spikes on hits) → GRADE (adjustment: vignette 35, grain Fine 35 mm) → FX GLITCH (adjustment, only in the break) → titles → MUSIC → BOTTOM SHADE (legibility) → PLATES (scale punches and shake expressions on hits).
- Titles: bold display font (e.g. Unbounded Black) with blur-in and scale 125→100 % on the beat, subtle glow in the brand colour, plus a mono kicker with a scramble expression. One idea per shot, ≤ 4 words.
- After every change, look at `render_frame` with several times as a contact sheet, especially around cuts and hits.
- Export: render queue H.264, 1080p, ~24 Mbit/s, audio on. Then `save_project`.

## 7. QA and delivery

- Pull a final contact sheet with ffmpeg (`fps=1,tile=8x4`) and look at all of it. Check duration, resolution and audio with ffprobe, levels with `volumedetect` (max ≈ −1…0 dB).
- Make a small copy < 30 MB for phone/web (CRF 20–21, maxrate 6–8 M). Deliver both files.
- In the wrap-up name: the shot list, music title, artist and licence, what was rendered with fewer samples, where the project lives, what was installed (fonts). Offer next steps: 9:16 cut, 15 s ad cut, full-quality re-render.

## Working with the user

- Long renders run in the background. Every now and then say in one sentence what is happening and how long it will take.
- If the user wants to stop and see the current state, stop the renders (really kill the processes, see pitfalls), export the work area and send it. Then offer to render the rest faster (fewer samples) or at full quality.
- Show what will come out before rendering (contact sheet of the test stills). That is cheaper than a wrong 2-hour render.

## The most expensive pitfalls (short version)

1. **No `reset()` in `build()`**: the default cube and light stay in the scene and the first frames are black.
2. **Area lights with `visible_camera=True`** show up as grey rectangles. `area()` in vlib already handles this.
3. **Two Blender instances at once** cause CUDA out of memory. When aborting, also kill the bash loop, not just Blender, or it starts the next shot.
4. **Footage with premultiplied/auto alpha** in EffectCraft looks milky. Use `file.interpretFootage {alpha:"straight"}`.
5. **A rim plate behind glass panels** shows flat coloured rectangles when they turn. The rim belongs inside the glass (that is how vlib builds it).
6. **Camera too close:** UI panels fill the frame and titles sit on top of content. Pull back and leave room for text. The lower third is reserved for titles.
7. **Glow too strong** makes titles look mushy. Start at threshold 55, radius 24, intensity 0.6.
8. **Files > 30 MB** may not reach phone viewers. Always deliver a small copy too.
