"""
Builds the UNIT-06 wheel-walker in Blender from code (see docs/MECH_DESIGN.md).

Run headless from the repository root:
    blender -b -P ArtSource/Mech/build_unit06.py -- [--fbx OUT.fbx] [--blend OUT.blend]
        [--render OUT_DIR [--modes 0,0.5,1] [--views front34,rear34,side]]

The model is built in the game rig's rest pose: wheel mode, turret forward, origin on the
ground. Measurements are in Unity space (x right, y up, z forward, metres) and match
Unit06Layout.cs; they are converted to Blender space (front facing -Y) when meshes are made.
Every mesh is a rigid part under an empty named after the Unity joint that moves it, and keeps
its rest pose relative to that joint, so the game's procedural animation drives the model
without skinning. Material names (Hull, Trim, Frame, Accent, Metal, Glow, Reactor) are
remapped to the game's own materials on import.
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
    "Hull":    make_mat("Hull",    (0.15, 0.16, 0.11), 0.55, 0.45),
    "Frame":   make_mat("Frame",   (0.03, 0.03, 0.028), 0.6, 0.7),
    "Trim":    make_mat("Trim",    (0.24, 0.24, 0.19), 0.5, 0.4),
    "Accent":  make_mat("Accent",  (0.7, 0.28, 0.05), 0.5, 0.3),
    "Metal":   make_mat("Metal",   (0.4, 0.39, 0.37), 0.35, 1.0),
    "Glow":    make_mat("Glow",    (0.8, 0.05, 0.03), 0.3, 0.0, (1.0, 0.1, 0.06), 14.0),
    "Reactor": make_mat("Reactor", (0.8, 0.3, 0.05), 0.3, 0.0, (1.0, 0.45, 0.1), 14.0),
}

# ----------------------------------------------------------------------------- joints
# All joints hang flat under the root, at their rest positions; rest rotations are identity.

JOINTS = {}
REST = {}

def joint(name, rest_unity):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.25
    scene.collection.objects.link(e)
    if name != ROOT_NAME:
        e.parent = JOINTS[ROOT_NAME]
    e.location = ub(rest_unity)
    JOINTS[name] = e
    REST[name] = Vector(rest_unity)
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
    """Moves a part built at the origin to `pos` (mech frame, rest pose) with Unity rotation `rot`,
    stored relative to its joint."""
    bm.normal_update()
    r = rot_unity(rot) if not isinstance(rot, Matrix) else rot
    m4 = Matrix.Translation(Vector(pos) - REST[joint_name]) @ r.to_4x4()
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

def rivets(j, origin, u, v, nu, nv, du, dv, normal, r=0.045, mat="Metal"):
    """A grid of rivet heads on a surface: origin is the grid centre, u/v unit directions on the surface."""
    bm = new_bm()
    n = Vector(normal).normalized()
    look = n.to_track_quat("Y", "Z").to_matrix()
    for a in range(nu):
        for b in range(nv):
            c = Vector(origin) + Vector(u) * ((a - (nu - 1) / 2) * du) + Vector(v) * ((b - (nv - 1) / 2) * dv)
            tmp = new_bm()
            bmesh.ops.create_cone(tmp, cap_ends=True, segments=6, radius1=r, radius2=r * 0.7, depth=r * 0.8)
            bmesh.ops.rotate(tmp, verts=tmp.verts, matrix=Matrix.Rotation(math.radians(-90), 3, "X"))
            bmesh.ops.transform(tmp, matrix=Matrix.Translation(c) @ look.to_4x4(), verts=tmp.verts)
            me = bpy.data.meshes.new("tmp"); tmp.to_mesh(me); tmp.free()
            bm.from_mesh(me); bpy.data.meshes.remove(me)
    return place(bm, "Rivets", j, mat, (0, 0, 0), Matrix.Identity(3))

def text(j, body, pos, rot, size, mat="Metal", depth=0.012):
    """Stencilled lettering as real geometry (works in any engine without textures)."""
    cu = bpy.data.curves.new("Text", "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = depth
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    ob = bpy.data.objects.new("Text", cu)
    scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bm = new_bm(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    # Font geometry lies in XY facing +Z. Mirror x so it reads right once converted from Unity space.
    bmesh.ops.scale(bm, vec=(-1, 1, 1), verts=bm.verts)
    return place(bm, "Text", j, mat, pos, rot)

# ----------------------------------------------------------------------------- layout (= Unit06Layout.cs)

ROOT_NAME = "UNIT06"
LEGS = ["FL", "FR", "RL", "RR"]
def side_x(i): return -1.0 if i % 2 == 0 else 1.0
def side_z(i): return 1.0 if i < 2 else -1.0
HIP_X, HIP_Z = 1.5, 1.9
THIGH = 2.3
SHIN_WHEEL, SHIN_WALK = 1.4, 3.6
WHEEL_R = 0.85
OUTSET = 0.7
FOOT_WALK = 1.0
TH_WHEEL, SH_WHEEL = 58.0, 8.0
TH_WALK, SH_WALK = 112.0, 14.0
HULL_Y = 0.75
TURRET = Vector((0, 2.55, 0.4))
GUN = Vector((0, 0.05, 1.0))
MUZZLE = Vector((0, 0, 4.15))
MBOX = Vector((0.95, 0.7, -0.4))
def leg_yaw(i): return side_x(i) * (90 - side_z(i) * 32)
def seg_dir(from_down, yaw): return rot_unity((-from_down, yaw, 0)) @ Vector((0, -1, 0))
def ride(th, sa, sl, fh): return fh + math.cos(math.radians(th)) * THIGH + math.cos(math.radians(sa)) * sl
RIDE_WHEEL = ride(TH_WHEEL, SH_WHEEL, SHIN_WHEEL, WHEEL_R)
RIDE_WALK = ride(TH_WALK, SH_WALK, SHIN_WALK, FOOT_WALK)
def hp(v): return Vector(v) + Vector((0, RIDE_WHEEL, 0))
def hip(i): return Vector((side_x(i) * HIP_X, 0, side_z(i) * HIP_Z))
def pod(s): return Vector((s * 2.15, 1.65, -0.2))
def engine(s, upper): return Vector((s * 1.25, 1.1 if upper else 0.3, -2.9))
SHELL_SIZE = [(1.15, 1.9, 0.16), (1.15, 1.9, 0.16), (1.15, 0.16, 2.05), (0.14, 1.6, 1.2), (0.14, 1.6, 1.2)]
SHELL_STOWED = [(0, -1.25, 0.53), (0, -1.25, -0.53), (0, -1.1, 0.7), (0.46, -1.2, 0), (-0.46, -1.2, 0)]
SHELL_STOWED_EULER = [(0, 0, 0), (0, 0, 0), (90, 0, 0), (0, 0, 0), (0, 0, 0)]
SHELL_DEPLOYED = [(0, -0.05, 0.95), (0, -0.05, -0.95), (0, 0.98, 0), (0.58, -0.1, 0), (-0.58, -0.1, 0)]
def thigh_frame(i): return rot_unity((-TH_WHEEL, leg_yaw(i), 0))
def shin_frame(i): return rot_unity((-SH_WHEEL, leg_yaw(i), 0))

# ----------------------------------------------------------------------------- the mech

joint(ROOT_NAME, (0, 0, 0))
J = "Chassis"
joint(J, hp((0, 0, 0)))
y = HULL_Y

# ---- hull: faceted armoured body, riveted plates
box("Hull", J, "Hull", hp((0, y, 0)), (3.5, 2.2, 5.4), taper_top=(0.78, 0.8), taper_front=(0.86, 0.72), bev=0.12,
    panels=[("x", 1), ("x", -1), ("y", 1), ("z", 1)])
box("Deck", J, "Hull", hp((0, y + 0.9, -0.2)), (2.8, 0.5, 4.4), taper_top=(0.9, 0.95), bev=0.06, panels=[("y", 1)])
box("Belly", J, "Frame", hp((0, y - 1.25, 0)), (2.6, 0.45, 4.4), bev=0.06)
box("Glacis", J, "Trim", hp((0, y + 0.35, 2.75)), (2.6, 1.2, 0.3), rot=(-35, 0, 0), bev=0.05, panels=[("z", 1)])
box("Nose", J, "Hull", hp((0, y - 0.55, 2.75)), (2.9, 0.8, 0.3), rot=(30, 0, 0), bev=0.05, panels=[("z", 1)])
rivets(J, hp((0, y + 0.35, 2.93)) , rot_unity((-35, 0, 0)) @ Vector((1, 0, 0)), rot_unity((-35, 0, 0)) @ Vector((0, 1, 0)), 9, 2, 0.28, 0.95,
       rot_unity((-35, 0, 0)) @ Vector((0, 0, 1)))
for s in (-1, 1):
    box("Headlight", J, "Trim", hp((s * 1.05, y + 0.05, 2.86)), (0.35, 0.18, 0.1), rot=(-20, 0, 0), bev=0.02)
    box("TowHook", J, "Metal", hp((s * 0.8, y - 0.9, 2.95)), (0.18, 0.28, 0.3), bev=0.03)
    box("SidePlate", J, "Trim", hp((s * 1.78, y + 0.05, 0.2)), (0.16, 1.3, 3.6), bev=0.03, panels=[("x", s)])
    rivets(J, hp((s * 1.87, y + 0.05, 0.2)), (0, 0, 1), (0, 1, 0), 12, 2, 0.3, 1.1, (s, 0, 0))
    box("Slit", J, "Frame", hp((s * 1.62, y + 0.85, 1.4)), (0.1, 0.22, 0.8), bev=0.0)
    box("Rail", J, "Metal", hp((s * 1.35, y + 1.2, -0.3)), (0.08, 0.08, 4.0), bev=0.0)
    for z in (-2.0, -0.3, 1.4):
        box("RailPost", J, "Metal", hp((s * 1.35, y + 1.1, z)), (0.08, 0.2, 0.08), bev=0.0)
    box("Stripe", J, "Accent", hp((s * 1.87, y + 0.62, 0.2)), (0.04, 0.08, 3.4), bev=0.0)
    box("Skirt", J, "Hull", hp((s * 1.62, y - 0.95, 0.0)), (0.2, 0.6, 3.0), rot=(0, 0, s * 12), bev=0.03)
    # Stencil, as on the reference sheet.
    text(J, '"IRON REQUIEM"', hp((s * 1.875, y + 0.25, 0.2)), (0, s * 90, 0), 0.34)
    text(J, "UNIT-06 // FIRE TEAM", hp((s * 1.875, y - 0.15, 0.2)), (0, s * 90, 0), 0.2)

    # Flank missile pods on swivel mounts.
    pc = pod(s)
    ball("PodMount", J, "Metal", hp((s * 1.85, pc.y, pc.z)), 0.5)
    pn = "PodL" if s < 0 else "PodR"
    joint(pn, hp(pc))
    box("Pod", pn, "Hull", hp(pc), (0.75, 1.1, 1.3), bev=0.05, panels=[("x", s)])
    box("PodHood", pn, "Trim", hp(pc + Vector((0, 0.62, 0.05))), (0.8, 0.12, 1.35), rot=(-4, 0, 0), bev=0.02)
    for a in (-1, 1):
        for b in (-1, 1):
            cyl("Tube", pn, "Frame", hp(pc + Vector((a * 0.18, b * 0.25, 0.62))), 0.16, 0.1, axis="z", segs=10)
    rivets(pn, hp(pc + Vector((s * 0.385, 0, 0))), (0, 0, 1), (0, 1, 0), 4, 2, 0.3, 0.8, (s, 0, 0), r=0.035)

    # Twin thrusters at the back, ribbed housings and glowing nozzles.
    for u in (0, 1):
        e = engine(s, u)
        cyl("Engine", J, "Frame", hp(e), 0.48, 1.5, axis="z", segs=16)
        for k in range(3):
            cyl("Rib", J, "Metal", hp(e + Vector((0, 0, -0.45 + k * 0.4))), 0.5, 0.08, axis="z", segs=16)
        cyl("Nozzle", J, "Metal", hp(e + Vector((0, 0, -0.85))), 0.52, 0.22, r2=0.44, axis="z", segs=16)
        cyl("EngGlow", J, "Reactor", hp(e + Vector((0, 0, -0.97))), 0.32, 0.03, axis="z", segs=16)

# Rear deck: grille, tool box, spare plates.
for k in range(5):
    box("Grille", J, "Frame", hp((0, y + 0.55 - k * 0.22, -2.72)), (1.4, 0.06, 0.1), bev=0.0)
box("ToolBox", J, "Trim", hp((0, y + 1.25, -2.0)), (1.6, 0.3, 0.7), bev=0.03)
box("Spare", J, "Hull", hp((0.6, y + 1.2, 1.6)), (0.9, 0.12, 0.7), rot=(0, 15, 0), bev=0.02)

# ---- turret: free traverse, long cannon, quad missile box
cyl("TurretRing", J, "Frame", hp((0, TURRET.y - 0.45, TURRET.z)), 1.0, 0.2, segs=24)
T = "Turret"
joint(T, hp(TURRET))
box("TurretBody", T, "Hull", hp(TURRET), (1.7, 0.75, 2.1), taper_top=(0.8, 0.8), taper_front=(0.8, 0.8), bev=0.06,
    panels=[("x", 1), ("x", -1), ("y", 1)])
box("TurretTop", T, "Trim", hp(TURRET + Vector((0, 0.45, -0.2))), (1.3, 0.2, 1.5), bev=0.03)
cyl("Hatch", T, "Hull", hp(TURRET + Vector((-0.35, 0.6, -0.4))), 0.32, 0.1, segs=14)
box("Periscope", T, "Frame", hp(TURRET + Vector((0.3, 0.62, 0.35))), (0.25, 0.18, 0.2), bev=0.01)
cyl("Antenna", T, "Metal", hp(TURRET + Vector((-0.6, 1.25, -0.6))), 0.025, 1.6, segs=6)
for s in (-1, 1):
    for k in range(3):
        cyl("Smoke", T, "Frame", hp(TURRET + Vector((s * 0.82, 0.1 + k * 0.17, 0.6))), 0.07, 0.35, rot=(-20, s * 25, 0), axis="z", segs=8)
rivets(T, hp(TURRET + Vector((0, 0.385, 0.95))), (1, 0, 0), (0, 1, 0), 6, 1, 0.22, 0.2, (0, 0, 1), r=0.035)
G = "Gun"
gp = TURRET + GUN
joint(G, hp(gp))
box("Mantlet", G, "Trim", hp(gp + Vector((0, -0.05, 0.15))), (0.7, 0.5, 0.4), bev=0.04)
cyl("Sleeve", G, "Hull", hp(gp + Vector((0, 0, 0.75))), 0.2, 0.9, axis="z", segs=12)
cyl("Cannon", G, "Metal", hp(gp + Vector((0, 0, 2.0))), 0.13, 3.6, axis="z", segs=12)
cyl("Evacuator", G, "Metal", hp(gp + Vector((0, 0, 2.2))), 0.19, 0.5, axis="z", segs=12)
box("Brake", G, "Frame", hp(gp + Vector((0, 0, 3.85))), (0.36, 0.3, 0.5), bev=0.03)
for k in (-1, 1):
    box("BrakeSlot", G, "Metal", hp(gp + Vector((k * 0.19, 0, 3.85))), (0.03, 0.18, 0.36), bev=0.0)
joint("Muzzle", hp(gp + MUZZLE))
mb = TURRET + MBOX
box("MissileBox", T, "Hull", hp(mb), (1.0, 0.95, 1.4), bev=0.05, panels=[("x", 1), ("y", 1)])
box("MissileFrame", T, "Frame", hp(mb + Vector((0, 0, 0.68))), (0.92, 0.88, 0.06), bev=0.0)
for a in (-1, 1):
    for b in (-1, 1):
        cyl("Warhead", T, "Glow", hp(mb + Vector((a * 0.22, b * 0.22, 0.71))), 0.14, 0.05, axis="z", segs=12)
box("MissileArm", T, "Metal", hp(mb + Vector((-0.55, -0.35, 0))), (0.12, 0.3, 0.6), bev=0.0)

# ---- legs: splayed to the corners, telescoping shins, segmented wheels, armour shells
for i, n in enumerate(LEGS):
    sx, yaw = side_x(i), leg_yaw(i)
    td, sd = seg_dir(TH_WHEEL, yaw), seg_dir(SH_WHEEL, yaw)
    TF, SF = thigh_frame(i), shin_frame(i)
    hipP = hp(hip(i))
    kneeP = hipP + td * THIGH
    ankleP = kneeP + sd * SHIN_WHEEL
    wheelP = ankleP + Vector((sx * OUTSET, 0, 0))

    H = "Hip_" + n
    joint(H, hipP)
    ball("HipJoint", H, "Metal", hipP, 0.75, segs=16)
    cyl("HipCap", H, "Frame", hipP, 0.42, 0.95, rot=(0, yaw, 0), axis="x", segs=14)
    mid = hipP + td * (THIGH * 0.5)
    box("Thigh", H, "Hull", mid, (0.75, THIGH, 0.85), rot=TF, bev=0.06, taper_top=(1.15, 1.1), panels=[("z", 1), ("z", -1)])
    cyl("Ram", H, "Metal", mid + TF @ Vector((0, 0, -0.5)), 0.09, 1.6, rot=TF, segs=8)
    cyl("RamSleeve", H, "Frame", mid + TF @ Vector((0, 0.45, -0.5)), 0.14, 0.7, rot=TF, segs=8)
    rivets(H, mid + TF @ Vector((0.38, 0, 0)), TF @ Vector((0, 1, 0)), TF @ Vector((0, 0, 1)), 6, 2, 0.32, 0.55, TF @ Vector((1, 0, 0)), r=0.035)

    K = "Knee_" + n
    joint(K, kneeP)
    ball("KneeJoint", K, "Metal", kneeP, 0.62, segs=16)
    cyl("KneeCap", K, "Frame", kneeP, 0.36, 0.85, rot=(0, yaw, 0), axis="x", segs=14)
    box("ShinSleeve", K, "Frame", kneeP + sd * 0.65, (0.6, 1.3, 0.66), rot=SF, bev=0.04, panels=[("z", 1)])
    box("Collar", K, "Metal", kneeP + sd * 1.25, (0.7, 0.14, 0.76), rot=SF, bev=0.02)
    M = "ShinMid_" + n
    joint(M, kneeP + sd * (SHIN_WHEEL * 0.5))
    box("ShinMid", M, "Metal", kneeP + sd * (SHIN_WHEEL * 0.5), (0.48, 1.3, 0.52), rot=SF, bev=0.03)
    Lo = "ShinLow_" + n
    joint(Lo, ankleP)
    box("ShinLow", Lo, "Frame", ankleP - sd * 0.65, (0.38, 1.3, 0.42), rot=SF, bev=0.03)
    ball("Ankle", Lo, "Metal", ankleP, 0.45)

    W = "Wheel_" + n
    joint(W, wheelP)
    cyl("Axle", W, "Metal", wheelP + Vector((-sx * 0.5, 0, 0)), 0.2, 0.5, axis="x", segs=10)
    Sp = "Spin_" + n
    joint(Sp, wheelP)
    cyl("Hub", Sp, "Metal", wheelP, 0.42, 0.95, axis="x", segs=16)
    for sgn in (-1, 1):
        cyl("Rim", Sp, "Frame", wheelP + Vector((sgn * 0.42, 0, 0)), 0.62, 0.08, axis="x", segs=16)
        for b in range(6):
            a = 360 * b / 6
            p = wheelP + Vector((sgn * 0.48, 0, 0)) + rot_unity((a, 0, 0)) @ Vector((0, 0.3, 0))
            cyl("Bolt", Sp, "Metal", p, 0.05, 0.06, axis="x", segs=6)
    for k in range(14):
        th = 360 * k / 14
        R = rot_unity((th, 0, 0))
        p = wheelP + R @ Vector((0, WHEEL_R - 0.15, 0))
        box("Tread", Sp, "Frame" if k % 2 else "Metal", p, (0.9, 0.3, 0.42), rot=(th, 0, 0), bev=0.04)
        box("Grip", Sp, "Frame", wheelP + R @ Vector((0, WHEEL_R - 0.01, 0)), (0.75, 0.06, 0.12), rot=(th, 0, 0), bev=0.0)

    # Shells in their stowed place on the thigh (the game slides them onto the wheel).
    for k in range(5):
        sp = hipP + TF @ Vector(SHELL_STOWED[k])
        Rk = TF @ rot_unity(SHELL_STOWED_EULER[k])
        S = "Shell_%s_%d" % (n, k)
        joint(S, sp)
        size = SHELL_SIZE[k]
        thin = min(range(3), key=lambda a: size[a])
        box("Shell", S, "Trim" if k < 2 else "Hull", sp, size, rot=Rk, bev=0.04, panels=[("xyz"[thin], 1)])
        # Rivet line along the plate's long edge.
        axes = [Rk @ Vector(v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
        longest = max(range(3), key=lambda a: size[a] if a != thin else -1)
        other = [a for a in range(3) if a not in (thin, longest)][0]
        rivets(S, sp + axes[thin] * (size[thin] * 0.5), axes[longest], axes[other], 5, 2,
               size[longest] * 0.2, size[other] * 0.75, axes[thin], r=0.03)

# ----------------------------------------------------------------------------- report

tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in scene.objects if o.type == "MESH")
print("UNIT-06: %d parts, %d triangles" % (sum(1 for o in scene.objects if o.type == "MESH"), tris))

# ----------------------------------------------------------------------------- pose (a port of the game's posing, for previews)

PARENT = {"Chassis": ROOT_NAME, "Turret": "Chassis", "Gun": "Turret", "Muzzle": "Gun", "PodL": "Chassis", "PodR": "Chassis"}
for n in LEGS:
    PARENT.update({"Hip_" + n: "Chassis", "Knee_" + n: "Hip_" + n, "ShinMid_" + n: "Knee_" + n,
                   "ShinLow_" + n: "Knee_" + n, "Spin_" + n: "Wheel_" + n})

def look_rotation(fwd, up):
    z = fwd.normalized(); x = up.cross(z).normalized(); y = z.cross(x)
    return Matrix((x, y, z)).transposed()

def trs(pos, rot=None):
    m = (rot if rot is not None else Matrix.Identity(3)).to_4x4()
    m.translation = Vector(pos)
    return m

def smooth(t): return t * t * (3 - 2 * t)

def pose(t, turret_yaw=0.0, gun_pitch=0.0):
    """Sets the joints for mode blend t (0 wheels, 1 walking) the way PlayerMech/Unit06Rig do."""
    e = smooth(t)
    W = {ROOT_NAME: Matrix.Identity(4)}
    local = {"Turret": rot_unity((0, turret_yaw, 0)), "Gun": rot_unity((gun_pitch, 0, 0))}
    def world(name, rot=None):
        if name in W: return W[name]
        par = PARENT[name]
        pw = world(par)
        m = pw @ trs(REST[name] - REST[par], rot if rot is not None else local.get(name))
        W[name] = m
        return m
    W["Chassis"] = trs((0, (1 - e) * RIDE_WHEEL + e * RIDE_WALK, 0))
    shin = SHIN_WHEEL + (SHIN_WALK - SHIN_WHEEL) * e
    foot_h = WHEEL_R + (FOOT_WALK - WHEEL_R) * e
    for i, n in enumerate(LEGS):
        sx, yaw = side_x(i), leg_yaw(i)
        a_wheel = hip(i) + seg_dir(TH_WHEEL, yaw) * THIGH + seg_dir(SH_WHEEL, yaw) * SHIN_WHEEL
        a_walk = hip(i) + seg_dir(TH_WALK, yaw) * THIGH + seg_dir(SH_WALK, yaw) * SHIN_WALK
        foot = a_wheel.lerp(a_walk, e) + Vector((sx * OUTSET, 0, 0)); foot.y = 0
        ankle = foot + Vector((0, foot_h, 0)) - Vector((sx * OUTSET, 0, 0))
        h = W["Chassis"] @ hip(i)
        to = ankle - h
        L1, L2 = THIGH, shin
        d = min(max(to.length, abs(L1 - L2) + 0.05), L1 + L2 - 0.01)
        dr = to.normalized()
        outward = rot_unity((0, yaw, 0)) @ Vector((0, 0, 1))
        v = outward + Vector((0, 1, 0))
        bend = (v - dr * v.dot(dr)).normalized()
        cos_a = max(-1, min(1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d)))
        sin_a = math.sqrt(1 - cos_a * cos_a)
        knee = h + L1 * (dr * cos_a + bend * sin_a)
        end = h + dr * d
        hinge = dr.cross(bend).normalized()
        rest_hinge = outward.cross(Vector((0, 1, 0))).normalized()
        def seg_rot(rest_dir, dir_now):
            now = look_rotation(dir_now, hinge.cross(dir_now))
            rest = look_rotation(rest_dir, rest_hinge.cross(rest_dir))
            return now @ rest.transposed()
        td, sd = seg_dir(TH_WHEEL, yaw), seg_dir(SH_WHEEL, yaw)
        Rh, Rk = seg_rot(td, (knee - h).normalized()), seg_rot(sd, (end - knee).normalized())
        W["Hip_" + n] = trs(h, Rh)
        W["Knee_" + n] = trs(knee, Rk)
        W["ShinMid_" + n] = trs(knee + Rk @ (sd * (shin * 0.5)), Rk)
        low = knee + Rk @ (sd * shin)
        W["ShinLow_" + n] = trs(low, Rk)
        W["Wheel_" + n] = trs(low + Vector((sx * OUTSET, 0, 0)))
        TF = thigh_frame(i)
        for k in range(5):
            w = smooth(max(0, min(1, (t - k * 0.08) / 0.68)))
            stowed_rot = TF @ rot_unity(SHELL_STOWED_EULER[k])
            sp = h + Rh @ (TF @ Vector(SHELL_STOWED[k]))
            so = (Rh @ stowed_rot).to_quaternion()
            wheel = W["Wheel_" + n].translation
            dp = wheel + Vector(SHELL_DEPLOYED[k])
            out = (wheel - low).normalized()
            pos = sp.lerp(dp, w) + Vector((0, 1, 0)) * (math.sin(w * math.pi) * 0.35) + out * (math.sin(w * math.pi) * 0.4)
            orient = so.slerp(Matrix.Identity(3).to_quaternion(), w).to_matrix()
            W["Shell_%s_%d" % (n, k)] = trs(pos, orient @ stowed_rot.transposed())
    U4 = U2B.to_4x4()
    for name, e_ in JOINTS.items():
        if name == ROOT_NAME: continue
        e_.matrix_world = U4 @ world(name) @ U4.transposed()

def rest_pose():
    for name, e_ in JOINTS.items():
        if name == ROOT_NAME: continue
        e_.matrix_world = Matrix.Translation(ub(REST[name]))

# ----------------------------------------------------------------------------- render

def render(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.05, 0.05, 0.055, 1)
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
    ground = bpy.context.active_object
    ground.data.materials.append(make_mat("Ground", (0.08, 0.075, 0.07), 0.9, 0.0))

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

    light("Key", "AREA", (-9, -10, 11), 3500, (1.0, 0.93, 0.85), 6)
    light("Rim", "AREA", (8, 9, 7), 2500, (0.6, 0.72, 1.0), 5)
    light("Fill", "AREA", (10, -7, 4), 900, (0.8, 0.85, 1.0), 7)

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 45
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(OPTS.get("samples", "48"))
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"
    scene.render.resolution_x = int(OPTS.get("w", "1200"))
    scene.render.resolution_y = int(OPTS.get("h", "900"))
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        scene.view_settings.view_transform = "Filmic"

    target = Vector((0, 0, 3.2))
    views = {
        "front34": Vector((-15.0, -19.0, 8.0)),
        "rear34": Vector((14.0, 18.0, 8.5)),
        "side": Vector((-24.0, -1.0, 4.5)),
    }
    for t in [float(x) for x in OPTS.get("modes", "0,1").split(",")]:
        pose(t, turret_yaw=-18.0)
        for name in OPTS.get("views", "front34,rear34").split(","):
            cam.location = views[name]
            cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
            scene.render.filepath = os.path.join(out_dir, "unit06_%s_%s.png" % ("wheels" if t == 0 else "walk" if t == 1 else "t%.2f" % t, name))
            try:
                bpy.ops.render.render(write_still=True)
            except RuntimeError:
                # Some Linux distro builds of Blender ship without the denoiser.
                scene.cycles.use_denoising = False
                bpy.ops.render.render(write_still=True)
            print("rendered", scene.render.filepath)
    bpy.data.objects.remove(ground)
    rest_pose()

if __name__ == "__main__" or "fbx" in OPTS or "render" in OPTS or "blend" in OPTS:
    if "render" in OPTS:
        render(OPTS["render"])

    if "blend" in OPTS:
        rest_pose()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OPTS["blend"]))

    if "fbx" in OPTS:
        rest_pose()
        os.makedirs(os.path.dirname(os.path.abspath(OPTS["fbx"])), exist_ok=True)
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
