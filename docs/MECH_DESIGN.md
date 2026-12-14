# The Mech: HF-6 "DIRGE"

The pilot's machine. An original design for Iron Requiem: a modern heavy humanoid frame, closer to today's giant-robot films and anime than to 80s boxy robots, and not based on any existing franchise's mech.

## Design pillars

1. **Humanoid, but not human.** Real shoulders, elbows, knees and a waist, with proportions pushed toward a heavyweight boxer: a huge upper body on thick, bent legs. The head is small and sunk between raised collar armour, so the chest reads as the "face" of the machine. The pilot sits in the chest, behind the hatch.
2. **Heavy and loaded.** Every surface carries something: arm weapons, a shoulder missile pod, a folded long-range cannon, a reactor backpack with two large thrusters. The silhouette is wide at the shoulders and has weight low in the feet.
3. **Machinery you can see.** Exposed joints, hydraulic pistons behind the knees that extend and retract as the legs move, and heat vents. It should look serviced, patched and old.
4. **Moves like a machine.** It never snaps. Every part has mass, a servo that drives it, and a little overshoot when it stops.

## Silhouette and proportions

About 6.3 m tall, roughly 4 m across the shoulders.

| Part | Description |
|---|---|
| Head | Small armoured sensor block with a single horizontal visor slit and one swept sensor fin. Sunk low between collar plates. Visor colour follows the pilot's humanity (cyan → red). |
| Chest | The biggest mass. Wide upper chest that flares at the top into a V, a cockpit hatch at the front with hazard markings, side vent slats. |
| Backpack | Reactor block with a glowing core strip and two large thruster nozzles angled down and back. These are the boost-jump engines. |
| Shoulders | Oversized layered pauldrons that slope outward, over exposed ball joints. |
| Left shoulder | Six-cell missile pod (visual for now, future secondary weapon). |
| Right shoulder | Long-range rail cannon folded along the shoulder, barrel forward over the shoulder (visual for now). |
| Right arm | Heavy forearm with a three-barrel rotary autocannon. The barrels spin up when firing. |
| Left arm | Slab shield on the outside of the forearm, with a twin-barrel cannon under it. |
| Waist and pelvis | Exposed waist joint (the torso twists here), pelvis with front and side skirt armour. |
| Legs | Armoured thighs, big knee caps, heavy calves, hydraulic pistons behind each knee, wide flat feet with a toe plate and a heel spur. Knees always stay bent. |

## Paint

- **Hull:** gunmetal blue-grey. It drifts from a soldier's olive toward bare gunmetal as the pilot loses humanity.
- **Frame and joints:** near-black.
- **Accents:** faded hazard orange, only on the hatch, thigh plates and pauldron trims.
- **Glow:** visor (humanity-driven) and the reactor strip.

## How it moves

| Feature | What the player sees |
|---|---|
| Inertia | Takes about 0.7 s to reach full speed and leans into it, and skids to a stop over about half a second. Air control is weak. |
| Legs vs torso | The legs turn toward where it walks at a limited rate. The torso twists toward the aim on its own servo. It strafes by turning its legs up to 75° off the aim, and backs up by walking backward. Standing still, if the aim swings past about 70°, the legs step around to follow. |
| Footsteps | Procedural: each foot stays planted in the world while the body passes over it, then lifts, swings and slams down ahead. Cadence rises with speed (about 2 steps a second walking, 3.5 at full speed). Each footfall dips the hips, kicks the camera and throws dust. |
| Servos | The torso traverses at a fixed maximum speed, then settles with a small overshoot. Arms pitch to the aim. The head tracks faster than the torso. |
| Settling | When it stops, it rocks back on its springs and takes one last shuffle step to square its feet. |
| Boost jump | Short crouch wind-up while the thrusters ignite, then launch with a camera kick and a wider field of view. The legs tuck in the air. |
| Landing | Deep crouch that scales with fall speed, a heavy camera hit, dust, and a short recovery when it can barely accelerate. |
| Firing | Arms alternate, each kicks back with recoil, and the rotary barrels spin. |

All of the tuning values are on the **Player Mech** object's **Tuning** section in the Inspector during Play mode, so they can be tweaked live. Values changed in Play mode reset when you stop, so copy the ones you like into `MechTuning.cs`.

## The model

The DIRGE's art model is built by a Blender script, [`ArtSource/Mech/build_dirge.py`](../ArtSource/Mech/build_dirge.py), and exported to `Assets/_Project/Resources/Mech/DIRGE.fbx`. It is about 6,800 triangles, made of rigid hard-surface parts.

- Every part is parented to an empty named after the Unity joint that moves it (`Pelvis`, `Waist`, `Head`, `ShoulderL`, `Elbow_L`, `Forearm_L`, `Barrels`, `HipL`, `Knee_L`, `Foot_L`, and so on). At runtime `MechModel.cs` moves each part onto the matching joint of the procedural rig, so the movement code animates it without skinning.
- Material names (`Hull`, `Trim`, `Frame`, `Accent`, `Metal`, `Glow`, `Reactor`) are swapped for the game's own materials, so the paint still follows the pilot's humanity.
- If the FBX is missing, the primitive blockout in `MechRig.cs` is used instead.

Build or rebuild it from Unity with **Iron Requiem → Build Mech Model (Blender)** (or **... + Preview Renders**). Blender must be installed; if it isn't on the PATH, use **Iron Requiem → Set Blender Path...**. Commit the generated FBX (Git LFS tracks it). From a terminal it's:

```
blender -b -P ArtSource/Mech/build_dirge.py -- --fbx Assets/_Project/Resources/Mech/DIRGE.fbx --render ArtSource/Mech/previews
```

`--blend file.blend` also saves a Blender file to refine by hand. Keep the empties' names and pivots, and parent any new piece to the right empty.

Routes to more detail, in order of recommendation:

1. **Refine in Blender by hand**: curved armour, panel lines, decals and a texture pass on top of the scripted base.
2. **Commission or buy** a hard-surface mech that fits this sheet, then split it into parts parented to the same empties.
3. **Free or CC0 models** as placeholders. Most free humanoid mechs are low-detail or fan art of existing franchises, so check each one's licence and originality first.
