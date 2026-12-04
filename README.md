# Cinematic 3D Skill for Claude

A [Claude skill](https://docs.claude.com/en/docs/claude-code/skills) that lets Claude produce high-end product,
app and brand trailers: real 3D shots rendered headless in **Blender** (Cycles), compositing, titles and effects
in **EffectCraft** (via its MCP server), and music whose cuts land exactly on the beats and drops
(**ffmpeg** + **librosa**).

It was distilled from a real 30-second trailer production and contains the workflow, the hard-won pitfalls and
the working code, so the next trailer starts at that quality level instead of at zero.

## What's inside

```
cinematic-3d-trailer/
├── SKILL.md                     workflow: tools → research → assets → music → shot list → Blender → EffectCraft → QA
├── references/
│   ├── blender-lookdev.md       why 3D looks "flat / like paper" and how to fix it; light kit, materials,
│   │                            camera, motion recipes, render times, debugging
│   ├── effectcraft.md           comp structure, scripting snippets for titles, glow, punches, shakes,
│   │                            flashes, glitch, grade, render queue, gotchas
│   ├── music-sync.md            licensed music sources, beat analysis, ffmpeg edit recipe, beat grid → shot list
│   └── assets.md                website assets, reference videos, rectifying screenshots, logo → 3D, fonts
└── scripts/
    ├── blender/vlib.py          scene library: reflection studio world, lacquer/chrome/glass materials,
    │                            glass UI panels, extruded 3D logo from SVG or polygons, light kit, dust bokeh,
    │                            camera rig, camera shake, keyframe helpers, CLI (still / anim / save)
    ├── blender/shots_example.py five shot recipes: logo_reveal, tunnel, ui_slam, graze, carousel
    └── tools/
        ├── beats.py             tempo, beats, downbeats, strongest hits, drops
        ├── music_scan.py        compare candidate tracks (ASCII energy curves)
        ├── sheet.py             contact sheets of test stills
        ├── rectify.py           perspective-correct screenshots into flat UI textures
        ├── logo_trace.py        raster logo → polygons for the 3D logo
        └── render_shots.sh      render shots one after another in the background
```

## Install

**Claude Code:** copy the `cinematic-3d-trailer` folder into `~/.claude/skills/` (or `.claude/skills/` of a project).

**Claude.ai / Claude Desktop:** zip the `cinematic-3d-trailer` folder and upload it under Settings → Capabilities → Skills.

Claude picks the skill up automatically when you ask for a trailer, promo video, logo animation, a Blender or
EffectCraft video, or beat-synced cuts.

## Requirements

- Blender 4.2+ (tested with 5.x), an NVIDIA/AMD/Apple GPU recommended
- ffmpeg / ffprobe, yt-dlp
- Python 3 with `numpy scipy Pillow librosa`
- Optional: EffectCraft with its MCP bridge for compositing (an ffmpeg-only fallback is described, but weaker)

## Quick test

```bash
export VID_ROOT=/path/to/project            # needs assets/logo.svg (or logo_polys.json) and assets/ui/*.png
export VID_BRAND="#8731e9,#ab61f2,#bb7fff"  # primary, light, accent
VID_SAMPLES=24 VID_SHOT=logo_reveal blender -b --factory-startup \
  -P cinematic-3d-trailer/scripts/blender/shots_example.py -- still 0,60,120 "$VID_ROOT/test_#.png" 40
```

## Notes

- Use only music, fonts and footage you are allowed to use. The skill points to licence-friendly sources
  (Pixabay Music, Google Fonts) and tells Claude to note licences.
- Reference trailers are used for quality and rhythm, not copied.

## License

MIT, see [LICENSE](LICENSE).
