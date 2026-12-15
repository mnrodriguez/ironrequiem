# IRON REQUIEM / UNIT-06 // FIRE TEAM  -  procedural Blender model, v4
#
# Blender 5.x (tested headless on 5.3.1; should also run on 4.2+).
# Run it from Blender > Scripting > Open > Run Script. It wipes the current scene.
#
# What it builds (proportions measured from the reference picture, see EVALUACION.md)
#   - crew body: a WEDGE 2.4 m tall, ~4.6 m long, 2.7 m wide, with a V nose in plan
#     (two glacis facets meeting on a crease). Its skin is cut into irregular angular
#     slabs with dark gaps, some layered over their neighbours, a few bolts at corners
#     (the "Nolan Batmobile" look of the reference, not rows of WWII rivets)
#   - turret with cannon + muzzle brake, red-tipped 2x2 pod on top, asymmetric 2x3
#     shoulder pods (left forward, right aft), two big stacked engines per side, spoked drum
#   - four legs: long arched femur, low knee, short near-vertical shin flaring into a
#     boot. Armour is creased slabs stacked like slate (Slabs.row), solved with 2-bone IK
#   - feet: a wheel made of 20 separate segments. In walker mode the same segments
#     shift (same perimeter, no gaps) into a pointed drop: the claw. The boot (hood)
#     slides up the shin in wheel mode.
#   - worn paint / rust / edge wear materials, battle damage, ruined industrial yard, haze
#
# Animation (frames 1-72)
#   1-24   WHEEL MODE   hull low, legs folded, hoods up, round wheels spinning (3 turns)
#   24-48  TRANSFORM    hull rises, legs spread, wheels close into claws, hoods slide down
#   48-72  WALKER MODE  the stance in the reference picture
#
# Everything is a separate, named object, parented to "CHASSIS | master", so you
# can keep sculpting/detailing by hand afterwards.

import bpy, bmesh, math, random, os
from mathutils import Vector, Matrix, Euler

random.seed(6)
R = math.radians

# Edge wear (scraped bare steel on sharp edges) only renders in Cycles.
# Set to 'EEVEE' for faster previews: rust, chips, streaks, grime and dust still show.
RENDER_ENGINE = 'CYCLES'
# Walker foot: the same 20 wheel segments shift into one of these shapes (see FOOT_SHAPES).
#   talon  - pointed drop, the default claw
#   anchor - two talons (fore and aft) over an arch: braces on slopes and against recoil
#   stomper- wide flat sole, segment teeth as cleats: low ground pressure on mud/sand/snow
#   pick   - long narrow spike: punches through rubble and ice, climbs debris
#   hook   - forward hook + rear heel: grabs ledges and drags the machine over walls
FOOT_STYLE = os.environ.get('IR_FOOT', 'talon')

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
        line = math('MULTIPLY', line, remap(noise(1.5, 2, -2500 - 200 * k), 0.64, 0.7, -2500 - 200 * k),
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
    'armor':  mat_worn('01 | worn olive armour', (0.045, 0.047, 0.042), rust_amount=0.45, grime=0.8, bump=0.4),
    'armor2': mat_worn('02 | darker olive plates', (0.032, 0.034, 0.031), rust_amount=0.6, grime=0.8, bump=0.45),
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
    'ruin':   mat_worn('ruin | dusty concrete', (0.045, 0.044, 0.042), rust=(0.03, 0.028, 0.026),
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
        rivet_face='+z', spacing=0.34, rivet_r=0.022):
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
def _shell(bm, outer, inner, smooth=True):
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
        f.smooth = smooth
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

def facet_plate(name, parent, length, width, mat, center, xdir, zdir, thick=0.06, ridge=0.08,
                taper=0.0, rivets=True, bevel=0.015, spacing=0.32, clip=0.18, skew=0.0):
    """Angular armour plate bent along a centre ridge (two facets) with clipped corners,
    like the reference. Local X = length (xdir), local Z = outward (zdir).
    taper>0 narrows toward +X, taper<0 widens. skew shifts the +X end sideways."""
    cx = min(0.45, clip * 0.8 / max(length, 0.1))
    xs = (-1, -1 + 2 * cx, 1 - 2 * cx, 1)
    def half_w(xn):
        w = width * (1 - taper * (xn * 0.5 + 0.5)) / 2
        if xn <= -1 + 2 * cx or xn >= 1 - 2 * cx:      # clipped corners
            w *= 1 - clip * (1 - min(1, (1 - abs(xn)) / (2 * cx)))
        return w
    def surf(xn, yn, outer):
        z = ridge * (1 - abs(yn)) + (thick / 2 if outer else -thick / 2)
        return Vector((xn * length / 2, yn * half_w(xn) + skew * (xn * 0.5 + 0.5), z))
    grid = lambda outer: [[surf(xn, yn, outer) for yn in (-1, 0, 1)] for xn in xs]
    bm = bmesh.new(); _shell(bm, grid(True), grid(False), smooth=False)
    o = make_obj(name, bm, mat, parent, bevel=bevel, segs=2)
    X = Vector(xdir).normalized(); Z = Vector(zdir); Z = (Z - X * Z.dot(X)).normalized(); Y = Z.cross(X)
    mtx = Matrix((X, Y, Z)).transposed().to_4x4(); mtx.translation = Vector(center)
    o.matrix_basis = mtx
    if rivets:
        pts = []
        n = max(2, round((length - 0.12) / spacing))
        lim = 1 - max(0.12 / length, 2 * cx)
        for i in range(n + 1):
            xn = -lim + 2 * lim * i / n
            for yn in (-0.82, 0.82):
                pts.append(surf(xn, yn, True))
        m_ = max(1, round((width - 0.2) / spacing))
        for j in range(1, m_):
            yn = -0.7 + 1.4 * j / m_
            for xn in (-1 + 0.12 / length, 1 - 0.12 / length):
                pts.append(surf(xn, yn, True))
        _rivets(name + ' rivets', o, pts)
    return o

# ---------------------------------------------------------------- angular slab armour
# The reference's armour (and the Nolan-Batmobile look it has) is big flat slabs with
# hard creases and chopped corners, layered over each other with dark gaps, and only a
# few bolts near the edges. These helpers build that: convex 2D outlines -> folded,
# thick plates, many plates merged into one mesh per part.
def _clip_half(poly, a, b, c):
    """Keep the part of a convex polygon where a*x + b*y + c >= 0."""
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        dp, dq = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
        if dp >= 0:
            out.append(p)
        if (dp >= 0) != (dq >= 0):
            t = dp / (dp - dq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out

def _area2(poly):
    return sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1])) / 2

def _offset_poly(poly, g):
    """Shrink a convex CCW polygon by g (the gap between neighbouring plates)."""
    n = len(poly); lines = []
    for i in range(n):
        p, q = Vector(poly[i]), Vector(poly[(i + 1) % n])
        d = (q - p)
        if d.length < 1e-6:
            continue
        d.normalize(); nrm = Vector((-d.y, d.x))
        lines.append((p + nrm * g, d))
    out = []
    for (p1, d1), (p2, d2) in zip(lines, lines[1:] + lines[:1]):
        den = d1.x * d2.y - d1.y * d2.x
        if abs(den) < 1e-6:
            continue
        t = ((p2.x - p1.x) * d2.y - (p2.y - p1.y) * d2.x) / den
        out.append(tuple(p1 + d1 * t))
    return out if len(out) >= 3 and _area2(out) > 0.004 else None

def _plate(bm, bmr, poly, mtx, thick, fold, rng, mat_index=0, bolts=None, fold_w=None):
    """Thick plate from a convex CCW outline in local XY, creased along y=0 (ridge
    height fold), outer face toward local +Z. Writes into bm; bolts into bmr."""
    if _area2(poly) < 0:
        poly = poly[::-1]
    W = fold_w or max(abs(p[1]) for p in poly) or 1.0
    zf = lambda y: fold * (1 - min(1.0, abs(y) / W))
    pts = []                                     # outline with the two ridge crossings
    for p, q in zip(poly, poly[1:] + poly[:1]):
        pts.append((p, False))
        if (p[1] > 0) != (q[1] > 0) and abs(q[1] - p[1]) > 1e-9:
            t = p[1] / (p[1] - q[1])
            pts.append(((p[0] + (q[0] - p[0]) * t, 0.0), True))
    vt = [bm.verts.new(mtx @ Vector((x, y, zf(y)))) for (x, y), _ in pts]
    vb = [bm.verts.new(mtx @ Vector((x, y, zf(y) - thick))) for (x, y), _ in pts]
    cross = [i for i, (_, r) in enumerate(pts) if r]
    n = len(pts); faces = []
    if fold and len(cross) == 2:
        i, j = cross
        a = list(range(i, j + 1)); b = list(range(j, n)) + list(range(0, i + 1))
        for idx in (a, b):
            faces.append(bm.faces.new([vt[k] for k in idx]))
            faces.append(bm.faces.new([vb[k] for k in reversed(idx)]))
    else:
        faces.append(bm.faces.new(vt)); faces.append(bm.faces.new(vb[::-1]))
    for k in range(n):
        faces.append(bm.faces.new((vt[(k + 1) % n], vt[k], vb[k], vb[(k + 1) % n])))
    for f in faces:
        f.material_index = mat_index; f.smooth = False
    if bolts is None:
        bolts = rng.choice((0, 2, 2, 3, 4))
    if bolts and bmr is not None:
        cx = sum(p[0] for p in poly) / len(poly); cy = sum(p[1] for p in poly) / len(poly)
        corners = sorted(poly, key=lambda p: -((p[0] - cx) ** 2 + (p[1] - cy) ** 2))[:max(bolts, 3)]
        rng.shuffle(corners)
        for x, y in corners[:bolts]:
            d = Vector((cx - x, cy - y)); d = d.normalized() * min(0.075, d.length * 0.4)
            px, py = x + d.x, y + d.y
            r = bmesh.ops.create_cone(bmr, cap_ends=True, segments=6, radius1=0.028, radius2=0.022,
                                      depth=0.022)
            bmesh.ops.transform(bmr, matrix=mtx @ Matrix.Translation((px, py, zf(py) + 0.008)),
                                verts=r['verts'])

def shard_outline(rng, length, width, taper=0.0, chop=0.75, notch=0.25):
    """Irregular angular outline: a (tapered) rectangle with random chopped corners."""
    a = length / 2; w0 = width / 2; w1 = width / 2 * (1 - taper)
    quad = [(-a, -w0), (a, -w1), (a, w1), (-a, w0)]
    poly = quad
    for (x, y) in quad:
        if rng.random() < chop:
            c = rng.uniform(0.12, 0.38) * min(length, width)
            k = rng.uniform(0.6, 1.6)
            sx, sy = (1 if x > 0 else -1), (1 if y > 0 else -1)
            # line through (x - sx*c*k, y) and (x, y - sy*c): keep the inner side
            p1 = (x - sx * c * k, y); p2 = (x, y - sy * c)
            A, B = p2[1] - p1[1], p1[0] - p2[0]
            C = -(A * p1[0] + B * p1[1])
            if A * 0 + B * 0 + C < 0:
                A, B, C = -A, -B, -C
            poly = _clip_half(poly, A, B, C)
    if rng.random() < notch:                     # a diagonal bite out of one edge
        sgn = rng.choice((-1, 1)); x0 = rng.uniform(-0.3, 0.3) * length
        A = rng.uniform(-0.35, 0.35) * width / max(length, 0.1)
        C = w0 * rng.uniform(0.72, 0.88) - A * x0
        if C > 0:
            poly = _clip_half(poly, A, -sgn, C)
    return poly

def frame(center, xdir, zdir):
    X = Vector(xdir).normalized(); Z = Vector(zdir); Z = (Z - X * Z.dot(X)).normalized(); Y = Z.cross(X)
    mtx = Matrix((X, Y, Z)).transposed().to_4x4(); mtx.translation = Vector(center)
    return mtx

class Slabs:
    """Collects many slab plates into one mesh object (+ one bolt mesh)."""
    def __init__(self, seed):
        self.bm, self.bmr, self.rng = bmesh.new(), bmesh.new(), random.Random(seed)
    def add(self, center, xdir, zdir, length, width, fold=0.05, thick=0.05, taper=0.0,
            mat=None, bolts=None, chop=0.75, notch=0.25, roll=0.0):
        r = self.rng
        poly = shard_outline(r, length, width, taper, chop, notch)
        m = frame(center, xdir, zdir)
        if roll:
            m = m @ Matrix.Rotation(r.uniform(-roll, roll), 4, 'X') @ Matrix.Rotation(r.uniform(-roll, roll), 4, 'Y')
        _plate(self.bm, self.bmr, poly, m, thick, fold, r,
               mat if mat is not None else (0 if r.random() < 0.6 else 1), bolts, fold_w=width / 2)
    def row(self, start, xdir, zdir, length, width, n, fold=0.08, thick=0.055, taper=0.0,
            lift=0.04, over='start', bolts=(3, 4, 5), roll=0.06):
        """n slabs in a shingled row along xdir: each overlaps the next, the upper one
        (at 'start' or 'end') lying on top, a little skewed, like the reference's legs."""
        r = self.rng
        X = Vector(xdir).normalized(); Z = Vector(zdir); Z = (Z - X * Z.dot(X)).normalized()
        Y = Z.cross(X)
        for i in range(n):
            u = (i + 0.5) / n
            k = (n - 1 - i) if over == 'start' else i
            c = Vector(start) + X * (length * u) + Z * (k * lift) + Y * r.uniform(-0.03, 0.03)
            w = width * (1 - taper * u) * r.uniform(0.93, 1.06)
            self.add(c, X, Z, length / n * 1.35, w, fold * r.uniform(0.8, 1.2), thick,
                     taper * 0.4, bolts=r.choice(bolts), roll=roll)

    def build(self, name, parent, mats=None, bevel=0.008):
        o = make_obj(name, self.bm, mats or [M['armor'], M['armor2']], parent, bevel=bevel, segs=2)
        for f in self.bmr.faces:
            f.smooth = True
        if self.bmr.verts:
            make_obj(name + ' bolts', self.bmr, M['rivet'], o)
        else:
            self.bmr.free()
        return o

def shard(name, parent, length, width, mat, center, xdir, zdir, thick=0.05, fold=0.05,
          taper=0.0, seed=0, bolts=None, chop=0.75):
    """One standalone slab (own object, so it can be hung loose or bent by damage).
    Built at the origin, placed with matrix_basis like facet_plate."""
    s = Slabs(seed or hash(name) % 9973)
    s.add((0, 0, 0), (1, 0, 0), (0, 0, 1), length, width, fold, thick, taper,
          mat=0, bolts=bolts, chop=chop)
    o = s.build(name, parent, [mat])
    o.matrix_basis = frame(center, xdir, zdir)
    return o

# ---------------------------------------------------------------- chassis / hull (crew body)
# Measured from the reference: height 2.4, length ~4.3 (nose to tail), width 2.7,
# belly 1.3 above the ground in walker mode. Faceted in section AND in plan.
chassis = empty('CHASSIS | master', size=1.0)
HULL_H, HULL_W = 2.4, 2.7

PROFILE = [(-0.8, 1.2), (0.0, 1.2), (0.8, 1.2), (1.35, 0.72), (1.35, -0.35),
           (0.85, -1.2), (0.0, -1.2), (-0.85, -1.2), (-1.35, -0.35), (-1.35, 0.72)]
# WEDGE: a long glacis (~43 deg) runs from the roof edge down to a low, narrow prow,
# and the belly rises to meet it, so the flank reads as a hexagon with a nose.
# In plan the nose is a V (the centre line runs ahead of the corners), so the glacis is
# two facets meeting on a crease, like the reference's (and the Tumbler's) nose.
STATIONS = [  # y, width scale, top z, bottom z, vee (how far the centre line leads)
    (-2.45, 0.58, -0.38, -0.98, 0.34),   # prow, low, near the belly
    (-1.15, 1.0, 1.2, -1.2, 0.14),       # roof front edge / glacis top
    (0.0, 1.0, 1.2, -1.2, 0.0),          # panel seams
    (1.0, 1.0, 1.2, -1.2, 0.0),
    (1.75, 1.0, 1.2, -1.2, 0.0),
    (2.15, 0.78, 1.04, -0.96, -0.1),     # tail facets
]
bm = bmesh.new()
rings = []
for y, sx, top, bot, vee in STATIONS:
    rings.append([bm.verts.new((x * sx, y - vee * (1 - abs(x) / 1.35), bot + (z + 1.2) / 2.4 * (top - bot)))
                  for x, z in PROFILE])
n = len(PROFILE)
for a, b in zip(rings, rings[1:]):
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
for ring, push in ((rings[0], -0.1), (rings[-1], 0.05)):     # pointed caps (fans)
    c = sum((v.co for v in ring), Vector()) / n + Vector((0, push, 0))
    cv = bm.verts.new(c)
    for i in range(n):
        bm.faces.new((ring[i], ring[(i + 1) % n], cv))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
# split the quads that the V nose bent out of plane, so every facet is flat
warped = []
for f in bm.faces:
    if len(f.verts) == 4:
        nrm = f.normal; c = f.calc_center_median()
        if max(abs((v.co - c).dot(nrm)) for v in f.verts) > 0.004:
            warped.append(f)
bmesh.ops.triangulate(bm, faces=warped, quad_method='SHORT_EDGE')
bmesh.ops.dissolve_limit(bm, angle_limit=R(0.5), verts=bm.verts, edges=bm.edges)
def _concave(f):
    nrm = f.normal; vs = [v.co for v in f.verts]; k = len(vs)
    return any((vs[(i + 1) % k] - vs[i]).cross(vs[(i + 2) % k] - vs[(i + 1) % k]).dot(nrm) < -1e-6
               for i in range(k))
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3 and _concave(f)])
bm.edges.ensure_lookup_table()
sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle() > R(12)]
bmesh.ops.bevel(bm, geom=sharp, offset=0.03, offset_type='OFFSET', segments=1, profile=0.5,
                affect='EDGES', clamp_overlap=True)

# ARMOUR SKIN: every facet is cut by a few random, mostly diagonal lines into irregular
# slabs; each slab sits proud of the hull with a dark gap, some overlap their neighbours
# one layer up, a few are creased. Bolts only near some corners.
skin = Slabs(11)
srng = random.Random(5)
for f in list(bm.faces):
    if f.calc_area() < 0.1:
        continue
    nrm = f.normal.copy(); c = f.calc_center_median()
    edges = [(v.co, w.co) for v, w in zip(f.verts, list(f.verts[1:]) + [f.verts[0]])]
    p, q = max(edges, key=lambda e: (e[1] - e[0]).length)
    X = (q - p); X = (X - nrm * X.dot(nrm)).normalized(); Y = nrm.cross(X)
    poly = [((v.co - c).dot(X), (v.co - c).dot(Y)) for v in f.verts]
    if _area2(poly) < 0:
        poly = poly[::-1]
    side = abs(nrm.x) > 0.95 and abs(nrm.z) < 0.2        # the flank that carries the stencil
    pieces = []
    def cut(pl, depth):
        ar = abs(_area2(pl))
        if depth < 4 and ar > srng.uniform(0.35, 0.75):
            xs = [pt[0] for pt in pl]; ys = [pt[1] for pt in pl]
            cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
            ang = (0 if max(xs) - min(xs) > max(ys) - min(ys) else math.pi / 2) + srng.uniform(-0.65, 0.65)
            a, b = math.cos(ang), math.sin(ang)
            cc = -(a * (cx + srng.uniform(-0.15, 0.15)) + b * (cy + srng.uniform(-0.15, 0.15)))
            l, r = _clip_half(pl, a, b, cc), _clip_half(pl, -a, -b, -cc)
            if len(l) >= 3 and len(r) >= 3 and min(abs(_area2(l)), abs(_area2(r))) > 0.05:
                cut(l, depth + 1); cut(r, depth + 1); return
        pieces.append(pl)
    cut(poly, 0)
    for pl in pieces:
        top = (not side) and srng.random() < 0.3
        sh = _offset_poly(pl, -0.035 if top else 0.022)
        if not sh:
            continue
        cx = sum(pt[0] for pt in sh) / len(sh); cy = sum(pt[1] for pt in sh) / len(sh)
        local = [(x - cx, y - cy) for x, y in sh]
        ang = srng.uniform(-0.4, 0.4)                    # crease direction per slab
        ca, sa = math.cos(ang), math.sin(ang)
        local = [(x * ca - y * sa, x * sa + y * ca) for x, y in local]
        lift = 0.06 if top else 0.018
        ctr = c + X * cx + Y * cy + nrm * (lift + 0.045)
        xd = X * ca - Y * sa
        m = frame(ctr, xd, nrm)
        if not side:
            m = m @ Matrix.Rotation(srng.uniform(-0.02, 0.02), 4, 'X') @ Matrix.Rotation(srng.uniform(-0.02, 0.02), 4, 'Y')
        fold = 0.0 if side else srng.choice((0.0, 0.0, 0.012, 0.022))
        _plate(skin.bm, skin.bmr, local, m, 0.045, fold, srng,
               0 if srng.random() < 0.62 else 1, srng.choice((2, 3, 4, 4, 5)) if not side else srng.choice((0, 2)))
hull = make_obj('HULL | crew body', bm, [M['gun']], chassis)
hull.modifiers.new('normals', 'WEIGHTED_NORMAL').keep_sharp = True
skin.build('HULL | armour slabs', chassis)

# lower chamfer applique slabs (the layered plates above the hips)
lc_n = Vector((0.862, 0, -0.507))
for s in (-1, 1):
    side = 'L' if s < 0 else 'R'
    for k, y in enumerate((-1.05, 0.05, 1.05)):
        shard('HULL %s | lower applique %d' % (side, k), chassis, 0.95, 0.72, M['armor2'],
              Vector((s * 1.14, y, -0.8)) + Vector((s * lc_n.x, 0, lc_n.z)) * 0.1, (0, 1, 0),
              (s * lc_n.x, 0, lc_n.z), fold=0.03, thick=0.05, seed=31 + k + (s > 0) * 7)

# engine deck slats at the rear of the roof
for i in range(6):
    box('HULL | engine deck slat %d' % i, (1.1, 0.07, 0.05), (0, 1.0 + i * 0.12, 1.21),
        M['gun'], chassis, bevel=0.01)

# optics: big front window and one window per side on the upper strip
def viewport(name, loc, rot, w=0.5, h=0.2):
    hood = box(name + ' hood', (w + 0.16, 0.14, h + 0.12), loc, M['gun'], chassis, rot=rot, bevel=0.03)
    box(name + ' glass', (w, 0.04, h), (0, -0.06, -0.005), M['glass'], hood, bevel=0.01)
    box(name + ' visor lip', (w + 0.24, 0.22, 0.035), (0, -0.05, h / 2 + 0.07), M['gun'], hood, bevel=0.008)
    return hood

GLACIS = math.atan2(1.58, 1.3)              # glacis angle from the horizontal
gl_n = Vector((0, -math.sin(GLACIS), math.cos(GLACIS)))
viewport('OPTIC | front window', Vector((0, -1.6, 0.72)) + gl_n * 0.2, (-(math.pi / 2 - GLACIS), 0, 0),
         w=0.62, h=0.22)
uc_tilt = math.atan2(0.55, 0.48)            # upper strip normal elevation
for s in (-1, 1):
    side = 'L' if s < 0 else 'R'
    viewport('OPTIC %s | side window' % side, (s * 1.15, -0.85, 1.04), (-uc_tilt, 0, s * R(90)),
             w=0.5, h=0.18)

# stencil, large, on the side panel (right in the picture; mirrored on the left)
for s in (-1, 1):
    side = 'R' if s > 0 else 'L'
    rot = (R(90), 0, R(90) * s)
    text('MARKING %s | IRON REQUIEM' % side, '"IRON REQUIEM"', 0.27, (s * 1.42, 0.3, 0.47),
         rot, M['paint'], chassis)
    text('MARKING %s | UNIT-06' % side, 'UNIT-06 // FIRE TEAM', 0.18, (s * 1.42, 0.3, 0.2),
         rot, M['paint'], chassis)

# spoked drum at the rear of each flank, below the engines
for s in (-1, 1):
    side = 'L' if s < 0 else 'R'
    drum = cyl('HULL %s | drum housing' % side, 0.46, 0.18, (s * 1.43, 0.95, -0.36), M['gun'], chassis,
               rot=(0, R(90), 0), bevel=0.03)
    cyl('HULL %s | drum face' % side, 0.39, 0.04, (0, 0, s * 0.09), M['black'], drum, seg=32)
    bm = bmesh.new()
    for i in range(8):
        a = 2 * math.pi * i / 8
        bm_box(bm, (0.36, 0.06, 0.06), (0.19 * math.cos(a), 0.19 * math.sin(a), s * 0.11), (0, 0, a))
    bm_cyl(bm, 0.1, 0.1, (0, 0, s * 0.12), seg=20)
    make_obj('HULL %s | drum spokes' % side, bm, M['steel'], drum, bevel=0.01)
    tube('HULL %s | drum rim' % side, [(0.38 * math.cos(a), 0.38 * math.sin(a), s * 0.11)
                                      for a in [2 * math.pi * i / 40 for i in range(40)]],
         0.035, M['gun'], drum, closed=True)

# hand rails: roof edges, front edges (top to bottom), U handles at the front corners
for s in (-1, 1):
    side = 'L' if s < 0 else 'R'
    tube('RAIL %s | roof rail' % side, rounded_path(
        [(s * 0.6, -1.92, 1.12), (s * 0.78, -1.65, 1.44), (s * 0.78, 1.3, 1.44), (s * 0.6, 1.6, 1.15)],
        r=0.15), 0.04, M['gun'], chassis)
    for y in (-1.0, 0.2, 1.0):
        cyl('RAIL %s | post' % side, 0.035, 0.24, (s * 0.78, y, 1.32), M['gun'], chassis, seg=12)
    # long rail down the glacis edge to the prow, like the reference
    tube('RAIL %s | glacis edge rail' % side, rounded_path(
        [(s * 0.62, -0.95, 1.36), (s * 0.95, -1.12, 1.3), (s * 0.66, -2.42, -0.2), (s * 0.66, -2.58, -0.55),
         (s * 0.55, -2.5, -0.9)], r=0.14), 0.042, M['gun'], chassis)
    for p in ((s * 0.86, -1.6, 0.72), (s * 0.74, -2.15, 0.08)):
        box('RAIL %s | bracket' % side, (0.09, 0.16, 0.09), p, M['gun'], chassis, bevel=0.01)
    tube('RAIL %s | prow U handle' % side, rounded_path(
        [(s * 0.2, -2.42, -0.8), (s * 0.2, -2.62, -0.8), (s * 0.48, -2.62, -0.8), (s * 0.48, -2.42, -0.8)],
        r=0.06), 0.032, M['steel'], chassis)
for x in (-0.3, 0.3):
    cyl('HULL | tow hook', 0.07, 0.25, (x, -2.4, -0.98), M['steel'], chassis, rot=(0, R(90), 0), seg=16)

# ---------------------------------------------------------------- turret
tur = empty('TURRET | yaw pivot', chassis, (0, -0.3, 1.2))
cyl('TURRET | bearing ring', 0.68, 0.14, (0, 0, 0.07), M['gun'], tur, bevel=0.02)
bm = bmesh.new()
tp = [(-0.42, 0.0), (0.42, 0.0), (0.55, 0.1), (0.55, 0.42), (0.36, 0.55), (-0.36, 0.55),
      (-0.55, 0.42), (-0.55, 0.1)]
TS = 1.15
r0 = [bm.verts.new((x * 0.85 * TS, -0.72 * TS, z * 0.85 * TS)) for x, z in tp]
r1 = [bm.verts.new((x * TS, -0.45 * TS, z * TS)) for x, z in tp]
r2 = [bm.verts.new((x * TS, 0.7 * TS, z * TS)) for x, z in tp]
for a, b in ((r0, r1), (r1, r2)):
    for i in range(len(tp)):
        bm.faces.new((a[i], a[(i + 1) % len(tp)], b[(i + 1) % len(tp)], b[i]))
bm.faces.new(list(reversed(r0))); bm.faces.new(r2)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
make_obj('TURRET | armoured housing', bm, M['armor'], tur, (0, 0, 0.12), bevel=0.04, segs=3)
box('TURRET | top hatch', (0.5, 0.55, 0.06), (-0.2, 0.15, 0.78), M['armor2'], tur, bevel=0.02, rivets=True)
for s in (-1, 1):
    box('TURRET | cheek plate', (0.05, 1.0, 0.36), (s * 0.65, 0.05, 0.44), M['armor2'], tur,
        bevel=0.015, rivets=True, rivet_face=('+x' if s > 0 else '-x'))
gun = empty('CANNON | elevation pivot', tur, (0, -0.8, 0.42), (R(-6), 0, 0))
box('CANNON | mantlet', (0.6, 0.35, 0.48), (0, -0.05, 0), M['gun'], gun, bevel=0.05, rivets=True,
    rivet_face='-y')
cyl('CANNON | barrel', 0.09, 2.0, (0, -1.2, 0), M['steel'], gun, rot=(R(90), 0, 0), bevel=0.01)
cyl('CANNON | thermal sleeve', 0.13, 0.8, (0, -0.55, 0), M['gun'], gun, rot=(R(90), 0, 0), bevel=0.015)
cyl('CANNON | fume extractor', 0.15, 0.35, (0, -1.3, 0), M['gun'], gun, rot=(R(90), 0, 0), bevel=0.02)
mb = box('CANNON | muzzle brake', (0.3, 0.45, 0.24), (0, -2.32, 0), M['gun'], gun, bevel=0.03)
for k, y in enumerate((-0.1, 0.08)):
    box('CANNON | brake port %d' % k, (0.34, 0.08, 0.12), (0, y, 0), M['black'], mb, bevel=0.0)
cyl('CANNON | coax gun', 0.035, 0.55, (0.24, -0.38, 0.12), M['gun'], gun, rot=(R(90), 0, 0), seg=12)
box('TURRET | sight box', (0.22, 0.32, 0.2), (-0.4, -0.55, 0.74), M['gun'], tur, bevel=0.02)
box('TURRET | sight glass', (0.15, 0.02, 0.1), (-0.4, -0.72, 0.74), M['glass'], tur, bevel=0.0)

def rocket_pod(name, parent, loc, cols, rows, size, red=False, rot=(0, 0, 0), brace=0):
    pod = box(name, size, loc, M['armor2'], parent, rot=rot, bevel=0.035, rivets=True,
              rivet_face='+z', spacing=0.3)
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
                bm_ball(bm_r, rad * 0.8, (x, face - 0.04, z), seg=12)
    make_obj(name + ' launch tubes', bm_t, M['gun'], pod, bevel=0.008)
    make_obj(name + ' tube bores', bm_i, M['black'], pod)
    if red:
        make_obj(name + ' warheads', bm_r, M['red'], pod)
    if brace:  # X brace straps on the outer side face
        diag = math.atan2(size[2], size[1])
        for sgn in (-1, 1):
            box(name + ' brace', (0.03, math.hypot(size[1], size[2]) * 0.92, 0.06),
                (brace * (size[0] / 2 + 0.015), 0, 0), M['gun'], pod, rot=(sgn * diag, 0, 0), bevel=0.008)
        box(name + ' side frame', (0.02, size[1] * 0.95, size[2] * 0.95), (brace * (size[0] / 2 + 0.005), 0, 0),
            M['armor'], pod, bevel=0.01)
    return pod

rocket_pod('WEAPON | turret rocket pod', tur, (0.34, 0.45, 1.2), 2, 2, (1.0, 1.15, 0.74), red=True,
           rot=(R(-6), 0, R(-8)))
box('WEAPON | turret pod mount', (0.24, 0.3, 0.36), (0.34, 0.55, 0.78), M['gun'], tur, bevel=0.02)
# asymmetric shoulder pods: left one forward, right one aft beside the engines (as in the picture)
for s, y in ((-1, -1.1), (1, 0.55)):
    side = 'L' if s < 0 else 'R'
    box('WEAPON %s | pod pylon' % side, (0.4, 0.5, 0.3), (s * 1.42, y, 1.2), M['gun'], chassis, bevel=0.03)
    rocket_pod('WEAPON %s | shoulder rocket pod' % side, chassis, (s * 1.84, y, 1.4), 2, 3,
               (0.8, 0.9, 0.95), brace=s)
cyl('COMMS | antenna mast A', 0.018, 1.6, (-0.45, 0.6, 1.75), M['gun'], tur, seg=8)
cyl('COMMS | antenna mast B', 0.014, 1.1, (-0.62, 1.7, 1.75), M['gun'], chassis, seg=8)
ball('COMMS | antenna tip', 0.035, (-0.45, 0.6, 2.55), M['orange'], tur, seg=10)

# ---------------------------------------------------------------- rear engines (both flanks)
for s in (-1, 1):
    side = 'L' if s < 0 else 'R'
    for k, z in enumerate((0.8, -0.05)):
        eng = cyl('ENGINE %s%d | nacelle' % (side, k), 0.42, 1.3, (s * 1.86, 1.95, z), M['gun'],
                  chassis, rot=(R(90), 0, 0), bevel=0.03)
        cyl('ENGINE %s%d | front cowl' % (side, k), 0.45, 0.25, (0, 0, 0.6), M['armor'], eng, bevel=0.03)
        for j, zz in enumerate((-0.15, 0.25)):
            cyl('ENGINE %s%d | band %d' % (side, k, j), 0.435, 0.07, (0, 0, zz), M['steel'], eng, bevel=0.01)
        cyl('ENGINE %s%d | nozzle' % (side, k), 0.41, 0.3, (0, 0, -0.78), M['gun'], eng,
            radius2=0.36, bevel=0.015)
        cyl('ENGINE %s%d | nozzle heat' % (side, k), 0.3, 0.05, (0, 0, -0.92), M['glow'], eng)
        tube('ENGINE %s%d | glowing rim' % (side, k), [(0.385 * math.cos(a), 0.385 * math.sin(a), -0.94)
             for a in [2 * math.pi * i / 40 for i in range(40)]], 0.025, M['glow'], eng, closed=True)
    box('ENGINE %s | mount plate' % side, (0.2, 1.2, 1.4), (s * 1.45, 1.85, 0.38), M['armor2'],
        chassis, bevel=0.03, rivets=True, rivet_face=('+x' if s > 0 else '-x'))
    tube('ENGINE %s | fuel line' % side,
         rounded_path([(s * 1.4, 0.95, 0.3), (s * 1.55, 1.05, 0.3), (s * 1.55, 1.15, 0.6)], 0.08),
         0.035, M['steel'], chassis)

# ---------------------------------------------------------------- legs
# Reference: hip under the lower chamfer -> short thigh rising to a HIGH knee (~2.0 m) ->
# big pauldron on the shin -> vertical boot skirt -> segmented wheel that turns into a claw.
L1, L2 = 2.1, 1.0                  # femur, tibia: long arched femur, low knee, near-vertical boot
HIP_OFFSET = (1.02, 1.45, -0.85)
ANKLE_TO_WHEEL = 0.38
N_SHOES = 20
SHOE_RM = 0.42                     # wheel radius at the shoe centres
SHOE_H, TOOTH_H = 0.17, 0.08
CIRCLE_CENTER_Z = SHOE_RM + SHOE_H / 2 + TOOTH_H

def _teardrop(rm, rc_ratio=0.8, tip_extra=0.26):
    """Pointed-down drop with the same perimeter as the wheel circle, so the
    segments only shift: no gaps, no overlap."""
    P = 2 * math.pi * rm; rc = rc_ratio * rm; zt = -(rm + tip_extra)
    per = lambda zc: (2 * rc * (math.pi - math.acos(rc / (zc - zt))) + 2 * math.sqrt((zc - zt) ** 2 - rc * rc))
    lo, hi = zt + rc + 1e-5, rm * 3
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if per(mid) < P else (lo, mid)
    zc = (lo + hi) / 2
    g = math.acos(rc / (zc - zt))
    return dict(P=P, rc=rc, zc=zc, zt=zt, g=g, A=rc * (math.pi - g), Ll=math.sqrt((zc - zt) ** 2 - rc * rc))

TD = _teardrop(SHOE_RM)

def shoe_circle(i):
    a = 2 * math.pi * i / N_SHOES
    return Vector((0, -SHOE_RM * math.sin(a), SHOE_RM * math.cos(a))), a

def shoe_drop(i):
    s = TD['P'] * i / N_SHOES
    rc, zc, zt, g, A, Ll = TD['rc'], TD['zc'], TD['zt'], TD['g'], TD['A'], TD['Ll']
    arc = lambda a: Vector((0, -rc * math.sin(a), zc + rc * math.cos(a)))
    tip = Vector((0, 0, zt))
    if s <= A:
        a = s / rc; return arc(a), a
    if s <= A + Ll:
        u = (s - A) / Ll; t1 = arc(math.pi - g)
        return t1.lerp(tip, u), math.pi - g + g * smooth((u - 0.7) / 0.3)
    if s <= A + 2 * Ll:
        u = (s - A - Ll) / Ll; t2 = arc(math.pi + g)
        return tip.lerp(t2, u), math.pi + g - g * smooth((0.3 - u) / 0.3)
    a = math.pi + g + (s - A - 2 * Ll) / rc
    return arc(a), a

def smooth(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)

# Other walker feet. Each is a closed outline in the wheel plane (y forward is -Y, z up),
# listed from the top, down the front, along the bottom and up the back, with a corner
# radius per point. The outline is scaled so its length equals the wheel's, so the same
# segments only shift into it: no extra parts, nothing to snap off, any segment replaceable.
FOOT_SHAPES = {
    'anchor':  ([(0, 0.42), (-0.32, 0.3), (-0.52, -0.7), (0, -0.2), (0.48, -0.68), (0.32, 0.3)],
                [0.25, 0.2, 0.02, 0.18, 0.02, 0.2]),
    'stomper': ([(0, 0.34), (-0.42, 0.18), (-0.56, -0.42), (0.56, -0.42), (0.42, 0.18)],
                [0.25, 0.2, 0.1, 0.1, 0.2]),
    'pick':    ([(0, 0.3), (-0.26, 0.12), (0, -1.0), (0.26, 0.12)],
                [0.2, 0.18, 0.015, 0.18]),
    'hook':    ([(0, 0.4), (-0.34, 0.22), (-0.78, -0.66), (-0.2, -0.3), (0.34, -0.5), (0.38, 0.16)],
                [0.25, 0.22, 0.015, 0.14, 0.08, 0.2]),
}

def _outline(pts, radii, n=14):
    """Rounded polygon, sampled densely, in the given order."""
    out = []
    k = len(pts)
    for i in range(k):
        p0, p1, p2 = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % k])
        d1, d2 = (p0 - p1), (p2 - p1)
        t = min(radii[i] / max(math.tan(d1.angle(d2) / 2), 1e-3), 0.45 * d1.length, 0.45 * d2.length)
        a, b = p1 + d1.normalized() * t, p1 + d2.normalized() * t
        out += [a * (1 - u) ** 2 + p1 * 2 * u * (1 - u) + b * u * u for u in (j / n for j in range(n + 1))]
    return out

def _shape_layout(pts, radii):
    """Shoe positions/angles along an outline of the same length as the wheel."""
    c = _outline(pts, radii)
    i0 = max(range(len(c)), key=lambda i: c[i].y - 10 * abs(c[i].x))   # top centre
    c = c[i0:] + c[:i0] + [c[i0]]
    seg = [(b - a).length for a, b in zip(c, c[1:])]
    k = 2 * math.pi * SHOE_RM / sum(seg)
    c = [p * k for p in c]; seg = [l * k for l in seg]
    out, acc, j = [], 0.0, 0
    for i in range(N_SHOES):
        s = 2 * math.pi * SHOE_RM * i / N_SHOES
        while j < len(seg) - 1 and acc + seg[j] < s:
            acc += seg[j]; j += 1
        u = (s - acc) / max(seg[j], 1e-9)
        p = c[j].lerp(c[j + 1], u)
        t = (c[min(j + 2, len(c) - 1)] - c[max(j - 1, 0)]).normalized()
        nrm = Vector((t.y, -t.x))                       # outward (outline runs counter-clockwise)
        a = math.atan2(-nrm.x, nrm.y)
        ac = 2 * math.pi * i / N_SHOES
        a += 2 * math.pi * round((ac - a) / (2 * math.pi))
        out.append((Vector((0, p.x, p.y)), a))
    return out

if FOOT_STYLE in FOOT_SHAPES:
    WALK = _shape_layout(*FOOT_SHAPES[FOOT_STYLE])
else:
    WALK = [shoe_drop(i) for i in range(N_SHOES)]
def shoe_walk(i):
    return WALK[i]
WALKER_CENTER_Z = -min(p.z for p, _ in WALK) + SHOE_H / 2 + TOOTH_H
# hub radius in walker mode: shrink it so it stays inside the shoes of the new outline
HUB_WALK = 1.0 if FOOT_STYLE not in FOOT_SHAPES else max(0.4, min(1.0, (min(
    p.length for p, _ in WALK) - SHOE_H / 2 - 0.04) / 0.3))

# chassis heights + foot targets (ankle position, world) for both modes
CHASSIS_Z = {'wheel': 0.85 + HULL_H / 2, 'walker': 1.3 + HULL_H / 2}
FOOT = {'wheel': {-1: (2.9, 2.6), 1: (2.8, 2.8)}, 'walker': {-1: (3.0, 2.55), 1: (2.85, 2.75)}}
ANKLE_ZS = {'wheel': CIRCLE_CENTER_Z + ANKLE_TO_WHEEL, 'walker': WALKER_CENTER_Z + ANKLE_TO_WHEEL}


def lerp(a, b, t): return a + (b - a) * t

def build_leg(tag, sx, sy):
    seed = (sx > 0) * 2 + (sy > 0)
    hip_local = Vector((sx * HIP_OFFSET[0], sy * HIP_OFFSET[1], HIP_OFFSET[2]))
    box('LEG %s | hip bracket' % tag, (0.5, 0.75, 0.55), hip_local + Vector((-sx * 0.05, 0, 0.12)),
        M['gun'], chassis, bevel=0.04)
    hip = empty('LEG %s | hip yaw' % tag, chassis, hip_local)
    hd = cyl('LEG %s | hip drum' % tag, 0.34, 0.8, (0, 0, 0), M['gun'], hip, rot=(R(90), 0, 0), bevel=0.03)
    for s in (-1, 1):
        cyl('LEG %s | hip cap' % tag, 0.24, 0.08, (0, 0, s * 0.43), M['steel'], hd, bevel=0.02)
        cyl('LEG %s | hip bolt' % tag, 0.08, 0.05, (0, 0, s * 0.48), M['rivet'], hd, seg=12)

    # FEMUR: a dark box-beam frame with its ram, roofed by big creased slabs (a peaked
    # carapace) and side slabs that hang over it, overlapping like slate.
    thigh = empty('LEG %s | thigh pitch' % tag, hip)
    box('LEG %s | femur frame' % tag, (L1 - 0.5, 0.34, 0.3), (L1 / 2, 0, 0), M['gun'], thigh, bevel=0.03)
    for x in (0.55, 1.05, 1.55):
        box('LEG %s | femur rib' % tag, (0.06, 0.42, 0.38), (x, 0, 0), M['gun'], thigh, bevel=0.01)
    cyl('LEG %s | femur ram cylinder' % tag, 0.085, 0.75, (0.6, 0, -0.33), M['gun'], thigh, rot=(0, R(90), 0), seg=16)
    cyl('LEG %s | femur ram rod' % tag, 0.045, 0.75, (1.25, 0, -0.33), M['steel'], thigh, rot=(0, R(90), 0), seg=12)
    tube('LEG %s | femur hose' % tag, rounded_path([(0.1, 0.2, -0.2), (0.8, 0.27, -0.4), (1.7, 0.22, -0.25)], 0.15),
         0.028, M['black'], thigh)
    fa = Slabs(100 + seed)
    fa.row((0.25, 0, 0.27), (1, 0, -0.04), (0.04, 0, 1), 1.1, 0.8, 2, fold=0.12, taper=-0.12, over='end')
    for sg in (-1, 1):
        fa.row((0.2, sg * 0.3, 0.02), (1, 0, 0), (0, sg, 0.45), 1.6, 0.52, 3, fold=0.05, thick=0.05,
               taper=-0.2, lift=0.03, over='end')
    fa.build('LEG %s | femur armour' % tag, thigh)
    shard('LEG %s | femur carapace' % tag, thigh, 0.95, 0.95, M['armor'], (1.5, 0, 0.36),
          (1, 0, -0.12), (0.12, 0, 1), fold=0.15, thick=0.065, taper=-0.12, seed=200 + seed, bolts=5)

    # KNEE: the drum with its caps, under a big angled cop
    knee = empty('LEG %s | knee pitch' % tag, thigh, (L1, 0, 0))
    kd = cyl('LEG %s | knee drum' % tag, 0.32, 0.9, (0, 0, 0), M['gun'], knee, rot=(R(90), 0, 0), bevel=0.03)
    for s in (-1, 1):
        cyl('LEG %s | knee cap' % tag, 0.25, 0.1, (0, 0, s * 0.48), M['steel'], kd, bevel=0.02)
        cyl('LEG %s | knee bolt' % tag, 0.09, 0.06, (0, 0, s * 0.55), M['rivet'], kd, seg=12)
        cyl('LEG %s | knee disc' % tag, 0.16, 0.05, (0, 0, s * 0.58), M['gun'], kd, seg=20)

    # TIBIA: a near-vertical pillar that flares into a boot. Dark frame + ram inside,
    # an upper ring of slabs, and a lower ring (the hood) that hangs over the claw and
    # telescopes up the shin in wheel mode.
    box('LEG %s | tibia frame' % tag, (L2 - 0.3, 0.4, 0.38), (L2 / 2 + 0.05, 0, 0), M['gun'], knee, bevel=0.03)
    cyl('LEG %s | tibia ram cylinder' % tag, 0.085, 0.6, (0.45, 0, -0.32), M['gun'], knee, rot=(0, R(90), 0), seg=16)
    cyl('LEG %s | tibia ram rod' % tag, 0.05, 0.5, (0.95, 0, -0.32), M['steel'], knee, rot=(0, R(90), 0), seg=12)
    tube('LEG %s | tibia hose' % tag,
         rounded_path([(-0.2, 0.32, -0.1), (0.3, 0.38, -0.3), (1.0, 0.36, -0.28)], 0.12), 0.03, M['black'], knee)
    ta = Slabs(300 + seed)
    # knee cop: two wide creased slabs over the joint, angled up toward the femur
    ta.add((-0.1, 0, 0.38), (1, 0, -0.45), (0.45, 0, 1), 0.7, 0.98, fold=0.14, thick=0.065, taper=0.2, bolts=4)
    ta.add((0.22, 0, 0.38), (1, 0, -0.1), (0.1, 0, 1), 0.6, 0.9, fold=0.12, thick=0.06, taper=0.1, bolts=3)
    F = 0.16                                    # flare toward the foot
    ta.row((0.35, 0, 0.3), (1, 0, F), (-F, 0, 1), 0.55, 0.8, 1, fold=0.1, taper=-0.15)
    for sg in (-1, 1):
        ta.row((0.15, sg * 0.31, 0.02), (1, sg * F, 0), (0, sg, 0.1), 0.7, 0.62, 2, fold=0.06,
               thick=0.05, taper=-0.18, lift=0.03)
    ta.row((0.2, 0, -0.29), (1, 0, -F * 0.6), (0, 0, -1), 0.6, 0.55, 1, fold=0.05, thick=0.05, taper=-0.1)
    ta.build('LEG %s | tibia armour' % tag, knee)

    hood = empty('FOOT %s | hood slide' % tag, knee, size=0.15)
    ha = Slabs(400 + seed)
    ha.row((L2 - 0.62, 0, 0.47), (1, 0, F), (-F, 0, 1), 1.25, 1.0, 3, fold=0.13, thick=0.06, taper=-0.15)
    for sg in (-1, 1):
        ha.row((L2 - 0.65, sg * 0.52, 0.05), (1, sg * F, 0), (0, sg, 0.12), 1.0, 0.85, 2, fold=0.07,
               thick=0.055, taper=-0.2, lift=0.035)
        # claw guards: lower slabs that wrap the sides of the claw, tapering to a point
        ha.add((L2 + 0.42, sg * 0.62, 0.08), (1, sg * 0.05, 0), (0, sg, 0.05), 0.55, 0.8, fold=0.06,
               thick=0.05, taper=0.35, bolts=3, roll=0.05)
    ha.row((L2 - 0.55, 0, -0.45), (1, 0, -F * 0.6), (0, 0, -1), 0.9, 0.75, 2, fold=0.06, thick=0.05,
           taper=-0.15)
    ha.build('FOOT %s | hood armour' % tag, hood)
    box('FOOT %s | lock pin' % tag, (0.12, 0.12, 0.06), (L2 + 0.05, 0.3, 0.66), M['orange'], hood, bevel=0.01)

    ankle = empty('LEG %s | ankle pitch' % tag, knee, (L2, 0, 0))
    foot = empty('FOOT %s | upright' % tag, ankle)
    ball('FOOT %s | ankle ball' % tag, 0.27, (0, 0, 0), M['steel'], foot)
    for s in (-1, 1):
        box('FOOT %s | yoke arm' % tag, (0.07, 0.36, ANKLE_TO_WHEEL + 0.1),
            (s * 0.44, 0, -ANKLE_TO_WHEEL / 2 - 0.05), M['gun'], foot, bevel=0.02)
    box('FOOT %s | yoke bridge' % tag, (0.95, 0.36, 0.1), (0, 0, -0.18), M['gun'], foot, bevel=0.02)

    # segmented wheel: hub + 20 separate shoes, each with a chisel tooth (the claw)
    wheel = empty('WHEEL %s | spin' % tag, foot, (0, 0, -ANKLE_TO_WHEEL))
    hub = cyl('WHEEL %s | hub' % tag, 0.3, 0.62, (0, 0, 0), M['gun'], wheel, rot=(0, R(90), 0), bevel=0.03)
    for s in (-1, 1):
        cyl('WHEEL %s | hub cap' % tag, 0.18, 0.08, (0, 0, s * 0.33), M['steel'], hub, bevel=0.015)
    shoes = []
    for i in range(N_SHOES):
        bm = bmesh.new()
        bm_box(bm, (0.62, 0.15, SHOE_H), (0, 0, 0))
        for x in (-0.33, 0.33):
            bm_box(bm, (0.04, 0.12, 0.12), (x, 0, -0.02), mat_index=1)
        v = bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.1, radius2=0.015, depth=TOOTH_H)['verts']
        bmesh.ops.transform(bm, matrix=Matrix.Translation((0, 0, SHOE_H / 2 + TOOTH_H / 2)) @
                            Matrix.Rotation(R(45), 4, 'Z') @ Matrix.Diagonal((2.4, 0.9, 1, 1)), verts=v)
        for f in {f for vv in v for f in vv.link_faces}:
            f.material_index = 1
        shoes.append(make_obj('WHEEL %s | segment %02d' % (tag, i), bm, [M['tread'], M['steel']], wheel, bevel=0.012))
    wheel.driver_add('rotation_euler', 0).driver.expression = '-0.785398*min(frame,24)'  # 3 full turns
    return dict(hip=hip, thigh=thigh, knee=knee, ankle=ankle, foot=foot, shoes=shoes, hood=hood, hub=hub,
                hip_local=hip_local, sx=sx, sy=sy)

legs = [build_leg(('L' if sx < 0 else 'R') + ('_F' if sy < 0 else '_R'), sx, sy)
        for sx in (-1, 1) for sy in (-1, 1)]

# ---------------------------------------------------------------- IK pose + animation
def pose(t):
    """t=0 wheel mode, t=1 walker mode. Sets every rig transform."""
    cz = lerp(CHASSIS_Z['wheel'], CHASSIS_Z['walker'], t)
    chassis.location = (0, 0, cz)
    ankle_z = lerp(ANKLE_ZS['wheel'], ANKLE_ZS['walker'], t)
    for lg in legs:
        fw, fk = FOOT['wheel'][lg['sy']], FOOT['walker'][lg['sy']]      # front / rear feet differ
        fx = lerp(fw[0], fk[0], t) * lg['sx']
        fy = lerp(fw[1], fk[1], t) * lg['sy']
        hip = lg['hip_local'] + Vector((0, 0, cz))
        dx, dy = fx - hip.x, fy - hip.y
        d = math.hypot(dx, dy); h = hip.z - ankle_z
        D = min(math.hypot(d, h), L1 + L2 - 1e-3)
        phi = math.atan2(h, d)
        alpha = math.acos(max(-1, min(1, (L1 * L1 + D * D - L2 * L2) / (2 * L1 * D))))
        beta = math.acos(max(-1, min(1, (L1 * L1 + L2 * L2 - D * D) / (2 * L1 * L2))))
        a1 = phi - alpha            # thigh pitch (positive = down), knee bends up
        a2 = math.pi - beta
        yaw = math.atan2(dy, dx)
        lg['hip'].rotation_euler = (0, 0, yaw)
        lg['thigh'].rotation_euler = (0, a1, 0)
        lg['knee'].rotation_euler = (0, a2, 0)
        lg['ankle'].rotation_euler = (0, -(a1 + a2), 0)
        lg['foot'].rotation_euler = (0, 0, -yaw)
        # wheel segments: circle -> pointed drop (claw). Same perimeter, they only shift.
        for i, sh in enumerate(lg['shoes']):
            (pc, ac), (pd, ad) = shoe_circle(i), shoe_walk(i)
            sh.location = pc.lerp(pd, t)
            sh.rotation_euler = (lerp(ac, ad, t), 0, 0)
        lg['hood'].location = (lerp(-0.35, 0.0, t), 0, 0)
        hs = lerp(1.0, HUB_WALK, t)                            # hub draws in to clear the new outline
        lg['hub'].scale = (hs, hs, 1.0)     # hood telescopes up the shin in wheel mode

def key_all(frame):
    chassis.keyframe_insert('location', frame=frame)
    for lg in legs:
        for k in ('hip', 'thigh', 'knee', 'ankle', 'foot'):
            lg[k].keyframe_insert('rotation_euler', frame=frame)
        for sh in lg['shoes']:
            sh.keyframe_insert('location', frame=frame)
            sh.keyframe_insert('rotation_euler', frame=frame)
        lg['hood'].keyframe_insert('location', frame=frame)
        lg['hub'].keyframe_insert('scale', frame=frame)

for f in (1, 24) + tuple(range(26, 49, 2)) + (72,):
    pose(smooth((f - 24) / 24))
    key_all(f)

# turret slew during the transform for some life
tur.rotation_euler = (0, 0, 0); tur.keyframe_insert('rotation_euler', frame=24)
tur.rotation_euler = (0, 0, R(10)); tur.keyframe_insert('rotation_euler', frame=48)
tur.rotation_euler = (0, 0, R(8)); tur.keyframe_insert('rotation_euler', frame=72)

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
        target = Vector((rng.uniform(-1.4, 1.4), rng.uniform(-2.4, 2.4), rng.uniform(0.6, 4.2)))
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
    # torn-off lower applique hanging from one corner, exposing the frame and cut wiring
    bend('HULL R | lower applique 0', (0.45, 0.33, 0.0), 'Z', R(-20))
    bend('HULL R | lower applique 0', (0.45, 0.33, 0.0), 'X', R(14))
    facet_plate('DAMAGE | exposed frame', chassis, 0.9, 0.68, M['black'], (1.19, -1.05, -0.83),
                (0, 1, 0), (0.862, 0, -0.507), ridge=0.0, thick=0.02, rivets=False, bevel=0.0)
    for k in range(3):
        y0 = -1.35 + 0.22 * k
        tube('DAMAGE | severed cable %d' % k,
             [(1.12, y0, -0.72), (1.25, y0 + 0.05, -0.85), (1.33 + 0.03 * k, y0 + 0.02, -1.05 - 0.1 * k),
              (1.36 + 0.03 * k, y0 + 0.07, -1.25 - 0.12 * k)], 0.018,
             (M['orange'], M['black'], M['weld'])[k], chassis)
    # the femur carapace on the front-right leg knocked loose
    bend('LEG R_F | femur carapace', (-0.5, 0.4, 0.0), 'X', R(-9))
    # bent antennae
    bend('COMMS | antenna mast B', (0, 0, -0.55), 'X', R(38))
    bend('COMMS | antenna mast A', (0, 0, -0.8), 'Y', R(-9))
    # shattered front window
    g = bpy.data.objects.get('OPTIC | front window glass')
    if g:
        g.data.materials[0] = mat_plain('07b | shattered optics', (0.06, 0.07, 0.07), 0.1, 0.6)

    # targeted heavy hits where they read best from the hero camera, then random ones
    for origin, target in (((7, -3, 2.9), (1.35, -0.9, 2.9)),     # right flank near the stencil
                           ((7, -4, 4.0), (1.9, 0.35, 3.3)),      # right shoulder pod
                           ((2, -8, 2.8), (-0.3, -2.1, 2.6)),     # front face
                           ((7, -6, 2.1), (2.1, -2.2, 2.0))):     # front right pauldron
        h = _armour_hit(Vector(origin), Vector(target))
        if h:
            shell_impact(h[2], h[0], h[1], rng.uniform(0.09, 0.13))
    scattered(2, lambda o, l, n: shell_impact(o, l, n, rng.uniform(0.07, 0.1)))
    scattered(9, burst)
    scattered(5, weld_patch)
    print('Battle damage applied.')

# ---------------------------------------------------------------- set dressing
# Ruined industrial yard like the reference: cracked dark ground, debris, steel frames and
# broken concrete behind the machine, layered haze so the background falls off.
env = random.Random(77)

def mat_ground(name):
    m = mat_worn(name, (0.034, 0.032, 0.03), rust=(0.02, 0.018, 0.017), metallic=0.0, rough=0.92,
                 rust_amount=0.6, grime=0.9, bump=0.7, edge=0.0, chips=0.0, dust=0.0)
    nt = m.node_tree; N, L = nt.nodes, nt.links
    bs = next(n for n in N if n.type == 'BSDF_PRINCIPLED')
    src = bs.inputs['Base Color'].links[0].from_socket
    tc = N.new('ShaderNodeTexCoord'); tc.location = (-600, 900)
    vo = N.new('ShaderNodeTexVoronoi'); vo.feature = 'DISTANCE_TO_EDGE'; vo.location = (-400, 900)
    vo.inputs['Scale'].default_value = 0.9
    nz = N.new('ShaderNodeTexNoise'); nz.location = (-600, 700); nz.inputs['Scale'].default_value = 3
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    add = N.new('ShaderNodeVectorMath'); add.operation = 'ADD'; add.location = (-500, 800)
    L.new(tc.outputs['Object'], add.inputs[0]); L.new(nz.outputs['Color'], add.inputs[1])
    L.new(add.outputs[0], vo.inputs['Vector'])
    cr = N.new('ShaderNodeMapRange'); cr.location = (-200, 900); cr.clamp = True
    cr.inputs['From Min'].default_value = 0.0; cr.inputs['From Max'].default_value = 0.03
    cr.inputs['To Min'].default_value = 0.15
    L.new(vo.outputs['Distance'], cr.inputs['Value'])
    mul = N.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.location = (500, 600)
    mul.inputs['Factor'].default_value = 1.0
    L.new(src, _sock(mul, 'A', 'RGBA')); L.new(cr.outputs['Result'], _sock(mul, 'B', 'RGBA'))
    L.new(_sock(mul, 'Result', 'RGBA', True), bs.inputs['Base Color'])
    return m

def mat_fog(name, alpha, color=(0.22, 0.225, 0.235)):
    m, nt, bs = _new_mat(name)
    N, L = nt.nodes, nt.links
    N.remove(bs)
    out = next(n for n in N if n.type == 'OUTPUT_MATERIAL')
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*color, 1)
    em.inputs['Strength'].default_value = 1.0
    tr = N.new('ShaderNodeBsdfTransparent')
    tc = N.new('ShaderNodeTexCoord')
    sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sep.inputs[0])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3; nz.inputs['Detail'].default_value = 4
    L.new(tc.outputs['Generated'], nz.inputs['Vector'])
    h = N.new('ShaderNodeMapRange'); h.clamp = True
    h.inputs['From Min'].default_value = 0.0; h.inputs['From Max'].default_value = 0.8
    h.inputs['To Min'].default_value = alpha; h.inputs['To Max'].default_value = alpha * 0.35
    L.new(sep.outputs['Z'], h.inputs['Value'])
    mu = N.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'
    L.new(h.outputs['Result'], mu.inputs[0])
    nr = N.new('ShaderNodeMapRange'); nr.inputs['To Min'].default_value = 0.6; nr.inputs['To Max'].default_value = 1.3
    L.new(nz.outputs['Fac'], nr.inputs['Value']); L.new(nr.outputs['Result'], mu.inputs[1])
    ms = N.new('ShaderNodeMixShader')
    L.new(mu.outputs[0], ms.inputs[0]); L.new(tr.outputs[0], ms.inputs[1]); L.new(em.outputs[0], ms.inputs[2])
    L.new(ms.outputs[0], out.inputs['Surface'])
    try:
        m.surface_render_method = 'BLENDED'
    except AttributeError:
        m.blend_method = 'BLEND'
    return m

M['ground'] = mat_ground('ground | cracked asphalt')
M['ruin_steel'] = mat_worn('ruin | rusted girders', (0.06, 0.055, 0.05), rust_amount=0.9, edge=0.0, dust=0.3)

bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=200)
make_obj('DISPLAY | ground', bm, M['ground'])

bm = bmesh.new()
for i in range(260):  # rubble and concrete chunks
    a = env.uniform(0, 2 * math.pi); r = env.uniform(2.6, 22)
    s = env.uniform(0.03, 0.2) * (1 + r / 15)
    bm_box(bm, (s * env.uniform(0.8, 2.2), s * env.uniform(0.8, 2), s * env.uniform(0.4, 1)),
           (r * math.cos(a), r * math.sin(a), s * 0.2),
           (env.uniform(-.5, .5), env.uniform(-.5, .5), env.uniform(0, 3)))
make_obj('DISPLAY | rubble', bm, M['ruin'], bevel=0.015, segs=1)
bm = bmesh.new()
for i in range(40):  # bent rebar and scrap rods
    a = env.uniform(0, 2 * math.pi); r = env.uniform(3, 16)
    bm_cyl(bm, 0.015, env.uniform(0.4, 1.4), (r * math.cos(a), r * math.sin(a), 0.1),
           (env.uniform(1.2, 1.9), 0, env.uniform(0, 6.3)), seg=6)
make_obj('DISPLAY | rebar', bm, M['ruin_steel'])

# behind the machine as seen from the hero camera
BACK = Vector((-0.85, 0.53, 0)); SIDE = Vector((0.53, 0.85, 0))
def ibeam(bm, a, b, s=0.35):
    """I-beam between two points."""
    d = Vector(b) - Vector(a); L_ = d.length
    rot = d.to_track_quat('Z', 'Y').to_euler()
    c = (Vector(a) + Vector(b)) / 2
    m3 = Euler(rot).to_matrix().to_4x4()
    for off, size in (((0, s / 2, 0), (s, 0.05, L_)), ((0, -s / 2, 0), (s, 0.05, L_)), ((0, 0, 0), (0.05, s, L_))):
        v = bmesh.ops.create_cube(bm, size=1.0)['verts']
        bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ m3 @ Matrix.Translation(off) @
                            Matrix.Diagonal((*size, 1)), verts=v)

bm_s, bm_c = bmesh.new(), bmesh.new()
for k in range(11):  # gutted steel frame bays
    dist = env.uniform(16, 36); lat = env.uniform(-24, 22)
    base = BACK * dist + SIDE * lat
    h = env.uniform(10, 22); wdt = env.uniform(5, 9)
    cols = [base + SIDE * (-wdt / 2), base + SIDE * (wdt / 2)]
    tops = []
    for c in cols:
        hh = h * env.uniform(0.55, 1.0)
        lean = Vector((env.uniform(-0.6, 0.6), env.uniform(-0.6, 0.6), 0))
        ibeam(bm_s, c, c + Vector((0, 0, hh)) + lean, 0.45); tops.append(c + Vector((0, 0, hh)) + lean)
    for lv in range(2, int(h), 4):
        if env.random() < 0.7:
            p = cols[0] + Vector((0, 0, lv)); q = cols[1] + Vector((0, 0, lv + env.uniform(-0.8, 0.8)))
            if env.random() < 0.35:
                q = p.lerp(q, env.uniform(0.4, 0.8)) + Vector((0, 0, -env.uniform(0.5, 2)))  # snapped girder
            ibeam(bm_s, p, q, 0.35)
    if env.random() < 0.6:
        ibeam(bm_s, cols[0] + Vector((0, 0, 1)), tops[1], 0.25)                       # diagonal brace
    if env.random() < 0.6:  # broken concrete wall panel
        bm_box(bm_c, (wdt * env.uniform(0.4, 0.9), 0.4, h * env.uniform(0.2, 0.5)),
               base + Vector((0, 0, h * 0.15)), (env.uniform(-0.1, 0.1), 0, math.atan2(SIDE.y, SIDE.x)))
make_obj('DISPLAY | ruined steel frames', bm_s, M['ruin_steel'])
make_obj('DISPLAY | ruined concrete', bm_c, M['ruin'])

# haze cards facing the camera, denser near the ground
for k, (dist, alpha) in enumerate(((11, 0.18), (17, 0.3), (26, 0.42), (40, 0.65))):
    bm = bmesh.new()
    v = bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0)['verts']
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((60, 1, 1, 1)) @ Matrix.Rotation(R(90), 4, 'X') @
                        Matrix.Diagonal((1, 14, 1, 1)), verts=v)
    bmesh.ops.translate(bm, vec=(0, 0, 14), verts=v)
    o = make_obj('DISPLAY | haze %d' % k, bm, mat_fog('haze %d' % k, alpha))
    o.location = BACK * dist; o.rotation_euler = (0, 0, math.atan2(0.85, 0.53))
    o.visible_shadow = False

# camera (three-quarter from the front-right, like the reference)
def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat('-Z', 'Y').to_euler()

cam_data = bpy.data.cameras.new('CAMERA | hero'); cam_data.lens = 52
cam = bpy.data.objects.new('CAMERA | hero three-quarter', cam_data); COLL.objects.link(cam)
cam.location = (14.7, -9.6, 2.1); aim(cam, (-0.3, 0.05, 2.1)); scene.camera = cam
cam_data.dof.use_dof = True; cam_data.dof.focus_distance = 16.5; cam_data.dof.aperture_fstop = 5.6

def light(name, kind, loc, energy, size=1.0, color=(1, 1, 1), target=(0, 0, 2)):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = color
    if kind == 'AREA': ld.shape = 'DISK'; ld.size = size
    if kind == 'SUN': ld.angle = R(size)
    o = bpy.data.objects.new(name, ld); COLL.objects.link(o); o.location = loc; aim(o, target)
    return o

light('LIGHT | overcast sun', 'SUN', (-3, -8, 10), 1.8, size=15, color=(0.95, 0.97, 1.0))
light('LIGHT | key', 'AREA', (2, -9, 7), 1300, size=8, color=(1.0, 0.95, 0.88))
light('LIGHT | rim', 'AREA', (-6, 8, 6), 2600, size=6, color=(0.8, 0.88, 1.0))
light('LIGHT | low fill', 'AREA', (8, 2, 1.5), 250, size=4)
for s_ in (-1, 1):  # warm spill from the engine nozzles
    for z_ in (0.8, -0.05):
        pl = light('LIGHT | engine glow', 'POINT', (s_ * 1.86, 3.05, z_), 60, color=(1.0, 0.45, 0.12))
        pl.data.shadow_soft_size = 0.3
        pl.parent = chassis

world = scene.world or bpy.data.worlds.new('World'); scene.world = world
if world.node_tree is None:
    world.use_nodes = True
bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
if bg:
    bg.inputs['Color'].default_value = (0.2, 0.2, 0.21, 1); bg.inputs['Strength'].default_value = 0.5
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
print('IRON REQUIEM v4 built: %d objects. Frames 1-24 wheels, 24-48 transform, 48-72 walker.'
      % len(bpy.data.objects))
