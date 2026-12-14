"""
Builds the HF-6 "DIRGE" heavy mech in Blender from code (see docs/MECH_DESIGN.md).

Run headless from the repository root:
    blender -b -P ArtSource/Mech/build_dirge.py -- [--render OUT_DIR] [--fbx OUT.fbx] [--blend OUT.blend]

All measurements are written in Unity space (x right, y up, z forward, metres) so they
match MechRig.cs, and converted to Blender space (character facing -Y) when meshes are made.
Every mesh is a rigid part parented to an empty named after the Unity joint that moves it,
so the game's procedural animation drives the model without skinning.
Material names (Hull, Trim, Frame, Accent, Metal, Glow, Reactor) are remapped to the game's own
materials on import.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix

# ----------------------------------------------------------------------------- setup

def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {}
    i = 0
    while i < len(argv):
        if argv[i].startswith("--") and i + 1 < len(argv):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            i += 1
    return opts

OPTS = parse_args()

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# Unity (x, y, z) -> Blender (-x, -z, y): Unity forward becomes Blender -Y (front view).
U2B = Matrix(((-1, 0, 0), (0, 0, -1), (0, 1, 0)))

def ub(v):
    return U2B @ Vector(v)

def rot_unity(euler):
    """Unity Quaternion.Euler(x, y, z) as a 3x3 matrix in Unity space (applied Z, then X, then Y)."""
    x, y, z = (math.radians(a) for a in euler)
    rx = Matrix(((1, 0, 0), (0, math.cos(x), -math.sin(x)), (0, math.sin(x), math.cos(x))))
    ry = Matrix(((math.cos(y), 0, math.sin(y)), (0, 1, 0), (-math.sin(y), 0, math.cos(y))))
    rz = Matrix(((math.cos(z), -math.sin(z), 0), (math.sin(z), math.cos(z), 0), (0, 0, 1)))
    return ry @ rx @ rz

# ----------------------------------------------------------------------------- materials

def make_mat(name, color, rough=0.5, metal=0.6, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m

MAT = {
    "Hull":    make_mat("Hull",    (0.16, 0.19, 0.23), 0.42, 0.6),
    "Frame":   make_mat("Frame",   (0.025, 0.025, 0.03), 0.6, 0.7),
    "Trim":    make_mat("Trim",    (0.52, 0.53, 0.55), 0.4, 0.35),
    "Accent":  make_mat("Accent",  (0.75, 0.25, 0.04), 0.5, 0.3),
    "Metal":   make_mat("Metal",   (0.55, 0.55, 0.56), 0.3, 1.0),
    "Glow":    make_mat("Glow",    (0.1, 0.5, 0.8), 0.3, 0.0, (0.25, 0.8, 1.0), 18.0),
    "Reactor": make_mat("Reactor", (0.8, 0.3, 0.05), 0.3, 0.0, (1.0, 0.4, 0.08), 14.0),
}

# ----------------------------------------------------------------------------- joints

JOINTS = {}

def joint(name, parent, local_unity):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.25
    scene.collection.objects.link(e)
    if parent:
        e.parent = JOINTS[parent]
    e.location = ub(local_unity)
    JOINTS[name] = e
    return e

# ----------------------------------------------------------------------------- mesh helpers
# Each helper builds geometry in the part's own Unity-space frame (centre at origin), then
# `place` moves it to `pos` with Unity rotation `rot` relative to its joint.

def new_bm():
    return bmesh.new()

def bm_box(bm, size, taper_top=(1.0, 1.0), taper_front=(1.0, 1.0), shift_top=(0.0, 0.0)):
    """Box centred at origin. taper_top scales the +y face (x, z); taper_front scales the +z face (x, y);
    shift_top slides the +y face (x, z)."""
    sx, sy, sz = (s * 0.5 for s in size)
    verts = []
    for y in (-sy, sy):
        for z in (-sz, sz):
            for x in (-sx, sx):
                vx, vz, vy = x, z, y
                if y > 0:
                    vx *= taper_top[0]; vz *= taper_top[1]
                    vx += shift_top[0]; vz += shift_top[1]
                if z > 0:
                    vx *= taper_front[0]; vy *= taper_front[1]
                verts.append(bm.verts.new((vx, vy, vz)))
    # indices: y(-/+) z(-/+) x(-/+)
    def v(yi, zi, xi): return verts[yi * 4 + zi * 2 + xi]
    faces = [
        (v(0,0,0), v(0,0,1), v(0,1,1), v(0,1,0)),  # bottom
        (v(1,0,0), v(1,1,0), v(1,1,1), v(1,0,1)),  # top
        (v(0,1,0), v(0,1,1), v(1,1,1), v(1,1,0)),  # front (+z)
        (v(0,0,0), v(1,0,0), v(1,0,1), v(0,0,1)),  # back
        (v(0,0,1), v(1,0,1), v(1,1,1), v(0,1,1)),  # right (+x)
        (v(0,0,0), v(0,1,0), v(1,1,0), v(1,0,0)),  # left
    ]
    for f in faces:
        bm.faces.new(f)
    return bm

def bm_cyl(bm, r1, r2, length, segs=12, axis="y"):
    """Cylinder/cone centred at origin along an axis; r1 at -end, r2 at +end."""
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r1, radius2=r2, depth=length)
    # create_cone is along +z; rotate to the axis in Unity space
    if axis == "y":
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.radians(-90), 3, "X"))
    elif axis == "x":
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.radians(90), 3, "Y"))
    return bm

def bm_sphere(bm, d, segs=12, rings=8):
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=d * 0.5)
    return bm

def bevel(bm, amount, segs=1):
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=amount, segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)

def panel(bm, axis, sign, inset=0.05, depth=0.025):
    """Inset the largest face pointing along axis*sign and push it in: a recessed panel line."""
    n = Vector((0, 0, 0)); n["xyz".index(axis)] = sign
    best, area = None, 0.0
    for f in bm.faces:
        if f.normal.dot(n) > 0.9 and f.calc_area() > area:
            best, area = f, f.calc_area()
    if best is None or area < 0.04:
        return
    r = bmesh.ops.inset_individual(bm, faces=[best], thickness=inset, depth=-depth)
    return best

def place(bm, name, joint_name, mat, pos=(0, 0, 0), rot=(0, 0, 0), mirror_x=False):
    bm.normal_update()
    r = rot_unity(rot)
    m4 = Matrix.Translation(Vector(pos)) @ r.to_4x4()
    if mirror_x:
        m4 = Matrix.Scale(-1, 4, Vector((1, 0, 0))) @ m4
    bmesh.ops.transform(bm, matrix=m4, verts=bm.verts)
    bmesh.ops.transform(bm, matrix=U2B.to_4x4(), verts=bm.verts)
    # Both U2B and mirroring are reflections; fix the winding.
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False
    me.materials.append(MAT[mat])
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    ob.parent = JOINTS[joint_name]
    return ob

def box(name, j, mat, pos, size, rot=(0, 0, 0), bev=0.04, taper_top=(1, 1), taper_front=(1, 1),
        shift_top=(0, 0), panels=(), mirror_x=False):
    bm = bm_box(new_bm(), size, taper_top, taper_front, shift_top)
    if bev > 0:
        bevel(bm, bev)
    for axis, sign in panels:
        panel(bm, axis, sign)
    return place(bm, name, j, mat, pos, rot, mirror_x)

def cyl(name, j, mat, pos, r1, length, r2=None, rot=(0, 0, 0), axis="y", segs=12, bev=0.0):
    bm = bm_cyl(new_bm(), r1, r1 if r2 is None else r2, length, segs, axis)
    if bev > 0:
        bevel(bm, bev)
    return place(bm, name, j, mat, pos, rot)

def ball(name, j, mat, pos, d, segs=12, rings=8):
    return place(bm_sphere(new_bm(), d, segs, rings), name, j, mat, pos)

SIDES = (("L", -1.0), ("R", 1.0))

# ----------------------------------------------------------------------------- the mech

STAND = 2.95
root = joint("DIRGE", None, (0, 0, 0))
joint("Pelvis", "DIRGE", (0, STAND, 0))
joint("Waist", "Pelvis", (0, 0.45, 0))
joint("Head", "Waist", (0, 2.12, 0.38))
for s, x in SIDES:
    joint("Shoulder" + s, "Waist", (x * 1.85, 1.55, 0))
    joint("Elbow_" + s, "Shoulder" + s, (0, -1.1, 0))
    joint("Forearm_" + s, "Elbow_" + s, (0, 0, 0))
    joint("Hip" + s, "Pelvis", (x * 0.85, -0.1, 0))
    joint("Knee_" + s, "Hip" + s, (0, -1.45, 0))
    joint("Foot_" + s, "Knee_" + s, (0, -1.4, 0))
joint("Barrels", "Forearm_R", (0, -0.1, 1.7))

# ---- pelvis
J = "Pelvis"
box("PelvisCore", J, "Frame", (0, 0, 0), (1.4, 0.6, 1.0), bev=0.06)
box("Crotch", J, "Hull", (0, -0.38, 0.12), (0.55, 0.5, 0.75), taper_top=(1.3, 1.0), bev=0.05)
box("SkirtFront", J, "Trim", (0, -0.3, 0.62), (0.95, 0.8, 0.14), rot=(-12, 0, 0), taper_top=(1.15, 1), bev=0.03, panels=[("z", 1)])
box("SkirtFrontStripe", J, "Accent", (0, -0.28, 0.7), (0.12, 0.62, 0.05), rot=(-12, 0, 0), bev=0.0)
box("SkirtRear", J, "Hull", (0, -0.25, -0.6), (1.1, 0.65, 0.14), rot=(12, 0, 0), bev=0.03, panels=[("z", -1)])
for s, x in SIDES:
    box("SkirtSide" + s, J, "Hull", (x * 0.98, -0.28, 0), (0.14, 0.9, 1.1), rot=(0, 0, x * 12), taper_top=(1, 0.85), bev=0.03, panels=[("x", x)])
cyl("WaistJoint", J, "Frame", (0, 0.32, 0), 0.58, 0.5, segs=16)
cyl("WaistRing", J, "Metal", (0, 0.5, 0), 0.62, 0.08, segs=16)

# ---- torso
J = "Waist"
# Narrow armoured abdomen under a wide chest: the V of a heavyweight.
for i, y in enumerate((0.22, 0.42, 0.62)):
    box("Abdomen%d" % i, J, "Frame", (0, y, 0.05 + i * 0.02), (0.95 + i * 0.15, 0.17, 0.95 + i * 0.06), bev=0.04)
box("ChestCore", J, "Frame", (0, 1.15, -0.1), (2.1, 1.3, 1.4), taper_top=(1.15, 1.0), bev=0.06)
# Chest prow: a forward-pointing wedge with angled pec plates either side of a centre keel.
box("ChestMain", J, "Hull", (0, 1.2, 0.1), (2.4, 1.2, 1.5), taper_top=(1.12, 1.05), taper_front=(0.62, 0.85), bev=0.07, panels=[("x", 1), ("x", -1)])
box("ChestFlare", J, "Hull", (0, 1.76, 0.0), (3.0, 0.55, 1.8), taper_top=(0.8, 0.85), taper_front=(0.85, 1.0), bev=0.06, panels=[("y", 1)])
box("Keel", J, "Trim", (0, 1.25, 0.92), (0.34, 1.05, 0.3), taper_top=(1.0, 1.4), taper_front=(0.5, 1.0), bev=0.03)
box("KeelStripe", J, "Accent", (0, 1.35, 1.03), (0.08, 0.7, 0.1), bev=0.0)
box("Hatch", J, "Frame", (0, 0.72, 0.62), (0.75, 0.45, 0.4), rot=(-30, 0, 0), taper_top=(1.25, 1), bev=0.03)
for s, x in SIDES:
    box("Pec" + s, J, "Trim", (x * 0.62, 1.38, 0.72), (0.95, 0.85, 0.22), rot=(-10, -x * 26, 0), taper_top=(1.15, 1), shift_top=(x * 0.08, 0), taper_front=(1, 0.92), bev=0.04, panels=[("z", 1)])
    box("PecEdge" + s, J, "Accent", (x * 1.06, 1.42, 0.5), (0.07, 0.75, 0.14), rot=(-10, -x * 26, 0), bev=0.0)
    for v in range(4):
        box("Intake%s%d" % (s, v), J, "Frame", (x * 0.62, 0.8 + v * 0.09, 0.66), (0.55, 0.045, 0.1), rot=(-10, -x * 26, 0), bev=0.0)
    for v in range(3):
        box("SideVent%s%d" % (s, v), J, "Frame", (x * 1.25, 0.85 + v * 0.17, 0.15), (0.06, 0.07, 0.85), bev=0.0)
    # Collar armour, low and swept outward so the head stays visible.
    box("Collar" + s, J, "Hull", (x * 0.78, 2.04, -0.05), (0.7, 0.45, 1.4), rot=(0, 0, x * 22), taper_top=(0.75, 0.8), bev=0.04)
    # Pauldrons: layered blades that sweep outward and back.
    box("Pauldron" + s, J, "Hull", (x * 2.0, 1.95, 0), (1.35, 0.9, 1.85), rot=(0, x * 6, -x * 16), taper_top=(0.8, 0.8), shift_top=(-x * 0.1, -0.05), taper_front=(0.85, 0.8), bev=0.06, panels=[("z", 1), ("x", x)])
    box("PauldronTop" + s, J, "Trim", (x * 2.05, 2.5, -0.1), (1.1, 0.2, 1.6), rot=(0, x * 6, -x * 16), taper_top=(0.85, 0.8), taper_front=(0.7, 1), bev=0.03)
    box("PauldronBlade" + s, J, "Trim", (x * 2.62, 1.55, -0.05), (0.14, 0.75, 1.95), rot=(0, x * 6, -x * 16), taper_front=(1, 0.6), bev=0.02)
    box("PauldronTrim" + s, J, "Accent", (x * 2.7, 1.25, 0), (0.1, 0.12, 1.75), rot=(0, x * 6, -x * 16), bev=0.0)
    cyl("PauldronVent" + s, J, "Frame", (x * 2.0, 1.95, -1.0), 0.16, 0.25, r2=0.2, axis="z", segs=10)
cyl("Neck", J, "Frame", (0, 2.05, 0.32), 0.26, 0.45, segs=10)

# Reactor backpack and boost thrusters.
box("Backpack", J, "Frame", (0, 1.25, -1.05), (1.9, 1.6, 0.7), taper_top=(1.05, 0.9), bev=0.06, panels=[("z", -1)])
box("BackpackArmor", J, "Trim", (0, 1.55, -1.38), (1.5, 0.75, 0.14), bev=0.03)
box("ReactorStrip", J, "Reactor", (0, 1.15, -1.41), (1.0, 0.14, 0.06), bev=0.0)
for s, x in SIDES:
    box("HeatSink" + s, J, "Metal", (x * 0.45, 2.2, -1.15), (0.08, 0.55, 0.6), taper_top=(1, 0.7), bev=0.0)
    box("HeatSinkB" + s, J, "Metal", (x * 0.65, 2.15, -1.15), (0.08, 0.45, 0.55), taper_top=(1, 0.7), bev=0.0)
    cyl("Nozzle" + s, J, "Frame", (x * 0.6, 0.5, -1.25), 0.48, 0.75, r2=0.36, rot=(25, 0, 0), segs=14)
    cyl("NozzleRing" + s, J, "Metal", (x * 0.6, 0.83, -1.4), 0.4, 0.08, rot=(25, 0, 0), segs=14)
    cyl("NozzleCore" + s, J, "Reactor", (x * 0.6, 0.12, -1.07), 0.3, 0.04, rot=(25, 0, 0), segs=14)

# Left shoulder: six-cell missile pod.
box("MissilePod", J, "Frame", (-1.5, 2.62, -0.2), (1.0, 0.72, 1.3), rot=(-8, 0, 0), bev=0.04)
box("MissilePodArmor", J, "Trim", (-1.5, 3.0, -0.25), (1.05, 0.08, 1.35), rot=(-8, 0, 0), bev=0.02)
box("MissilePodSide", J, "Hull", (-2.02, 2.62, -0.25), (0.06, 0.6, 1.2), rot=(-8, 0, 0), bev=0.0)
for c in range(6):
    cx = -1.5 + (-0.3 + (c % 3) * 0.3)
    cy = 2.62 + (0.16 if c < 3 else -0.14)
    box("MissileRim%d" % c, J, "Accent", (cx, cy, 0.455), (0.24, 0.24, 0.04), rot=(-8, 0, 0), bev=0.0)
    cyl("MissileCap%d" % c, J, "Metal", (cx, cy, 0.48), 0.09, 0.05, rot=(-8, 0, 0), axis="z", segs=8)
# Right shoulder: folded rail cannon.
box("RailHousing", J, "Frame", (1.4, 2.5, -0.5), (0.6, 0.6, 1.6), bev=0.05, panels=[("x", 1)])
cyl("RailBarrel", J, "Metal", (1.4, 2.55, 0.85), 0.14, 2.9, axis="z", segs=10)
box("RailFin", J, "Hull", (1.4, 2.72, 0.6), (0.06, 0.16, 2.2), bev=0.0)
box("RailBrake", J, "Frame", (1.4, 2.55, 2.3), (0.4, 0.4, 0.34), bev=0.03)
for k in range(2):
    box("RailSlot%d" % k, J, "Metal", (1.4, 2.55, 2.22 + k * 0.14), (0.42, 0.05, 0.05), bev=0.0)

# ---- head
J = "Head"
box("Helmet", J, "Frame", (0, 0.2, -0.02), (0.8, 0.55, 0.9), taper_top=(0.8, 0.85), bev=0.05)
box("Faceplate", J, "Trim", (0, 0.04, 0.35), (0.6, 0.34, 0.26), taper_front=(0.55, 0.8), bev=0.03)
box("Visor", J, "Glow", (0, 0.22, 0.41), (0.5, 0.07, 0.06), bev=0.0)
box("Brow", J, "Trim", (0, 0.32, 0.33), (0.66, 0.1, 0.24), rot=(-15, 0, 0), bev=0.02)
box("Crest", J, "Hull", (0, 0.5, -0.12), (0.06, 0.28, 0.75), rot=(-14, 0, 0), taper_top=(1, 0.6), shift_top=(0, -0.12), bev=0.0)
box("Antenna", J, "Metal", (-0.3, 0.55, -0.25), (0.03, 0.6, 0.03), rot=(-25, 0, 10), bev=0.0)
for s, x in SIDES:
    cyl("Ear" + s, J, "Hull", (x * 0.4, 0.15, 0.0), 0.14, 0.14, axis="x", segs=10)
    box("Cheek" + s, J, "Frame", (x * 0.25, -0.06, 0.38), (0.12, 0.16, 0.12), bev=0.0)

# ---- arms
for s, x in SIDES:
    J = "Shoulder" + s
    ball("ShoulderBall" + s, J, "Frame", (0, 0, 0), 0.85)
    box("UpperArm" + s, J, "Hull", (0, -0.55, 0), (0.68, 1.1, 0.75), taper_top=(1.1, 1.05), bev=0.05, panels=[("x", x)])
    box("UpperArmPlate" + s, J, "Hull", (x * 0.38, -0.45, 0), (0.12, 0.8, 0.65), bev=0.03)
    J = "Elbow_" + s
    cyl("ElbowHinge" + s, J, "Metal", (0, 0, 0), 0.3, 0.78, axis="x", segs=12)
    box("ElbowGuard" + s, J, "Frame", (0, 0.05, -0.3), (0.62, 0.5, 0.3), bev=0.04)
    J = "Forearm_" + s
    box("Forearm" + s, J, "Hull", (0, -0.05, 0.6), (0.85, 0.8, 1.5), taper_front=(1.1, 1.1), bev=0.06, panels=[("y", 1), ("x", x)])
    box("ForearmTop" + s, J, "Trim", (0, 0.4, 0.55), (0.7, 0.12, 1.2), bev=0.03)
    box("Wrist" + s, J, "Frame", (0, -0.1, 1.38), (0.7, 0.65, 0.2), bev=0.03)

# Right arm: three-barrel rotary autocannon with an ammo drum.
J = "Forearm_R"
cyl("CannonHousing", J, "Frame", (0, -0.1, 1.45), 0.38, 0.55, axis="z", segs=14)
cyl("AmmoDrum", J, "Frame", (0.5, -0.1, 0.6), 0.38, 0.32, axis="x", segs=14)
box("AmmoFeed", J, "Metal", (0.38, -0.25, 1.05), (0.2, 0.18, 0.7), bev=0.0)
J = "Barrels"
for b in range(3):
    a = b * math.tau / 3
    cyl("Barrel%d" % b, J, "Metal", (math.cos(a) * 0.15, math.sin(a) * 0.15, 0.7), 0.085, 1.4, axis="z", segs=8)
cyl("BarrelClamp", J, "Frame", (0, 0, 1.15), 0.27, 0.12, axis="z", segs=12)
cyl("BarrelClampB", J, "Frame", (0, 0, 0.4), 0.27, 0.1, axis="z", segs=12)

# Left arm: faceted shield with a twin cannon under it.
J = "Forearm_L"
box("Shield", J, "Hull", (-0.58, 0.05, 0.7), (0.16, 1.7, 2.1), rot=(0, 0, 8), taper_front=(1, 0.75), bev=0.05, panels=[("x", -1)])
box("ShieldStripe", J, "Accent", (-0.68, 0.72, 0.65), (0.06, 0.14, 1.8), rot=(0, 0, 8), bev=0.0)
box("ShieldSpike", J, "Frame", (-0.62, -0.75, 0.9), (0.18, 0.3, 1.2), rot=(0, 0, 8), taper_top=(1, 1.2), bev=0.02)
for b in range(2):
    cyl("TwinBarrel%d" % b, J, "Metal", (-0.15 if b == 0 else 0.15, -0.42, 1.35), 0.11, 1.5, axis="z", segs=10)
box("TwinMount", J, "Frame", (0, -0.42, 0.75), (0.55, 0.3, 0.5), bev=0.03)

# ---- legs
for s, x in SIDES:
    J = "Hip" + s
    ball("HipBall" + s, J, "Frame", (0, 0, 0), 0.75)
    box("Thigh" + s, J, "Hull", (0, -0.72, 0.05), (0.85, 1.25, 0.95), taper_top=(1.1, 1.1), bev=0.06, panels=[("x", x), ("x", -x)])
    box("ThighPlate" + s, J, "Trim", (0, -0.62, 0.55), (0.66, 0.85, 0.14), rot=(4, 0, 0), taper_top=(1.1, 1), bev=0.03)
    box("ThighStripe" + s, J, "Accent", (0, -0.5, 0.63), (0.12, 0.5, 0.05), rot=(4, 0, 0), bev=0.0)
    box("HipFlap" + s, J, "Hull", (x * 0.5, -0.15, 0), (0.12, 0.55, 0.8), rot=(0, 0, x * 8), bev=0.02)
    box("ThighSide" + s, J, "Hull", (x * 0.5, -0.8, 0.0), (0.16, 0.95, 0.85), rot=(0, 0, -x * 4), taper_top=(1, 1.15), taper_front=(1, 0.7), bev=0.03, panels=[("x", x)])
    box("ThighRear" + s, J, "Frame", (0, -0.75, -0.5), (0.6, 0.8, 0.12), bev=0.02)
    J = "Knee_" + s
    cyl("KneeHinge" + s, J, "Metal", (0, 0, 0), 0.32, 0.9, axis="x", segs=12)
    box("KneeCap" + s, J, "Trim", (0, 0.12, 0.45), (0.66, 0.75, 0.38), rot=(18, 0, 0), taper_front=(0.5, 0.75), bev=0.03)
    box("KneeSpike" + s, J, "Accent", (0, 0.32, 0.6), (0.1, 0.35, 0.25), rot=(30, 0, 0), taper_top=(1, 0.3), bev=0.0)
    box("Shin" + s, J, "Hull", (0, -0.68, -0.02), (0.78, 1.2, 0.9), taper_top=(0.85, 0.85), bev=0.05, panels=[("x", x), ("x", -x)])
    box("ShinPlate" + s, J, "Trim", (0, -0.55, 0.48), (0.6, 0.95, 0.14), rot=(-6, 0, 0), taper_top=(1.15, 1), bev=0.03, panels=[("z", 1)])
    box("Calf" + s, J, "Frame", (0, -0.95, -0.32), (0.95, 0.8, 0.75), taper_top=(0.85, 0.8), bev=0.05)
    box("CalfArmor" + s, J, "Hull", (x * 0.48, -0.85, -0.15), (0.12, 1.0, 0.9), taper_top=(1, 0.8), bev=0.03, panels=[("x", x)])
    cyl("CalfNozzle" + s, J, "Frame", (0, -1.0, -0.7), 0.18, 0.25, r2=0.22, axis="z", segs=10)
    J = "Foot_" + s
    ball("Ankle" + s, J, "Frame", (0, 0, 0), 0.5)
    box("FootBase" + s, J, "Hull", (0, -0.2, 0.25), (1.05, 0.3, 1.85), taper_top=(0.85, 0.9), bev=0.04)
    box("FootTop" + s, J, "Trim", (0, 0.0, 0.45), (0.75, 0.2, 0.9), taper_top=(0.8, 0.7), bev=0.03)
    box("Toe" + s, J, "Frame", (0, -0.24, 1.2), (0.85, 0.22, 0.42), rot=(15, 0, 0), bev=0.03)
    box("Heel" + s, J, "Frame", (0, -0.18, -0.75), (0.55, 0.26, 0.45), bev=0.03)
    for k, side in enumerate((-1, 1)):
        box("AnkleGuard%s%d" % (s, k), J, "Hull", (side * 0.38, 0.05, 0.05), (0.1, 0.5, 0.6), bev=0.02)

# ----------------------------------------------------------------------------- report

tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in scene.objects if o.type == "MESH")
print("DIRGE: %d parts, %d triangles" % (sum(1 for o in scene.objects if o.type == "MESH"), tris))

# ----------------------------------------------------------------------------- pose + render

def set_pose(stand=True):
    """Bend the legs into the game's stance (knees forward) for previews; rest pose for export."""
    for s, _ in SIDES:
        for n in ("Hip" + s, "Knee_" + s, "Foot_" + s, "Shoulder" + s):
            JOINTS[n].rotation_euler = (0, 0, 0)
    JOINTS["Pelvis"].location = ub((0, STAND, 0))
    JOINTS["Waist"].rotation_euler = (0, 0, 0)
    if not stand:
        return
    # Same solve as MechRig.SolveLeg for a foot planted under the hip.
    L1, L2, ank = 1.45, 1.4, 0.35
    d = STAND - 0.1 - ank
    a = math.acos((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))
    knee_angle = math.acos((L1 * L1 + L2 * L2 - d * d) / (2 * L1 * L2))
    for s, _ in SIDES:
        # Rotating about Blender X by -a swings the leg (pointing -Z) toward -Y, the front.
        JOINTS["Hip" + s].rotation_euler = (-a, 0, 0)
        JOINTS["Knee_" + s].rotation_euler = (math.pi - knee_angle, 0, 0)
        # Feet flat: the foot cancels the hip and knee rotations.
        JOINTS["Foot_" + s].rotation_euler = (a - (math.pi - knee_angle), 0, 0)
    JOINTS["ShoulderL"].rotation_euler = (math.radians(-6), 0, 0)
    JOINTS["ShoulderR"].rotation_euler = (math.radians(-6), 0, 0)
    JOINTS["Waist"].rotation_euler = (0, 0, math.radians(-8))

def render(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    set_pose(True)
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.022, 0.026, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    ground = bpy.context.active_object
    ground.data.materials.append(make_mat("Ground", (0.05, 0.05, 0.055), 0.8, 0.0))

    def light(name, kind, loc, energy, color=(1, 1, 1), size=4.0):
        ld = bpy.data.lights.new(name, kind)
        ld.energy = energy
        ld.color = color
        if kind == "AREA":
            ld.size = size
        ob = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 3)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return ob

    light("Key", "AREA", (-7, -8, 9), 2000, (1.0, 0.93, 0.85), 5)
    light("Rim", "AREA", (6, 7, 6), 1800, (0.55, 0.7, 1.0), 4)
    light("Fill", "AREA", (8, -6, 3), 600, (0.8, 0.85, 1.0), 6)

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(OPTS.get("samples", "48"))
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"
    scene.render.resolution_x = int(OPTS.get("w", "900"))
    scene.render.resolution_y = int(OPTS.get("h", "1100"))
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "None"

    target = Vector((0, 0, 3.4))
    views = {
        "front34": Vector((-7.0, -17.0, 5.4)),
        "back34": Vector((10.5, 14.5, 6.0)),
        "side": Vector((-18.0, -1.0, 3.9)),
    }
    for name in OPTS.get("views", "front34,back34,side").split(","):
        cam.location = views[name]
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(out_dir, "dirge_%s.png" % name)
        try:
            bpy.ops.render.render(write_still=True)
        except RuntimeError:
            # Some Linux distro builds of Blender ship without the denoiser.
            scene.cycles.use_denoising = False
            bpy.ops.render.render(write_still=True)
        print("rendered", scene.render.filepath)
    bpy.data.objects.remove(ground)
    set_pose(False)

if "render" in OPTS:
    render(OPTS["render"])

if "blend" in OPTS:
    set_pose(False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OPTS["blend"]))

if "fbx" in OPTS:
    set_pose(False)
    for o in list(scene.objects):
        if o.type not in ("MESH", "EMPTY"):
            bpy.data.objects.remove(o)
    bpy.ops.export_scene.fbx(
        filepath=os.path.abspath(OPTS["fbx"]),
        object_types={"EMPTY", "MESH"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        bake_space_transform=False,
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
    )
    print("exported", OPTS["fbx"])
