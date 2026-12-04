# Gathering assets: website, references, screenshots, logo, fonts

## 1. The product's website

- Read the page with `get_page_text` / `read_page` in the browser or with a fetch. Note: claims, features (= the shot list), numbers (ratings, users, FPS, prices, discounts), colours, fonts, tone.
- Find media: search the HTML for `.webp .png .svg .mp4 .jpg`. Next.js sites put them under `/_next/static/media/`. Download the logo (`logo*.svg/webp`), product images, posters and hero videos:
  `curl -s -L -o src/site/<name> "https://domain/<path>"`.
- The site's hero and product videos are often the best source of clean UI frames.
- Screenshots of pages or web apps can also be taken with the browser tool (1920 × 1080 window, then crop). Never capture logins or private data.

## 2. Reference and old videos (YouTube)

```bash
yt-dlp --no-warnings --skip-download --print "%(title)s | %(duration)s s | %(width)sx%(height)s" "<url>"
yt-dlp --no-warnings --no-playlist -f "bv*[height<=1440][ext=mp4]+ba[ext=m4a]/b" --merge-output-format mp4 -o "src/ref/ref.%(ext)s" "<url>"
# find cuts
ffmpeg -hide_banner -i src/ref/ref.mp4 -vf "select='gt(scene,0.25)',showinfo" -an -f null - 2>&1 | grep -o "pts_time:[0-9.]*"
# contact sheet with timecodes (4 fps, 5x4 per sheet)
ffmpeg -v error -i src/ref/ref.mp4 -vf "fps=4,scale=400:-1,drawtext=text='%{pts\:hms}':x=6:y=6:fontsize=20:fontcolor=yellow:box=1:boxcolor=black@0.7:fontfile='C\:/Windows/Fonts/arial.ttf',tile=5x4:padding=4" work/ref_sheet_%02d.jpg
# beats of the reference (learn the cut rate)
ffmpeg -v error -y -i src/ref/ref.mp4 -vn -ac 1 -ar 22050 work/ref.wav && python <skill>/scripts/tools/beats.py work/ref.wav
```
Look at the sheets and describe the reference in bullet points: shot types, camera, light, title style, pace.
References are **inspiration for quality and rhythm**. Don't copy them shot for shot and don't take over other
people's logos or brands.

## 3. UI screens as flat textures

1. Extract frames: `ffmpeg -v error -i src/x.mp4 -vf fps=2 work/allf/%04d.png` (for 1080p sources).
2. Pick good frames (sharp, no motion blur, complete UI) and read the four corners of the screen. Render a zoomed crop and estimate pixel coordinates.
3. Write a spec and rectify:
```json
{"dashboard": {"src": "work/allf/0052.png", "quad": [[465,297],[1497,258],[1545,978],[423,953]], "scale": 1.6},
 "settings":  {"src": "work/allf/0122.png", "crop": [0,0,1920,985], "scale": 1.2}}
```
```bash
python <skill>/scripts/tools/rectify.py work/ui_spec.json assets/ui
```
4. Look at `assets/ui/_sheet.jpg`. Fix distorted edges or cropped parts. Target: ≥ 1600 px wide, straight edges.

## 4. Logo → 3D

- **SVG available:** put it at `assets/logo.svg`. `vlib.logo()` imports it. Saturated fill colours become the glowing accent, the rest becomes lacquer + chrome. Text in the SVG must be converted to paths.
- **Raster only (PNG/WebP with alpha):**
```bash
python <skill>/scripts/tools/logo_trace.py src/site/logo.webp assets/logo_polys.json --eps 2.0
```
  Check the preview `assets/logo_polys.png`: every region is one part, accents are filled purple. Holes are
  filled; split ring shapes into two parts manually if needed. Adjust `--accent-sat` if the accent colour is not
  detected.
- Check in a test still that the logo is the right way up (image Y points down; vlib flips it correctly).

## 5. Fonts

Get matching display and mono fonts from Google Fonts (OFL licence, free to use), e.g. Unbounded, Space
Grotesk, JetBrains Mono, Inter Tight, Sora, or Clash/General Sans (Fontshare). Variable TTFs are at
`https://github.com/google/fonts/raw/main/ofl/<name>/<Name>%5Bwght%5D.ttf`.

Install for the current Windows user only, without admin rights (PowerShell):
```powershell
$dst = "$env:LOCALAPPDATA\Microsoft\Windows\Fonts"; New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item "src\fonts\Unbounded.ttf" "$dst\Unbounded.ttf" -Force
New-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts' -Name 'Unbounded (TrueType)' -Value "$dst\Unbounded.ttf" -PropertyType String -Force | Out-Null
```
Then in EffectCraft `list_fonts {rescan:true, query:"Unbounded"}`. Tell the user in the wrap-up which fonts were installed.

## 6. Colours

Read them from CSS (`--primary`, `theme-color`) or the logo. Define a primary colour, a lighter variant and an
accent, e.g. `VID_BRAND="#8731e9,#ab61f2,#bb7fff"`. For text: white plus a very light accent variant (#d4b6ff)
for kickers.
