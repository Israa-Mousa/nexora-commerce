"""
Nexora studio packshots — real 3D renders (Blender/Cycles) of the fictional
demo products: glass, liquid, metal, printed labels, soft studio light.
Every label carries the product's own brand, name and size from the catalogue.

Usage:
  python3 studio.py <catalog.json> <out_dir> product SKU [SKU ...]   # <slug>-1.png (front) + <slug>-2.png (3/4 on plinth)
  python3 studio.py <catalog.json> <out_dir> category KEY [KEY ...]  # <key>.png group shot
  options via env: NX_SAMPLES (default 48), NX_RES (default 1200)
"""
import json
import math
import os
import sys

import bpy  # must come before bmesh
import bmesh
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont


def find_font(names):
    for root, _, files in os.walk("/usr/share/fonts"):
        for n in names:
            if n in files:
                return os.path.join(root, n)
    return None


SERIF = find_font(["PlayfairDisplay-Regular.ttf", "DejaVuSerif.ttf", "LiberationSerif-Regular.ttf"])
SANS_BOLD = find_font(["Montserrat-SemiBold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"])
SANS = find_font(["Montserrat-Light.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"])

BACKDROPS = {"women": "#f3dfe2", "unisex": "#f2e0e2", "kids": "#f2e6ea", "men": "#ece5e0"}
if os.environ.get("NX_BACKDROPS"):
    BACKDROPS.update(json.loads(os.environ["NX_BACKDROPS"]))


def hex_rgb(h, a=1.0):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def col(h, a=1.0):
    c = hex_rgb(h, a)
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c[:3]) + (c[3],)


def shade(h, f):
    """Lighten (f>1) or darken (f<1) a hex colour."""
    r, g, b, _ = hex_rgb(h)
    if f >= 1:
        r, g, b = (x + (1 - x) * (f - 1) for x in (r, g, b))
    else:
        r, g, b = (x * f for x in (r, g, b))
    return "#%02x%02x%02x" % tuple(int(max(0, min(1, x)) * 255) for x in (r, g, b))


# ---------------------------------------------------------------- labels
def label_panel(product, brand, pw, ph, dark=False, paper="#fbf7f4", compact=False):
    """The printed label artwork, pw x ph pixels."""
    img = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ink = (250, 244, 238) if dark else (28, 20, 22)
    accent = (226, 196, 150) if dark else tuple(int(v * 255 * 0.5) for v in hex_rgb(brand["color"])[:3])
    panel = (40, 32, 34, 255) if dark else tuple(int(v * 255) for v in hex_rgb(paper)[:3]) + (255,)
    d.rectangle((0, 0, pw, ph), fill=panel)
    cx = pw // 2
    k = min(pw / 700, ph / 900) if not compact else min(pw / 700, ph / 500)

    def center(y, text, f, fill):
        tw = d.textlength(text, font=f)
        d.text((cx - tw / 2, y), text, font=f, fill=fill)
        bb = f.getbbox(text)
        return bb[3] - bb[1]

    y = int(ph * (0.16 if not compact else 0.12))
    fs = int(70 * k)
    fb = ImageFont.truetype(SERIF, fs)
    while d.textlength(brand["en"].upper(), font=fb) > pw * 0.82 and fs > 12:
        fs -= 2
        fb = ImageFont.truetype(SERIF, fs)
    y += center(y, brand["en"].upper(), fb, accent) + int(28 * k)
    d.line((cx - pw * 0.16, y, cx + pw * 0.16, y), fill=accent, width=max(2, int(3 * k)))
    y += int(40 * k)
    fsz = int(86 * k)
    ft = ImageFont.truetype(SANS_BOLD, fsz)
    words = product["en"].split(" — ")[0].upper().split()
    while True:  # wrap; shrink the type until the whole name fits on three lines (never cut words off)
        lines, cur = [], ""
        for wd in words:
            t = (cur + " " + wd).strip()
            if d.textlength(t, font=ft) > pw * 0.88 and cur:
                lines.append(cur)
                cur = wd
            else:
                cur = t
        lines.append(cur)
        if len(lines) <= 3 or fsz <= 14:
            break
        fsz -= 4
        ft = ImageFont.truetype(SANS_BOLD, fsz)
    for line in lines:
        while d.textlength(line, font=ft) > pw * 0.92 and fsz > 12:
            fsz -= 2
            ft = ImageFont.truetype(SANS_BOLD, fsz)
        y += center(y, line, ft, ink) + int(18 * k)
    y += int(28 * k)
    center(y, product["size"], ImageFont.truetype(SANS_BOLD, int(52 * k)), ink)
    return img


def make_wrap_label(path, product, brand, vertical=False, dark=False, w=1400, h=900):
    """Texture for a wrap-around sleeve: the panel sits in the middle half."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pw = w // 2
    if vertical:
        panel = label_panel(product, brand, h, pw, dark=dark, compact=True).rotate(90, expand=True)
    else:
        panel = label_panel(product, brand, pw, h, dark=dark)
    img.alpha_composite(panel, ((w - panel.width) // 2, (h - panel.height) // 2))
    img.save(path)
    return path


def make_flat_label(path, product, brand, w=900, h=700, dark=False, transparent=False):
    img = label_panel(product, brand, w, h, dark=dark, compact=True)
    if transparent:
        px = img.load()
        bg = px[0, 0]
        for yy in range(h):
            for xx in range(w):
                if px[xx, yy] == bg:
                    px[xx, yy] = (0, 0, 0, 0)
    img.save(path)
    return path


# ---------------------------------------------------------------- materials
def principled(name, color, rough=0.4, metal=0.0, trans=0.0, ior=1.45, coat=0.0, sss=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Transmission Weight"].default_value = trans
    b.inputs["IOR"].default_value = ior
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Subsurface Weight"].default_value = sss
    return m


def textured(name, image_path, rough=0.45):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(image_path)
    tex.extension = "CLIP"
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = rough
    return m


def decal(name, base_hex, image_path, rect, rough=0.38, metal=0.0, axis="front"):
    """Base material with a printed label projected onto it.
    rect = (x0, x1, z0, z1) in object space for axis 'front' (projection along Y),
    or (x0, x1, y0, y1) for axis 'top' (projection along Z)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    a0, a1, c0, c1 = rect

    def remap(out, lo, hi):
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = lo
        mr.inputs["From Max"].default_value = hi
        mr.clamp = False
        nt.links.new(out, mr.inputs["Value"])
        return mr.outputs["Result"]

    u = remap(sep.outputs["X"], a0, a1)
    v = remap(sep.outputs["Z"] if axis == "front" else sep.outputs["Y"], c0, c1)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(u, comb.inputs["X"])
    nt.links.new(v, comb.inputs["Y"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(image_path)
    tex.extension = "CLIP"
    nt.links.new(comb.outputs[0], tex.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = col(base_hex)
    nt.links.new(tex.outputs["Alpha"], mix.inputs["Factor"])
    nt.links.new(tex.outputs["Color"], mix.inputs["B"])
    if axis == "front":
        # print only on the front (normal facing -Y)
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sepn = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Normal"], sepn.inputs[0])
        front = nt.nodes.new("ShaderNodeMath")
        front.operation = "LESS_THAN"
        front.inputs[1].default_value = -0.05
        nt.links.new(sepn.outputs["Y"], front.inputs[0])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        nt.links.new(tex.outputs["Alpha"], mul.inputs[0])
        nt.links.new(front.outputs[0], mul.inputs[1])
        nt.links.new(mul.outputs[0], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    return m


def glass(name, tint="#ffffff", rough=0.03):
    return principled(name, col(tint), rough=rough, trans=1.0, ior=1.5)


def frosted(name, tint):
    return principled(name, col(tint), rough=0.35, trans=0.85, ior=1.5)


def plastic(name, tint, rough=0.32):
    return principled(name, col(tint), rough=rough, coat=0.4)


def metal(name, tint="#c9a46a", rough=0.22):
    return principled(name, col(tint), rough=rough, metal=1.0)


# ---------------------------------------------------------------- geometry
def link(ob):
    bpy.context.collection.objects.link(ob)
    return ob


def lathe(name, profile, mat, segments=96):
    """Revolve a (radius, z) profile around Z — bottles, caps, jars."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / segments), r * math.sin(2 * math.pi * i / segments), z)) for i in range(segments)])
    for k in range(len(rings) - 1):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
    if rings[0][0].co.xy.length > 1e-6:
        bm.faces.new(list(reversed(rings[0])))
    if rings[-1][0].co.xy.length > 1e-6:
        bm.faces.new(rings[-1])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me))
    ob.data.materials.append(mat)
    return ob


def arc(r, z, a0, a1, n=8, dz=0.0):
    """Points along a quarter-round fillet for lathe profiles."""
    return [(r + 0 * i, z) for i in range(0)] + [(r * math.cos(a0 + (a1 - a0) * i / n), z + dz * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def bottle_profile(r, h, shoulder=0.16, neck=0.32, foot=0.004):
    """Rounded bottle silhouette: foot fillet, straight wall, shoulder curve, neck."""
    p = [(0.0, 0.0), (r * 0.9, 0.0)]
    p += [(r - foot + foot * math.sin(a), foot - foot * math.cos(a)) for a in [i * math.pi / 2 / 5 for i in range(1, 6)]]
    top = h * (1 - shoulder)
    p.append((r, top))
    for i in range(1, 11):
        a = i * math.pi / 2 / 10
        p.append((neck * r + (r - neck * r) * math.cos(a), top + h * shoulder * math.sin(a)))
    return p


def rounded_box(name, sx, sy, sz, z0, mat, bevel=0.006):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, z0 + sz / 2))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True)
    m = ob.modifiers.new("bev", "BEVEL")
    m.width = bevel
    m.segments = 6
    m.limit_method = "NONE"
    ob.data.materials.append(mat)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def sleeve(name, radius, z0, z1, mat, arc_deg=150, segments=64):
    """A label wrapped around the front (-Y) of a round body, with UVs."""
    arc_r = math.radians(arc_deg)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new()
    cols = []
    for i in range(segments + 1):
        t = i / segments
        a = -math.pi / 2 - arc_r / 2 + arc_r * t
        cols.append((t, bm.verts.new((radius * math.cos(a), radius * math.sin(a), z0)), bm.verts.new((radius * math.cos(a), radius * math.sin(a), z1))))
    for i in range(segments):
        t0, b0, u0 = cols[i]
        t1, b1, u1 = cols[i + 1]
        f = bm.faces.new((b0, b1, u1, u0))
        for loop, uv in zip(f.loops, ((t0, 0), (t1, 0), (t1, 1), (t0, 1))):  # printed panel = middle half of the arc
            loop[uv_layer].uv = uv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me))
    ob.data.materials.append(mat)
    return ob


def quad(name, corners, uvs, mat):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new()
    f = bm.faces.new([bm.verts.new(c) for c in corners])
    for loop, uv in zip(f.loops, uvs):
        loop[uv_layer].uv = uv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    ob.data.materials.append(mat)
    return ob


def tube_mesh(name, r, h, mat, flat=0.88, segments=64, rows=24):
    """Squeeze tube standing on its cap: round at the bottom, pressed flat at the top."""
    bm = bmesh.new()
    rings = []
    for k in range(rows + 1):
        t = k / rows
        z = h * t
        e = t ** 1.6
        rx = r * (1 + 0.28 * e)
        ry = r * (1 - flat * e)
        rings.append([bm.verts.new((rx * math.cos(2 * math.pi * i / segments), ry * math.sin(2 * math.pi * i / segments), z)) for i in range(segments)])
    for k in range(rows):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me))
    ob.data.materials.append(mat)
    # crimped seal at the top
    seal = rounded_box(name + "-seal", r * 2.56, r * 0.16, 0.007, h - 0.001, mat, 0.0015)
    return ob, seal


# ---------------------------------------------------------------- products
def build(product, brand, tmp):
    """Build one product at the origin. Returns (height, footprint radius, camera mode)."""
    shape = product["shape"]
    tone = product["tone"]
    kids = product["audience"] == "kids"
    men = product["audience"] == "men"
    sku = product["sku"]
    cap_hex = "#ffffff" if kids else ("#2b2527" if men or shape in ("perfume", "wand") else "#2b2527")
    gold = metal("gold", "#c9a46a" if not men else "#9a9aa0")

    def wrap(vertical=False, dark=False):
        return textured("label", make_wrap_label(os.path.join(tmp, f"{sku}-wrap.png"), product, brand, vertical=vertical, dark=dark))

    if shape == "dropper":
        r, h = 0.026, 0.075
        lathe("bottle", bottle_profile(r, h, 0.2, 0.42), glass("glass", "#fff8f2"))
        lathe("liquid", [(0.0, 0.003), (r * 0.9, 0.003), (r * 0.9, h * 0.7), (0.0, h * 0.7)], principled("liquid", col(tone), rough=0.05, trans=0.9, ior=1.33))
        lathe("collar", [(0.0, h - 0.001), (r * 0.5, h - 0.001), (r * 0.5, h + 0.014), (0.0, h + 0.014)], gold)
        lathe("bulb", [(0.0, h + 0.014), (r * 0.4, h + 0.014)] + [(r * 0.41 * math.cos(a), h + 0.028 + r * 0.9 * math.sin(a)) for a in [i * math.pi / 2 / 10 for i in range(11)]], plastic("bulb", cap_hex, 0.55))
        sleeve("label", r * 1.004, 0.012, h * 0.72, wrap())
        return h + 0.052, r, "stand"

    if shape in ("pump", "bottle", "spray", "rollon"):
        r = 0.03 if shape != "rollon" else 0.024
        h = {"pump": 0.105, "bottle": 0.12, "spray": 0.1, "rollon": 0.07}[shape]
        body = frosted("body", tone) if shape in ("pump", "spray") else plastic("body", tone, 0.3)
        lathe("bottle", bottle_profile(r, h, 0.14 if shape != "bottle" else 0.1, 0.36 if shape != "bottle" else 0.5), body)
        sleeve("label", r * 1.004, 0.016, h * 0.8, wrap())
        if shape == "pump":
            white = plastic("pump", "#fbf8f5" if not men else "#2b2527", 0.28)
            lathe("collar", [(0.0, h), (r * 0.44, h), (r * 0.45, h + 0.002)] + [(r * 0.45, h + 0.004 + 0.008 * k / 6) for k in range(7)] + [(r * 0.4, h + 0.014), (0.0, h + 0.014)], white)
            lathe("neck", [(0.0, h + 0.014), (r * 0.13, h + 0.014), (r * 0.13, h + 0.026), (0.0, h + 0.026)], white)
            lathe("head", [(0.0, h + 0.026), (r * 0.36, h + 0.026), (r * 0.38, h + 0.029), (r * 0.38, h + 0.038), (r * 0.33, h + 0.042), (0.0, h + 0.043)], white)
            nz = rounded_box("nozzle", r * 0.95, r * 0.24, 0.0075, h + 0.031, white, 0.0028)
            nz.location.x = -r * 0.62
            return h + 0.045, r, "stand"
        if shape == "bottle":
            capm = plastic("cap", cap_hex if not kids else "#ffffff", 0.3)
            lathe("cap", [(0.0, h), (r * 0.55, h)] + [(r * 0.55, h + 0.002 + 0.016 * k / 8) for k in range(9)] + [(r * 0.5, h + 0.02), (0.0, h + 0.021)], capm)
            return h + 0.022, r, "stand"
        if shape == "spray":
            lathe("actuator", [(0.0, h), (r * 0.3, h), (r * 0.3, h + 0.02), (0.0, h + 0.02)], plastic("act", "#fbf8f5"))
            lathe("overcap", [(0.0, h - 0.004), (r * 0.62, h - 0.004), (r * 0.62, h + 0.034), (r * 0.58, h + 0.038), (0.0, h + 0.038)], glass("overcap", "#ffffff", 0.06))
            return h + 0.04, r, "stand"
        # roll-on: domed cap
        lathe("cap", [(0.0, h), (r * 0.92, h)] + [(r * 0.92 * math.cos(a), h + 0.03 * math.sin(a)) for a in [i * math.pi / 2 / 12 for i in range(13)]], plastic("cap", cap_hex))
        return h + 0.03, r, "stand"

    if shape == "perfume":
        w, dpt, h = 0.07, 0.04, 0.075
        rounded_box("bottle", w, dpt, h, 0.0, glass("glass", "#fffafa", 0.02), 0.008)
        rounded_box("juice", w * 0.86, dpt * 0.78, h * 0.78, 0.006, principled("juice", col(tone), rough=0.05, trans=0.95, ior=1.33), 0.006)
        lathe("neck", [(0.0, h), (0.008, h), (0.008, h + 0.008), (0.0, h + 0.008)], gold)
        if men:
            rounded_box("cap", 0.03, 0.03, 0.036, h + 0.008, plastic("cap", "#1f1c1d", 0.2), 0.003)
        else:
            lathe("cap", [(0.0, h + 0.008)] + [(0.019 * math.sin(a), h + 0.008 + 0.019 - 0.019 * math.cos(a)) for a in [i * math.pi / 12 for i in range(13)]], plastic("cap", shade(tone, 0.55), 0.18))
        lab = textured("label", make_flat_label(os.path.join(tmp, f"{sku}-flat.png"), product, brand))
        quad("label", [(-w * 0.28, -dpt / 2 - 0.0006, h * 0.27), (w * 0.28, -dpt / 2 - 0.0006, h * 0.27), (w * 0.28, -dpt / 2 - 0.0006, h * 0.67), (-w * 0.28, -dpt / 2 - 0.0006, h * 0.67)], ((0, 0), (1, 0), (1, 1), (0, 1)), lab)
        return h + 0.045, w / 2, "stand"

    if shape == "jar":
        r, h = 0.045, 0.045
        lathe("jar", [(0.0, 0.0), (r * 0.95, 0.0), (r, 0.004), (r, h), (r * 0.9, h + 0.002), (0.0, h + 0.002)], frosted("jar", tone) if not men else plastic("jar", tone))
        lathe("lid", [(0.0, h), (r * 1.01, h)] + [(r * 1.02, h + 0.002 + 0.02 * k / 8) for k in range(9)] + [(r * 0.96, h + 0.026), (0.0, h + 0.026)], gold if not kids else plastic("lid", "#ffffff"))
        sleeve("label", r * 1.003, 0.008, h - 0.006, wrap(), arc_deg=150)
        return h + 0.03, r, "stand"

    if shape == "tube":
        r, h = 0.021, 0.12
        cap_h = 0.024
        lathe("cap", [(0.0, 0.0), (r * 0.68, 0.0)] + [(r * 0.68, 0.003 + (cap_h - 0.006) * k / 8) for k in range(9)] + [(r * 0.55, cap_h), (0.0, cap_h)], plastic("cap", cap_hex))
        lab = make_flat_label(os.path.join(tmp, f"{sku}-flat.png"), product, brand, w=700, h=900, transparent=True)
        body = decal("tube", tone, lab, (-r * 0.82, r * 0.82, cap_h + 0.02, cap_h + 0.02 + r * 1.64 * 900 / 700), rough=0.35)
        t, seal = tube_mesh("tube", r, h, body)
        t.location.z = cap_h
        seal.location.z += cap_h
        return h + cap_h, r * 1.3, "stand"

    if shape == "tin":
        r, h = 0.042, 0.026
        lathe("tin", [(0.0, 0.0), (r * 0.97, 0.0), (r, 0.002), (r, h * 0.62), (0.0, h * 0.62)], metal("tinbody", "#d8d2cf", 0.3))
        lab = make_flat_label(os.path.join(tmp, f"{sku}-flat.png"), product, brand, w=900, h=900, transparent=True)
        lidm = decal("lid", tone, lab, (-r * 0.78, r * 0.78, -r * 0.78, r * 0.78), rough=0.28, metal=0.6, axis="top")
        lathe("lid", [(0.0, h * 0.55), (r * 1.015, h * 0.55), (r * 1.02, h * 0.56)] + [(r * 1.02, h * 0.58 + (h * 0.4) * k / 6) for k in range(7)] + [(r * 0.98, h + 0.001), (0.0, h + 0.001)], lidm)
        return h, r, "flat"

    if shape == "wand":
        r, h = 0.011, 0.075
        lathe("vial", [(0.0, 0.0), (r * 0.9, 0.0), (r, 0.003), (r, h), (r * 0.7, h + 0.002), (0.0, h + 0.002)], plastic("vial", tone, 0.22))
        lathe("cap", [(0.0, h + 0.002), (r * 1.02, h + 0.002), (r * 1.02, h + 0.06), (r * 0.9, h + 0.063), (0.0, h + 0.064)], gold if not kids else plastic("cap", "#ffffff"))
        sleeve("label", r * 1.01, 0.008, h - 0.006, wrap(vertical=True), arc_deg=170)
        return h + 0.064, r, "stand"

    if shape == "lipstick":
        r = 0.011
        rg = metal("case", "#c9a46a")
        lathe("base", [(0.0, 0.0), (r * 1.05, 0.0), (r * 1.05, 0.04), (0.0, 0.04)], rg)
        lathe("sleeve", [(0.0, 0.04), (r * 0.82, 0.04), (r * 0.82, 0.052), (0.0, 0.052)], metal("inner", "#e2c48f", 0.18))
        bullet = lathe("bullet", [(0.0, 0.05), (r * 0.7, 0.05), (r * 0.7, 0.078), (0.0, 0.078)], principled("bullet", col(shade(tone, 0.62)), rough=0.25, coat=0.6))
        bpy.ops.mesh.primitive_cube_add(size=0.06, location=(0, 0, 0.078 + 0.02))
        cutter = bpy.context.active_object
        cutter.rotation_euler = (0, math.radians(38), 0)
        boo = bullet.modifiers.new("cut", "BOOLEAN")
        boo.object = cutter
        boo.operation = "DIFFERENCE"
        cutter.hide_render = True
        cap = lathe("cap", [(0.0, 0.0), (r * 1.08, 0.0), (r * 1.08, 0.042), (r * 0.95, 0.045), (0.0, 0.045)], rg)
        cap.rotation_euler = (0, math.radians(90), math.radians(20))
        cap.location = (0.024, 0.024, r * 1.08)
        lab = textured("label", make_wrap_label(os.path.join(tmp, f"{sku}-wrap.png"), product, brand, vertical=True))
        sleeve("label", r * 1.06, 0.006, 0.034, lab, arc_deg=150)
        return 0.08, 0.042, "stand"

    if shape == "compact":
        r, h = 0.042, 0.014
        lab = make_flat_label(os.path.join(tmp, f"{sku}-flat.png"), product, brand, w=900, h=900, transparent=True)
        lathe("base", [(0.0, 0.0), (r * 0.97, 0.0), (r, 0.002), (r, h * 0.5), (0.0, h * 0.5)], metal("base", "#d9b9a6", 0.25))
        lidm = decal("lid", "#e8c9bb", lab, (-r * 0.75, r * 0.75, -r * 0.75, r * 0.75), rough=0.2, metal=0.85, axis="top")
        lathe("lid", [(0.0, h * 0.5), (r, h * 0.5)] + [(r - 0.003 + 0.003 * math.cos(a), h * 0.5 + (h * 0.5) * math.sin(a)) for a in [i * math.pi / 2 / 6 for i in range(7)]] + [(0.0, h)], lidm)
        # a little powder puff beside it
        puff = lathe("puff", [(0.0, 0.0), (0.022, 0.0), (0.024, 0.003), (0.024, 0.006), (0.02, 0.008), (0.0, 0.008)], principled("puff", col(shade(tone, 1.15)), rough=0.9, sss=0.2))
        puff.location = (0.055, 0.02, 0)
        return h, 0.08, "flat"

    if shape == "palette":
        w, d, h = 0.12, 0.08, 0.012
        lab = make_flat_label(os.path.join(tmp, f"{sku}-flat.png"), product, brand, w=900, h=600, dark=True, transparent=True)
        rounded_box("case", w, d, h, 0.0, plastic("case", "#2b2527", 0.3), 0.003)
        shades = [shade(tone, f) for f in (1.25, 1.0, 0.8, 0.62, 0.5, 0.4)]
        for i, sh in enumerate(shades):
            cx = -w * 0.3 + (i % 3) * w * 0.3
            cy = -d * 0.18 + (i // 3) * d * 0.36
            pan = lathe(f"pan{i}", [(0.0, h - 0.002), (0.014, h - 0.002), (0.014, h + 0.0012), (0.0, h + 0.0012)], principled(f"pow{i}", col(sh), rough=0.85, metal=0.0 if i % 2 else 0.25), segments=48)
            pan.location = (cx, cy, 0)
        lidm = decal("lid", "#2b2527", lab, (-w * 0.4, w * 0.4, -d * 0.36, d * 0.36), rough=0.3, axis="top")
        lid = rounded_box("lid", w, d, 0.006, 0.0, lidm, 0.003)
        lid.location = (0.0, d * 0.95, 0.0)
        return h, w * 0.75, "flat"

    if shape == "brushes":
        cup = lathe("cup", [(0.0, 0.0), (0.028, 0.0), (0.03, 0.004), (0.03, 0.06), (0.0284, 0.06), (0.0284, 0.004), (0.0, 0.004)], glass("cup", "#fff6f4", 0.12))
        handle = plastic("handle", "#2b2527", 0.3) if not men else principled("wood", col("#8a6a52"), rough=0.5)
        for i, (x, tilt, hgt) in enumerate(((-0.012, -12, 0.15), (0.0, 2, 0.17), (0.013, 14, 0.14))):
            parts = [
                lathe(f"h{i}", [(0.0, 0.006), (0.004, 0.006), (0.0055, hgt * 0.6), (0.0, hgt * 0.6)], handle, segments=32),
                lathe(f"f{i}", [(0.0, hgt * 0.6), (0.0055, hgt * 0.6), (0.0062, hgt * 0.72), (0.0, hgt * 0.72)], metal(f"fer{i}", "#c9a46a"), segments=32),
                lathe(f"b{i}", [(0.0, hgt * 0.72), (0.0062, hgt * 0.72), (0.009, hgt * 0.8)] + [(0.009 * math.cos(a), hgt * 0.8 + 0.022 * math.sin(a)) for a in [k * math.pi / 2 / 8 for k in range(9)]], principled(f"bri{i}", col(shade(tone, 1.1 - i * 0.15)), rough=0.8, sss=0.1), segments=32),
            ]
            for p in parts:
                p.location.x = x
                p.rotation_euler = (0, math.radians(tilt), 0)
        lab = textured("label", make_wrap_label(os.path.join(tmp, f"{sku}-wrap.png"), product, brand))
        sleeve("label", 0.0302, 0.01, 0.045, lab, arc_deg=130)
        return 0.17, 0.035, "stand"

    if shape == "sponge":
        mat = principled("sponge", col(tone), rough=0.95, sss=0.15)
        prof = [(0.0, 0.0)] + [(0.026 * math.sin(a), 0.026 - 0.026 * math.cos(a)) for a in [i * math.pi / 2 / 10 for i in range(1, 11)]]
        prof += [(0.026 - 0.022 * (t ** 1.7), 0.026 + 0.05 * t) for t in [i / 12 for i in range(1, 13)]]
        prof += [(0.0, 0.078)]
        s = lathe("sponge", prof, mat)
        s.modifiers.new("sub", "SUBSURF").levels = 1
        return 0.08, 0.03, "stand"

    raise ValueError(shape)


# ---------------------------------------------------------------- scene
def studio(backdrop):
    bm = bmesh.new()
    prof = [(-1.2, 0.0)] + [(0.25 + 0.3 * math.sin(a), 0.3 - 0.3 * math.cos(a)) for a in [i * math.pi / 2 / 16 for i in range(17)]] + [(0.55, 1.5)]
    rows = [[bm.verts.new((x, y, z)) for y, z in prof] for x in (-2.0, 2.0)]
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    me = bpy.data.meshes.new("sweep")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new("sweep", me))
    ob.data.materials.append(principled("paper", col(backdrop), rough=0.85))

    def area(name, loc, rot, size, power, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.size = size
        ld.energy = power * float(os.environ.get("NX_LIGHT", "1"))
        ld.color = color
        o = link(bpy.data.objects.new(name, ld))
        o.location = loc
        o.rotation_euler = rot

    area("key", (-0.45, -0.55, 0.55), (math.radians(55), 0, math.radians(-38)), 0.9, 22)
    area("fill", (0.6, -0.5, 0.25), (math.radians(70), 0, math.radians(50)), 1.2, 7, (1.0, 0.96, 0.95))
    area("rim", (0.15, 0.35, 0.5), (math.radians(-40), 0, math.radians(160)), 0.5, 12)
    area("top", (0, -0.05, 0.9), (0, 0, 0), 0.8, 9)
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.95, 0.9, 0.9, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.05
    bpy.context.scene.world = w


def camera(h, footprint, mode, azimuth=0.0):
    cam = bpy.data.cameras.new("cam")
    cam.lens = 85
    o = link(bpy.data.objects.new("cam", cam))
    size = max(h, footprint * 2.3)
    dist = size * 3.6
    if mode == "flat":
        size = max(h, footprint * 1.55)
        dist = size * 4.0
        elev = math.radians(38)
        look = Vector((0, 0, h * 0.4))
    else:
        elev = math.atan2(h * 0.7 - h * 0.46, dist)
        look = Vector((0, 0, h * 0.46))
    o.location = look + Vector((math.sin(azimuth) * dist * math.cos(elev), -math.cos(azimuth) * dist * math.cos(elev), dist * math.sin(elev)))
    o.rotation_euler = (look - o.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = o


def setup(samples, res):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.max_bounces = 8
    sc.cycles.transmission_bounces = 8
    sc.cycles.blur_glossy = 1.0
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = os.environ.get("NX_LOOK", "AgX - Medium High Contrast")
    sc.view_settings.exposure = float(os.environ.get("NX_EXPOSURE", "0"))
    sc.render.image_settings.file_format = "PNG"
    return sc


def new_objects(before):
    # identity, not names: Blender may rename an older object when a new one takes its name
    return [o for o in bpy.data.objects if o.as_pointer() not in before]


def plinth(backdrop, height=0.018, radius=0.07):
    lathe("plinth", [(0.0, 0.0), (radius, 0.0), (radius, height - 0.002), (radius - 0.002, height), (0.0, height)], principled("stone", col(shade(backdrop, 0.93)), rough=0.6))


def render_product(product, brand, out_dir, tmp, samples, res):
    for variant in (1, 2):
        sc = setup(samples, res)
        before = {o.as_pointer() for o in bpy.data.objects}
        h, fp, mode = build(product, brand, tmp)
        backdrop = BACKDROPS.get(product["audience"], BACKDROPS["women"])
        if variant == 2:
            ph = 0.018
            for o in new_objects(before):
                if o.parent is None:
                    o.location.z += ph
            pivot_objs = [o for o in new_objects(before) if o.parent is None]
            for o in pivot_objs:
                # turn the product a little so the label reads at an angle
                x, y = o.location.x, o.location.y
                a = math.radians(12)
                o.location.x, o.location.y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
                o.rotation_euler.z += a
            plinth(backdrop, ph, min(0.085, max(0.05, fp * 1.35)))
            h += ph
        studio(backdrop)
        camera(h, fp, mode, azimuth=math.radians(18) if variant == 2 else 0.0)
        sc.render.filepath = os.path.join(out_dir, f"{product['slug']}-{variant}.png")
        bpy.ops.render.render(write_still=True)


def render_group(key, picks, brands, audience, out_dir, tmp, samples, res):
    sc = setup(samples, res)
    backdrop = BACKDROPS.get(audience, BACKDROPS["women"])
    placed = []
    modes = []
    for p in picks:
        before = {o.as_pointer() for o in bpy.data.objects}
        h, fp, mode = build(p, brands[p["brand"]], tmp)
        placed.append((new_objects(before), h, fp))
        modes.append(mode)
    # arrange: tallest in the middle-back, others either side in front
    order = sorted(range(len(placed)), key=lambda i: -placed[i][1])
    slots = [(0.0, 0.02)] + [(-1, -0.02), (1, -0.02)]
    total_w = sum(placed[i][2] for i in range(len(placed)))
    xs = {}
    if len(order) == 1:
        xs[order[0]] = (0.0, 0.0)
    else:
        mid = order[0]
        xs[mid] = (0.0, 0.025)
        others = order[1:]
        gap = 0.012
        for side, i in zip((-1, 1), others):
            xs[i] = (side * (placed[mid][2] + placed[i][2] + gap), -0.02)
    cx = (min(x - placed[i][2] for i, (x, _) in xs.items()) + max(x + placed[i][2] for i, (x, _) in xs.items())) / 2
    for i, (objs, h, fp) in enumerate(placed):
        x, y = xs[i]
        x -= cx  # keep the group centred in frame
        for o in objs:
            if o.parent is None:
                o.location.x += x
                o.location.y += y
    H = max(h for _, h, _ in placed)
    W = sum(fp for _, _, fp in placed) + 0.03
    studio(backdrop)
    camera(H, W * 0.85, "flat" if all(m == "flat" for m in modes) else "stand")
    sc.render.filepath = os.path.join(out_dir, f"{key}.png")
    bpy.ops.render.render(write_still=True)


def arch_panel(backdrop, width, height, y):
    """Soft arched panel behind a scene (the Nexora arch motif)."""
    bm = bmesh.new()
    r = width / 2
    pts = [(-r, 0.0), (r, 0.0)] + [(r * math.cos(a), height - r + r * math.sin(a)) for a in [i * math.pi / 32 for i in range(33)]]
    vs = [bm.verts.new((x, y, z)) for x, z in pts]
    bm.faces.new(vs)
    me = bpy.data.meshes.new("arch")
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new("arch", me))
    mod = ob.modifiers.new("solid", "SOLIDIFY")
    mod.thickness = 0.006
    bev = ob.modifiers.new("bevel", "BEVEL")
    bev.width = 0.002
    bev.segments = 3
    ob.data.materials.append(principled("arch", col(shade(backdrop, 1.035)), rough=0.5))


def render_scene(name, picks, brands, backdrop, out_dir, tmp, samples, width, height):
    sc = setup(samples, 100)
    sc.render.resolution_x, sc.render.resolution_y = width, height
    if sum(hex_rgb(backdrop)[:3]) < 0.6:
        sc.view_settings.exposure = float(os.environ.get("NX_DARK_EXPOSURE", "-1.1"))  # moody wine set
    pattern = [0.42, 0.22, 0.6, 0.3]
    built = []
    for p in picks:
        before = {o.as_pointer() for o in bpy.data.objects}
        h, fp, mode = build(p, brands[p["brand"]], tmp)
        objs = new_objects(before)
        pivot = link(bpy.data.objects.new(f"pivot-{p['sku']}", None))
        for o in objs:
            if o.parent is None:
                o.parent = pivot
        if mode == "flat":
            # stand compacts / palettes up, leaning back, so the lid faces the camera like a display
            pivot.rotation_euler.x = math.radians(72)
            bpy.context.view_layer.update()
            zs, ys = [], []
            for o in objs:
                if o.type == "MESH":
                    for v in o.bound_box:
                        w = o.matrix_world @ Vector(v)
                        zs.append(w.z)
                        ys.append(w.y)
            pivot.location.z -= min(zs)
            pivot.location.y -= (min(ys) + max(ys)) / 2
            h, fp = max(zs) - min(zs), max(fp * 0.75, (max(ys) - min(ys)) / 2)
        built.append(([pivot], h, fp, mode))
    hmax = max(b[1] for b in built)
    radii = [max(b[2] * 1.15, 0.034) for b in built]
    gap = 0.014
    total = sum(2 * r for r in radii) + gap * (len(radii) - 1)
    x = -total / 2
    tops = []
    stone = principled("stone", col(os.environ.get("NX_PLINTH") or shade(backdrop, 0.95)), rough=0.35 if os.environ.get("NX_PLINTH") else 0.55, metal=0.35 if os.environ.get("NX_PLINTH") else 0.0)
    for i, ((objs, h, fp, mode), r) in enumerate(zip(built, radii)):
        cx = x + r
        x += 2 * r + gap
        ph = hmax * pattern[i % len(pattern)]
        pl = lathe(f"plinth{i}", [(0.0, 0.0), (r, 0.0), (r, ph - 0.003), (r - 0.003, ph), (0.0, ph)], stone)
        pl.location.x = cx
        for o in objs:
            if o.parent is None:
                o.location.x += cx
                o.location.z += ph
        tops.append(ph + h)
    H = max(tops)
    arch_panel(backdrop, total * 0.78, H * 1.25, 0.11)
    studio(backdrop)
    cam = bpy.data.cameras.new("cam")
    cam.lens = 85
    cam.sensor_fit = "HORIZONTAL"
    cam.sensor_width = 36
    o = link(bpy.data.objects.new("cam", cam))
    th = math.tan(math.atan(18 / 85))
    tv = th * height / width
    frame_w = min(width, height * 1.3) / width  # keep the group inside a centred crop
    fill = float(os.environ.get("NX_FILL", "0.7"))  # share of the frame the group may take
    d_w = (total / (fill * frame_w)) / (2 * th)
    d_h = (H / fill) / (2 * tv)
    dist = max(d_w, d_h)
    look = Vector((0, 0, H * 0.5))
    elev = math.radians(5)
    o.location = look + Vector((0, -dist * math.cos(elev), dist * math.sin(elev)))
    o.rotation_euler = (look - o.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = o
    sc.render.filepath = os.path.join(out_dir, f"{name}.png")
    bpy.ops.render.render(write_still=True)


def walk(nodes, parent=None, root=None):
    for n in nodes:
        r = root or n
        yield n, parent, r
        yield from walk(n.get("children", []), n, r)


if __name__ == "__main__":
    catalog = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    mode = sys.argv[3]
    keys = sys.argv[4:]
    samples = int(os.environ.get("NX_SAMPLES", "48"))
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, "_labels")
    os.makedirs(tmp, exist_ok=True)
    brands = catalog["brands"]
    if mode == "product":
        res = int(os.environ.get("NX_RES", "1200"))
        by = {p["sku"]: p for p in catalog["products"]}
        for sku in keys:
            p = by[sku]
            render_product(p, brands[p["brand"]], out, tmp, samples, res)
            print("rendered", sku, p["shape"], flush=True)
    elif mode == "scene":
        # scene NAME WIDTHxHEIGHT BACKDROP_HEX SKU [SKU ...] -- homepage / banner still life
        by = {p["sku"]: p for p in catalog["products"]}
        name, size, bd, skus = keys[0], keys[1], keys[2], keys[3:]
        w, h = (int(v) for v in size.split("x"))
        render_scene(name, [by[s] for s in skus], brands, bd, out, tmp, samples, w, h)
        print("rendered scene", name, skus, flush=True)
    elif mode == "group":
        # group KEY AUDIENCE SKU [SKU ...] -- explicit picks for store categories not in the catalog tree
        res = int(os.environ.get("NX_RES", "900"))
        by = {p["sku"]: p for p in catalog["products"]}
        key, audience, skus = keys[0], keys[1], keys[2:]
        render_group(key, [by[s] for s in skus], brands, audience, out, tmp, samples, res)
        print("rendered category", key, skus, flush=True)
    else:
        res = int(os.environ.get("NX_RES", "900"))
        products = catalog["products"]
        for node, parent, root in walk(catalog["categories"]):
            if keys and node["key"] not in keys:
                continue
            audience = root["key"] if root["key"] in BACKDROPS else "women"
            if root["key"] == "kids":
                audience = "kids"
            sub = {n["key"] for n, _, _ in walk([node])}
            picks = [p for p in products if set(p["categories"]) & sub][:3] or [p for p in products if p["audience"] == audience][:3]
            render_group(node["key"], picks, brands, audience, out, tmp, samples, res)
            print("rendered category", node["key"], [p["shape"] for p in picks], flush=True)
