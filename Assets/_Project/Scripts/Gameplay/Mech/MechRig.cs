using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// The HF-6 "DIRGE" heavy frame, built from primitives (see docs/MECH_DESIGN.md).
    /// A plain joint hierarchy so real art can replace the primitives part by part:
    /// Root → Pelvis → Waist (torso twist) → Head, Shoulders → Elbows → Forearms,
    /// and Pelvis → Hips → Knees → Feet, posed with two-bone IK.
    /// </summary>
    public class MechRig
    {
        public const float ThighLength = 1.45f;
        public const float ShinLength = 1.4f;
        public const float AnkleHeight = 0.35f;
        public const float HipSpread = 0.85f;
        public const float HipDrop = 0.1f;
        public const float WaistHeight = 0.45f;

        public Transform Root, Pelvis, Waist, Head;
        public readonly Transform[] Shoulders = new Transform[2];
        public readonly Transform[] Forearms = new Transform[2];
        public readonly Transform[] Muzzles = new Transform[2];
        public readonly Transform[] Hips = new Transform[2];
        public readonly Transform[] Knees = new Transform[2];
        public readonly Transform[] Feet = new Transform[2];
        public Transform Barrels;

        readonly Transform[] flames = new Transform[2];
        readonly Transform[] pistonTop = new Transform[2], pistonBottom = new Transform[2];
        readonly Transform[] pistonSleeve = new Transform[2], pistonRod = new Transform[2];

        Material hull, trim, frame, accent, metal, eye, reactor, flame, flameCore;

        /// <summary>Index 0 is the left side, 1 the right.</summary>
        public static float Side(int i) => i == 0 ? -1f : 1f;

        /// <summary>Path of the art model under a Resources folder. Without it the primitive blockout is used.</summary>
        public const string ModelResource = "Mech/DIRGE";

        public static MechRig Build(Transform root, float humanity01, float standHeight)
        {
            var rig = new MechRig { Root = root };
            rig.MakeMaterials(humanity01);
            rig.BuildPelvis(standHeight);
            rig.BuildTorso();
            for (int i = 0; i < 2; i++)
            {
                rig.BuildArm(i);
                rig.BuildLeg(i);
            }

            var model = Resources.Load<GameObject>(ModelResource);
            if (model != null && MechModel.Attach(rig, model, rig.MaterialFor))
                rig.RemoveBlockout();
            return rig;
        }

        /// <summary>The game's material for a model material name (Hull, Trim, Frame, Accent, Metal, Glow, Reactor).</summary>
        Material MaterialFor(string modelMaterial)
        {
            string n = modelMaterial.ToLowerInvariant();
            if (n.StartsWith("trim")) return trim;
            if (n.StartsWith("frame")) return frame;
            if (n.StartsWith("accent")) return accent;
            if (n.StartsWith("metal")) return metal;
            if (n.StartsWith("glow")) return eye;
            if (n.StartsWith("reactor")) return reactor;
            return hull;
        }

        /// <summary>Removes the primitive armour once a model is attached; keeps flames and pistons.</summary>
        void RemoveBlockout()
        {
            var keep = new System.Collections.Generic.HashSet<Transform>();
            foreach (var f in flames) foreach (Transform c in f) keep.Add(c);
            for (int i = 0; i < 2; i++) { keep.Add(pistonSleeve[i]); keep.Add(pistonRod[i]); }
            foreach (var r in Root.GetComponentsInChildren<MeshRenderer>(true))
            {
                if (keep.Contains(r.transform) || r.GetComponent<MechModel.Part>() != null) continue;
                Object.Destroy(r.gameObject);
            }
        }

        void MakeMaterials(float h)
        {
            // Paint drifts from soldier olive to bare gunmetal as the pilot turns to metal.
            hull = Prims.Lit(Color.Lerp(new Color(0.3f, 0.32f, 0.35f), new Color(0.34f, 0.37f, 0.29f), h));
            frame = Prims.Lit(new Color(0.1f, 0.1f, 0.11f));
            trim = Prims.Lit(new Color(0.55f, 0.56f, 0.58f));
            metal = Prims.Lit(new Color(0.5f, 0.5f, 0.52f));
            accent = Prims.Lit(new Color(0.78f, 0.4f, 0.12f));
            eye = Prims.Glow(Color.Lerp(new Color(1f, 0.15f, 0.1f), new Color(0.3f, 0.8f, 1f), h), 3f);
            reactor = Prims.Glow(new Color(1f, 0.45f, 0.15f), 2.5f);
            flame = Prims.Glow(new Color(1f, 0.5f, 0.18f), 6f);
            flameCore = Prims.Glow(new Color(1f, 0.85f, 0.6f), 8f);
        }

        // ------------------------------------------------------------------ build

        void BuildPelvis(float standHeight)
        {
            Pelvis = Joint("Pelvis", Root, new Vector3(0f, standHeight, 0f));
            Box(Pelvis, new Vector3(0f, 0f, 0f), new Vector3(1.5f, 0.65f, 1.1f), frame);
            Box(Pelvis, new Vector3(0f, -0.3f, 0.62f), new Vector3(0.9f, 0.75f, 0.12f), hull, new Vector3(-10f, 0f, 0f));
            Box(Pelvis, new Vector3(0f, -0.25f, -0.6f), new Vector3(1.1f, 0.6f, 0.12f), hull, new Vector3(10f, 0f, 0f));
            for (int i = 0; i < 2; i++)
            {
                float s = Side(i);
                Box(Pelvis, new Vector3(s * 0.98f, -0.25f, 0f), new Vector3(0.12f, 0.8f, 1.0f), hull, new Vector3(0f, 0f, s * 10f));
            }
            Cyl(Pelvis, new Vector3(0f, 0.32f, 0f), 0.55f, 0.5f, frame, Vector3.zero);
        }

        void BuildTorso()
        {
            Waist = Joint("Waist", Pelvis, new Vector3(0f, WaistHeight, 0f));
            var t = Waist;

            // Chest: abdomen, main block, flared upper chest, cockpit hatch.
            Box(t, new Vector3(0f, 0.45f, 0.05f), new Vector3(1.3f, 0.75f, 1.15f), frame);
            Box(t, new Vector3(0f, 1.15f, 0f), new Vector3(2.3f, 1.3f, 1.6f), hull);
            Box(t, new Vector3(0f, 1.72f, 0.05f), new Vector3(2.8f, 0.65f, 1.85f), hull);
            Box(t, new Vector3(0f, 1.1f, 0.82f), new Vector3(1.0f, 0.85f, 0.1f), frame);
            for (int i = 0; i < 2; i++)
            {
                float s = Side(i);
                Box(t, new Vector3(s * 0.43f, 1.1f, 0.88f), new Vector3(0.1f, 0.8f, 0.04f), accent);
                for (int v = 0; v < 3; v++)
                    Box(t, new Vector3(s * 1.17f, 0.85f + v * 0.18f, 0.2f), new Vector3(0.06f, 0.08f, 0.9f), frame);
                // Collar armour that the head sinks between.
                Box(t, new Vector3(s * 0.68f, 2.08f, 0.05f), new Vector3(0.75f, 0.55f, 1.5f), hull, new Vector3(0f, 0f, s * 18f));
                // Pauldrons over exposed shoulder joints.
                Box(t, new Vector3(s * 1.95f, 1.98f, 0f), new Vector3(1.3f, 0.85f, 1.7f), hull, new Vector3(0f, 0f, -s * 14f));
                Box(t, new Vector3(s * 2.55f, 1.62f, 0f), new Vector3(0.1f, 0.22f, 1.6f), accent, new Vector3(0f, 0f, -s * 14f));
            }

            // Head: small, armoured, sunk low.
            Head = Joint("Head", t, new Vector3(0f, 2.12f, 0.38f));
            Box(Head, new Vector3(0f, 0.15f, 0f), new Vector3(0.7f, 0.55f, 0.8f), frame);
            Box(Head, new Vector3(0f, 0.02f, 0.38f), new Vector3(0.62f, 0.3f, 0.12f), hull);
            Box(Head, new Vector3(0f, 0.2f, 0.42f), new Vector3(0.52f, 0.07f, 0.04f), eye);
            Box(Head, new Vector3(0.2f, 0.5f, -0.1f), new Vector3(0.05f, 0.35f, 0.55f), hull, new Vector3(-25f, 0f, 0f));

            // Reactor backpack and boost thrusters.
            Box(t, new Vector3(0f, 1.25f, -1.05f), new Vector3(1.9f, 1.6f, 0.7f), frame);
            Box(t, new Vector3(0f, 1.45f, -1.42f), new Vector3(1.0f, 0.18f, 0.04f), reactor);
            for (int i = 0; i < 2; i++)
            {
                float s = Side(i);
                var nozzleRot = Quaternion.Euler(25f, 0f, 0f);
                var nozzlePos = new Vector3(s * 0.6f, 0.55f, -1.25f);
                Cyl(t, nozzlePos, 0.42f, 0.7f, frame, nozzleRot.eulerAngles);
                var pivot = Joint(i == 0 ? "FlameL" : "FlameR", t, nozzlePos + nozzleRot * new Vector3(0f, -0.35f, 0f));
                pivot.localRotation = nozzleRot;
                var outer = Prims.Part(PrimitiveType.Cylinder, pivot, new Vector3(0f, -0.9f, 0f), new Vector3(0.6f, 0.9f, 0.6f), flame);
                var core = Prims.Part(PrimitiveType.Cylinder, pivot, new Vector3(0f, -0.55f, 0f), new Vector3(0.3f, 0.55f, 0.3f), flameCore);
                outer.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                core.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                flames[i] = pivot;
                pivot.gameObject.SetActive(false);
            }

            // Left shoulder: six-cell missile pod.
            var pod = Joint("MissilePod", t, new Vector3(-1.5f, 2.62f, -0.2f));
            pod.localRotation = Quaternion.Euler(-8f, 0f, 0f);
            Box(pod, Vector3.zero, new Vector3(1.0f, 0.7f, 1.3f), frame);
            for (int c = 0; c < 6; c++)
                Box(pod, new Vector3(-0.3f + (c % 3) * 0.3f, c < 3 ? 0.15f : -0.15f, 0.66f), new Vector3(0.2f, 0.2f, 0.04f), accent);

            // Right shoulder: folded long-range rail cannon, barrel forward over the shoulder.
            Box(t, new Vector3(1.4f, 2.5f, -0.5f), new Vector3(0.55f, 0.55f, 1.5f), frame);
            Cyl(t, new Vector3(1.4f, 2.55f, 0.75f), 0.15f, 3.0f, hull, new Vector3(90f, 0f, 0f));
            Box(t, new Vector3(1.4f, 2.55f, 2.25f), new Vector3(0.38f, 0.38f, 0.3f), frame);
        }

        void BuildArm(int i)
        {
            float s = Side(i);
            var shoulder = Joint(i == 0 ? "ShoulderL" : "ShoulderR", Waist, new Vector3(s * 1.85f, 1.55f, 0f));
            Shoulders[i] = shoulder;
            Ball(shoulder, Vector3.zero, 0.85f, frame);
            Box(shoulder, new Vector3(0f, -0.55f, 0f), new Vector3(0.7f, 1.1f, 0.75f), hull);

            var elbow = Joint(i == 0 ? "Elbow_L" : "Elbow_R", shoulder, new Vector3(0f, -1.1f, 0f));
            Ball(elbow, Vector3.zero, 0.62f, frame);
            var fore = Joint(i == 0 ? "Forearm_L" : "Forearm_R", elbow, Vector3.zero);
            Forearms[i] = fore;
            Box(fore, new Vector3(0f, -0.05f, 0.6f), new Vector3(0.85f, 0.8f, 1.5f), hull);

            var muzzle = new GameObject("Muzzle").transform;
            muzzle.SetParent(fore, false);
            Muzzles[i] = muzzle;

            if (i == 1)
            {
                // Right arm: three-barrel rotary autocannon.
                Cyl(fore, new Vector3(0f, -0.1f, 1.45f), 0.36f, 0.5f, frame, new Vector3(90f, 0f, 0f));
                Barrels = Joint("Barrels", fore, new Vector3(0f, -0.1f, 1.7f));
                for (int b = 0; b < 3; b++)
                {
                    float a = b * Mathf.PI * 2f / 3f;
                    Cyl(Barrels, new Vector3(Mathf.Cos(a) * 0.15f, Mathf.Sin(a) * 0.15f, 0.7f), 0.09f, 1.4f, frame, new Vector3(90f, 0f, 0f));
                }
                Cyl(Barrels, new Vector3(0f, 0f, 1.2f), 0.26f, 0.12f, hull, new Vector3(90f, 0f, 0f));
                muzzle.localPosition = new Vector3(0f, -0.1f, 2.5f);
            }
            else
            {
                // Left arm: slab shield with a twin cannon under it.
                Box(fore, new Vector3(s * 0.55f, 0.05f, 0.7f), new Vector3(0.16f, 1.6f, 2.0f), hull, new Vector3(0f, 0f, -s * 8f));
                Box(fore, new Vector3(s * 0.64f, 0.75f, 0.7f), new Vector3(0.06f, 0.14f, 1.8f), accent, new Vector3(0f, 0f, -s * 8f));
                for (int b = 0; b < 2; b++)
                    Cyl(fore, new Vector3(b == 0 ? -0.15f : 0.15f, -0.42f, 1.35f), 0.11f, 1.5f, frame, new Vector3(90f, 0f, 0f));
                muzzle.localPosition = new Vector3(0f, -0.42f, 2.15f);
            }
        }

        void BuildLeg(int i)
        {
            float s = Side(i);
            var hip = Joint(i == 0 ? "HipL" : "HipR", Pelvis, new Vector3(s * HipSpread, -HipDrop, 0f));
            Hips[i] = hip;
            Ball(hip, Vector3.zero, 0.75f, frame);
            Box(hip, new Vector3(0f, -0.72f, 0.05f), new Vector3(0.85f, 1.25f, 0.95f), hull);
            Box(hip, new Vector3(0f, -0.6f, 0.53f), new Vector3(0.6f, 0.8f, 0.1f), accent);
            pistonTop[i] = Joint("PistonTop", hip, new Vector3(0f, -0.4f, -0.5f));

            var knee = Joint(i == 0 ? "Knee_L" : "Knee_R", hip, new Vector3(0f, -ThighLength, 0f));
            Knees[i] = knee;
            Ball(knee, Vector3.zero, 0.68f, frame);
            Box(knee, new Vector3(0f, 0.08f, 0.42f), new Vector3(0.62f, 0.62f, 0.32f), hull, new Vector3(15f, 0f, 0f));
            Box(knee, new Vector3(0f, -0.68f, -0.02f), new Vector3(0.78f, 1.2f, 0.9f), hull);
            Box(knee, new Vector3(0f, -0.95f, -0.32f), new Vector3(0.9f, 0.75f, 0.7f), frame);
            pistonBottom[i] = Joint("PistonBottom", knee, new Vector3(0f, -0.6f, -0.55f));

            var foot = Joint(i == 0 ? "Foot_L" : "Foot_R", knee, new Vector3(0f, -ShinLength, 0f));
            Feet[i] = foot;
            Ball(foot, Vector3.zero, 0.5f, frame);
            Box(foot, new Vector3(0f, -0.2f, 0.22f), new Vector3(0.95f, 0.3f, 1.75f), hull);
            Box(foot, new Vector3(0f, -0.24f, 1.2f), new Vector3(0.85f, 0.22f, 0.4f), frame, new Vector3(15f, 0f, 0f));
            Box(foot, new Vector3(0f, -0.18f, -0.75f), new Vector3(0.55f, 0.26f, 0.45f), frame);

            // Hydraulic piston behind the knee: a sleeve and a rod that telescope as the knee bends.
            pistonSleeve[i] = Prims.Part(PrimitiveType.Cylinder, Pelvis, Vector3.zero, Vector3.one, frame).transform;
            pistonRod[i] = Prims.Part(PrimitiveType.Cylinder, Pelvis, Vector3.zero, Vector3.one, hull).transform;
        }

        // ------------------------------------------------------------------ pose

        /// <summary>
        /// Two-bone IK: bends the knee toward the pole (forward) so the ankle reaches the target,
        /// then sets the foot's world rotation.
        /// </summary>
        public void SolveLeg(int i, Vector3 ankleTarget, Quaternion footRotation, Vector3 pole)
        {
            var hip = Hips[i];
            Vector3 h = hip.position;
            Vector3 toTarget = ankleTarget - h;
            float d = Mathf.Clamp(toTarget.magnitude, 0.3f, ThighLength + ShinLength - 0.01f);
            Vector3 dir = toTarget.sqrMagnitude > 1e-6f ? toTarget.normalized : Vector3.down;

            Vector3 bend = Vector3.ProjectOnPlane(pole, dir);
            if (bend.sqrMagnitude < 1e-4f) bend = Vector3.ProjectOnPlane(Root.forward, dir);
            bend.Normalize();

            float cosA = Mathf.Clamp((ThighLength * ThighLength + d * d - ShinLength * ShinLength) / (2f * ThighLength * d), -1f, 1f);
            float sinA = Mathf.Sqrt(1f - cosA * cosA);
            Vector3 kneePos = h + ThighLength * (dir * cosA + bend * sinA);
            Vector3 anklePos = h + dir * d;

            Vector3 thighUp = (h - kneePos).normalized;
            hip.rotation = Quaternion.LookRotation(Vector3.ProjectOnPlane(bend, thighUp).normalized, thighUp);
            Vector3 shinUp = (kneePos - anklePos).normalized;
            Knees[i].rotation = Quaternion.LookRotation(Vector3.ProjectOnPlane(bend, shinUp).normalized, shinUp);
            Feet[i].rotation = footRotation;

            UpdatePiston(i);
        }

        void UpdatePiston(int i)
        {
            Vector3 a = pistonTop[i].position, b = pistonBottom[i].position;
            Vector3 ab = b - a;
            float len = ab.magnitude;
            if (len < 1e-3f) return;
            var rot = Quaternion.FromToRotation(Vector3.up, ab / len);
            // The sleeve hangs from the thigh at a fixed length; the rod spans the whole gap.
            const float sleeveLen = 0.7f;
            pistonSleeve[i].SetPositionAndRotation(a + ab / len * (sleeveLen * 0.5f), rot);
            pistonSleeve[i].localScale = new Vector3(0.26f, sleeveLen * 0.5f, 0.26f);
            pistonRod[i].SetPositionAndRotation(a + ab * 0.5f, rot);
            pistonRod[i].localScale = new Vector3(0.13f, len * 0.5f, 0.13f);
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
                f.localScale = new Vector3(Mathf.Lerp(0.6f, 1f, Mathf.Clamp01(amount)), amount * flicker, Mathf.Lerp(0.6f, 1f, Mathf.Clamp01(amount)));
            }
        }

        // ------------------------------------------------------------------ helpers

        /// <summary>Every joint by name, for attaching a model's parts.</summary>
        public readonly System.Collections.Generic.Dictionary<string, Transform> JointsByName =
            new System.Collections.Generic.Dictionary<string, Transform>();

        Transform Joint(string name, Transform parent, Vector3 localPos)
        {
            var t = new GameObject(name).transform;
            t.SetParent(parent, false);
            t.localPosition = localPos;
            JointsByName[name] = t;
            return t;
        }

        static void Box(Transform parent, Vector3 pos, Vector3 size, Material mat, Vector3 euler = default)
        {
            var go = Prims.Part(PrimitiveType.Cube, parent, pos, size, mat);
            if (euler != Vector3.zero) go.transform.localRotation = Quaternion.Euler(euler);
        }

        static void Cyl(Transform parent, Vector3 pos, float radius, float length, Material mat, Vector3 euler)
        {
            var go = Prims.Part(PrimitiveType.Cylinder, parent, pos, new Vector3(radius * 2f, length * 0.5f, radius * 2f), mat);
            if (euler != Vector3.zero) go.transform.localRotation = Quaternion.Euler(euler);
        }

        static void Ball(Transform parent, Vector3 pos, float diameter, Material mat) =>
            Prims.Part(PrimitiveType.Sphere, parent, pos, Vector3.one * diameter, mat);
    }
}
