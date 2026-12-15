# IRON REQUIEM / UNIT-06 // FIRE TEAM  -  procedural Blender model, v2
#
# Blender 5.x (tested headless on 5.3.1; should also run on 4.2+).
# Run it from Blender > Scripting > Open > Run Script. It wipes the current scene.
#
# What it builds
#   - faceted octagonal armoured hull with riveted applique plates, slit optics,
#     hand rails, side drum hatch, stencil "IRON REQUIEM / UNIT-06 // FIRE TEAM"
#   - turret with long cannon + muzzle brake, a red-tipped rocket pod on top,
#     two shoulder rocket pods (2x3 tubes), two stacked rear engines per side
#   - four spider legs (thigh, knee, shin, ankle ball) solved with 2-bone IK
#   - feet: segmented tread wheel wrapped by sliding armour petals ("boots")
#   - procedural worn olive / rust materials, rubble ground, ruins, camera, lights
#
# Animation (frames 1-72)
#   1-24   WHEEL MODE   hull low, legs folded, petals raised, wheels spinning
#   24-48  TRANSFORM    hull rises, legs spread, petals close around the wheels
#   48-72  WALKER MODE  the stance in the reference picture
#
# Everything is a separate, named object, parented to "CHASSIS | master", so you
# can keep sculpting/detailing by hand afterwards.

import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Euler

random.seed(6)
R = math.radians

# Edge wear (scraped bare steel on sharp edges) only renders in Cycles.
# Set to 'EEVEE' for faster previews: rust, chips, streaks, grime and dust still show.
RENDER_ENGINE = 'CYCLES'

# ---------------------------------------------------------------- scene reset
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.materials,
             bpy.data.cameras, bpy.data.lights, bpy.data.actions):
    for d in list(coll):
        if d.users == 0:
            coll.remove(d)

scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, 72
scene.render.fps = 24
COLL = scene.collection

# ---------------------------------------------------------------- materials
def _sock(node, name, kind, out=False):
    socks = node.outputs if out else node.inputs
    for s in socks:
        if s.name == name and s.type == kind:
            return s
    return socks[name]

def _new_mat(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if m.node_tree is None or not m.node_tree.nodes:
        m.use_nodes = True  # only needed on older versions
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (900, 0)
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled'); bs.location = (600, 0)
    nt.links.new(bs.outputs[0], out.inputs['Surface'])
    return m, nt, bs

def mat_plain(name, color, metallic=0.0, rough=0.5, emit=None, emit_strength=0.0):
    m, nt, bs = _new_mat(name)
    bs.inputs['Base Color'].default_value = (*color, 1)
    bs.inputs['Metallic'].default_value = metallic
    bs.inputs['Roughness'].default_value = rough
    if emit:
        bs.inputs['Emission Color'].default_value = (*emit, 1)
        bs.inputs['Emission Strength'].default_value = emit_strength
    m.diffuse_color = (*color, 1)
    return m

def mat_worn(name, color, rust=(0.075, 0.032, 0.016), metallic=0.55, rough=0.5,
             rust_amount=0.5, grime=0.5, bump=0.25, edge=1.0, chips=1.0, dust=0.6,
             bare=(0.42, 0.41, 0.38)):
    """Battle-worn painted metal, built in layers:
      paint -> paint chips (dark primer) -> rust patches, drip streaks and rust
      creeping out of chips/edges/crevices (two-tone rust) -> bare steel scraped on
      sharp edges -> grime in crevices -> dust on upward faces. Flaky rust bump.
    rust_amount, grime, edge, chips and dust go 0..1.
    Edge wear uses the Bevel node (Cycles); crevice grime uses AO (Cycles + EEVEE).
    In EEVEE the edge layer simply turns off, everything else still works."""
    m, nt, bs = _new_mat(name)
    N, L = nt.nodes, nt.links
    X = [-2200]  # running x position so the node tree stays readable
    def nx(step=220):
        X[0] += step; return X[0]

    tc = N.new('ShaderNodeTexCoord'); tc.location = (-2400, 0)
    geo = N.new('ShaderNodeNewGeometry'); geo.location = (-2400, -400)

    def noise(scale, detail, y, stretch=(1, 1, 1), rough_=0.6, distort=0.0, kind='Noise'):
        mp = N.new('ShaderNodeMapping'); mp.location = (-2200, y)
        mp.inputs['Scale'].default_value = stretch
        L.new(tc.outputs['Object'], mp.inputs['Vector'])
        if kind == 'Voronoi':
            nz = N.new('ShaderNodeTexVoronoi'); nz.inputs['Scale'].default_value = scale
            L.new(mp.outputs['Vector'], nz.inputs['Vector']); nz.location = (-2000, y)
            return nz.outputs['Distance']
        nz = N.new('ShaderNodeTexNoise'); nz.location = (-2000, y)
        nz.inputs['Scale'].default_value = scale
        nz.inputs['Detail'].default_value = detail
        nz.inputs['Roughness'].default_value = rough_
        nz.inputs['Distortion'].default_value = distort
        L.new(mp.outputs['Vector'], nz.inputs['Vector'])
        return nz.outputs['Fac']

    def remap(src, a, b, y, lo=0.0, hi=1.0, x=-1750):
        r = N.new('ShaderNodeMapRange'); r.location = (x, y); r.clamp = True
        r.inputs['From Min'].default_value = a; r.inputs['From Max'].default_value = b
        r.inputs['To Min'].default_value = lo; r.inputs['To Max'].default_value = hi
        if isinstance(src, float):
            r.inputs['Value'].default_value = src
        else:
            L.new(src, r.inputs['Value'])
        return r.outputs['Result']

    def math(op, a, b, y, x=-1500):
        n = N.new('ShaderNodeMath'); n.operation = op; n.location = (x, y); n.use_clamp = True
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    def mix(fac, a, b, y, x, blend='MIX'):
        n = N.new('ShaderNodeMix'); n.data_type = 'RGBA'; n.blend_type = blend; n.location = (x, y)
        for sock, v in ((n.inputs['Factor'], fac), (_sock(n, 'A', 'RGBA'), a), (_sock(n, 'B', 'RGBA'), b)):
            if isinstance(v, (tuple, list)):
                sock.default_value = (*v, 1) if len(v) == 3 else v
            elif isinstance(v, (int, float)):
                sock.default_value = v
            else:
                L.new(v, sock)
        return _sock(n, 'Result', 'RGBA', True)

    def fmix(fac, a, b, y, x):
        n = N.new('ShaderNodeMix'); n.data_type = 'FLOAT'; n.location = (x, y)
        for sock, v in ((n.inputs['Factor'], fac), (_sock(n, 'A', 'VALUE'), a), (_sock(n, 'B', 'VALUE'), b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            else:
                L.new(v, sock)
        return _sock(n, 'Result', 'VALUE', True)

    # --- masks -------------------------------------------------------------
    # sharp convex edges: true normal vs a rounded (bevel) normal
    bev = N.new('ShaderNodeBevel'); bev.location = (-2200, -600); bev.samples = 8
    bev.inputs['Radius'].default_value = 0.03
    dot = N.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'; dot.location = (-2000, -600)
    L.new(bev.outputs['Normal'], dot.inputs[0]); L.new(geo.outputs['Normal'], dot.inputs[1])
    edge_raw = remap(dot.outputs['Value'], 0.995, 0.93, -600)
    breakup = noise(14, 8, -800, rough_=0.7)
    edge_mask = math('MULTIPLY', remap(math('MULTIPLY', edge_raw, remap(breakup, 0.3, 0.65, -800), -700),
                                       0.15, 0.5, -700), edge, -700, x=-1250)
    edge_halo = math('MULTIPLY', remap(math('MULTIPLY', edge_raw, remap(breakup, 0.25, 0.7, -900), -900),
                                       0.05, 0.35, -900), 1.0, -900, x=-1250)

    # crevices (works in EEVEE too)
    ao = N.new('ShaderNodeAmbientOcclusion'); ao.location = (-2200, -1100); ao.samples = 16
    ao.inputs['Distance'].default_value = 0.25
    cavity = remap(ao.outputs['AO'], 0.95, 0.45, -1100)

    # paint chips exposing primer, which rusts
    chip_n = noise(9, 12, -1300, rough_=0.75, distort=0.4)
    chip_mask = math('MULTIPLY', remap(chip_n, 0.66 - 0.08 * chips, 0.68 - 0.08 * chips, -1300), chips, -1300)

    # rust patches, drip streaks (stretched along Z), rust bleeding from chips/edges/crevices
    lo = 0.7 - 0.16 * rust_amount
    patches = remap(noise(3.5, 14, 300, rough_=0.7, distort=0.25), lo, lo + 0.07, 300)
    patches2 = remap(noise(11, 10, 150, rough_=0.7), lo + 0.04, lo + 0.1, 150)
    streak = remap(noise(10.0, 8, 0, stretch=(1, 1, 0.07)), lo - 0.04, lo + 0.2, 0, hi=0.85)
    streak = math('MULTIPLY', streak, remap(noise(2.0, 2, -150), 0.4, 0.6, -150), 0, x=-1500)
    bleed = math('MAXIMUM', math('MULTIPLY', edge_halo, 0.8, -900, x=-1100),
                 math('MULTIPLY', cavity, 0.75 * rust_amount + 0.2, -1100, x=-1100), -1000, x=-950)
    bleed = math('MAXIMUM', bleed, math('MULTIPLY', chip_mask, 0.9, -1300, x=-1100), -1000, x=-800)
    rust_mask = math('MAXIMUM', math('MAXIMUM', patches, patches2, 250, x=-1300),
                     math('MAXIMUM', streak, bleed, 0, x=-650), 150, x=-500)

    # scratches and gouges: cell borders of a stretched Voronoi are always hair-thin lines
    scr = None
    for k, (rot, st) in enumerate((((0.3, 0.5, 0.2), (1.5, 1.5, 14)), ((1.1, -0.4, 0.9), (12, 1.2, 1.2)))):
        mp = N.new('ShaderNodeMapping'); mp.location = (-2200, -2100 - 200 * k)
        mp.inputs['Rotation'].default_value = rot; mp.inputs['Scale'].default_value = st
        L.new(tc.outputs['Object'], mp.inputs['Vector'])
        vo = N.new('ShaderNodeTexVoronoi'); vo.feature = 'DISTANCE_TO_EDGE'; vo.location = (-2000, -2100 - 200 * k)
        vo.inputs['Scale'].default_value = 2.5
        L.new(mp.outputs['Vector'], vo.inputs['Vector'])
        line = remap(vo.outputs['Distance'], 0.012, 0.0, -2100 - 200 * k, x=-1100)
        line = math('MULTIPLY', line, remap(noise(1.5, 2, -2500 - 200 * k), 0.6, 0.68, -2500 - 200 * k),
                    -2100 - 200 * k, x=-900)
        scr = line if scr is None else math('MAXIMUM', scr, line, -2200, x=-700)
    edge_mask = math('MAXIMUM', edge_mask, math('MULTIPLY', scr, edge * 0.9, -2200, x=-550), -700, x=-450)

    # --- colour ------------------------------------------------------------
    tone = noise(6, 6, 500)
    paint = mix(remap(tone, 0.35, 0.7, 500), color, tuple(c * 0.7 for c in color), 500, -1250)  # faded/blotchy paint
    primer = (rust[0] * 0.7, rust[1] * 0.75, rust[2] * 0.8)
    paint = mix(chip_mask, paint, primer, 450, -1000)
    rust_col = mix(remap(noise(16, 10, 700, rough_=0.7), 0.35, 0.65, 700), rust,
                   (min(1, rust[0] * 1.9), rust[1] * 1.35, rust[2] * 1.0), 700, -1000)  # dark + orange rust
    col = mix(rust_mask, paint, rust_col, 400, -350)
    col = mix(edge_mask, col, bare, 400, -150)
    col = mix(math('MULTIPLY', cavity, grime, -1100, x=-350), col, tuple(c * 0.15 for c in color), 350, 50,
              blend='MULTIPLY')
    sep = N.new('ShaderNodeSeparateXYZ'); sep.location = (-2000, -1500)
    L.new(geo.outputs['Normal'], sep.inputs[0])
    dust_mask = math('MULTIPLY', remap(sep.outputs['Z'], 0.55, 0.95, -1500),
                     remap(noise(5, 6, -1650), 0.4, 0.7, -1650), -1550, x=-1250)
    dust_mask = math('MULTIPLY', dust_mask, dust * 0.7, -1550, x=-1050)
    col = mix(dust_mask, col, (0.16, 0.145, 0.12), 300, 250)
    L.new(col, bs.inputs['Base Color'])

    # --- surface response --------------------------------------------------
    r = fmix(rust_mask, rough, 0.88, -100, 250)
    r = fmix(edge_mask, r, 0.28, -100, 400)
    r = fmix(dust_mask, r, 0.95, -100, 550)
    L.new(r, bs.inputs['Roughness'])
    mt = fmix(rust_mask, metallic, 0.05, -250, 250)
    mt = fmix(edge_mask, mt, 1.0, -250, 400)
    mt = fmix(dust_mask, mt, 0.0, -250, 550)
    L.new(mt, bs.inputs['Metallic'])

    # flaky rust + pitting + chipped paint step
    height = math('ADD', math('MULTIPLY', rust_mask, noise(40, 10, -1800, rough_=0.8), -1800, x=-1000),
                  math('MULTIPLY', noise(70, 6, -1950), 0.25, -1950, x=-1000), -1850, x=-800)
    height = math('SUBTRACT', height, math('MULTIPLY', chip_mask, 0.3, -1300, x=-800), -1850, x=-600)
    bp = N.new('ShaderNodeBump'); bp.location = (350, -500)
    bp.inputs['Strength'].default_value = bump
    bp.inputs['Distance'].default_value = 0.03
    L.new(height, bp.inputs['Height']); L.new(bp.outputs['Normal'], bs.inputs['Normal'])
    m.diffuse_color = (*color, 1)
    return m

M = {
    'armor':  mat_worn('01 | worn olive armour', (0.07, 0.075, 0.058), rust_amount=0.45, grime=0.8, bump=0.4),
    'armor2': mat_worn('02 | darker olive plates', (0.05, 0.054, 0.044), rust_amount=0.6, grime=0.8, bump=0.45),
    'gun':    mat_worn('03 | gunmetal', (0.045, 0.05, 0.05), metallic=0.85, rough=0.35,
                       rust_amount=0.45, grime=0.6),
    'steel':  mat_worn('04 | bare steel', (0.3, 0.3, 0.28), metallic=0.95, rough=0.3,
                       rust_amount=0.35, grime=0.6, bump=0.15, chips=0.0),
    'tread':  mat_worn('05 | tread steel', (0.06, 0.062, 0.058), metallic=0.8, rough=0.5,
                       rust_amount=0.85, grime=0.9, chips=0.0, dust=1.0),
    'rivet':  mat_worn('06 | rivet heads', (0.09, 0.07, 0.05), metallic=0.7, rough=0.5, rust_amount=1.0,
                       grime=0.5, edge=0.0, chips=0.0, dust=0.2),
    'glass':  mat_plain('07 | optics', (0.01, 0.02, 0.02), 0.2, 0.08),
    'red':    mat_plain('08 | warhead tips', (0.5, 0.02, 0.02), 0.2, 0.25,
                        emit=(1.0, 0.05, 0.02), emit_strength=1.5),
    'black':  mat_plain('09 | tube interior', (0.006, 0.006, 0.006), 0.2, 0.7),
    'paint':  mat_worn('10 | stencil paint', (0.75, 0.74, 0.68), metallic=0.0, rough=0.7,
                       rust=(0.2, 0.19, 0.17), rust_amount=0.5, grime=0.6, bump=0.05, edge=0.0, dust=0.3),
    'orange': mat_plain('11 | hazard orange', (0.7, 0.2, 0.04), 0.3, 0.45),
    'glow':   mat_plain('12 | engine heat', (0.2, 0.05, 0.01), 0.0, 0.5,
                        emit=(1.0, 0.35, 0.08), emit_strength=6.0),
    'ground': mat_worn('ground | cracked concrete', (0.065, 0.062, 0.058), rust=(0.03, 0.028, 0.026),
                       metallic=0.0, rough=0.9, rust_amount=0.6, grime=0.8, bump=0.6, edge=0.0, chips=0.0, dust=0.0),
    'ruin':   mat_worn('ruin | dusty concrete', (0.09, 0.09, 0.09), rust=(0.05, 0.048, 0.045),
                       metallic=0.0, rough=0.95, rust_amount=0.4, grime=0.7, bump=0.4, edge=0.0, chips=0.0, dust=0.5),
}

# ---------------------------------------------------------------- geometry helpers
def _mat4(loc=(0, 0, 0), rot=(0, 0, 0), scale=None):
    mtx = Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4()
    if scale is not None:
        mtx = mtx @ Matrix.Diagonal((*scale, 1))
    return mtx

def _smooth_sides(bm, verts):
    vs = set(verts)
    for f in bm.faces:
        if all(v in vs for v in f.verts):
            f.smooth = len(f.verts) == 4

def bm_box(bm, size, loc=(0, 0, 0), rot=(0, 0, 0), mat_index=0):
    r = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=_mat4(loc, rot, size), verts=r['verts'])
    for f in {f for v in r['verts'] for f in v.link_faces}:
        f.material_index = mat_index
    return r['verts']

def bm_cyl(bm, radius, depth, loc=(0, 0, 0), rot=(0, 0, 0), seg=32, radius2=None, mat_index=0, cap=True):
    r = bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=seg,
                              radius1=radius, radius2=radius if radius2 is None else radius2,
                              depth=depth)
    bmesh.ops.transform(bm, matrix=_mat4(loc, rot), verts=r['verts'])
    _smooth_sides(bm, r['verts'])
    for f in {f for v in r['verts'] for f in v.link_faces}:
        f.material_index = mat_index
    return r['verts']

def bm_ball(bm, radius, loc=(0, 0, 0), seg=24, mat_index=0):
    r = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=radius)
    bmesh.ops.transform(bm, matrix=_mat4(loc), verts=r['verts'])
    for f in {f for v in r['verts'] for f in v.link_faces}:
        f.smooth = True; f.material_index = mat_index
    return r['verts']

def make_obj(name, bm, mats, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, segs=2):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    COLL.objects.link(o)
    o.parent = parent; o.location = loc; o.rotation_euler = rot
    if bevel:
        b = o.modifiers.new('chamfer', 'BEVEL')
        b.width = bevel; b.segments = segs; b.limit_method = 'ANGLE'
        b.harden_normals = True
        o.modifiers.new('normals', 'WEIGHTED_NORMAL').keep_sharp = True
    return o

def empty(name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), size=0.25):
    o = bpy.data.objects.new(name, None)
    COLL.objects.link(o)
    o.parent = parent; o.location = loc; o.rotation_euler = rot
    o.empty_display_size = size
    return o

def rivet_points(sx, sy, inset=0.07, spacing=0.17):
    """Points around the perimeter of an sx*sy rectangle (centered)."""
    pts = []
    hx, hy = sx / 2 - inset, sy / 2 - inset
    if hx <= 0 or hy <= 0:
        return pts
    nx, ny = max(1, round(2 * hx / spacing)), max(1, round(2 * hy / spacing))
    for i in range(nx + 1):
        x = -hx + 2 * hx * i / nx
        pts += [(x, -hy), (x, hy)]
    for j in range(1, ny):
        y = -hy + 2 * hy * j / ny
        pts += [(-hx, y), (hx, y)]
    return pts

def box(name, size, loc, mat, parent=None, rot=(0, 0, 0), bevel=0.04, rivets=False,
        rivet_face='+z', spacing=0.17, rivet_r=0.022):
    """Beveled box. rivets=True adds a separate rivet mesh on the chosen face."""
    bm = bmesh.new(); bm_box(bm, size)
    o = make_obj(name, bm, mat, parent, loc, rot, bevel)
    if rivets:
        axis = 'xyz'.index(rivet_face[1]); sign = 1 if rivet_face[0] == '+' else -1
        a, b = [i for i in range(3) if i != axis]
        bm = bmesh.new()
        for p, q in rivet_points(size[a], size[b], inset=max(0.05, bevel + 0.03), spacing=spacing):
            c = [0, 0, 0]; c[a], c[b] = p, q; c[axis] = sign * size[axis] / 2
            r = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rivet_r)
            sc = [1, 1, 1]; sc[axis] = 0.55
            bmesh.ops.transform(bm, matrix=_mat4(c, scale=sc), verts=r['verts'])
        for f in bm.faces: f.smooth = True
        make_obj(name + ' rivets', bm, M['rivet'], o)
    return o

def cyl(name, radius, depth, loc, mat, parent=None, rot=(0, 0, 0), seg=32, bevel=0.02, radius2=None):
    bm = bmesh.new(); bm_cyl(bm, radius, depth, seg=seg, radius2=radius2)
    return make_obj(name, bm, mat, parent, loc, rot, bevel)

def ball(name, radius, loc, mat, parent=None, seg=24):
    bm = bmesh.new(); bm_ball(bm, radius, seg=seg)
    return make_obj(name, bm, mat, parent, loc)

def tube(name, pts, radius, mat, parent=None, closed=False):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = radius; cu.bevel_resolution = 3; cu.use_fill_caps = True
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (*co, 1)
    sp.use_cyclic_u = closed
    cu.materials.append(mat)
    o = bpy.data.objects.new(name, cu); COLL.objects.link(o); o.parent = parent
    return o

def rounded_path(pts, r=0.12, n=4):
    """Round the corners of a polyline so rails look bent, not welded."""
    out = [Vector(pts[0])]
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[i + 1])
        a = p1 + (p0 - p1).normalized() * min(r, (p0 - p1).length / 2)
        b = p1 + (p2 - p1).normalized() * min(r, (p2 - p1).length / 2)
        for k in range(n + 1):
            t = k / n
            out.append(a.lerp(p1, t).lerp(p1.lerp(b, t), t))
    out.append(Vector(pts[-1]))
    return [tuple(v) for v in out]

def text(name, body, size, loc, rot, mat, parent, align='CENTER'):
    cu = bpy.data.curves.new(name, 'FONT'); cu.body = body; cu.size = size
    cu.extrude = 0.004; cu.align_x = align; cu.align_y = 'CENTER'
    cu.space_line = 1.1
    cu.materials.append(mat)
    o = bpy.data.objects.new(name, cu); COLL.objects.link(o)
    o.parent = parent; o.location = loc; o.rotation_euler = rot
    return o

# ---------------------------------------------------------------- organic armour shells
def _shell(bm, outer, inner):
    """Closed shell from two matching grids (outer / inner surface) of points."""
    nu, nv = len(outer), len(outer[0])
    vo = [[bm.verts.new(p) for p in row] for row in outer]
    vi = [[bm.verts.new(p) for p in row] for row in inner]
    for i in range(nu - 1):
        for j in range(nv - 1):
            bm.faces.new((vo[i][j], vo[i + 1][j], vo[i + 1][j + 1], vo[i][j + 1]))
            bm.faces.new((vi[i][j + 1], vi[i + 1][j + 1], vi[i + 1][j], vi[i][j]))
    rim = ([(i, 0) for i in range(nu)] + [(nu - 1, j) for j in range(1, nv)] +
           [(i, nv - 1) for i in range(nu - 2, -1, -1)] + [(0, j) for j in range(nv - 2, 0, -1)])
    for (a, b), (c, d) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((vo[a][b], vo[c][d], vi[c][d], vi[a][b]))
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

def _rivets(name, parent, pts, r=0.022):
    bm = bmesh.new()
    for p in pts:
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
        bmesh.ops.transform(bm, matrix=Matrix.Translation(p), verts=res['verts'])
    for f in bm.faces: f.smooth = True
    return make_obj(name, bm, M['rivet'], parent)

def petal_shell(name, parent, radius, span, width, mat, thick=0.06, crown=0.07, lip=0.022,
                roll=0.05, taper=0.16, nu=14, nv=12):
    """Curved armour shell wrapped around the X axis, centred on the top (angle 0).
    Crowned across its width, edges rolled inwards, a raised lip on the front edge."""
    def surf(phi, xn, outer):
        fn = 2 * phi / span                                     # -1 rear edge .. +1 front edge
        x = xn * width / 2 * (1 - taper * fn * fn)
        r = radius + crown * (1 - xn * xn) - roll * xn ** 8
        if outer:
            r += lip * math.exp(-((fn - 0.92) / 0.09) ** 2) + thick / 2
        else:
            r -= thick / 2
        return Vector((x, -r * math.sin(phi), r * math.cos(phi)))
    grid = lambda outer: [[surf(-span / 2 + span * i / (nu - 1), -1 + 2 * j / (nv - 1), outer)
                           for j in range(nv)] for i in range(nu)]
    bm = bmesh.new(); _shell(bm, grid(True), grid(False))
    o = make_obj(name, bm, mat, parent, bevel=0.012, segs=2)
    pts = [surf(span / 2 * 0.62, xn, True) for xn in (-0.7, -0.35, 0.0, 0.35, 0.7)]
    pts += [surf(span / 2 * f, xn, True) for xn in (-0.86, 0.86) for f in (-0.6, 0.0)]
    _rivets(name + ' rivets', o, pts)
    return o

def dome_scale(name, parent, side, hy, hz, base, loc, rot, mat, dome=0.06, thick=0.05,
               roundness=0.5, curl=0.03, n=12):
    """Rounded-rectangle armour scale bulging outwards along +/-X (side = +1/-1)."""
    def surf(u, v, outer):
        dy, dz = u * math.sqrt(max(0, 1 - v * v / 2)), v * math.sqrt(max(0, 1 - u * u / 2))
        py, pz = u + (dy - u) * roundness, v + (dz - v) * roundness
        h = dome * max(0.0, 1 - (py * py + pz * pz) / 1.6) - curl * max(abs(u), abs(v)) ** 8
        x = base + h + (thick / 2 if outer else -thick / 2)
        return Vector((side * x, py * hy, pz * hz))
    grid = lambda outer: [[surf(-1 + 2 * i / (n - 1), -1 + 2 * j / (n - 1), outer)
                           for j in range(n)] for i in range(n)]
    bm = bmesh.new(); _shell(bm, grid(True), grid(False))
    o = make_obj(name, bm, mat, parent, bevel=0.012, segs=2)
    o.rotation_euler = rot; o.location = loc
    # make the scale rotate about its own centre, not the carrier origin
    c = Vector((side * base, 0, 0))
    o.data.transform(Matrix.Translation(-c)); o.location = Vector(loc) + Euler(rot).to_matrix() @ c
    pts = [surf(u * 0.8, v * 0.78, True) - c for u, v in
           [(-1, -1), (-0.33, -1), (0.33, -1), (1, -1), (-1, 1), (-0.33, 1), (0.33, 1), (1, 1), (-1, 0), (1, 0)]]
    _rivets(name + ' rivets', o, pts)
    return o

# ---------------------------------------------------------------- chassis / hull
chassis = empty('CHASSIS | master', size=1.0)

# octagonal cross-section (x, z), lower half narrower, swept along Y (forward = -Y)
PROFILE = [(-0.85, 0.75), (0.85, 0.75), (1.3, 0.32), (1.3, -0.22),
           (0.92, -0.75), (-0.92, -0.75), (-1.3, -0.22), (-1.3, 0.32)]
STATIONS = [  # y, x-scale, z-scale, z-shift
    (-2.40, 0.70, 0.62, -0.06),
    (-1.80, 1.00, 1.00, 0.00),
    (1.75, 1.00, 1.00, 0.00),
    (2.20, 0.84, 0.82, -0.04),
]
bm = bmesh.new()
rings = []
for y, sx, sz, dz in STATIONS:
    rings.append([bm.verts.new((x * sx, y, z * sz + dz)) for x, z in PROFILE])
n = len(PROFILE)
for a, b in zip(rings, rings[1:]):
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
hull = make_obj('HULL | faceted armour shell', bm, M['armor'], chassis, bevel=0.07, segs=3)

# raised roof deck
box('HULL | roof deck', (1.5, 3.0, 0.2), (0, 0.15, 0.84), M['armor2'], chassis, bevel=0.06,
    rivets=True)
# engine deck grille at the back of the roof
for i in range(6):
    box('HULL | engine deck slat %d' % i, (1.2, 0.07, 0.05), (0, 1.45 + i * 0.11, 0.96),
        M['gun'], chassis, bevel=0.01)

# side applique plates on the vertical faces and on the upper chamfers
for s in (-1, 1):
    side = 'L' if s < 0 else 'R'
    for k, (y, ln) in enumerate(((-0.8, 1.95), (0.55, 0.65))):
        box('HULL %s | side applique %d' % (side, k), (0.07, ln, 0.48), (s * 1.33, y, 0.04),
            M['armor2'], chassis, bevel=0.025, rivets=True, rivet_face=('+x' if s > 0 else '-x'))
    for k, (y, ln) in enumerate(((-1.2, 1.15), (0.2, 1.5), (1.3, 0.8))):
        box('HULL %s | chamfer plate %d' % (side, k), (0.58, ln, 0.06),
            (s * 1.1, y, 0.56), M['armor'], chassis, rot=(0, s * R(44), 0), bevel=0.02,
            rivets=True)
    # lower skirt
    box('HULL %s | lower skirt' % side, (0.06, 3.2, 0.32), (s * 1.135, 0.0, -0.5),
        M['armor2'], chassis, rot=(0, s * R(35), 0), bevel=0.02, rivets=True,
        rivet_face=('+x' if s > 0 else '-x'))

# front glacis plates (front face is tilted ~24 deg)
gl_tilt = math.atan2(0.75 - (0.75 * 0.62 - 0.06), 0.6)
for k, x in enumerate((-0.42, 0.42)):
    box('HULL | glacis plate %d' % k, (0.78, 0.66, 0.06), (x, -2.12, 0.6),
        M['armor2'], chassis, rot=(gl_tilt, 0, 0), bevel=0.02, rivets=True)
box('HULL | nose plate', (1.75, 0.07, 0.62), (0, -2.43, -0.05), M['armor2'], chassis,
    bevel=0.02, rivets=True, rivet_face='-y')
for x in (-0.55, 0.55):
    cyl('HULL | tow hook', 0.07, 0.25, (x, -2.5, -0.42), M['steel'], chassis, rot=(0, R(90), 0), seg=16)

# slit optics: two on the front glacis, two on each upper chamfer
def viewport(name, loc, rot, w=0.48, h=0.16):
    hood = box(name + ' hood', (w + 0.14, 0.12, h + 0.1), loc, M['gun'], chassis, rot=rot, bevel=0.03)
    box(name + ' glass', (w, 0.04, h), (0, -0.05, -0.005), M['glass'], hood, bevel=0.01)
    box(name + ' visor lip', (w + 0.2, 0.18, 0.03), (0, -0.04, h / 2 + 0.06), M['gun'], hood, bevel=0.008)
    return hood

for x in (-0.45, 0.45):
    viewport('OPTIC | front slit %s' % ('L' if x < 0 else 'R'), (x, -2.24, 0.57),
             (-gl_tilt, 0, 0))
for s in (-1, 1):
    side = 'L' if s < 0 else 'R'
    for y in (-0.75, 0.35):
        viewport('OPTIC %s | side slit %.1f' % (side, y), (s * 1.16, y, 0.52),
                 (R(-44), 0, s * R(90)), w=0.44, h=0.14)

# stencil on the right flank (faces +X), mirrored copy on the left
text('MARKING | IRON REQUIEM R', '"IRON REQUIEM"\nUNIT-06 // FIRE TEAM', 0.15,
     (1.372, -0.85, 0.08), (R(90), 0, R(90)), M['paint'], chassis)
text('MARKING | IRON REQUIEM L', '"IRON REQUIEM"\nUNIT-06 // FIRE TEAM', 0.15,
     (-1.372, -0.85, 0.08), (R(90), 0, R(-90)), M['paint'], chassis)

# side drum hatch with gear teeth (right side in the picture, mirrored)
for s in (-1, 1):
    side = 'L' if s < 0 else 'R'
    drum = cyl('HULL %s | drum hatch' % side, 0.36, 0.14, (s * 1.42, 0.32, -0.16), M['gun'],
               chassis, rot=(0, R(90), 0), bevel=0.025)
    cyl('HULL %s | drum boss' % side, 0.17, 0.12, (0, 0, s * 0.09), M['steel'], drum, seg=24)
    bm = bmesh.new()
    for i in range(20):
        a = 2 * math.pi * i / 20
        bm_box(bm, (0.08, 0.08, 0.12), (0.38 * math.cos(a), 0.38 * math.sin(a), 0), (0, 0, a))
    make_obj('HULL %s | drum teeth' % side, bm, M['steel'], drum, bevel=0.01)
    bm = bmesh.new()
    for i in range(8):
        a = 2 * math.pi * i / 8
        bm_cyl(bm, 0.025, 0.05, (0.27 * math.cos(a), 0.27 * math.sin(a), s * 0.075), seg=8)
    make_obj('HULL %s | drum bolts' % side, bm, M['rivet'], drum)

# hand rails: along the roof edges, and diagonally down each flank
for s in (-1, 1):
    side = 'L' if s < 0 else 'R'
    pts = rounded_path([(s * 0.78, -1.95, 0.72), (s * 0.95, -1.75, 1.05), (s * 0.95, 1.55, 1.05),
                        (s * 0.78, 1.8, 0.82)], r=0.15)
    tube('RAIL %s | roof rail' % side, pts, 0.035, M['gun'], chassis)
    for y in (-1.2, 0.0, 1.2):
        cyl('RAIL %s | post' % side, 0.03, 0.2, (s * 0.95, y, 0.93), M['gun'], chassis, seg=12)
pts = rounded_path([(-0.7, -2.28, 0.52), (-0.7, -2.48, 0.38), (0.7, -2.48, 0.38), (0.7, -2.28, 0.52)], r=0.1)
tube('RAIL | nose bar', pts, 0.03, M['gun'], chassis)

# ---------------------------------------------------------------- turret
tur = empty('TURRET | yaw pivot', chassis, (0, -0.35, 0.94))
cyl('TURRET | bearing ring', 0.6, 0.14, (0, 0, 0.07), M['gun'], tur, bevel=0.02)
bm = bmesh.new()
tp = [(-0.42, 0.0), (0.42, 0.0), (0.55, 0.1), (0.55, 0.42), (0.36, 0.55), (-0.36, 0.55),
      (-0.55, 0.42), (-0.55, 0.1)]  # (x, z) profile
r0 = [bm.verts.new((x * 0.85, -0.7, z * 0.85)) for x, z in tp]
r1 = [bm.verts.new((x, -0.45, z)) for x, z in tp]
r2 = [bm.verts.new((x, 0.7, z)) for x, z in tp]
for a, b in ((r0, r1), (r1, r2)):
    for i in range(len(tp)):
        bm.faces.new((a[i], a[(i + 1) % len(tp)], b[(i + 1) % len(tp)], b[i]))
bm.faces.new(list(reversed(r0))); bm.faces.new(r2)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
make_obj('TURRET | armoured housing', bm, M['armor'], tur, (0, 0, 0.12), bevel=0.04, segs=3)
box('TURRET | top hatch', (0.45, 0.5, 0.06), (-0.18, 0.15, 0.7), M['armor2'], tur, bevel=0.02, rivets=True)
for s in (-1, 1):
    box('TURRET | cheek plate', (0.05, 0.9, 0.32), (s * 0.57, 0.05, 0.4), M['armor2'], tur,
        bevel=0.015, rivets=True, rivet_face=('+x' if s > 0 else '-x'))
gun = empty('CANNON | elevation pivot', tur, (0, -0.68, 0.38), (R(-7), 0, 0))
box('CANNON | mantlet', (0.5, 0.3, 0.4), (0, -0.05, 0), M['gun'], gun, bevel=0.05, rivets=True,
    rivet_face='-y')
cyl('CANNON | barrel', 0.075, 2.5, (0, -1.4, 0), M['steel'], gun, rot=(R(90), 0, 0), bevel=0.01)
cyl('CANNON | thermal sleeve', 0.11, 0.8, (0, -0.55, 0), M['gun'], gun, rot=(R(90), 0, 0), bevel=0.015)
cyl('CANNON | fume extractor', 0.12, 0.35, (0, -1.5, 0), M['gun'], gun, rot=(R(90), 0, 0), bevel=0.02)
mb = box('CANNON | muzzle brake', (0.26, 0.42, 0.2), (0, -2.75, 0), M['gun'], gun, bevel=0.03)
for k, y in enumerate((-0.09, 0.07)):
    box('CANNON | brake port %d' % k, (0.3, 0.07, 0.1), (0, y, 0), M['black'], mb, bevel=0.0)
# coax pipe + optic
cyl('CANNON | coax gun', 0.03, 0.5, (0.2, -0.35, 0.1), M['gun'], gun, rot=(R(90), 0, 0), seg=12)
box('TURRET | sight box', (0.2, 0.3, 0.18), (-0.35, -0.5, 0.65), M['gun'], tur, bevel=0.02)
box('TURRET | sight glass', (0.14, 0.02, 0.09), (-0.35, -0.66, 0.65), M['glass'], tur, bevel=0.0)

def rocket_pod(name, parent, loc, cols, rows, size, cell=0.17, red=False, rot=(0, 0, 0)):
    pod = box(name, size, loc, M['armor2'], parent, rot=rot, bevel=0.035, rivets=True,
              rivet_face='+z', spacing=0.15)
    face = -size[1] / 2
    bm_t, bm_i, bm_r = bmesh.new(), bmesh.new(), bmesh.new()
    sx = (size[0] - 0.12) / cols; sz = (size[2] - 0.12) / rows
    for c in range(cols):
        for r in range(rows):
            x = -size[0] / 2 + 0.06 + sx * (c + 0.5)
            z = -size[2] / 2 + 0.06 + sz * (r + 0.5)
            rad = min(sx, sz) * 0.36
            bm_cyl(bm_t, rad * 1.25, 0.06, (x, face - 0.02, z), (R(90), 0, 0), seg=20)
            bm_cyl(bm_i, rad, 0.02, (x, face - 0.045, z), (R(90), 0, 0), seg=20)
            if red:
                bm_ball(bm_r, rad * 0.75, (x, face - 0.04, z), seg=12)
    make_obj(name + ' launch tubes', bm_t, M['gun'], pod, bevel=0.008)
    make_obj(name + ' tube bores', bm_i, M['black'], pod)
    if red:
        make_obj(name + ' warheads', bm_r, M['red'], pod)
    # side bracket
    return pod

rocket_pod('WEAPON | turret rocket pod', tur, (0.12, 0.35, 1.0), 2, 2, (0.75, 0.95, 0.6), red=True)
box('WEAPON | turret pod mount', (0.2, 0.3, 0.25), (0.12, 0.4, 0.65), M['gun'], tur, bevel=0.02)
for s in (-1, 1):
    side = 'L' if s < 0 else 'R'
    arm = box('WEAPON %s | pod pylon' % side, (0.35, 0.45, 0.22), (s * 1.42, -1.25, 0.52), M['gun'],
              chassis, bevel=0.03)
    rocket_pod('WEAPON %s | shoulder rocket pod' % side, chassis, (s * 1.7, -1.3, 0.62), 2, 3,
               (0.55, 0.8, 0.78))
cyl('COMMS | antenna mast A', 0.018, 1.6, (-0.4, 0.55, 1.65), M['gun'], tur, seg=8)
cyl('COMMS | antenna mast B', 0.014, 1.1, (-0.62, 1.8, 1.5), M['gun'], chassis, seg=8)
ball('COMMS | antenna tip', 0.035, (-0.4, 0.55, 2.45), M['orange'], tur, seg=10)

# ---------------------------------------------------------------- rear engines (both flanks)
for s in (-1, 1):
    side = 'L' if s < 0 else 'R'
    for k, z in enumerate((0.82, 0.26)):
        eng = cyl('ENGINE %s%d | nacelle' % (side, k), 0.33, 1.5, (s * 1.68, 1.4, z), M['gun'],
                  chassis, rot=(R(90), 0, 0), bevel=0.03)
        cyl('ENGINE %s%d | front cowl' % (side, k), 0.36, 0.25, (0, 0, 0.72), M['armor'], eng, bevel=0.03)
        for j, zz in enumerate((-0.2, 0.2)):
            cyl('ENGINE %s%d | band %d' % (side, k, j), 0.345, 0.07, (0, 0, zz), M['steel'], eng, bevel=0.01)
        cyl('ENGINE %s%d | nozzle' % (side, k), 0.3, 0.35, (0, 0, -0.9), M['steel'], eng,
            radius2=0.25, bevel=0.015)
        cyl('ENGINE %s%d | nozzle heat' % (side, k), 0.22, 0.05, (0, 0, -1.07), M['glow'], eng)
    box('ENGINE %s | mount plate' % side, (0.25, 1.1, 0.95), (s * 1.42, 1.4, 0.55), M['armor2'],
        chassis, bevel=0.03, rivets=True, rivet_face=('+x' if s > 0 else '-x'))
    # fuel lines
    tube('ENGINE %s | fuel line' % side,
         rounded_path([(s * 1.35, 0.6, 0.3), (s * 1.5, 0.7, 0.3), (s * 1.5, 0.75, 0.62)], 0.08),
         0.035, M['steel'], chassis)

# ---------------------------------------------------------------- legs
L1, L2 = 1.6, 1.7            # thigh, shin length
ANKLE_TO_WHEEL = 0.62        # ankle sits this far above the wheel centre
WHEEL_R = 0.68
HIP_OFFSET = (1.05, 1.3, -0.35)

# chassis heights + foot targets (ankle position, world) for both modes
CHASSIS_Z = {'wheel': 2.05, 'walker': 3.0}
FOOT = {'wheel': (2.15, 2.3), 'walker': (3.0, 2.75)}
ANKLE_Z = WHEEL_R + ANKLE_TO_WHEEL

def plate_stack(prefix, parent, length, width, base_z, count, mat, tilt=R(6)):
    """Overlapping armour plates along +X, like the layered thigh/shin armour."""
    for i in range(count):
        ln = length / count * 1.35
        x = length * (i + 0.5) / count
        box('%s plate %d' % (prefix, i), (ln, width, 0.07), (x, 0, base_z + 0.02 * i),
            mat, parent, rot=(0, -tilt, 0), bevel=0.025, rivets=True, spacing=0.15)

def build_leg(tag, sx, sy):
    hip_local = Vector((sx * HIP_OFFSET[0], sy * HIP_OFFSET[1], HIP_OFFSET[2]))
    # hip housing fixed to the hull
    mount = box('LEG %s | hip housing' % tag, (0.55, 0.7, 0.6), hip_local + Vector((-sx * 0.1, 0, 0.05)),
                M['armor2'], chassis, bevel=0.05, rivets=True, rivet_face='+z')
    cyl('LEG %s | hip bearing' % tag, 0.36, 0.25, hip_local + Vector((0, 0, -0.25)), M['gun'], chassis,
        bevel=0.02)
    hip = empty('LEG %s | hip yaw' % tag, chassis, hip_local)
    ball('LEG %s | shoulder ball' % tag, 0.3, (0, 0, 0), M['steel'], hip)
    thigh = empty('LEG %s | thigh pitch' % tag, hip)
    # thigh: core beam, side plates, layered top armour, hydraulic ram underneath
    box('LEG %s | thigh beam' % tag, (L1, 0.34, 0.3), (L1 / 2, 0, 0), M['gun'], thigh, bevel=0.04)
    for s in (-1, 1):
        box('LEG %s | thigh side plate' % tag, (L1 * 0.8, 0.06, 0.42), (L1 * 0.5, s * 0.21, 0.02),
            M['armor'], thigh, bevel=0.02, rivets=True, rivet_face=('+y' if s > 0 else '-y'))
    plate_stack('LEG %s | thigh armour' % tag, thigh, L1 * 0.92, 0.62, 0.2, 3, M['armor'])
    box('LEG %s | thigh crest' % tag, (L1 * 0.55, 0.1, 0.1), (L1 * 0.45, 0, 0.34), M['armor2'], thigh,
        bevel=0.02)
    cyl('LEG %s | thigh ram cylinder' % tag, 0.08, 0.8, (0.55, 0, -0.27), M['gun'], thigh,
        rot=(0, R(90), 0), seg=16)
    cyl('LEG %s | thigh ram rod' % tag, 0.045, 0.75, (1.15, 0, -0.27), M['steel'], thigh,
        rot=(0, R(90), 0), seg=12)
    knee = empty('LEG %s | knee pitch' % tag, thigh, (L1, 0, 0))
    kd = cyl('LEG %s | knee drum' % tag, 0.3, 0.55, (0, 0, 0), M['gun'], knee, rot=(R(90), 0, 0), bevel=0.03)
    for s in (-1, 1):
        cyl('LEG %s | knee cap' % tag, 0.2, 0.1, (0, 0, s * 0.31), M['steel'], kd, bevel=0.02)
        cyl('LEG %s | knee bolt' % tag, 0.07, 0.06, (0, 0, s * 0.38), M['orange'], kd, seg=12)
    # shin: heavier, layered plates on the outside, ram on the inside
    box('LEG %s | shin beam' % tag, (L2, 0.44, 0.38), (L2 / 2, 0, 0), M['gun'], knee, bevel=0.05)
    for s in (-1, 1):
        box('LEG %s | shin side plate' % tag, (L2 * 0.75, 0.07, 0.55), (L2 * 0.45, s * 0.27, 0.03),
            M['armor'], knee, bevel=0.02, rivets=True, rivet_face=('+y' if s > 0 else '-y'))
    plate_stack('LEG %s | shin armour' % tag, knee, L2 * 0.85, 0.7, 0.24, 4, M['armor2'], tilt=R(4))
    cyl('LEG %s | shin ram cylinder' % tag, 0.09, 0.8, (0.6, 0, -0.3), M['gun'], knee, rot=(0, R(90), 0), seg=16)
    cyl('LEG %s | shin ram rod' % tag, 0.05, 0.7, (1.25, 0, -0.3), M['steel'], knee, rot=(0, R(90), 0), seg=12)
    tube('LEG %s | hydraulic hose' % tag,
         rounded_path([(0.2, 0.2, -0.15), (0.05, 0.3, -0.35), (-0.25, 0.3, -0.1)], 0.08), 0.025,
         M['black'], knee)
    ankle = empty('LEG %s | ankle pitch' % tag, knee, (L2, 0, 0))
    foot = empty('FOOT %s | upright' % tag, ankle)
    ball('FOOT %s | ankle ball' % tag, 0.27, (0, 0, 0), M['steel'], foot)
    cyl('FOOT %s | ankle collar' % tag, 0.3, 0.14, (0, 0, -0.18), M['gun'], foot, bevel=0.02)
    # yoke straddling the wheel
    for s in (-1, 1):
        box('FOOT %s | yoke arm' % tag, (0.08, 0.4, ANKLE_TO_WHEEL + 0.1), (s * 0.46, 0, -ANKLE_TO_WHEEL / 2 - 0.05),
            M['gun'], foot, bevel=0.02)
    box('FOOT %s | yoke bridge' % tag, (1.0, 0.4, 0.1), (0, 0, -0.27), M['gun'], foot, bevel=0.02)

    # wheel: hub + one merged ring of tread shoes and cleats (axis = X, rolls along Y)
    wheel = empty('WHEEL %s | spin' % tag, foot, (0, 0, -ANKLE_TO_WHEEL))
    cyl('WHEEL %s | hub' % tag, 0.4, 0.7, (0, 0, 0), M['gun'], wheel, rot=(0, R(90), 0), bevel=0.03)
    for s in (-1, 1):
        cyl('WHEEL %s | hub cap' % tag, 0.2, 0.08, (s * 0.38, 0, 0), M['steel'], wheel, rot=(0, R(90), 0))
    bm = bmesh.new(); count = 20
    for i in range(count):
        a = 2 * math.pi * i / count
        c = (0, -(WHEEL_R - 0.08) * math.sin(a), (WHEEL_R - 0.08) * math.cos(a))
        bm_box(bm, (0.74, 0.19, 0.17), c, (a, 0, 0))
        c2 = (0, -(WHEEL_R - 0.01) * math.sin(a), (WHEEL_R - 0.01) * math.cos(a))
        bm_box(bm, (0.12, 0.13, 0.05), (0.2, *c2[1:]), (a, 0, 0), mat_index=1)
        bm_box(bm, (0.12, 0.13, 0.05), (-0.2, *c2[1:]), (a, 0, 0), mat_index=1)
    make_obj('WHEEL %s | segmented tread' % tag, bm, [M['tread'], M['steel']], wheel, bevel=0.02)
    wheel.driver_add('rotation_euler', 0).driver.expression = '-0.35*min(frame,24)'

    # armour "boot": curved, crowned shells shingled around the wheel (pivot = wheel centre)
    petals = []
    walker_angles = [-112, -75, -38, 0, 38, 75, 112]   # front is positive
    wheel_angles = [-33, -22, -11, 0, 11, 22, 33]
    for j, (aw, ah) in enumerate(zip(walker_angles, wheel_angles)):
        piv = empty('FOOT %s | petal pivot %d' % (tag, j), foot, (0, 0, -ANKLE_TO_WHEEL), size=0.1)
        petal_shell('FOOT %s | boot shell %d' % (tag, j), piv,
                    radius=WHEEL_R + 0.1 + 0.024 * j, span=R(46), width=1.14 - 0.03 * (j % 2),
                    mat=M['armor'] if j % 2 else M['armor2'], lip=0.03 if j in (0, 6) else 0.022)
        petals.append((piv, R(aw), R(ah)))
    # outer cheek armour: three overlapping domed scales per side, on a sliding carrier
    cheeks = []
    for s in (-1, 1):
        ch = empty('FOOT %s | cheek carrier %s' % (tag, 'in' if s * sx < 0 else 'out'), foot,
                   (0, 0, -ANKLE_TO_WHEEL + 0.2), size=0.15)
        for k, (dz, ang, dy, hy, hz) in enumerate(((0.34, -14, -0.05, 0.6, 0.3),
                                                   (0.0, 0, 0.08, 0.68, 0.33),
                                                   (-0.33, 12, -0.02, 0.56, 0.28))):
            dome_scale('FOOT %s | cheek scale %d' % (tag, k), ch, s, hy, hz,
                       base=0.56 + 0.04 * (2 - k), loc=(0, dy, dz), rot=(R(ang), s * R(-6), 0),
                       mat=M['armor2'] if k % 2 else M['armor'])
        box('FOOT %s | cheek lock pin' % tag, (0.05, 0.12, 0.12), (s * 0.72, -0.45, 0.36), M['orange'], ch,
            bevel=0.01)
        cheeks.append(ch)
    return dict(hip=hip, thigh=thigh, knee=knee, ankle=ankle, foot=foot, petals=petals, cheeks=cheeks,
                hip_local=hip_local, sx=sx, sy=sy)

legs = [build_leg(('L' if sx < 0 else 'R') + ('_F' if sy < 0 else '_R'), sx, sy)
        for sx in (-1, 1) for sy in (-1, 1)]

# ---------------------------------------------------------------- IK pose + animation
def smooth(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)

def lerp(a, b, t): return a + (b - a) * t

def pose(t):
    """t=0 wheel mode, t=1 walker mode. Sets every rig transform."""
    cz = lerp(CHASSIS_Z['wheel'], CHASSIS_Z['walker'], t)
    chassis.location = (0, 0, cz)
    for lg in legs:
        fx = lerp(FOOT['wheel'][0], FOOT['walker'][0], t) * lg['sx']
        fy = lerp(FOOT['wheel'][1], FOOT['walker'][1], t) * lg['sy']
        hip = lg['hip_local'] + Vector((0, 0, cz))
        dx, dy = fx - hip.x, fy - hip.y
        d = math.hypot(dx, dy); h = hip.z - ANKLE_Z
        D = min(math.hypot(d, h), L1 + L2 - 1e-3)
        phi = math.atan2(h, d)
        alpha = math.acos(max(-1, min(1, (L1 * L1 + D * D - L2 * L2) / (2 * L1 * D))))
        beta = math.acos(max(-1, min(1, (L1 * L1 + L2 * L2 - D * D) / (2 * L1 * L2))))
        a1 = phi - alpha            # thigh pitch (positive = down), knee bends up
        a2 = math.pi - beta         # knee pitch
        yaw = math.atan2(dy, dx)
        lg['hip'].rotation_euler = (0, 0, yaw)
        lg['thigh'].rotation_euler = (0, a1, 0)
        lg['knee'].rotation_euler = (0, a2, 0)
        lg['ankle'].rotation_euler = (0, -(a1 + a2), 0)
        lg['foot'].rotation_euler = (0, 0, -yaw)
        for piv, aw, ah in lg['petals']:
            piv.rotation_euler = (lerp(ah, aw, t), 0, 0)
            piv.location = (0, 0, -ANKLE_TO_WHEEL + lerp(0.32, 0.0, t))
        for ch in lg['cheeks']:
            ch.location.z = -ANKLE_TO_WHEEL + 0.2 + lerp(0.6, 0.0, t)

def key_all(frame):
    chassis.keyframe_insert('location', frame=frame)
    for lg in legs:
        for k in ('hip', 'thigh', 'knee', 'ankle', 'foot'):
            lg[k].keyframe_insert('rotation_euler', frame=frame)
        for piv, _, _ in lg['petals']:
            piv.keyframe_insert('rotation_euler', frame=frame)
            piv.keyframe_insert('location', frame=frame)
        for ch in lg['cheeks']:
            ch.keyframe_insert('location', frame=frame)

# boot petals close slightly after the legs start moving, so it reads as a sequence
for f in (1, 24) + tuple(range(26, 49, 2)) + (72,):
    pose(smooth((f - 24) / 24))
    key_all(f)

# turret slew during the transform for some life
tur.rotation_euler = (0, 0, 0); tur.keyframe_insert('rotation_euler', frame=24)
tur.rotation_euler = (0, 0, R(-12)); tur.keyframe_insert('rotation_euler', frame=48)
tur.rotation_euler = (0, 0, R(-8)); tur.keyframe_insert('rotation_euler', frame=72)

# ---------------------------------------------------------------- battle damage
# Done in the walker pose: impacts are ray-cast onto the evaluated armour and parented
# to whatever they hit, so they stay stuck to it through the whole animation.
DAMAGE = True
rng = random.Random(1906)

def mat_soot(name):
    """Scorch mark: dark soot fading out radially (alpha) with a ragged edge."""
    m, nt, bs = _new_mat(name)
    N, L = nt.nodes, nt.links
    bs.inputs['Base Color'].default_value = (0.012, 0.01, 0.009, 1)
    bs.inputs['Roughness'].default_value = 0.95
    tc = N.new('ShaderNodeTexCoord'); tc.location = (-900, 0)
    gr = N.new('ShaderNodeTexGradient'); gr.gradient_type = 'SPHERICAL'; gr.location = (-650, 100)
    L.new(tc.outputs['Object'], gr.inputs['Vector'])
    nz = N.new('ShaderNodeTexNoise'); nz.location = (-650, -150)
    nz.inputs['Scale'].default_value = 4.0; nz.inputs['Detail'].default_value = 8
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.location = (-400, 0)
    L.new(gr.outputs['Fac'], mul.inputs[0]); L.new(nz.outputs['Fac'], mul.inputs[1])
    mr = N.new('ShaderNodeMapRange'); mr.location = (-200, 0)
    mr.inputs['From Min'].default_value = 0.05; mr.inputs['From Max'].default_value = 0.4
    mr.inputs['To Max'].default_value = 0.92
    L.new(mul.outputs[0], mr.inputs['Value'])
    tr = N.new('ShaderNodeBsdfTransparent'); tr.location = (300, 200)
    ms = N.new('ShaderNodeMixShader'); ms.location = (750, 100)
    out = next(n for n in N if n.type == 'OUTPUT_MATERIAL'); out.location = (950, 100)
    L.new(mr.outputs['Result'], ms.inputs[0]); L.new(tr.outputs[0], ms.inputs[1])
    L.new(bs.outputs[0], ms.inputs[2]); L.new(ms.outputs[0], out.inputs['Surface'])
    try:
        m.surface_render_method = 'DITHERED'
    except AttributeError:
        m.blend_method = 'HASHED'
    return m

M['soot'] = mat_soot('13 | scorch soot')
M['weld'] = mat_worn('14 | weld bead', (0.06, 0.055, 0.06), metallic=0.9, rough=0.4, rust_amount=0.7,
                     bump=0.8, chips=0.0, dust=0.2)

ARMOUR = ('HULL', 'TURRET', 'LEG', 'FOOT', 'WEAPON', 'ENGINE', 'CANNON')

def _armour_hit(origin, target):
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, nor, _, ob, _ = scene.ray_cast(dg, origin, (target - origin).normalized())
    if not hit or ob is None:
        return None
    ob = ob.original
    if not ob.name.startswith(ARMOUR) or 'rivet' in ob.name or 'glass' in ob.name or ob.type != 'MESH':
        return None
    return loc, nor.normalized(), ob

def _stick(o, host, loc, nor, spin=None, lift=0.004):
    rot = nor.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    rot = rot @ Matrix.Rotation(rng.uniform(0, 6.283) if spin is None else spin, 4, 'Z')
    COLL.objects.link(o)
    o.parent = host
    o.matrix_parent_inverse = host.matrix_world.inverted()
    o.matrix_basis = Matrix.Translation(loc + nor * lift) @ rot
    return o

def _mesh_obj(name, bm, mats):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m_ in mats: me.materials.append(m_)
    return bpy.data.objects.new(name, me)

def bullet_hole(host, loc, nor, r):
    """Small-calibre hit: raised splash lip of bare steel around a dark hole."""
    bm = bmesh.new()
    bm_cyl(bm, r * 1.9, r * 0.5, (0, 0, 0), seg=14, radius2=r * 1.05, cap=False)  # splash lip (open)
    bm_cyl(bm, r * 1.1, r * 0.1, (0, 0, -0.01), seg=14, mat_index=1)               # dark hole
    _stick(_mesh_obj('DAMAGE | bullet hit', bm, [M['steel'], M['black']]), host, loc, nor, lift=0.0)

def shell_impact(host, loc, nor, r):
    """Heavy hit: punched crater with torn metal petals curling outwards + soot."""
    bm = bmesh.new()
    bm_cyl(bm, r * 0.85, r * 0.1, (0, 0, -0.01), seg=20, mat_index=1)             # dark hole
    bm_cyl(bm, r * 1.15, r * 0.35, (0, 0, 0.0), seg=20, radius2=r * 0.8, cap=False)  # crater rim (open)
    n = rng.randint(6, 9)
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.2, 0.2)
        ln = r * rng.uniform(0.5, 0.95)
        # a torn shard: thin wedge hinged on the rim and bent outward/up
        v = bmesh.ops.create_cone(bm, cap_ends=True, segments=3, radius1=r * 0.22, radius2=0.004,
                                  depth=ln)['verts']
        mtx = (Matrix.Rotation(a, 4, 'Z') @ Matrix.Translation((r * 0.95, 0, r * 0.08)) @
               Matrix.Rotation(R(90 - rng.uniform(15, 60)), 4, 'Y') @ Matrix.Translation((0, 0, ln / 2)) @
               Matrix.Diagonal((1, 0.18, 1, 1)))
        bmesh.ops.transform(bm, matrix=mtx, verts=v)
    o = _stick(_mesh_obj('DAMAGE | shell impact', bm, [M['steel'], M['black']]), host, loc, nor, lift=0.0)
    for k in range(2):  # two soot layers, different sizes, so the falloff is uneven
        bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=True, segments=32, radius=1.0)
        s = _stick(_mesh_obj('DAMAGE | scorch', bm, [M['soot']]), host, loc, nor, lift=0.006 + 0.002 * k)
        s.matrix_basis = s.matrix_basis @ Matrix.Diagonal((r * (4.5 - k * 1.5),) * 3 + (1,))
    return o

def weld_patch(host, loc, nor):
    """Field repair: a crooked plate welded over damage, with a bead around it."""
    w, h = rng.uniform(0.22, 0.4), rng.uniform(0.18, 0.3)
    bm = bmesh.new(); bm_box(bm, (w, h, 0.025), (0, 0, 0.012))
    pl = _stick(_mesh_obj('DAMAGE | weld patch plate', bm, [M['armor2']]), host, loc, nor)
    pts = rounded_path([(-w / 2, -h / 2, 0.0), (w / 2, -h / 2, 0.0), (w / 2, h / 2, 0.0),
                        (-w / 2, h / 2, 0.0), (-w / 2, -h / 2 + 0.001, 0.0)], r=0.03)
    t = tube('DAMAGE | weld bead', pts, 0.011, M['weld'], pl)
    t.data.bevel_resolution = 2

def scattered(n, pick):
    """Fire n rays from the camera side of the machine; call pick(host, loc, nor) per hit."""
    done = tries = 0
    while done < n and tries < n * 40:
        tries += 1
        az, el = R(rng.uniform(-110, 40)), R(rng.uniform(-8, 40))
        origin = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * 9
        origin.z += 2.5
        target = Vector((rng.uniform(-1.3, 1.3), rng.uniform(-2.6, 2.6), rng.uniform(0.5, 4.0)))
        h = _armour_hit(origin, target)
        if h:
            pick(h[2], h[0], h[1]); done += 1

def burst(host, loc, nor):
    """A short burst: a cluster of 4-9 bullet hits spread over the surface."""
    t1 = nor.orthogonal().normalized(); t2 = nor.cross(t1)
    bullet_hole(host, loc, nor, rng.uniform(0.022, 0.035))
    for _ in range(rng.randint(3, 8)):
        o = loc + nor * 0.3 + (t1 * rng.uniform(-0.35, 0.35) + t2 * rng.uniform(-0.25, 0.25))
        h = _armour_hit(o, o - nor)
        if h:
            bullet_hole(h[2], h[0], h[1], rng.uniform(0.018, 0.032))

def remove_tree(name):
    o = bpy.data.objects.get(name)
    if o:
        for c in list(o.children_recursive):
            bpy.data.objects.remove(c, do_unlink=True)
        bpy.data.objects.remove(o, do_unlink=True)

def bend(name, pivot_local, axis, angle, nudge=(0, 0, 0)):
    """Rotate a part about a point in its own space (a plate hanging off one bolt, a bent mast)."""
    o = bpy.data.objects.get(name)
    if not o:
        return None
    c = Vector(pivot_local)
    o.matrix_basis = (o.matrix_basis @ Matrix.Translation(c) @ Matrix.Rotation(angle, 4, axis) @
                      Matrix.Translation(-c) @ Matrix.Translation(nudge))
    return o

if DAMAGE:
    scene.frame_set(72)
    # torn-off plate hanging from one corner bolt, with the gap behind it showing wiring
    bend('HULL R | chamfer plate 0', (0.27, -0.55, 0.03), 'X', R(-22))
    bend('HULL R | chamfer plate 0', (0.27, -0.55, 0.03), 'Z', R(-8))
    gap = box('DAMAGE | exposed frame', (0.5, 1.0, 0.03), (1.085, -1.2, 0.55), M['black'], chassis,
              rot=(0, R(44), 0), bevel=0.01)
    for k in range(3):
        y0 = -1.35 + 0.2 * k
        tube('DAMAGE | severed cable %d' % k,
             [(1.05, y0, 0.55), (1.2, y0 + 0.05, 0.42), (1.34 + 0.03 * k, y0 + 0.02, 0.2 - 0.12 * k),
              (1.38 + 0.03 * k, y0 + 0.06, 0.02 - 0.12 * k)], 0.018,
             (M['orange'], M['black'], M['weld'])[k], chassis)
    # a shot-off boot shell on the front-right foot and a cheek scale knocked crooked
    remove_tree('FOOT R_F | boot shell 4')
    bend('FOOT R_F | cheek scale 2', (0, 0.4, 0.2), 'X', R(16))
    # bent antenna, damaged rear left mast
    bend('COMMS | antenna mast B', (0, 0, -0.55), 'X', R(38))
    bend('COMMS | antenna mast A', (0, 0, -0.8), 'Y', R(-9))
    # cracked optic: one front slit glass goes dull and gets a hit
    g = bpy.data.objects.get('OPTIC | front slit R glass')
    if g:
        g.data.materials[0] = mat_plain('07b | shattered optics', (0.06, 0.07, 0.07), 0.1, 0.6)

    # targeted heavy hits where they read best from the hero camera, then random ones
    for origin, target in (((6, -3, 3.1), (1.2, -0.6, 3.0)),     # right flank near the stencil
                           ((6, -6, 4.5), (1.5, -1.4, 3.75)),    # shoulder rocket pod
                           ((2, -7, 3.2), (0.5, -2.3, 3.1)),     # glacis
                           ((7, -4, 2.0), (2.6, -2.4, 2.4))):    # front right leg
        h = _armour_hit(Vector(origin), Vector(target))
        if h:
            shell_impact(h[2], h[0], h[1], rng.uniform(0.09, 0.13))
    scattered(2, lambda o, l, n: shell_impact(o, l, n, rng.uniform(0.07, 0.1)))
    scattered(9, burst)
    scattered(5, weld_patch)
    print('Battle damage applied.')

# ---------------------------------------------------------------- set dressing
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=200)
make_obj('DISPLAY | ground', bm, M['ground'])
bm = bmesh.new()
for i in range(140):  # rubble
    a = random.uniform(0, 2 * math.pi); r = random.uniform(2.5, 14)
    s = random.uniform(0.05, 0.28)
    bm_box(bm, (s * random.uniform(0.8, 2), s * random.uniform(0.8, 2), s * random.uniform(0.5, 1)),
           (r * math.cos(a), r * math.sin(a), s * 0.25),
           (random.uniform(-.4, .4), random.uniform(-.4, .4), random.uniform(0, 3)))
make_obj('DISPLAY | rubble', bm, M['ruin'], bevel=0.015, segs=1)
bm = bmesh.new()
for i in range(9):  # broken ruins in the background
    x = random.uniform(-30, 10); y = random.uniform(22, 34); h = random.uniform(4, 14)
    bm_box(bm, (random.uniform(1, 3), random.uniform(1, 3), h), (x, y, h / 2),
           (0, random.uniform(-0.05, 0.05), random.uniform(0, 0.6)))
    for k in range(int(h // 3)):
        bm_box(bm, (random.uniform(3, 6), 0.4, 0.35), (x + random.uniform(-1, 2), y, k * 3 + 2.5),
               (0, random.uniform(-0.2, 0.2), 0))
make_obj('DISPLAY | ruins', bm, M['ruin'])

# camera (three-quarter from the front-right, like the reference)
def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat('-Z', 'Y').to_euler()

cam_data = bpy.data.cameras.new('CAMERA | hero'); cam_data.lens = 36
cam = bpy.data.objects.new('CAMERA | hero three-quarter', cam_data); COLL.objects.link(cam)
cam.location = (9.4, -7.4, 2.4); aim(cam, (0.1, 0.3, 2.0)); scene.camera = cam
cam_data.dof.use_dof = True; cam_data.dof.focus_distance = 11.5; cam_data.dof.aperture_fstop = 5.6

def light(name, kind, loc, energy, size=1.0, color=(1, 1, 1), target=(0, 0, 2)):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = color
    if kind == 'AREA': ld.shape = 'DISK'; ld.size = size
    if kind == 'SUN': ld.angle = R(size)
    o = bpy.data.objects.new(name, ld); COLL.objects.link(o); o.location = loc; aim(o, target)
    return o

light('LIGHT | overcast sun', 'SUN', (-6, -4, 10), 2.2, size=12, color=(0.95, 0.97, 1.0))
light('LIGHT | key', 'AREA', (6, -8, 8), 2200, size=8, color=(1.0, 0.95, 0.88))
light('LIGHT | rim', 'AREA', (-7, 7, 6), 1800, size=6, color=(0.8, 0.88, 1.0))
light('LIGHT | low fill', 'AREA', (8, 2, 1.5), 400, size=4)

world = scene.world or bpy.data.worlds.new('World'); scene.world = world
if world.node_tree is None:
    world.use_nodes = True
bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
if bg:
    bg.inputs['Color'].default_value = (0.3, 0.3, 0.31, 1); bg.inputs['Strength'].default_value = 0.55
world.color = (0.32, 0.32, 0.33)

# ---------------------------------------------------------------- render settings
engines = {i.identifier for i in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items}
if RENDER_ENGINE == 'CYCLES':
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 128; scene.cycles.use_denoising = True
    scene.cycles.preview_samples = 32; scene.cycles.use_preview_denoising = True
    try:  # use the GPU when one is configured in Preferences > System
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.refresh_devices()
        if any(d.use for d in prefs.devices if d.type != 'CPU'):
            scene.cycles.device = 'GPU'
    except Exception:
        pass
else:
    scene.render.engine = next(e for e in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE', 'CYCLES') if e in engines)
scene.render.resolution_x, scene.render.resolution_y = 1600, 1100
scene.view_settings.view_transform = 'AgX' if 'AgX' in [
    i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
try:
    scene.view_settings.look = 'AgX - Medium High Contrast'
except TypeError:
    pass

scene.frame_set(72)
if bpy.context.screen:
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.shading.type = 'RENDERED' if RENDER_ENGINE == 'CYCLES' else 'MATERIAL'
print('IRON REQUIEM v2 built: %d objects. Frames 1-24 wheels, 24-48 transform, 48-72 walker.'
      % len(bpy.data.objects))
