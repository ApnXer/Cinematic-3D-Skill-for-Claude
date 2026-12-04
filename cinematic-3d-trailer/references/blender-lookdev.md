# Blender look-dev: making 3D look expensive instead of like paper

Contents: 1. Why things look "2D" · 2. Light kit · 3. Materials · 4. Camera · 5. Motion recipes ·
6. Shot types · 7. Rendering (commands, times) · 8. Debugging · 9. vlib API overview

## 1. Why things look "2D / like paper" and what fixes it

An object looks flat when the eye finds no **thickness**, no **edges**, no **environment** and no **imperfection**.

| Symptom | Cause | Fix |
|---|---|---|
| Logo looks like a sticker | too thin, no bevels | depth ≈ 13 % of width (`depth=0.42` at 3.2 width), bevel 0.02–0.025 with 5–6 segments. The edges catch the light. |
| Surface is one flat white/grey | nothing to reflect | `world_studio()` provides a horizon, strip lights and a top box only for reflections. Front as lacquer (dark base + coat), sides chrome. |
| Looks like plastic CG | perfect surfaces | `surface_detail()`: fine bump and smudged roughness. On every hero material. |
| Hard line across the logo | horizon too sharp | `soft=0.2` in `world_studio` (0.012 = razor line, 0.2 = smooth gradient) |
| Object "stuck" on black | no space | volume fog (`fog=0.004–0.012`), back spots behind it (god rays), reflective floor, dust bokeh |
| Dead still frame | nothing moves | camera always slightly moving, drifting dust, light sweep across the front, emission flickering on hits |
| White logo blows out | base too bright | darker base colour (0.3/0.29/0.34). Coat and reflections make it bright. Render with AgX Punchy. |

## 2. Light kit (in vlib: `studio_env()` for panels, see the `logo_reveal` recipe for logos)

- **Studio world** (`world_studio`): the camera never sees it, because the film is transparent and the PNGs go over black later. But it creates every reflection. With `sweep_keys` the world rotates and the highlights travel without anything moving.
- **Back spots** behind the subject, pointed at the camera (9000 W accent colour + 3500 W primary colour), plus fog: visible light rays. The single most "cinematic" element.
- **Rim lights** left and right (area 0.3 × 3, 200–300 W, `spread=40–50`) trace the silhouette.
- **Key** weak from front-top (40–60 W, 2.5–3 m²), only so the front doesn't sink.
- **Light cards** (`light_card`): emissive planes that appear only in reflections. A narrow, bright card (0.5 × 7, strength 120) moving via `location` from left to right makes the classic gloss sweep across the logo.
- **Flash card** in front of the subject, strength 0 → 8–9 → 0 within ~6 frames on a hit: the logo physically "flashes".
- Colour management: AgX + look "Punchy". Emissive parts then glow softly instead of clipping hard.

## 3. Materials

| Purpose | vlib | Key values |
|---|---|---|
| Logo front, devices | `lacquer()` | dark base, coat 1.0 with coat roughness 0–0.03, specular 1.0 + surface_detail |
| Edges, metal | `chrome()` | metallic 1, roughness ~0.06, fine bump |
| Accents (logo stripes, rims, neon) | `mat_emission()` | brand colour linearised (`lin()`), strength 4–18. Animate via `emission_input()` + `key_value()`. |
| UI screen | `mat_screen()` | image → emission 1.3–1.6, black glossy base (still catches reflections) |
| Glass slab | inside `ui_panel()` | almost black, coat 1.0, roughness 0.12, depth 0.12–0.14 |
| Floor | `floor_plane()` | almost black, coat, smudged roughness 0.05–0.35: blurred reflection instead of a mirror |

Always pass colours linear: `lin(hex_rgb("#8731e9"))`. sRGB values used directly look washed out.

## 4. Camera

- **Focal length** by effect: 22 mm (tunnel, speed), 24–28 mm (wall/carousel, space), 35–45 mm (panels), 55 mm (logo, compressed, premium).
- **Depth of field:** f/1.8–2.8 with a focus empty (`cam_rig(..., focus_keys=...)`) for rack focus. Without DOF it looks like a screenshot. f/1.0 makes defocused background plates for text shots.
- **Track-to rig:** key camera and aim empty separately; framing stays controllable.
- **Shake:** `cam_shake([cam, aim], amount=0.006)` subtle, 0.02 handheld. Big impact shakes are better done in compositing (expression on PLATES), because there they sit exactly on the hit.
- **Distance:** UI panels should fill ~60–70 % of the frame width, not 100 %. Keep the lower third free for titles.
- **Motion blur:** shutter 0.5 (default), 0.7 for fast moves.

## 5. Motion recipes (easing is everything)

| Move | Keys | Interpolation |
|---|---|---|
| **Slam** (panel/logo lands on the beat) | start far away + rotated → landing frame = beat frame (e.g. 4–7 frames after shot start) → slow drift until shot end | segment from 0: `seg_interp(ob, 0, "EXPO", "EASE_OUT")` |
| **Dive into the cut** (camera rushes into the logo / tunnel) | calm move, the last ~13 frames rush forward | `seg_interp(cam, n-13, "EXPO", "EASE_IN")` or everything `QUAD`/`EASE_IN` |
| **Whip orbit** | camera starts to the side, frontal after 8 frames, then slow | segment 0: EXPO/EASE_OUT |
| **Push-in** | camera moves 15–25 % closer | Bezier AUTO_CLAMPED (`ease_keys`) |
| **Grazing dolly** | camera low and oblique along the panel, focus travels with it | Bezier |
| **Top-down reveal** | panel lies flat, camera from above tilts forward | Bezier, panel rotates 10° along |
| **Carousel** | ring empty turns 40–70° per shot | Bezier, or LINEAR for an endless background |
| **Emission flicker** (neon turns on) | 0 → 7 → 0.8 → 9 → 2 → 7 within ~8 frames | `key_value()` |

Think of motion across the cut: if shot A ends in a fast forward move and shot B starts with a slam, the cut feels like a match cut.

## 6. Shot types (all in `shots_example.py`)

- `logo_reveal`: intro: fog, god rays, sweep, flicker, rush on the drop.
- `tunnel`: drop/transition: neon rings (`tube_ring`), floor reflection, end light, roll.
- `ui_slam`: feature: a panel lands on the beat, a second panel adds depth.
- `graze`: detail: flat angle, rack focus, light skims the glass edge.
- `carousel`: montage: all screens on a ring.
- Easy to build from these: **top-down** (panel `rot=(-90°,0,z)`, camera above), **panel pair** (two panels, sideways camera truck), **curved wall** (8 panels on an arc, pull-back with 24 mm), **defocused break plate** (carousel at f/1.0 as a text background), **end slam** (logo flies from the camera into position in 4 frames, stripe emission 40 → 7, flash card).

## 7. Rendering

```bash
B="/c/Program Files (x86)/Steam/steamapps/common/Blender/blender.exe"
export VID_ROOT="<project>" VID_BRAND="#8731e9,#ab61f2,#bb7fff"
# Test stills (frames 0,30,60 at 40 % resolution, 24 samples)
VID_SAMPLES=24 VID_SHOT=ui_slam "$B" -b --factory-startup -P work/blender/shots.py -- still 0,30,60 "$VID_ROOT/work/tests/ui_slam_#.png" 40
python <skill>/scripts/tools/sheet.py work/tests/sheet.jpg work/tests/ui_slam_*.png
# Save the scene for inspection
VID_SHOT=ui_slam "$B" -b --factory-startup -P work/blender/shots.py -- save work/tests/ui_slam.blend
# Final sequences, one after another, in the background (run_in_background)
BLENDER="$B" SHOTS="logo_reveal tunnel ui_slam" VID_SAMPLES=64 bash <skill>/scripts/tools/render_shots.sh work/blender/shots.py
```

- Find errors in the log: `grep -E "Traceback|Error" -A3 shot.log`. "HIPEW initialization failed" is only a harmless warning on NVIDIA cards.
- **Time budget** (RTX 3060 Ti, 1080p, OptiX + denoiser): 24 samples ≈ 3–5 s/frame, 40 ≈ 5–8 s, 80 ≈ 10–15 s. Volume fog and many panels cost the most. Under time pressure: 32–40 samples (the denoiser saves a lot), shorter filler shots, motion blur off for calm shots.
- Re-render single broken frames with `-- still 60,61,62 "$VID_ROOT/renders/shot/f_####.png"`. `####` is zero-padded to 4 digits, matching the `anim` output. Then `file.reloadFootage` in EffectCraft.
- PNG RGBA with transparent film, because the compositing background is black. If you want the fog visible as background, use `transparent=False` in `world_studio`.

## 8. Debugging

| Problem | Cause / fix |
|---|---|
| Grey rectangles in frame | area light visible → `visible_camera=False` (vlib does this) |
| First frames black, stray cube | `reset()` missing in `build()` |
| CUDA out of memory | a second Blender instance is still running: `tasklist \| grep -i blender`, kill old bash loops |
| Flat purple areas from behind | rim slab sits behind the glass instead of inside it |
| Everything milky in compositing | footage not interpreted as straight alpha |
| Logo front too bright / blown out | darker base, lower `upper` of the studio world, weaker key |
| Fireflies | `blur_glossy` 0.5–1, more samples, lower light card strength |
| Keyframes have no effect (Blender 5) | f-curves live in layered actions → use `all_fcurves()`, not `action.fcurves` |
| No panel image | path: `panel()` looks up relative names in `ASSETS/ui/` |

## 9. vlib API (quick reference)

Setup: `reset()`, `setup_render(f0, f1, res, mblur)`, `world_studio(...)`, `world(...)`, `studio_env(...)`
Materials: `mat_principled`, `surface_detail`, `lacquer`, `chrome`, `mat_emission`, `mat_screen`, `lin`, `hex_rgb`
Geometry: `rounded_slab`, `ui_panel`, `panel(name, img, width, loc, rot)`, `floor_plane`, `tube_ring`, `logo(svg=|polys_json=, width, depth)`
Lights: `area`, `spot`, `point`, `light_card`
Particles: `dust`, `drift_dust(n_frames, ...)`
Camera: `camera`, `cam_rig(lens, fstop, cam_keys, aim_keys, focus_keys)`, `cam_shake`, `track_to`, `look_at`, `target_empty`
Animation: `key(ob, path, frame, value)`, `ease_keys`, `seg_interp`, `key_value(socket, [(f,v)])`, `emission_input(mat)`, `all_fcurves`
CLI: `run_cli(build)` → `-- still f1,f2 out_#.png res%` | `-- anim dir` | `-- save file.blend`
Colours: `PRIMARY`, `PRIMARY_L`, `ACCENT` (from `VID_BRAND`, sRGB → use `lin()` for materials)
