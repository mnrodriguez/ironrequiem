# The Mech: UNIT-06 wheel-walker

The pilot's machine, from Martin's own concept sheet ("Iron Requiem Transformation Blueprint"): an armoured hull on four splayed legs, each ending in a segmented wheel. It drives fast on its wheels and, when the ground turns hostile, slides armour shells down over the wheels and walks on them as feet. Stencilled on the hull: **"IRON REQUIEM" UNIT-06 // FIRE TEAM**.

## Design pillars

1. **Built out of necessity.** Every part has a job: wheels for speed, legs for rough ground, armour that doubles as feet, a turret that fights while the hull drives.
2. **Two modes, one machine.** It changes mode on the move. The change is a visible, staged mechanical sequence, never a pop.
3. **Heavy, armed, beaten up.** A faceted, riveted hull, gun-metal olive paint, a long cannon, missiles everywhere.
4. **Moves like a machine.** Suspension springs, servo turret with overshoot, steering wheels, planted feet.

## Silhouette and parts

About 6.5 m tall to the turret top in wheel mode, about 7 m wide across the wheels.

| Part | Description |
|---|---|
| Hull | Faceted armoured body, hexagonal in profile: sloped glacis and nose, riveted side plates with the stencil, vision slits, grab rails, side skirts, rear grille and tool box. |
| Turret | Free 360° traverse on a ring. Long cannon with fume evacuator and a slotted muzzle brake, smoke launchers, hatch, periscope, antenna. |
| Missile box | Four-cell launcher riding on the turret, red-lit warheads. |
| Flank pods | A 2x2 missile pod on a swivel mount on each side. They pitch with the aim and swing up to 25° toward it. |
| Thrusters | Two ribbed engines on each side at the back, glowing nozzles. They power the boost jump in both modes. |
| Legs | Ball hip, armoured thigh with a hydraulic ram, ball knee, then a three-stage telescoping shin. |
| Wheels | Outboard on an axle stub: hub with bolted rims and 14 chunky tread segments. |
| Shells | Five armour plates per leg (front, rear, top, two sides). In wheel mode they ride on the thigh as armour; in walking mode they close round the wheel into a solid foot. |

## The two modes

| | Wheel mode | Walking mode |
|---|---|---|
| Speed | About 2x the pilot's Speed stat | About 0.7x |
| Handling | Drives like a heavy car: the hull turns toward the stick and drives along its nose, front wheels steer, rear wheels counter-steer a little, it drifts a bit in hard turns. Pull back on the stick to reverse. | Legs go any way the stick says (it can strafe); the hull swings round to face the aim. |
| Body | Rides low on suspension, rolls out of turns, squats when it accelerates and dips its nose when it brakes. | Stands tall; feet stay planted and step in diagonal pairs, landing where the hull will be. Each footfall throws dust and kicks the camera. |
| Aim | Shots spread more | Steadier aim |
| Damage taken | Full | 70% (the shells close round the wheels), and hits rock it less |

**Changing mode** (MODE button on touch, Q on keyboard, Y/north on a gamepad): about 1.3 s. The shins telescope out or in, and the five shells travel one after another between the thigh and the wheel, lifting clear on the way. It can keep moving slowly while it changes, then locks with a clunk, a camera hit and dust. It can't start a boost jump mid-change.

## Weapons

- **Turret cannon:** aims at the centre-screen aim point whatever the hull is doing. The turret traverses at a fixed top speed and settles with a little overshoot; it only fires once it has come round to within 30° of the aim. The barrel recoils on each shot.
- **Flank missiles:** every fourth shot the pods add a slower, heavier missile, left and right in turn.

## Paint

- **Hull:** field olive, drifting to bare gunmetal as the pilot loses humanity.
- **Frame and joints:** near-black. **Metal:** worn steel. **Accents:** faded hazard orange stripes.
- **Glow:** red missile warheads, orange thruster nozzles.

All tuning values are on the **Player Mech** object's **Tuning** section in the Inspector during Play mode. Values changed in Play mode reset when you stop, so copy the ones you like into `MechTuning.cs`.

## How it is built

- `Unit06Layout.cs` holds every measurement (leg lengths, angles, shell poses).
- `Unit06Rig.cs` builds the joints and a primitive blockout, solves each leg with two-bone IK (with a telescoping shin), places the wheels and slides the shells.
- `QuadFeet.cs` places the feet: wheels follow the hull, walking feet plant and step in diagonal pairs.
- `PlayerMech.cs` runs the movement, the mode change, the turret and the weapons.

## The model

The art model is built by a Blender script, [`ArtSource/Mech/build_unit06.py`](../ArtSource/Mech/build_unit06.py), and exported to `Assets/_Project/Resources/Mech/UNIT06.fbx`. It is about 29,000 triangles of rigid hard-surface parts, with rivets and the stencil as real geometry.

- It is built in the rig's rest pose (wheel mode, turret forward). Every part sits under an empty named after the Unity joint that moves it (`Chassis`, `Turret`, `Gun`, `PodL`, `Hip_FL`, `Knee_FL`, `ShinMid_FL`, `ShinLow_FL`, `Wheel_FL`, `Spin_FL`, `Shell_FL_0` to `_4`, and so on). At runtime `MechModel.cs` moves each part onto the matching joint, so the movement code animates it without skinning.
- Material names (`Hull`, `Trim`, `Frame`, `Accent`, `Metal`, `Glow`, `Reactor`) are swapped for the game's own materials.
- If the FBX is missing, the primitive blockout is used instead.
- The script's measurements match `Unit06Layout.cs`. Change both together.

Build or rebuild it from Unity with **Iron Requiem → Build Mech Model (Blender)** (or **... + Preview Renders**, which renders both modes). Blender must be installed; if it isn't on the PATH, use **Iron Requiem → Set Blender Path...**. The build also deletes the old `DIRGE.fbx` if it is still there. From a terminal:

```
blender -b -P ArtSource/Mech/build_unit06.py -- --fbx Assets/_Project/Resources/Mech/UNIT06.fbx --render ArtSource/Mech/previews --modes 0,0.5,1
```

`--blend file.blend` also saves a Blender file to refine by hand. Keep the empties' names, and parent any new piece to the right empty in the rest pose.

The next step for the look of the reference sheet (rust, chipped paint, grime) is a painted or baked texture pass on top of this geometry.
