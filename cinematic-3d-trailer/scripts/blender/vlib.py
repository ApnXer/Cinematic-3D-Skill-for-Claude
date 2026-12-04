"""vlib - scene-building helpers for cinematic product trailers (Blender 4.2+ / 5.x, Cycles GPU).

Import it from a shot script:
    import sys, os; sys.path.insert(0, "<skill>/scripts/blender"); from vlib import *

Configuration (environment variables, all optional):
    VID_ROOT     project folder (default: current dir). Assets are read from VID_ROOT/assets
    VID_ASSETS   override the assets folder
    VID_SAMPLES  Cycles samples (default 64). 32-48 for drafts, 64-128 for finals
    VID_ENGINE   CYCLES (default) or EEVEE
    VID_RES      "1920x1080" (default), "1080x1920" for 9:16, "2560x1440"...
    VID_FPS      30 (default)
    VID_BRAND    comma list of hex colours "primary,light,accent", e.g. "#8731e9,#ab61f2,#bb7fff"

Coordinate convention used everywhere: subjects face -Y (towards a camera placed at negative Y), Z is up.
"""
import bpy, bmesh, json, math, os, random, sys
from mathutils import Vector

ROOT = os.environ.get("VID_ROOT", os.getcwd()).replace("\\", "/")
ASSETS = os.environ.get("VID_ASSETS", ROOT + "/assets").replace("\\", "/")
FPS = int(os.environ.get("VID_FPS", "30"))
ENGINE = os.environ.get("VID_ENGINE", "CYCLES").upper()
CY_SAMPLES = int(os.environ.get("VID_SAMPLES", "64"))
RES = tuple(int(v) for v in os.environ.get("VID_RES", "1920x1080").lower().split("x"))


def hex_rgb(h):
    h = h.strip().lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def lin(c):
    """sRGB 0-1 tuple -> linear (Blender colour inputs are linear)."""
    def f(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return tuple(f(x) for x in c)


_brand = [hex_rgb(x) for x in os.environ.get("VID_BRAND", "#8731e9,#ab61f2,#bb7fff").split(",")]
while len(_brand) < 3:
    _brand.append(_brand[-1])
PRIMARY, PRIMARY_L, ACCENT = _brand[:3]     # sRGB tuples; wrap with lin() for materials/lights
PURPLE, PURPLE_L, LILAC = PRIMARY, PRIMARY_L, ACCENT   # legacy names


# ---------------------------------------------------------------- scene setup
def reset():
    """Empty scene. Call first in every build(), otherwise the default cube/light/camera stay in the shot."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_cycles(sc, samples):
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == backend]
            if devs:
                for d in prefs.devices:
                    d.use = d.type == backend
                sc.cycles.device = "GPU"
                break
        except Exception:
            continue
    cy = sc.cycles
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.use_denoising = True
    for dn in ("OPTIX", "OPENIMAGEDENOISE"):
        try:
            cy.denoiser = dn
            break
        except Exception:
            pass
    cy.max_bounces = 6
    cy.diffuse_bounces = 2
    cy.glossy_bounces = 3
    cy.transmission_bounces = 4
    cy.volume_bounces = 0
    cy.transparent_max_bounces = 8
    cy.volume_step_rate = 4.0          # coarse volume steps: fog stays cheap
    cy.volume_max_steps = 256
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 0.5               # kills fireflies on glossy surfaces
    cy.use_light_tree = True
    try:
        cy.use_auto_tile = True
        cy.tile_size = 2048
    except Exception:
        pass


def setup_render(frame_start, frame_end, res=100, samples=48, mblur=0.5):
    """res = resolution percentage (25 for quick checks). samples only used by EEVEE; Cycles uses VID_SAMPLES."""
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):    # id differs between 4.2-4.x and 5.x
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    if ENGINE == "CYCLES":
        setup_cycles(sc, CY_SAMPLES)
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.resolution_percentage = res
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = frame_start, frame_end
    ee = sc.eevee
    ee.taa_render_samples = samples
    for attr, val in [("use_raytracing", True), ("use_shadows", True), ("use_volumetric_shadows", True),
                      ("volumetric_tile_size", "4"), ("volumetric_samples", 64), ("volumetric_end", 60.0)]:
        try:
            setattr(ee, attr, val)
        except Exception:
            pass
    sc.render.use_motion_blur = mblur > 0
    sc.render.motion_blur_shutter = max(mblur, 0.01)
    sc.render.film_transparent = False
    sc.render.filter_size = 1.2
    vs = sc.view_settings
    vs.view_transform = "AgX"           # filmic highlight roll-off: emissive things glow instead of clipping
    for look in ("AgX - Punchy", "Punchy", "AgX - Medium High Contrast", "None"):
        try:
            vs.look = look
            break
        except Exception:
            continue
    vs.exposure = 0.0
    sc.display_settings.display_device = "sRGB"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    sc.render.use_persistent_data = True
    return sc


def world(color=(0.004, 0.002, 0.008), strength=1.0, fog=0.018, fog_color=(0.45, 0.25, 0.9), anis=0.55):
    """Simple dark world + optional volume fog (use world_studio for anything shiny)."""
    w = bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*color, 1)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    if fog > 0:
        vol = nt.nodes.new("ShaderNodeVolumePrincipled")
        vol.inputs["Color"].default_value = (*fog_color, 1)
        vol.inputs["Density"].default_value = fog
        vol.inputs["Anisotropy"].default_value = anis
        nt.links.new(vol.outputs[0], out.inputs["Volume"])
    return w


def world_studio(fog=0.007, fog_color=(0.6, 0.4, 1.0), anis=0.75, top=2.0, strips=14.0, floor=0.4,
                 strip_x=(-0.62, -0.40), strip_width=0.035, horizon=0.04, upper=1.6, lower=0.08, sweep_keys=None,
                 transparent=True, soft=0.012, tint=None):
    """Procedural reflection studio - THE key to non-flat chrome/glass/gloss.
    The camera never sees it (film is transparent; lay the PNGs over black in the compositor), but every glossy
    surface reflects: a soft top box, a horizon (bright above, dark brand colour below), vertical strip lights.
    soft: horizon softness (0.012 = razor line, 0.2 = smooth gradient - softer looks more premium on big faces).
    sweep_keys: [(frame, degrees), ...] rotates the whole studio -> moving highlights without moving objects."""
    tint = lin(tint or PRIMARY)
    w = bpy.data.worlds.new("Studio")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out = N("ShaderNodeOutputWorld")
    tc = N("ShaderNodeTexCoord")
    rot = N("ShaderNodeVectorRotate")
    rot.rotation_type = "Z_AXIS"
    L(tc.outputs["Generated"], rot.inputs["Vector"])
    if sweep_keys:
        for fr, a in sweep_keys:
            rot.inputs["Angle"].default_value = math.radians(a)
            rot.inputs["Angle"].keyframe_insert("default_value", frame=fr)
    sep = N("ShaderNodeSeparateXYZ")
    L(rot.outputs[0], sep.inputs[0])
    X, Y, Z = sep.outputs["X"], sep.outputs["Y"], sep.outputs["Z"]

    def mr(src, a, b, lo=0.0, hi=1.0):
        m = N("ShaderNodeMapRange")
        m.interpolation_type = "SMOOTHSTEP"
        m.inputs["From Min"].default_value, m.inputs["From Max"].default_value = a, b
        m.inputs["To Min"].default_value, m.inputs["To Max"].default_value = lo, hi
        L(src, m.inputs["Value"])
        return m.outputs[0]

    def mth(op, a, b=None):
        m = N("ShaderNodeMath")
        m.operation = op
        for k, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[k].default_value = v
            else:
                L(v, m.inputs[k])
        return m.outputs[0]

    def emit(color, strength):
        e = N("ShaderNodeEmission")
        e.inputs["Color"].default_value = (*color, 1)
        L(strength, e.inputs["Strength"])
        return e.outputs[0]

    def add(a, b):
        n = N("ShaderNodeAddShader")
        L(a, n.inputs[0])
        L(b, n.inputs[1])
        return n.outputs[0]

    front = mr(mth("MULTIPLY", Y, -1.0), 0.0, 0.35)
    topbox = mr(Z, 0.6, 0.85, 0.0, top)
    up = mth("MULTIPLY", mr(Z, horizon, horizon + soft, 0.0, upper), front)
    up = mth("MULTIPLY", up, mr(Z, 0.55, 0.3))
    low = mth("MULTIPLY", mr(Z, horizon, horizon - max(0.02, soft), 0.0, lower), front)
    flo = mr(mth("MULTIPLY", Z, -1.0), 0.4, 0.9, 0.0, floor)
    st = None
    for k, sx in enumerate(strip_x):
        band = mr(mth("ABSOLUTE", mth("SUBTRACT", X, sx)), strip_width, 0.0, 0.0, strips * (1.0 if k == 0 else 0.7))
        st = band if st is None else mth("ADD", st, band)
    if st is None:
        st = mth("MULTIPLY", X, 0.0)
    st = mth("MULTIPLY", mth("MULTIPLY", st, front), mr(mth("ABSOLUTE", Z), 0.7, 0.35))
    sh = add(add(emit((1.0, 0.97, 1.0), topbox), emit((0.95, 0.92, 1.0), up)), emit(tint, low))
    sh = add(add(sh, emit(tint, flo)), emit((1, 1, 1), st))
    L(sh, out.inputs["Surface"])
    if fog > 0:
        vol = N("ShaderNodeVolumePrincipled")
        vol.inputs["Color"].default_value = (*fog_color, 1)
        vol.inputs["Density"].default_value = fog
        vol.inputs["Anisotropy"].default_value = anis
        L(vol.outputs[0], out.inputs["Volume"])
    sc = bpy.context.scene
    if transparent:
        sc.render.film_transparent = True
        sc.render.image_settings.color_mode = "RGBA"
    return w


# ---------------------------------------------------------------- materials
def mat_principled(name, base=(0.02, 0.02, 0.03), metallic=0.0, rough=0.3, emit=None, emit_str=0.0,
                   coat=0.0, coat_rough=0.05, spec=0.5, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    try:
        b.inputs["Specular IOR Level"].default_value = spec
    except KeyError:
        pass
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = emit_str
    if coat > 0:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = coat_rough
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    return m


def surface_detail(m, bump=0.015, scale=900.0, rough_lo=0.06, rough_hi=0.16, smudge_scale=6.0, coat_rough=None):
    """Micro imperfections: fine noise bump + smudgy roughness variation.
    This is what stops flat faces from reading as paper/plastic CG. Use on every hero material."""
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    N, L = nt.nodes.new, nt.links.new
    tc = N("ShaderNodeTexCoord")
    fine = N("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = scale
    fine.inputs["Detail"].default_value = 2.0
    L(tc.outputs["Object"], fine.inputs["Vector"])
    bp = N("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    bp.inputs["Distance"].default_value = 0.02
    L(fine.outputs["Fac"], bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    sm = N("ShaderNodeTexNoise")
    sm.inputs["Scale"].default_value = smudge_scale
    sm.inputs["Detail"].default_value = 6.0
    sm.inputs["Roughness"].default_value = 0.65
    L(tc.outputs["Object"], sm.inputs["Vector"])
    mr = N("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.35, 0.7
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = rough_lo, rough_hi
    L(sm.outputs["Fac"], mr.inputs["Value"])
    L(mr.outputs[0], b.inputs["Roughness"])
    if coat_rough is not None:
        mr2 = N("ShaderNodeMapRange")
        mr2.inputs["From Min"].default_value, mr2.inputs["From Max"].default_value = 0.35, 0.7
        mr2.inputs["To Min"].default_value, mr2.inputs["To Max"].default_value = coat_rough[0], coat_rough[1]
        L(sm.outputs["Fac"], mr2.inputs["Value"])
        L(mr2.outputs[0], b.inputs["Coat Roughness"])
    return m


def mat_emission(name, color, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], o.inputs["Surface"])
    return m


def mat_screen(name, image_path, strength=1.4, gloss=0.08):
    """UI screen: image drives emission, glossy black base on top so it still catches reflections."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(image_path, check_existing=True)
    tex.interpolation = "Cubic"
    tex.extension = "EXTEND"
    b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    b.inputs["Roughness"].default_value = gloss
    b.inputs["Specular IOR Level"].default_value = 0.6
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = strength
    return m


def chrome(name="chrome", tint=(0.95, 0.92, 1.0), rough=0.06):
    m = mat_principled(name, base=tint, metallic=1.0, rough=rough)
    return surface_detail(m, bump=0.006, scale=1500.0, rough_lo=rough * 0.7, rough_hi=rough * 2.0)


def lacquer(name="lacquer", base=(0.3, 0.29, 0.34)):
    """Glossy coated face (logo fronts, devices). Darker base than you think: the coat adds the brightness."""
    m = mat_principled(name, base=base, rough=0.1, coat=1.0, coat_rough=0.005, spec=1.0, emit=(0.95, 0.93, 1.0))
    return surface_detail(m, bump=0.01, rough_lo=0.08, rough_hi=0.2, coat_rough=(0.0, 0.03))


# ---------------------------------------------------------------- geometry
def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def rounded_slab(name, w, h, d, radius, mat, segs=8):
    """Rounded-rect slab in XY (thickness along Z) with a soft edge bevel."""
    bm = bmesh.new()
    pts = []
    r = min(radius, w / 2 - 1e-3, h / 2 - 1e-3)
    for cx, cy, a0 in [(w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180),
                       (w / 2 - r, -h / 2 + r, 270)]:
        for i in range(segs + 1):
            a = math.radians(a0 + 90 * i / segs)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    vs = [bm.verts.new((x, y, -d / 2)) for x, y in pts]
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
        v.co.z += d
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    bev = ob.modifiers.new("bevel", "BEVEL")
    bev.width = min(d * 0.35, 0.03)
    bev.segments = 4
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(50)
    for p in me.polygons:
        p.use_smooth = True
    ob.data.materials.append(mat)
    return ob


def ui_panel(name, image, width=4.0, depth=0.12, glow=0.7, screen_strength=1.5, frame_color=None):
    """Floating glass device/panel showing a screenshot. Thick glass slab + thin glowing brand rim + screen.
    Returns the root empty (faces -Y). Keeps the image aspect ratio. depth >= 0.1 or it reads as a sticker."""
    frame_color = frame_color or PRIMARY_L
    img = bpy.data.images.load(image, check_existing=True)
    aw, ah = img.size
    height = width * ah / aw
    pad = 0.07 * width / 4
    root = link(bpy.data.objects.new(name, None))
    piv = link(bpy.data.objects.new(name + "_pivot", None))
    piv.parent = root
    piv.rotation_euler = (math.radians(90), 0, 0)
    glass = mat_principled(name + "_glass", base=(0.010, 0.006, 0.02), rough=0.12, coat=1.0, coat_rough=0.03, spec=0.7)
    slab = rounded_slab(name + "_slab", width + pad * 2, height + pad * 2, depth, 0.12 * width / 4, glass)
    slab.parent = piv
    # rim sits INSIDE the slab (thinner) -> only a glowing edge shows, never a flat coloured back plate
    rim = rounded_slab(name + "_rim", width + pad * 2 + 0.03, height + pad * 2 + 0.03, depth * 0.6,
                       0.12 * width / 4 + 0.015, mat_emission(name + "_rimmat", lin(frame_color), glow))
    rim.parent = piv
    bpy.ops.mesh.primitive_plane_add(size=1)
    scr = bpy.context.active_object
    scr.name = name + "_screen"
    scr.scale = (width, height, 1)
    scr.location.z = depth / 2 + 0.002
    scr.data.materials.append(mat_screen(name + "_scr", image, screen_strength))
    scr.parent = piv
    root["w"], root["h"] = width, height
    return root


def panel(name, img, width, loc, rot=(0, 0, 0), **kw):
    """ui_panel + placement. img: absolute path or file name inside ASSETS/ui/."""
    path = img if os.path.isabs(img) or ":" in img else ASSETS + "/ui/" + img
    p = ui_panel(name, path, width=width, **kw)
    p.location = loc
    p.rotation_euler = rot
    return p


def floor_plane(z=-1.9, size=80, name="Floor"):
    """Dark glossy floor with smudged roughness: grounds the scene and doubles the light in reflections."""
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    f = bpy.context.active_object
    f.name = name
    m = mat_principled(name + "_m", base=(0.006, 0.004, 0.01), rough=0.12, spec=0.6, coat=0.6, coat_rough=0.02)
    surface_detail(m, bump=0.004, scale=300.0, rough_lo=0.05, rough_hi=0.35, smudge_scale=1.2, coat_rough=(0.0, 0.12))
    f.data.materials.append(m)
    return f


def rounded_rect_pts(w, h, r, segs=6):
    pts = []
    for cx, cz, a0 in [(w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180),
                       (w / 2 - r, -h / 2 + r, 270)]:
        for i in range(segs + 1):
            a = math.radians(a0 + 90 * i / segs)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def tube_ring(name, w, h, r, thick, mat, y):
    """Rounded-rectangle neon tube in the XZ plane at depth y (tunnel rings, frames)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = thick
    cu.bevel_resolution = 3
    sp = cu.splines.new("POLY")
    pts = rounded_rect_pts(w, h, r)
    sp.points.add(len(pts) - 1)
    for p, (x, z) in zip(sp.points, pts):
        p.co = (x, 0, z, 1)
    sp.use_cyclic_u = True
    ob = link(bpy.data.objects.new(name, cu))
    ob.location = (0, y, 0)
    cu.materials.append(mat)
    return ob


# ---------------------------------------------------------------- lights
def light_card(name, loc, rot, size, strength, color=(1, 1, 1)):
    """Emissive card visible ONLY in reflections (shapes the highlights on chrome/glass). Animate its location
    across the subject for a travelling highlight sweep."""
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (size[0], size[1], 1)
    ob.data.materials.append(mat_emission(name + "_m", color, strength))
    ob.visible_camera = False
    ob.visible_shadow = False
    ob.visible_volume_scatter = False
    return ob


def area(name, loc, rot, size, power, color=(1, 1, 1), spread=180):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = power
    d.color = color
    d.shape = "RECTANGLE"
    d.size, d.size_y = size
    try:
        d.spread = math.radians(spread)
    except Exception:
        pass
    ob = link(bpy.data.objects.new(name, d))
    ob.location, ob.rotation_euler = loc, rot
    ob.visible_camera = False      # otherwise big grey rectangles appear in the shot
    return ob


def spot(name, loc, target, power, color=(1, 1, 1), angle=30, blend=0.6, radius=0.1):
    """Spot light; placed BEHIND the subject and pointed at the camera side it makes god rays in the fog."""
    d = bpy.data.lights.new(name, "SPOT")
    d.energy = power
    d.color = color
    d.spot_size = math.radians(angle)
    d.spot_blend = blend
    d.shadow_soft_size = radius
    ob = link(bpy.data.objects.new(name, d))
    ob.location = loc
    look_at(ob, target)
    return ob


def point(name, loc, power, color=(1, 1, 1), radius=0.2):
    d = bpy.data.lights.new(name, "POINT")
    d.energy, d.color, d.shadow_soft_size = power, color, radius
    ob = link(bpy.data.objects.new(name, d))
    ob.location = loc
    return ob


def studio_env(fog=0.0055, floor_z=-1.9, rays=(0.0, 9.0, 2.5), ray_power=7000, key_power=60, rim_power=(300, 130)):
    """Complete lighting kit for product/panel shots: reflection studio, floor, back spots (god rays),
    soft key, two rim lights, a top reflection card."""
    R = math.radians
    world_studio(fog=fog, top=1.2, strips=8.0, floor=0.15, strip_x=(-0.35, 0.3), horizon=0.06, upper=0.9,
                 lower=0.02, soft=0.15)
    if floor_z is not None:
        floor_plane(floor_z)
    spot("Rays", rays, (0, 0, 0), ray_power, lin(ACCENT), angle=28, blend=0.6, radius=0.05)
    spot("RaysLow", (rays[0] - 3.0, rays[1] - 1.0, -1.0), (0, -2, 0), ray_power * 0.4, lin(PRIMARY), angle=20,
         blend=0.7, radius=0.05)
    k = area("Key", (-3.0, -5.0, 3.5), (0, 0, 0), (3, 3), key_power, (1, 0.97, 1))
    look_at(k, (0, 0, 0))
    rl = area("RimL", (-5.0, 2.0, 1.0), (0, 0, 0), (0.4, 4.0), rim_power[0], lin(ACCENT), spread=50)
    look_at(rl, (0, 0, 0))
    rr = area("RimR", (5.0, 2.0, 0.5), (0, 0, 0), (0.4, 4.0), rim_power[1], (1, 1, 1), spread=50)
    look_at(rr, (0, 0, 0))
    light_card("TopCard", (0, -3.0, 5.0), (R(-35), 0, 0), (12, 1.5), 3.0)


# ---------------------------------------------------------------- particles
def dust(name, count=900, box=(14, 8, 14), center=(0, 0, 0), size=0.008, strength=6.0, color=(0.85, 0.78, 1.0), seed=3):
    """Floating emissive motes; out-of-focus ones become bokeh. Cheap depth cue, always worth adding."""
    random.seed(seed)
    me = bpy.data.meshes.new(name + "_pts")
    verts = [(center[0] + random.uniform(-box[0] / 2, box[0] / 2), center[1] + random.uniform(-box[1] / 2, box[1] / 2),
              center[2] + random.uniform(-box[2] / 2, box[2] / 2)) for _ in range(count)]
    me.from_pydata(verts, [], [])
    holder = link(bpy.data.objects.new(name, me))
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=size)
    sp = bpy.context.active_object
    sp.name = name + "_mote"
    sp.data.materials.append(mat_emission(name + "_m", color, strength))
    sp.parent = holder
    holder.instance_type = "VERTS"
    try:
        holder.show_instancer_for_render = False
    except Exception:
        pass
    return holder


def drift_dust(n_frames, count=1400, box=(16, 16, 8), center=(0, -1, 0), size=0.0045, strength=4.0, seed=3,
               drift=(-0.4, -0.5, 0.2)):
    d = dust("Dust", count=count, box=box, center=center, size=size, strength=strength, seed=seed)
    key(d, "location", 0, (0, 0, 0))
    key(d, "location", n_frames, drift)
    ease_keys(d, interp="LINEAR")
    return d


# ---------------------------------------------------------------- camera
def look_at(ob, target):
    direction = Vector(target) - ob.location
    ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def camera(name="Cam", lens=40, fstop=2.0, focus=None, sensor=36):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = sensor
    cd.clip_start, cd.clip_end = 0.05, 400
    cd.dof.use_dof = fstop > 0
    if fstop > 0:
        cd.dof.aperture_fstop = fstop
        cd.dof.aperture_blades = 7
        if focus is not None:
            cd.dof.focus_object = focus
    cam = link(bpy.data.objects.new(name, cd))
    bpy.context.scene.camera = cam
    return cam


def target_empty(name, loc):
    e = link(bpy.data.objects.new(name, None))
    e.location = loc
    return e


def track_to(ob, target):
    c = ob.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    return c


def cam_rig(lens, fstop, cam_keys, aim_keys, focus_keys=None, sensor=36):
    """Camera that tracks an aim empty; focus follows the aim unless focus_keys are given.
    cam_keys / aim_keys / focus_keys: [(frame, (x, y, z)), ...]. Returns (cam, aim, focus)."""
    aim = target_empty("Aim", aim_keys[0][1])
    for f, v in aim_keys:
        key(aim, "location", f, v)
    foc = aim
    if focus_keys:
        foc = target_empty("Focus", focus_keys[0][1])
        for f, v in focus_keys:
            key(foc, "location", f, v)
    cam = camera(lens=lens, fstop=fstop, focus=foc, sensor=sensor)
    for f, v in cam_keys:
        key(cam, "location", f, v)
    track_to(cam, aim)
    for ob in (cam, aim, foc):
        ease_keys(ob)
    return cam, aim, foc


def cam_shake(objs, amount=0.012, speed=10.0, seed=1):
    """Handheld micro-motion via Noise f-modifiers on location (works with track_to rigs: pass cam AND aim).
    amount in metres (0.005 subtle, 0.02 handheld, 0.05 impact). speed = noise scale in frames (lower = faster)."""
    if not isinstance(objs, (list, tuple)):
        objs = [objs]
    for n, ob in enumerate(objs):
        if not all_fcurves(ob):
            key(ob, "location", bpy.context.scene.frame_start, tuple(ob.location))
        for fc in all_fcurves(ob):
            if fc.data_path != "location":
                continue
            m = fc.modifiers.new("NOISE")
            m.strength = amount * 2
            m.scale = speed
            m.phase = seed * 31 + n * 7 + fc.array_index * 13


# ---------------------------------------------------------------- keyframes
def key(ob, path, frame, value, index=-1):
    setattr_path(ob, path, value)
    ob.keyframe_insert(data_path=path, frame=frame, index=index)
    return ob


def setattr_path(ob, path, value):
    if path in ("location", "rotation_euler", "scale"):
        setattr(ob, path, value)
    else:
        parts = path.split(".")
        tgt = ob
        for p in parts[:-1]:
            tgt = getattr(tgt, p)
        setattr(tgt, parts[-1], value)


def all_fcurves(idblock):
    """F-curves of an object/material/world - works with the layered actions of Blender 4.4+/5.x too."""
    ad = getattr(idblock, "animation_data", None)
    if not ad or not ad.action:
        return []
    act = ad.action
    try:
        return list(act.fcurves)
    except Exception:
        out = []
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    out.extend(bag.fcurves)
        return out


def ease_keys(idblock, interp="BEZIER", easing="AUTO", handle="AUTO_CLAMPED"):
    for fc in all_fcurves(idblock):
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            kp.easing = easing
            kp.handle_left_type = kp.handle_right_type = handle


def seg_interp(ob, frame, interp="EXPO", easing="EASE_OUT"):
    """Interpolation of the segment that STARTS at `frame` (e.g. EXPO/EASE_OUT for a slam that lands hard
    and settles, QUAD/EASE_IN for an accelerating dive into a cut)."""
    for fc in all_fcurves(ob):
        for kp in fc.keyframe_points:
            if abs(kp.co[0] - frame) < 0.01:
                kp.interpolation = interp
                kp.easing = easing


def key_value(socket, keys):
    """Animate a node socket default_value, e.g. an emission strength: key_value(inp, [(0, 0), (8, 7), (12, 2)])."""
    for f, v in keys:
        socket.default_value = v
        socket.keyframe_insert("default_value", frame=f)


def emission_input(mat_name):
    m = bpy.data.materials[mat_name]
    n = m.node_tree.nodes.get("Emission")
    if n:
        return n.inputs["Strength"]
    return m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]


# ---------------------------------------------------------------- logo
def _extrude_polys(name, polys, depth, accent_keys, scale, center, front_mat, side_mat, accent_mat, parent):
    for k, pts in polys.items():
        bm = bmesh.new()
        vs = [bm.verts.new(((x - center[0]) * scale, -(y - center[1]) * scale, 0)) for x, y in pts]
        f = bm.faces.new(vs)
        if f.normal.z < 0:
            f.normal_flip()
        is_acc = any(k.startswith(a) for a in accent_keys)
        dz = depth * (0.85 if is_acc else 1.0)
        ext = bmesh.ops.extrude_face_region(bm, geom=[f])
        for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
            v.co.z -= dz
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name + "_" + k)
        bm.to_mesh(me)
        bm.free()
        ob = link(bpy.data.objects.new(name + "_" + k, me))
        ob.parent = parent
        bev = ob.modifiers.new("bevel", "BEVEL")
        bev.width = 0.006 if is_acc else 0.024      # bevels catch light: the #1 anti-paper detail
        bev.segments = 6
        bev.limit_method = "ANGLE"
        if is_acc:
            me.materials.append(accent_mat)
            ob.location.z = -0.02
        else:
            me.materials.append(front_mat)
            me.materials.append(side_mat)
            for p in me.polygons:
                p.material_index = 0 if p.normal.z > 0.9 else 1


def logo(name="Logo", polys_json=None, svg=None, width=3.2, depth=0.42, accent_keys=("purple", "accent"),
         front_mat=None, side_mat=None, accent_mat=None, accent_strength=6.0):
    """Thick extruded 3D logo facing -Y: lacquered front, chrome sides, bevelled edges, emissive accent parts.
    Source (first found): svg=path, polys_json=path ({part_name: [[x,y],...]} in pixel coords; parts whose name
    starts with an accent_key glow), else ASSETS/logo.svg, else ASSETS/logo_polys.json.
    Animate the returned root empty. Emission of the accent: emission_input(name + '_accent')."""
    front_mat = front_mat or lacquer(name + "_front")
    side_mat = side_mat or chrome(name + "_chrome")
    accent_mat = accent_mat or mat_emission(name + "_accent", lin(PRIMARY), accent_strength)
    root = link(bpy.data.objects.new(name, None))
    pivot = link(bpy.data.objects.new(name + "_pivot", None))
    pivot.parent = root
    pivot.rotation_euler = (math.radians(90), 0, 0)
    if svg is None and polys_json is None:
        if os.path.exists(ASSETS + "/logo.svg"):
            svg = ASSETS + "/logo.svg"
        else:
            polys_json = ASSETS + "/logo_polys.json"
    if svg:
        _logo_from_svg(name, svg, width, depth, front_mat, side_mat, accent_mat, pivot)
    else:
        polys = json.load(open(polys_json))
        xs = [x for p in polys.values() for x, _ in p]
        ys = [y for p in polys.values() for _, y in p]
        scale = width / (max(xs) - min(xs))
        center = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2)
        _extrude_polys(name, polys, depth, accent_keys, scale, center, front_mat, side_mat, accent_mat, pivot)
    return root


def _logo_from_svg(name, svg, width, depth, front_mat, side_mat, accent_mat, parent):
    """Imports an SVG; saturated fill colours become the glowing accent, the rest lacquer+chrome."""
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=svg)
    curves = [o for o in bpy.data.objects if o not in before and o.type == "CURVE"]
    for o in list(bpy.data.objects):
        if o not in before and o.type != "CURVE":
            bpy.data.objects.remove(o)
    if not curves:
        raise RuntimeError("SVG contained no paths: " + svg)
    # bounds in curve space
    pts = [o.matrix_world @ Vector(p.co) for o in curves for s in o.data.splines for p in s.bezier_points]
    pts += [o.matrix_world @ Vector(p.co[:3]) for o in curves for s in o.data.splines for p in s.points]
    minx, maxx = min(p.x for p in pts), max(p.x for p in pts)
    miny, maxy = min(p.y for p in pts), max(p.y for p in pts)
    sc = width / (maxx - minx)
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    for i, o in enumerate(curves):
        col = o.active_material.diffuse_color[:3] if o.active_material else (1, 1, 1)
        is_acc = (max(col) - min(col)) > 0.25
        o.data.dimensions = "2D"
        o.data.fill_mode = "BOTH"
        o.data.extrude = depth * (0.85 if is_acc else 1.0) / 2 / sc
        o.data.resolution_u = 24
        o.data.materials.clear()
        bpy.context.view_layer.objects.active = o
        for s in bpy.context.selected_objects:
            s.select_set(False)
        o.select_set(True)
        bpy.ops.object.convert(target="MESH")
        me = o.data
        me.transform(o.matrix_world)
        o.matrix_world.identity()
        for v in me.vertices:
            v.co.x = (v.co.x - cx) * sc
            v.co.y = (v.co.y - cy) * sc
            v.co.z *= sc
        o.name = "%s_%s%d" % (name, "accent" if is_acc else "part", i)
        o.parent = parent
        if is_acc:
            me.materials.append(accent_mat)
            o.location.z = -0.02
        else:
            me.materials.append(front_mat)
            me.materials.append(side_mat)
            for p in me.polygons:
                p.material_index = 0 if p.normal.z > 0.9 else 1
        bev = o.modifiers.new("bevel", "BEVEL")
        bev.width = 0.006 if is_acc else 0.02
        bev.segments = 5
        bev.limit_method = "ANGLE"
        try:
            bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
        except Exception:
            pass


# ---------------------------------------------------------------- rendering / CLI
def render_still(path, frame):
    sc = bpy.context.scene
    sc.frame_set(frame)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def render_anim(out_dir):
    sc = bpy.context.scene
    os.makedirs(out_dir, exist_ok=True)
    sc.render.filepath = out_dir + "/f_"
    bpy.ops.render.render(animation=True)


def run_cli(build):
    """build(res_percent) -> scene. Command line after `--`:
        still <f1,f2,...> <out_#.png> [res%]   test frames (# = frame number, #### = zero-padded)
        anim <out_dir>                          full sequence as out_dir/f_0000.png ...
        save <file.blend>                       inspect the scene in the Blender UI"""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = argv[0] if argv else "still"
    res = int(argv[3]) if (mode == "still" and len(argv) > 3) else 100
    sc = build(res)
    if mode == "still":
        frames = [int(x) for x in (argv[1] if len(argv) > 1 else str(sc.frame_start)).split(",")]
        out = argv[2] if len(argv) > 2 else ROOT + "/test_#.png"
        for fr in frames:   # "####" -> zero-padded (matches anim output f_0060.png), "#" -> plain number
            path = out.replace("####", "%04d" % fr) if "####" in out else out.replace("#", str(fr))
            render_still(path, fr)
    elif mode == "anim":
        render_anim(argv[1])
    elif mode == "save":
        bpy.ops.wm.save_as_mainfile(filepath=argv[1])
