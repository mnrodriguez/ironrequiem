# Iron Requiem

An original mecha game for Android, made in Unity 6. Every mission damages the pilot, and every return to base patches him with cyber implants: stronger mech, less human. The campaign ends with a suicide run on the invading mothership.

Design doc: [docs/GDD.md](docs/GDD.md)

## Requirements

- Unity **6000.7.0f1** with Android Build Support (OpenJDK, SDK & NDK)
- Git LFS (`git lfs install` once per machine)

## First-time setup

1. Clone the repo and open the folder in Unity Hub (**Add project from disk**).
2. Unity imports the packages listed in `Packages/manifest.json` (URP, Input System). If it asks to enable the new Input System backends, click **Yes**. Unity restarts.
3. On first load the editor script runs **Iron Requiem → Run Project Setup** automatically. It:
   - creates a mobile URP asset in `Assets/_Project/Settings` and assigns it in Graphics and Quality settings,
   - creates the base materials in `Assets/_Project/Resources`,
   - sets Android player settings (IL2CPP, ARM64, landscape, min API 28, `com.mnrodriguez.ironrequiem`),
   - creates `Assets/_Project/Scenes/Main.unity` and adds it to the build,
   - switches the build target to Android.
   You can run it again any time from the **Iron Requiem** menu.
4. Open `Assets/_Project/Scenes/Main.unity` and press **Play**.
5. Commit the generated `ProjectSettings/`, `Assets/**/*.meta` and the new assets.

If a package version in the manifest doesn't exist for your editor, Unity will say so in the Package Manager. Pick the version it suggests.

## Testing

- **In the editor:** WASD to move, hold the right mouse button to look, left mouse to fire, Space to boost, Q to switch between wheels and walking. A gamepad also works.
- **Touch in the editor:** open **Window → General → Device Simulator** and choose a phone.
- **On a phone:** File → Build Profiles → Android → Build And Run, with the phone connected over USB and USB debugging on.
- **Reset progress:** Iron Requiem → Clear Save Data.
- **Mech model:** run **Iron Requiem → Build Mech Model (Blender)** once (needs Blender installed). Until then the mech uses the primitive blockout.
- **Tune the mech's feel:** in Play mode select **Player Mech** in the Hierarchy and open **Tuning** in the Inspector. Changes apply live but reset when you stop; copy the values you like into `Scripts/Gameplay/Mech/MechTuning.cs`.

## Layout

```
Assets/_Project/
  Scripts/Core      game loop, camera, atmosphere, combat helpers
  Scripts/Gameplay  player mech, enemies, mission controller
  Scripts/Gameplay/Mech  UNIT-06 rig (primitives + leg IK), feet, model attach, tuning
  Scripts/Input     touch / keyboard / gamepad input
  Scripts/UI        prototype HUD and menus (IMGUI)
  Scripts/Data      implants, missions, pilot save, story text
  Editor            one-click project setup
  Art Audio Materials Prefabs Scenes Settings Resources
docs/GDD.md         game design document
docs/MECH_DESIGN.md the UNIT-06 wheel-walker design, modes and movement feel
```
