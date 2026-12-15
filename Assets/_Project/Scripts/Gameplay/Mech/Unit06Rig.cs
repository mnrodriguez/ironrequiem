using System.Collections.Generic;
using UnityEngine;
using L = IronRequiem.Unit06Layout;

namespace IronRequiem
{
    /// <summary>
    /// The UNIT-06 wheel-walker: an armoured hull on four splayed legs, each ending in a
    /// segmented wheel. A free turret with a long cannon and a missile box, swivelling missile
    /// pods on the flanks, twin thrusters at the back. Every joint is built with no rotation in
    /// the rest pose (wheel mode), so a model's parts keep their rest pose relative to the joint
    /// that moves them, and posing a joint means rotating it away from rest.
    /// </summary>
    public class Unit06Rig
    {
        public class Leg
        {
            public Transform Hip, Knee, ShinMid, ShinLow, Wheel, Spin;
            public readonly Transform[] Shells = new Transform[5];
            public Quaternion RestThigh, RestShin;   // rest frames of the segments
            public Vector3 RestThighDir, RestShinDir, RestHinge;
        }

        public Transform Root, Chassis, Turret, Gun, Muzzle, MissileMuzzle;
        public readonly Transform[] Pods = new Transform[2];
        public readonly Transform[] PodMuzzles = new Transform[2];
        public readonly Leg[] Legs = new Leg[4];
        readonly List<Transform> flames = new List<Transform>();

        /// <summary>Every joint by name, and its rest position in the mech's frame.</summary>
        public readonly Dictionary<string, Transform> JointsByName = new Dictionary<string, Transform>();
        readonly Dictionary<Transform, Vector3> restPos = new Dictionary<Transform, Vector3>();

        Material hull, trim, frame, accent, metal, glow, reactor, flame, flameCore;

        public const string ModelResource = "Mech/UNIT06";

        public static Unit06Rig Build(Transform root, float humanity01)
        {
            var rig = new Unit06Rig { Root = root };
            rig.MakeMaterials(humanity01);
            rig.BuildHull();
            rig.BuildTurret();
            for (int i = 0; i < 4; i++) rig.BuildLeg(i);

            var model = Resources.Load<GameObject>(ModelResource);
            if (model != null && MechModel.Attach(rig, model, rig.MaterialFor))
                rig.RemoveBlockout();
            return rig;
        }

        void MakeMaterials(float h)
        {
            // Field olive, drifting to bare gunmetal as the pilot turns to metal.
            hull = Prims.Lit(Color.Lerp(new Color(0.3f, 0.31f, 0.3f), new Color(0.27f, 0.29f, 0.2f), h));
            trim = Prims.Lit(Color.Lerp(new Color(0.4f, 0.4f, 0.4f), new Color(0.36f, 0.36f, 0.29f), h));
            frame = Prims.Lit(new Color(0.09f, 0.09f, 0.085f));
            metal = Prims.Lit(new Color(0.45f, 0.44f, 0.42f));
            accent = Prims.Lit(new Color(0.75f, 0.36f, 0.1f));
            glow = Prims.Glow(new Color(1f, 0.12f, 0.08f), 3f);
            reactor = Prims.Glow(new Color(1f, 0.5f, 0.15f), 2.5f);
            flame = Prims.Glow(new Color(1f, 0.5f, 0.18f), 6f);
            flameCore = Prims.Glow(new Color(1f, 0.85f, 0.6f), 8f);
        }

        /// <summary>The game's material for a model material name (Hull, Trim, Frame, Accent, Metal, Glow, Reactor).</summary>
        public Material MaterialFor(string modelMaterial)
        {
            string n = modelMaterial.ToLowerInvariant();
            if (n.StartsWith("trim")) return trim;
            if (n.StartsWith("frame")) return frame;
            if (n.StartsWith("accent")) return accent;
            if (n.StartsWith("metal")) return metal;
            if (n.StartsWith("glow")) return glow;
            if (n.StartsWith("reactor")) return reactor;
            return hull;
        }

        /// <summary>Removes the primitive blockout once a model is attached; keeps the flames.</summary>
        void RemoveBlockout()
        {
            var keep = new HashSet<Transform>();
            foreach (var f in flames) foreach (Transform c in f) keep.Add(c);
            foreach (var r in Root.GetComponentsInChildren<MeshRenderer>(true))
            {
                if (keep.Contains(r.transform) || r.GetComponent<MechModel.Part>() != null) continue;
                Object.Destroy(r.gameObject);
            }
        }

        /// <summary>A joint's rest pose in the mech's frame (position only: rest rotations are identity).</summary>
        public Vector3 RestPosition(Transform joint) => restPos[joint];

        // ------------------------------------------------------------------ build

        Vector3 Hp(Vector3 p) => p + new Vector3(0f, L.RideWheel, 0f);   // hip-plane space to mech space

        void BuildHull()
        {
            Chassis = Joint("Chassis", Root, Hp(Vector3.zero));
            float y = L.HullY;
            Box(Chassis, Hp(new Vector3(0f, y, 0f)), new Vector3(3.5f, 2.2f, 5.4f), hull);
            Box(Chassis, Hp(new Vector3(0f, y + 0.9f, -0.2f)), new Vector3(2.8f, 0.5f, 4.4f), hull);
            Box(Chassis, Hp(new Vector3(0f, y - 1.25f, 0f)), new Vector3(2.6f, 0.45f, 4.4f), frame);
            Box(Chassis, Hp(new Vector3(0f, y + 0.35f, 2.75f)), new Vector3(2.6f, 1.2f, 0.3f), trim, new Vector3(-35f, 0f, 0f));
            Box(Chassis, Hp(new Vector3(0f, y - 0.55f, 2.75f)), new Vector3(2.9f, 0.8f, 0.3f), hull, new Vector3(30f, 0f, 0f));
            for (int s = -1; s <= 1; s += 2)
            {
                Box(Chassis, Hp(new Vector3(s * 1.78f, y + 0.05f, 0.2f)), new Vector3(0.16f, 1.3f, 3.6f), trim);
                Box(Chassis, Hp(new Vector3(s * 1.62f, y + 0.85f, 1.4f)), new Vector3(0.1f, 0.22f, 0.8f), frame);
                Box(Chassis, Hp(new Vector3(s * 1.35f, y + 1.2f, -0.3f)), new Vector3(0.08f, 0.08f, 4.0f), metal);
                Box(Chassis, Hp(new Vector3(s * 1.79f, y + 0.6f, 0.2f)), new Vector3(0.06f, 0.1f, 3.4f), accent);

                // Missile pods on swivel mounts.
                int i = s < 0 ? 0 : 1;
                var pc = L.SidePod(s);
                Ball(Chassis, Hp(new Vector3(s * 1.85f, pc.y, pc.z)), 0.5f, metal);
                var pod = Joint(i == 0 ? "PodL" : "PodR", Chassis, Hp(pc));
                Pods[i] = pod;
                Box(pod, Hp(pc), new Vector3(0.75f, 1.1f, 1.3f), hull);
                for (int a = -1; a <= 1; a += 2)
                    for (int b = -1; b <= 1; b += 2)
                        Cyl(pod, Hp(pc + new Vector3(a * 0.18f, b * 0.25f, 0.62f)), 0.16f, 0.1f, frame, Vector3.zero, 'z');
                PodMuzzles[i] = Joint("PodMuzzle", pod, Hp(pc + new Vector3(0f, 0f, 0.8f)));

                // Twin thrusters at the back.
                for (int u = 0; u < 2; u++)
                {
                    var e = L.Engine(s, u);
                    Cyl(Chassis, Hp(e), 0.48f, L.EngineLength, frame, Vector3.zero, 'z');
                    Cyl(Chassis, Hp(e + new Vector3(0f, 0f, -0.78f)), 0.52f, 0.12f, metal, Vector3.zero, 'z');
                    Cyl(Chassis, Hp(e + new Vector3(0f, 0f, -0.85f)), 0.32f, 0.03f, reactor, Vector3.zero, 'z');
                    var pivot = Joint("Flame", Chassis, Hp(e + new Vector3(0f, 0f, -0.85f)));
                    // Flames point backward: primitives along the pivot's local -z.
                    var outer = Prims.Part(PrimitiveType.Cylinder, pivot, new Vector3(0f, 0f, -0.9f), new Vector3(0.55f, 0.9f, 0.55f), flame);
                    var core = Prims.Part(PrimitiveType.Cylinder, pivot, new Vector3(0f, 0f, -0.55f), new Vector3(0.28f, 0.55f, 0.28f), flameCore);
                    outer.transform.localRotation = core.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
                    outer.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    core.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    pivot.gameObject.SetActive(false);
                    flames.Add(pivot);
                }
            }
        }

        void BuildTurret()
        {
            var tp = L.TurretPivot;
            Cyl(Chassis, Hp(new Vector3(0f, tp.y - 0.45f, tp.z)), 1.0f, 0.2f, frame, Vector3.zero);
            Turret = Joint("Turret", Chassis, Hp(tp));
            Box(Turret, Hp(tp), new Vector3(1.7f, 0.75f, 2.1f), hull);
            Box(Turret, Hp(tp + new Vector3(0f, 0.45f, -0.2f)), new Vector3(1.3f, 0.2f, 1.5f), trim);
            Cyl(Turret, Hp(tp + new Vector3(-0.6f, 1.25f, -0.6f)), 0.025f, 1.6f, metal, Vector3.zero);

            var gp = tp + L.GunPivot;
            Gun = Joint("Gun", Turret, Hp(gp));
            Box(Gun, Hp(gp + new Vector3(0f, -0.05f, 0.15f)), new Vector3(0.7f, 0.5f, 0.4f), trim);
            Cyl(Gun, Hp(gp + new Vector3(0f, 0f, 2.0f)), 0.13f, 3.6f, metal, Vector3.zero, 'z');
            Cyl(Gun, Hp(gp + new Vector3(0f, 0f, 3.8f)), 0.21f, 0.45f, frame, Vector3.zero, 'z');
            Muzzle = Joint("Muzzle", Gun, Hp(gp + L.GunMuzzle));

            var mb = tp + L.MissileBox;
            Box(Turret, Hp(mb), new Vector3(1.0f, 0.95f, 1.4f), hull);
            for (int a = -1; a <= 1; a += 2)
                for (int b = -1; b <= 1; b += 2)
                    Cyl(Turret, Hp(mb + new Vector3(a * 0.22f, b * 0.22f, 0.71f)), 0.14f, 0.05f, glow, Vector3.zero, 'z');
            MissileMuzzle = Joint("MissileMuzzle", Turret, Hp(mb + new Vector3(0f, 0f, 0.9f)));
        }

        void BuildLeg(int i)
        {
            var leg = new Leg();
            Legs[i] = leg;
            string n = L.LegNames[i];
            float sx = L.SideX(i), yaw = L.LegYaw(i);
            leg.RestThigh = L.ThighRestFrame(i);
            leg.RestShin = L.ShinRestFrame(i);
            leg.RestThighDir = L.SegmentDir(L.ThighWheel, yaw);
            leg.RestShinDir = L.SegmentDir(L.ShinAngleWheel, yaw);
            // The knee hinge: across the leg's plane (see SolveLeg's bend direction).
            leg.RestHinge = Vector3.Cross(Quaternion.Euler(0f, yaw, 0f) * Vector3.forward, Vector3.up).normalized;

            var hipP = Hp(L.Hip(i));
            var kneeP = hipP + leg.RestThighDir * L.ThighLength;
            var ankleP = kneeP + leg.RestShinDir * L.ShinWheel;
            var wheelP = ankleP + new Vector3(sx * L.WheelOutset, 0f, 0f);
            var thighE = leg.RestThigh.eulerAngles;
            var shinE = leg.RestShin.eulerAngles;

            leg.Hip = Joint("Hip_" + n, Chassis, hipP);
            Ball(leg.Hip, hipP, 0.75f, metal);
            Box(leg.Hip, hipP + leg.RestThighDir * (L.ThighLength * 0.5f), new Vector3(0.75f, L.ThighLength, 0.85f), hull, thighE);
            Box(leg.Hip, hipP + leg.RestThighDir * (L.ThighLength * 0.5f) + leg.RestThigh * new Vector3(0f, 0f, -0.5f),
                new Vector3(0.18f, 1.6f, 0.18f), metal, thighE);

            leg.Knee = Joint("Knee_" + n, leg.Hip, kneeP);
            Ball(leg.Knee, kneeP, 0.62f, metal);
            Box(leg.Knee, kneeP + leg.RestShinDir * 0.65f, new Vector3(0.6f, 1.3f, 0.66f), frame, shinE);
            leg.ShinMid = Joint("ShinMid_" + n, leg.Knee, kneeP + leg.RestShinDir * (L.ShinWheel * 0.5f));
            Box(leg.ShinMid, kneeP + leg.RestShinDir * (L.ShinWheel * 0.5f), new Vector3(0.48f, 1.3f, 0.52f), metal, shinE);
            leg.ShinLow = Joint("ShinLow_" + n, leg.Knee, ankleP);
            Box(leg.ShinLow, ankleP - leg.RestShinDir * 0.65f, new Vector3(0.38f, 1.3f, 0.42f), frame, shinE);

            // Wheel carrier: axle stub out to an outboard wheel. The carrier stays level; Spin rolls.
            leg.Wheel = Joint("Wheel_" + n, leg.Knee, wheelP);
            Cyl(leg.Wheel, wheelP + new Vector3(-sx * 0.5f, 0f, 0f), 0.2f, 0.5f, metal, Vector3.zero, 'x');
            leg.Spin = Joint("Spin_" + n, leg.Wheel, wheelP);
            Cyl(leg.Spin, wheelP, 0.42f, 0.95f, metal, Vector3.zero, 'x');
            for (int k = 0; k < 14; k++)
            {
                float th = 360f * k / 14f;
                var p = wheelP + Quaternion.Euler(th, 0f, 0f) * new Vector3(0f, L.WheelRadius - 0.15f, 0f);
                Box(leg.Spin, p, new Vector3(0.9f, 0.3f, 0.42f), k % 2 == 0 ? metal : frame, new Vector3(th, 0f, 0f));
            }

            // Armour shells, built in their stowed (wheel mode) place on the thigh.
            for (int s = 0; s < 5; s++)
            {
                var sp = hipP + leg.RestThigh * L.ShellStowedPos[s];
                var rot = leg.RestThigh * Quaternion.Euler(L.ShellStowedEuler[s]);
                var shell = Joint("Shell_" + n + "_" + s, Chassis, sp);
                leg.Shells[s] = shell;
                Box(shell, sp, L.ShellSize[s], s < 2 ? trim : hull, rot.eulerAngles);
            }
        }

        // ------------------------------------------------------------------ pose

        /// <summary>
        /// Two-bone IK for one leg: thigh from the hip, telescoping shin of length
        /// <paramref name="shinLen"/>, so that the ankle reaches <paramref name="ankle"/>.
        /// The knee bends out and up, away from the hull.
        /// </summary>
        public void SolveLeg(int i, Vector3 ankle, float shinLen)
        {
            var leg = Legs[i];
            var h = leg.Hip.position;
            var toTarget = ankle - h;
            float L1 = L.ThighLength, L2 = shinLen;
            float d = Mathf.Clamp(toTarget.magnitude, Mathf.Abs(L1 - L2) + 0.05f, L1 + L2 - 0.01f);
            var dir = toTarget.sqrMagnitude > 1e-6f ? toTarget.normalized : Vector3.down;

            var chassisRot = Chassis.rotation;
            var outward = chassisRot * (Quaternion.Euler(0f, L.LegYaw(i), 0f) * Vector3.forward);
            var bend = Vector3.ProjectOnPlane(outward + chassisRot * Vector3.up, dir);
            if (bend.sqrMagnitude < 1e-4f) bend = Vector3.ProjectOnPlane(Vector3.up, dir);
            bend.Normalize();

            float cosA = Mathf.Clamp((L1 * L1 + d * d - L2 * L2) / (2f * L1 * d), -1f, 1f);
            float sinA = Mathf.Sqrt(1f - cosA * cosA);
            var knee = h + L1 * (dir * cosA + bend * sinA);
            var end = h + dir * d;

            // Each segment turns from its rest direction to its new one, hinged on the knee axis.
            var hinge = Vector3.Cross(dir, bend).normalized;
            leg.Hip.rotation = SegmentRotation(chassisRot, leg.RestThighDir, (knee - h).normalized, leg.RestHinge, hinge);
            leg.Knee.rotation = SegmentRotation(chassisRot, leg.RestShinDir, (end - knee).normalized, leg.RestHinge, hinge);
            leg.ShinMid.localPosition = leg.RestShinDir * (shinLen * 0.5f);
            leg.ShinLow.localPosition = leg.RestShinDir * shinLen;
        }

        /// <summary>
        /// Rotation that takes a segment from its rest direction (chassis frame) to <paramref name="dirWorld"/>,
        /// keeping its roll tied to the knee hinge axis. It is the chassis rotation in the rest pose.
        /// </summary>
        static Quaternion SegmentRotation(Quaternion chassisRot, Vector3 restDir, Vector3 dirWorld, Vector3 restHinge, Vector3 hingeWorld)
        {
            var inv = Quaternion.Inverse(chassisRot);
            var dir = inv * dirWorld;
            var hinge = inv * hingeWorld;
            var now = Quaternion.LookRotation(dir, Vector3.Cross(hinge, dir));
            var rest = Quaternion.LookRotation(restDir, Vector3.Cross(restHinge, restDir));
            return chassisRot * now * Quaternion.Inverse(rest);
        }

        /// <summary>Places the wheel carrier beside the ankle, level, yawed by <paramref name="steer"/> degrees.</summary>
        public void PlaceWheel(int i, Quaternion level, float steer, float spinDegrees)
        {
            var leg = Legs[i];
            var rot = level * Quaternion.Euler(0f, steer, 0f);
            leg.Wheel.SetPositionAndRotation(leg.ShinLow.position + level * new Vector3(L.SideX(i) * L.WheelOutset, 0f, 0f), rot);
            leg.Spin.localRotation = Quaternion.Euler(spinDegrees, 0f, 0f);
        }

        /// <summary>
        /// Moves the armour shells between the thigh (wheel mode, 0) and the wheel (walking, 1).
        /// Plates move one after another for a mechanical, staged transformation.
        /// </summary>
        public void PlaceShells(int i, float t)
        {
            var leg = Legs[i];
            for (int s = 0; s < 5; s++)
            {
                float w = Mathf.Clamp01((t - s * 0.08f) / 0.68f);
                w = w * w * (3f - 2f * w);
                var stowedRot = leg.RestThigh * Quaternion.Euler(L.ShellStowedEuler[s]);
                var stowedPos = leg.Hip.position + leg.Hip.rotation * (leg.RestThigh * L.ShellStowedPos[s]);
                var stowedOrient = leg.Hip.rotation * stowedRot;
                var deployedPos = leg.Wheel.TransformPoint(L.ShellDeployedPos[s]);
                var deployedOrient = leg.Wheel.rotation;
                // Lift the plate out of the way while it travels, so it doesn't cut through the leg.
                var pos = Vector3.Lerp(stowedPos, deployedPos, w) + leg.Wheel.rotation * Vector3.up * (Mathf.Sin(w * Mathf.PI) * 0.35f)
                        + (leg.Wheel.position - leg.ShinLow.position).normalized * (Mathf.Sin(w * Mathf.PI) * 0.4f);
                var orient = Quaternion.Slerp(stowedOrient, deployedOrient, w);
                leg.Shells[s].SetPositionAndRotation(pos, orient * Quaternion.Inverse(stowedRot));
            }
        }

        public void SetTurret(float yaw, float pitch)
        {
            Turret.localRotation = Quaternion.Euler(0f, yaw, 0f);
            Gun.localRotation = Quaternion.Euler(pitch, 0f, 0f);
        }

        /// <summary>0 = thrusters off, 1 = full burn. Values above 1 make a longer flame.</summary>
        public void SetThrust(float amount)
        {
            bool on = amount > 0.03f;
            foreach (var f in flames)
            {
                if (f.gameObject.activeSelf != on) f.gameObject.SetActive(on);
                if (!on) continue;
                float flicker = Random.Range(0.85f, 1.15f);
                float w = Mathf.Lerp(0.6f, 1f, Mathf.Clamp01(amount));
                f.localScale = new Vector3(w, w, amount * flicker);
            }
        }

        // ------------------------------------------------------------------ helpers

        /// <summary>Creates a joint at a rest position given in the mech's frame (rest rotation identity).</summary>
        Transform Joint(string name, Transform parent, Vector3 restPosition)
        {
            var t = new GameObject(name).transform;
            t.SetParent(parent, false);
            var parentRest = parent == Root ? Vector3.zero : restPos[parent];
            t.localPosition = restPosition - parentRest;
            restPos[t] = restPosition;
            if (!JointsByName.ContainsKey(name)) JointsByName[name] = t;
            return t;
        }

        // Parts are given in the mech's frame in the rest pose.
        void Box(Transform joint, Vector3 pos, Vector3 size, Material mat, Vector3 euler = default)
        {
            var go = Prims.Part(PrimitiveType.Cube, joint, pos - restPos[joint], size, mat);
            if (euler != Vector3.zero) go.transform.localRotation = Quaternion.Euler(euler);
        }

        void Cyl(Transform joint, Vector3 pos, float radius, float length, Material mat, Vector3 euler, char axis = 'y')
        {
            var go = Prims.Part(PrimitiveType.Cylinder, joint, pos - restPos[joint], new Vector3(radius * 2f, length * 0.5f, radius * 2f), mat);
            var axisRot = axis == 'z' ? Quaternion.Euler(90f, 0f, 0f) : axis == 'x' ? Quaternion.Euler(0f, 0f, 90f) : Quaternion.identity;
            go.transform.localRotation = Quaternion.Euler(euler) * axisRot;
        }

        void Ball(Transform joint, Vector3 pos, float diameter, Material mat) =>
            Prims.Part(PrimitiveType.Sphere, joint, pos - restPos[joint], Vector3.one * diameter, mat);
    }
}
