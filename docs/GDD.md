# Iron Requiem: Game Design Document (v0.1)

> *Every time you come home, there is less of you to bring.*

## Pitch

The world has been invaded. You are a mech pilot. Every sortie damages you, and every time you return the base's surgeons patch you with cybernetic implants. They are not optional. Each implant makes the mech stronger and the pilot less human. The missions grow grimmer, the pilot grows colder, and the campaign ends with a one-way run that carries the mech's reactor into the heart of the invading mothership.

**Platform:** Android phones (landscape), Unity 6 (6000.7), URP.
**Camera:** Third-person, over the shoulder.
**Genre:** Mission-based mech action with a progression system that is also the story.

## Tone and inspiration

Martin's song is the mood reference: a D minor symphonic folk-rock anthem that starts as a hushed, intimate verse in a surgical bay and builds to a raging, operatic finale that cuts to a single held piano chord. The game follows the same arc:

| Song section | Game phase | Feel |
|---|---|---|
| Verse 1 (hushed, close) | Missions 1–2 | Naive soldier, warm colour, letters home |
| Chorus (driving rock) | Combat | Heavy, fast, loud mech fights |
| Verse 2 (grittier) | Missions 3–4 | Anger, revenge, the hangar gets darker |
| Bridge (bass and floor toms) | Mission 5 | No reinforcements, the mothership arrives |
| Final chorus and outro | REQUIEM | Carrier drop into the citadel, reactor overload, cut to black |

The song's lyrics stay inspiration only. All in-game text is original.

## Core loop

1. **Briefing:** the mission, plus the pilot's medical note and current implants.
2. **Mission:** third-person mech combat. Destroy the target number of hostiles, then reach the extraction beacon.
3. **Maintenance bay:** damage taken decides how many patches are needed (1–3, or 3 if the mech was destroyed). For each patch, the next body part in line is replaced. The player picks **which** implant (two options), never **whether**.
4. **Pilot log:** a short line from the pilot whose tone depends on remaining humanity.
5. Back to the briefing for the next mission. If the mech was destroyed, the mission repeats.

## Humanity

Humanity starts at 100 and only goes down. Every implant costs some, and the cost grows as the surgeons work inward (hand → arm → legs → ribs → lungs → eyes → spine → heart → voice → limbic system → memory).

| Humanity | Tier | What changes |
|---|---|---|
| 80–100 | HUMAN | Hopeful logs, warm colours, cyan cockpit light |
| 60–79 | SCARRED | Nightmares, phantom limbs |
| 40–59 | BITTER | Hate and revenge, volunteers for everything |
| 20–39 | HOLLOW | Flat affect, memories replaced by targeting data |
| 0–19 | MACHINE | Refers to itself as "the unit", heart rate N/A |

Lower humanity also drains colour from the world (post-processing saturation), raises contrast, and turns the mech's paint and cockpit light from olive/cyan to gunmetal/red.

**If humanity reaches 0** before the last mission, command skips ahead: "There is nothing left to send home." The machine goes straight to Operation REQUIEM.

## Implants

Each body part offers two implants with different stat boosts (armor, speed, damage, fire rate, boost fuel). Once every part is metal, further patches are "Redundant Plating". Full list: `Assets/_Project/Scripts/Data/Implants.cs`.

## Missions

| # | Codename | Setting | Goal |
|---|---|---|---|
| 1 | FIRST LIGHT | Ward 9 evacuation line | Cover the last convoy |
| 2 | ASHFALL | Halvard refinery | Burn out a drone nest |
| 3 | GLASS ORCHARD | Lumen greenhouse district | Scorched earth: deny the district |
| 4 | IRON LITANY | Cathedral Ridge | Fight through a dead company's mechs |
| 5 | BLACK TIDE | Southern coast | Hold the beach alone against the landing fleet |
| 6 | REQUIEM | The citadel (mothership) | Carrier drop, destroy 3 shield pylons, walk the reactor into the core |

Each mission increases enemy count, spawn rate, toughness and the share of walkers.

## The mech

The UNIT-06, a wheel-walker: an armoured hull on four legs that end in wheels. It drives fast in wheel mode and, at the press of MODE, closes armour shells over the wheels and walks on them. No free flight. Full design and movement feel: [MECH_DESIGN.md](MECH_DESIGN.md).

- **Wheel mode:** fast and car-like. The hull steers toward the stick, the wheels steer and roll, the body rolls and squats on its suspension. Pull back to reverse.
- **Walking mode:** slow, can strafe, steadier aim, takes 30% less damage. The feet plant and step in diagonal pairs.
- **Changing mode:** about 1.3 s, on the move, as a staged sequence of telescoping shins and sliding armour.
- **Boost jump:** a short crouch wind-up, then the back thrusters launch a long leap in the move direction. Holding Boost in the air burns fuel to glide further. Fuel regenerates on the ground.
- **Turret:** the cannon aims at the centre-screen aim point whatever the hull does and fires once the turret has come round; every fourth shot the flank pods add a missile. Light aim assist on touch.

## Enemies

- **Drone:** fast and fragile. Rushes the pilot and detonates.
- **Walker:** keeps its distance, strafes and shells the pilot.
- **Shield pylon** (finale): static and heavily armored, fires from range. All three must fall to drop the core's shield.

## Finale: REQUIEM

A carrier drone flies the mech over the citadel and drops it inside the walls (controls locked until landing). The reactor has been modified and cannot shut down. Destroy the three pylons, the shield collapses, and reaching the core starts the overload: the screen burns to white, and the ending plays as lines of text on black. The ending changes slightly depending on whether any humanity is left.

## Controls (Android)

| Action | Touch | Gamepad | Keyboard/mouse (editor) |
|---|---|---|---|
| Move | Left side, floating stick | Left stick | WASD |
| Look / aim | Drag on the right side (also while holding Fire) | Right stick | Hold right mouse and move |
| Fire | FIRE button | Right trigger | Left mouse |
| Boost | BOOST button | South button / left trigger | Space |
| Change mode (wheels / walking) | MODE button | North button | Q |

## Prototype scope (this build)

Everything is built from primitives in code, so the repo needs no binary assets yet:

- Full campaign loop: title, briefing, mission, maintenance bay, logs, ending, with a save to PlayerPrefs.
- Six missions with procedural ruins, drones, walkers, extraction beacon, carrier drop and pylons/core finale.
- Humanity-driven visuals (desaturation, mech colours) and text.
- IMGUI HUD and menus with touch controls.

## Next steps

1. Playtest feel on a device: camera sensitivity, stick size, aim assist strength.
2. Real mech and enemy models (Blender → FBX via Git LFS) and a UGUI/UI Toolkit interface.
3. Audio: Martin's song for the finale and title, with stems or an adaptive mix for combat.
4. Hangar scene between missions (the surgery as a short staged sequence).
5. More objective types (escort, defend, boss walkers) and mission-specific set pieces.
6. Particle effects, damage decals and screen-space effects tuned for mobile.
