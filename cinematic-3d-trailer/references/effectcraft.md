# EffectCraft (MCP) for trailer compositing

EffectCraft is an After-Effects-style compositor (tested with 0.26), driven through MCP tools. The most
important ones are `run_script` (ExtendScript-style JS with `app.project`, as in AE), `command_run` /
`command_batch` (engine commands such as `layer.setText`, `file.interpretFootage`, `renderQueue.add`),
`render_frame` (renders comp pixels without the window, also several times as a grid), `get_comp` /
`get_layer` (with property paths), `set_property`, `save_project`. Unknown commands: `command_list {filter}`,
then `describe_command {command}`.

Contents: 1. Start · 2. Comp structure · 3. Placing shots · 4. Titles · 5. Effects & accents · 6. Checking ·
7. Export · 8. Gotchas

## 1. Start

- `get_project`: path, comps, GPU renderer. `get_state`: version, export formats.
- `screenshot` needs a visible window ("window is covered or minimized" means: call `ui.focus`, or simply use `render_frame`, which always works).
- Fonts: `list_fonts {query, rescan:true}` after installing new fonts. JetBrains Mono, among others, is bundled.
- Find effects: `list_effects {compact:true, filter:"glow"}`. All standard AE effects exist.

## 2. Comp structure

```js
// run_script
var R = "C:/path/to/project/";
var aud = app.project.importFile(new ImportOptions(new File(R + "audio/trailer_music.wav")));
var plates = app.project.items.addComp("Plates", 1920, 1080, 1, 32, 30);   // name, w, h, par, duration s, fps
plates.bgColor = [0, 0, 0];
var main = app.project.items.addComp("Trailer", 1920, 1080, 1, 32, 30);
main.bgColor = [0, 0, 0];
var pl = main.layers.add(plates); pl.name = "PLATES";
var al = main.layers.add(aud); al.name = "MUSIC";
[plates.id, main.id].join(",")
```

Helper that recurs in every script:
```js
function comp(n){ for (var i=1;i<=app.project.items.length;i++){ if(app.project.items[i].name==n) return app.project.items[i]; } }
```
Wrap larger changes in `app.beginUndoGroup("x") … app.endUndoGroup()`. The last expression is the return value, so return IDs and check values.

## 3. Placing shots (PNG sequences) on the beat grid

```js
var plates = comp("Plates"), R = "C:/path/to/project/renders/";
var shots = [["logo_reveal",0,141],["tunnel",141,212],["ui_slam",212,281]];   // [name, startFrame, endFrame]
var ids = [];
for (var k=0;k<shots.length;k++){ var s = shots[k];
  var io = new ImportOptions(new File(R + s[0] + "/f_0000.png")); io.sequence = true;
  var it = app.project.importFile(io); it.mainSource.conformFrameRate = 30; it.name = s[0]; ids.push(it.id);
  var l = plates.layers.add(it); l.startTime = s[1]/30; l.inPoint = s[1]/30; l.outPoint = s[2]/30;
}
ids.join(",")
```
Then **immediately**: `command_run {"id":"file.interpretFootage","params":{"items":[<ids>],"alpha":"straight"}}`.
Blender delivers straight alpha; with auto/premultiplied everything looks milky and bright.

When frames are re-rendered: `command_run {"id":"file.reloadFootage","params":{"items":[id]}}`.
If a shot is shorter than planned, check the out point (`l.source.duration`), or you get a black frame.

## 4. Titles

Style system (proven):
- **Title:** bold display font (Unbounded Black / Space Grotesk Bold), white, 96–110 px in the lower third (y≈926), 125–190 px for centred hero claims. Tracking 0–20.
- **Kicker:** mono (JetBrains Mono), 28–36 px, light accent colour (#d4b6ff), tracking 260–400, above the title (y≈812), format "01 — FEATURE · DETAIL".
- **Slam:** number/claim huge (160–190 px), only 0.3–0.6 s, on single hits.

Create and animate a layer (blur-in, scale settle on the beat, glow):
```js
var main = comp("Trailer"), F = 1/30;
function mk(txt, tin, tout, x, y, kind){
  var l = main.layers.addText(txt); l.inPoint = tin; l.outPoint = tout;
  var T = l.property("ADBE Transform Group");
  T.property("ADBE Position").setValue([x,y]);
  var op = T.property("ADBE Opacity"), sc = T.property("ADBE Scale");
  if (kind == "kicker"){
    op.setValueAtTime(tin,0); op.setValueAtTime(tin+3*F,100); op.setValueAtTime(tout-3*F,100); op.setValueAtTime(tout,0);
    // decoder scramble: characters resolve left to right within 0.4 s
    l.property("ADBE Text Properties").property("ADBE Text Document").expression =
      'var s='+JSON.stringify(txt)+';var d=0.4;var n=s.length;var k=Math.floor(Math.min(Math.max((time-inPoint)/d,0),1)*n);'+
      'var cs="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/#%$&";seedRandom(Math.floor(time*30),true);var o=s.substr(0,k);'+
      'for(var i=k;i<n;i++){var c=s.charAt(i);o+=(c==" ")?" ":cs.charAt(Math.floor(random(cs.length)));}o';
  } else {
    var big = (kind=="slam") ? 140 : 125;
    op.setValueAtTime(tin,0); op.setValueAtTime(tin+2*F,100);
    sc.setValueAtTime(tin,[big,big]); sc.setValueAtTime(tin+7*F,[100,100]); sc.setValueAtTime(tout-2*F,[104,104]);
    if (kind!="hold"){ sc.setValueAtTime(tout,[110,110]); op.setValueAtTime(tout-2*F,100); op.setValueAtTime(tout,0); }
    var ez = new KeyframeEase(0,85); sc.setTemporalEaseAtKey(2,[ez,ez,ez],[ez,ez,ez]);
    var b = l.Effects.addProperty("ADBE Gaussian Blur 2");
    b.property(1).setValueAtTime(tin,22); b.property(1).setValueAtTime(tin+5*F,0);
    if (kind!="hold"){ b.property(1).setValueAtTime(tout-2*F,0); b.property(1).setValueAtTime(tout,14); }
  }
  return l.id;
}
mk("01 — BUILT FOR SPEED", 7.16, 9.37, 960, 812, "kicker");
mk("FEATURE NAME", 7.06, 9.37, 960, 926, "title");
```
Then set font and size. This works reliably **only** through the engine command:
```json
command_batch {"steps":[
 {"id":"layer.setText","params":{"layer":157,"font":"Unbounded","style":"Black","size":110,"fill":"#ffffff","tracking":10,"justify":"center"}},
 {"id":"layer.setText","params":{"layer":118,"font":"JetBrains Mono","style":"Regular","size":32,"fill":"#d4b6ff","tracking":260,"justify":"center"}}]}
```
Glow on titles: `command_run {"id":"effect.apply","params":{"effect":"Glow","layers":[ids]}}`, then set values by
script. Glow property indexes (1-based): 2 threshold, 3 radius, 4 intensity, 7 colors (enum: setValue(2) =
"A & B Colors"), 13 color A, 14 color B. Starting values: 55 / 24 / 0.6, A = light accent, B = brand colour.
```js
var g = layer.property("ADBE Effect Parade").property(2);   // glow as 2nd effect after the blur
g.property(2).setValue(55); g.property(3).setValue(24); g.property(4).setValue(0.6); g.property(7).setValue(2);
g.property(13).setValue([0.85,0.72,1.0,1]); g.property(14).setValue([0.53,0.19,0.91,1]);
```
Layout rules: two-line hero claims need ≥ 200 px between lines (e.g. y 470 / 690). Titles never on top of
important UI content. If they are, move the panel further away in 3D or use BOTTOM SHADE.

## 5. Effects and accents on hits

Hits = list of beat times from `beats.py` (strongest onsets, drops, cut points).

**Scale punch on PLATES** (the image "jumps" on the hit and settles in 10 frames):
```js
var sc = comp("Trailer").layer("PLATES").property("ADBE Transform Group").property("ADBE Scale"), F=1/30;
var acc = [7.059, 11.738, 29.966], amt = {7.059:110, 11.738:106, 29.966:112};
for (var k=0;k<acc.length;k++){ var t=acc[k], a=amt[t]||105;
  sc.setValueAtTime(t-F,[100,100]); sc.setValueAtTime(t,[a,a]); sc.setValueAtTime(t+10*F,[100,100]); }
```
**Impact shake** (expression on position and rotation, decays exponentially):
```js
pos.expression = 'var hits=[4.714,7.059,11.738,29.966];var a=0;for(var i=0;i<hits.length;i++){var d=time-hits[i];'+
  'if(d>=0&&d<0.6){a=Math.max(a,(i==1?34:16)*Math.exp(-d*8));}}value+[a*Math.sin(time*97.0),a*Math.cos(time*83.0)]';
rot.expression = 'var hits=[7.059,29.966];var a=0;for(var i=0;i<hits.length;i++){var d=time-hits[i];'+
  'if(d>=0&&d<0.6){a=Math.max(a,1.2*Math.exp(-d*8));}}value+a*Math.sin(time*71.0)';
```
**FLASH** (white solid on top, opacity spikes):
```js
var fl = main.layers.addSolid([1,1,1],"FLASH",1920,1080,1), op = fl.property("ADBE Transform Group").property("ADBE Opacity");
op.setValueAtTime(0,0);
function flash(t,peak,dec){ op.setValueAtTime(t-F,0); op.setValueAtTime(t,peak); op.setValueAtTime(t+dec*F,0); }
flash(4.714,70,6); flash(7.059,100,12); flash(9.381,35,4);   // drop = 100 %, normal cuts 35 %
```
**Glitch in the break** (adjustment layer with "VR Digital Glitch", amplitude spikes by expression; property 2 =
Master Amplitude, 5 = Evolution, 9 = Color Distortion, 11 = Scanlines):
```js
var adj = main.layers.addSolid([1,1,1],"FX GLITCH",1920,1080,1); adj.adjustmentLayer = true; adj.inPoint=14.66; adj.outPoint=15.85;
var g = adj.Effects.addProperty("VR Digital Glitch");
g.property(2).expression = 'var h=[14.68,14.97,15.27,15.56];var a=6;for(var i=0;i<h.length;i++){var d=time-h[i];if(d>=0&&d<0.3){a=Math.max(a,100*Math.exp(-d*13));}}a';
g.property(5).expression = 'time*720'; g.property(9).setValue(85); g.property(11).setValue(30);
```
**BOTTOM SHADE** for legible lower thirds: black solid above PLATES, "Linear Wipe" (1 completion 58, 2 angle 0,
3 feather 380), opacity 80 % only during the feature shots.
**GRADE**: adjustment layer at the top below FLASH, "Vignette" (amount 35) and "Add Grain" (preset `set_property
effects/#2/preset 1` = Fine 35mm, viewing mode 2 = Final Output). Grain glues 3D and text into one image.
**FADE OUT**: black solid, opacity 0 → 100 over the last ~0.65 s.

Check the layer order with `get_comp`. Move layers with `layer.moveBefore(other)` / `moveAfter`.

## 6. Checking

```json
render_frame {"comp":"Trailer","times":[4.6,4.72,7.06,7.1,9.4,11.75,14.75,15.1,20.6,24,28.6,30.0,31.5],"columns":4,"max_side":480}
```
Always check **right before and after** cuts and hits. Look for: text covering content, black frames between
shots, glow too strong, titles visible too long, a shot ending before its out point.
Single values: `set_property {comp, layer, path:"transform/position", value:[960,975]}`.

## 7. Export

```json
command_batch {"steps":[
 {"id":"renderQueue.add","params":{"comp":"Trailer","format":"h264","output":"C:/path/to/Trailer.mp4","timeSpan":"comp",
  "resolution":"full","quality":"best","bitrate":24000,"audio":"on","sampleRate":48000,"audioChannels":"stereo","motionBlur":true}},
 {"id":"renderQueue.render","params":{"wait":false}}]}
```
- Progress cut: `timeSpan:"workArea"`, after setting `main.workAreaStart / workAreaDuration`.
- Progress: `command_run {"id":"renderQueue.list"}`. It is done when the file exists and ffprobe reports the full duration.
- Remove the old queue item first: `renderQueue.remove {index:1}`.
- Finally `save_project`. The project belongs to the user, so don't delete anything outside your own comps.

## 8. Gotchas

- `AlphaMode` does not exist in the scripting API. Set alpha only through `file.interpretFootage`.
- `layer.setText` is the only reliable way to set font, size, colour and tracking.
- Address effect properties by index. Print the names first: `for(i=1..e.numProperties) e.property(i).name`.
- Layer IDs (from `addText` / `get_comp`) are stable; indexes change when new layers are added.
- `set_property` accepts numbers and arrays (also as strings).
- Enum values from `get_property` are 0-based, script `setValue` is 1-based (glow colors: option 1 = setValue(2)).
