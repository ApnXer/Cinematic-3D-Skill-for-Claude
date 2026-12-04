"""Example shot file: five proven shot recipes. Copy it into the project, then adapt frames/positions/assets.
One file holds all shots; pick one with VID_SHOT. Frames are LOCAL (0-based) per shot; the shot's length comes
from the beat grid (see references/music-sync.md).

    VID_ROOT=<project> VID_SHOT=logo_reveal blender -b --factory-startup -P shots.py -- still 0,40,80 <out_#.png> 50
    VID_ROOT=<project> VID_SHOT=logo_reveal blender -b --factory-startup -P shots.py -- anim <project>/renders/logo_reveal

Assets expected: ASSETS/logo.svg (or logo_polys.json) and ASSETS/ui/*.png (flat, rectified screenshots).
"""
import sys, os, math, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vlib import *

R = math.radians
SHOT = os.environ.get("VID_SHOT", "logo_reveal")
UI = sorted(os.path.basename(p) for p in glob.glob(ASSETS + "/ui/*.png"))


def ui(i):
    return UI[i % len(UI)]


# ---------------------------------------------------------------- 1. logo reveal (intro, ~4-5 s)
def logo_reveal(res, n=141):
    """Slow push-in through haze, god rays behind, highlight sweep across the face, accent flickers on with the
    first hits, then an expo rush into the logo on the drop (cut happens inside the motion)."""
    sc = setup_render(0, n, res=res, mblur=0.5)
    world_studio(fog=0.0045, top=2.0, strips=18.0, floor=0.5, strip_x=(-0.60, -0.36), horizon=-0.06, upper=2.4,
                 lower=0.03, soft=0.2)
    lg = logo()
    key(lg, "rotation_euler", 0, (R(7), 0, R(-24)))
    key(lg, "rotation_euler", n - 13, (R(-2.5), 0, R(-7)))
    key(lg, "rotation_euler", n, (R(-3), 0, R(-4)))
    ease_keys(lg)
    # accent: dark -> flicker on (hit 1) -> steady -> flare on the drop
    key_value(emission_input("Logo_accent"), [(0, 0.0), (7, 0.0), (8, 7.0), (9, 0.8), (11, 9.0), (12, 2.0), (15, 7.0),
                                              (n - 20, 7.0), (n - 17, 35.0), (n - 10, 8.0)])
    spot("Back", (0.4, 7.0, 1.4), (0, 0, 0.15), 9000, lin(ACCENT), angle=22, blend=0.5, radius=0.05)
    spot("BackLow", (-2.2, 6.0, -1.8), (0, 0, 0), 3500, lin(PRIMARY), angle=18, blend=0.6, radius=0.05)
    for nm, loc, pw, col in [("RimL", (-3.5, 1.2, 0.6), 260, lin(ACCENT)), ("RimR", (3.5, 1.0, -0.3), 220, (1, 1, 1))]:
        a = area(nm, loc, (0, 0, 0), (0.3, 3.0), pw, col, spread=40)
        look_at(a, (0, 0, 0))
    k = area("Key", (-2.0, -4.0, 3.0), (0, 0, 0), (2.5, 2.5), 40, (1, 0.98, 1))
    look_at(k, (0, 0, 0))
    sweep = light_card("Sweep", (-6.0, -3.2, 0.4), (R(-90), 0, R(-18)), (0.5, 7.0), 120.0)
    key(sweep, "location", 0, (-5.5, -3.2, 0.4))
    key(sweep, "location", 80, (5.5, -3.2, 0.4))
    light_card("Top", (0, -2.0, 4.0), (R(-30), 0, 0), (9, 1.2), 4.0, lin(ACCENT))
    light_card("Bottom", (0, -2.5, -3.5), (R(-150), 0, 0), (9, 0.8), 2.5, lin(PRIMARY))
    drift_dust(n, count=1500, box=(12, 14, 7))
    foc = target_empty("Focus", (0, -0.05, 0))
    cam = camera(lens=55, fstop=2.0, focus=foc)
    key(cam, "location", 0, (0.45, -8.8, 0.25))
    key(cam, "location", n - 13, (0.12, -5.9, 0.05))
    key(cam, "location", n, (0.0, -0.4, 0.0))
    track_to(cam, target_empty("Aim", (0, 0, 0)))
    ease_keys(cam)
    seg_interp(cam, n - 13, "EXPO", "EASE_IN")
    return sc


# ---------------------------------------------------------------- 2. neon tunnel (drop / transition, ~2 s)
def tunnel(res, n=70):
    """Camera accelerates (QUAD ease-in) down a tunnel of neon rings with a slow roll. Pure speed + light."""
    sc = setup_render(0, n, res=res, mblur=0.7)
    world_studio(fog=0.012, top=0.4, strips=0.0, floor=0.1, horizon=0.0, upper=0.2, lower=0.0, soft=0.3, strip_x=())
    hot, white, dim = (mat_emission("ring_hot", lin(PRIMARY), 18.0), mat_emission("ring_white", (1, 0.95, 1), 10.0),
                       mat_emission("ring_dim", lin(PRIMARY_L), 4.0))
    for i in range(46):
        y = i * 2.4
        if i % 4 == 0:
            ring = tube_ring("Ring%02d" % i, 7.2, 4.2, 0.7, 0.045, white, y)
        elif i % 2 == 0:
            ring = tube_ring("Ring%02d" % i, 7.2, 4.2, 0.7, 0.03, hot, y)
        else:
            ring = tube_ring("Ring%02d" % i, 7.6, 4.6, 0.8, 0.012, dim, y)
        ring.rotation_euler = (0, R(i * 3.0), 0)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 55, -2.15))
    fl = bpy.context.active_object
    fl.scale = (7.0, 120, 1)
    m = mat_principled("tfloor", base=(0.004, 0.003, 0.008), rough=0.08, spec=0.7)
    fl.data.materials.append(surface_detail(m, bump=0.003, scale=200.0, rough_lo=0.04, rough_hi=0.25, smudge_scale=0.6))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 112, 0), rotation=(R(90), 0, 0))
    end = bpy.context.active_object
    end.scale = (7, 4, 1)
    end.data.materials.append(mat_emission("endlight", (1, 0.96, 1), 30.0))
    drift_dust(n, count=2500, box=(7, 110, 4), center=(0, 55, 0), size=0.006, strength=5.0)
    cam = camera(lens=22, fstop=0)
    key(cam, "location", 0, (0.0, -2.0, -0.15))
    key(cam, "location", n, (0.0, 96.0, 0.1))
    key(cam, "rotation_euler", 0, (R(90), R(-4), 0))
    key(cam, "rotation_euler", n, (R(90), R(26), 0))
    for fc in all_fcurves(cam):
        for kp in fc.keyframe_points:
            kp.interpolation, kp.easing = "QUAD", "EASE_IN"
    return sc


# ---------------------------------------------------------------- 3. UI slam (feature shot, ~2.3 s)
def ui_slam(res, n=70):
    """Panel flies in from far right and LANDS on the beat at frame 7 (EXPO ease-out), then drifts slowly.
    A dimmer second panel in the background adds depth. Slow camera push for the rest of the beat."""
    sc = setup_render(0, n, res=res)
    studio_env()
    p = panel("Main", ui(0), 4.4, (3.0, 9.0, 1.2), (R(8), R(-12), R(-48)))
    key(p, "location", 0, (3.0, 9.0, 1.2))
    key(p, "rotation_euler", 0, (R(8), R(-12), R(-48)))
    key(p, "location", 7, (0, 0, 0))
    key(p, "rotation_euler", 7, (R(2), R(-2), R(-17)))
    key(p, "location", n, (0, 0, 0.06))
    key(p, "rotation_euler", n, (0, 0, R(-9)))
    ease_keys(p)
    seg_interp(p, 0, "EXPO", "EASE_OUT")
    bg = panel("Bg", ui(1), 4.0, (-5.2, 6.0, 0.7), (0, 0, R(28)), screen_strength=0.9)
    key(bg, "location", 0, (-5.0, 6.0, 0.7))
    key(bg, "location", n, (-5.6, 6.0, 0.8))
    drift_dust(n)
    cam, aim, foc = cam_rig(45, 2.2, [(0, (0.8, -8.8, 0.6)), (n, (0.2, -7.1, 0.3))], [(0, (0, 0, 0.1)), (n, (0, 0, 0.05))])
    cam_shake([cam, aim], amount=0.006)
    return sc


# ---------------------------------------------------------------- 4. grazing dolly (detail shot, ~2.3 s)
def graze(res, n=71):
    """Low camera skims along a panel at a steep angle with shallow focus, rack-focusing to the centre.
    Light rakes across the glass edge - the most 'real' looking shot type."""
    sc = setup_render(0, n, res=res)
    studio_env()
    panel("Main", ui(2), 4.6, (0, 0, 0.1), (R(-10), 0, R(30)))
    panel("Bg", ui(3), 4.0, (5.5, 7.5, 0.6), (0, 0, R(-25)), screen_strength=0.9)
    drift_dust(n)
    cam_rig(40, 1.8, [(0, (-4.4, -4.0, -0.35)), (n, (-0.9, -5.6, 0.5))],
            [(0, (-1.3, 0.4, 0.35)), (n, (0.6, 0.0, 0.0))],
            focus_keys=[(0, (-1.3, 0.4, 0.35)), (n, (0.3, 0.0, 0.05))])
    return sc


# ---------------------------------------------------------------- 5. carousel (montage, ~3.5 s)
def carousel(res, n=105):
    """All screenshots on a slowly turning ring; wide lens, front panel in focus, others fall into bokeh."""
    sc = setup_render(0, n, res=res)
    studio_env(floor_z=-2.0, rays=(0.0, 12.0, 2.5), ray_power=12000)
    ring = target_empty("Ring", (0, 4.0, 0))
    count = max(6, len(UI))
    for k in range(count):
        phi = R(k * 360 / count)
        p = panel("C%d" % k, ui(k), 3.4, (5.6 * math.sin(phi), -5.6 * math.cos(phi), 0), (0, 0, phi), depth=0.12)
        p.parent = ring
    key(ring, "rotation_euler", 0, (0, 0, 0))
    key(ring, "rotation_euler", n, (0, 0, R(-70)))
    ease_keys(ring)
    drift_dust(n)
    cam_rig(28, 2.0, [(0, (0.4, -7.0, 1.0)), (n, (-0.2, -6.2, 0.55))], [(0, (0, 1.0, 0)), (n, (0, 1.0, 0))],
            focus_keys=[(0, (0, -1.6, 0)), (n, (0, -1.6, 0))])
    return sc


def build(res):
    reset()
    return globals()[SHOT](res)


run_cli(build)
