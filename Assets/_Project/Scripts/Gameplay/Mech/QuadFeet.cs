using System;
using UnityEngine;
using L = IronRequiem.Unit06Layout;

namespace IronRequiem
{
    /// <summary>
    /// Where the UNIT-06's four feet are. Rolling, each wheel simply follows its place under the
    /// hull, pressed onto the ground. Walking, the feet stay planted and step in diagonal pairs
    /// (front-left with rear-right, front-right with rear-left) once they lag too far behind,
    /// landing where the hull will be by the time the step ends.
    /// </summary>
    public class QuadFeet
    {
        public class Foot
        {
            public Vector3 Position;            // current contact point (lifted while stepping)
            public Vector3 Plant;               // where it last landed
            public Vector3 From, To;
            public float StepTime, StepDuration;
            public bool Stepping;
            public float Lift;                  // 0..1 height of the current step
        }

        public readonly Foot[] Feet = new Foot[4];
        public event Action<int, float> Footfall;   // leg, strength 0..1

        static readonly int[][] Pairs = { new[] { 0, 3 }, new[] { 1, 2 } };
        int lastPair = 1;
        float idleTime;

        public QuadFeet()
        {
            for (int i = 0; i < 4; i++) Feet[i] = new Foot();
        }

        /// <summary>Ground point under a foot's home, for the hull's yaw and mode blend t.</summary>
        public static Vector3 Home(Transform root, int leg, float t, Vector3 offset = default) =>
            Ground(root.TransformPoint(L.FootHome(leg, t)) + offset, root);

        public void Snap(Transform root, float t)
        {
            for (int i = 0; i < 4; i++)
            {
                var f = Feet[i];
                f.Position = f.Plant = Home(root, i, t);
                f.Stepping = false;
                f.Lift = 0f;
            }
        }

        public void UpdateRolling(Transform root, float t)
        {
            for (int i = 0; i < 4; i++)
            {
                var f = Feet[i];
                f.Position = f.Plant = Home(root, i, t);
                f.Stepping = false;
                f.Lift = 0f;
            }
        }

        /// <summary>In the air the feet hang <paramref name="hang"/> metres below the ground level of the hull (negative tucks them up).</summary>
        public void UpdateAir(Transform root, float t, float hang)
        {
            for (int i = 0; i < 4; i++)
            {
                var f = Feet[i];
                f.Position = root.TransformPoint(L.FootHome(i, t)) + Vector3.down * hang;
                f.Stepping = false;
                f.Lift = 0f;
            }
        }

        public void UpdateWalking(float dt, Transform root, Vector3 velocity, float speed01, MechTuning tune)
        {
            float cadence = Mathf.Lerp(tune.CadenceSlow, tune.CadenceFast, speed01);
            float duration = 0.5f / cadence;
            bool anyStepping = false;

            for (int i = 0; i < 4; i++)
            {
                var f = Feet[i];
                if (!f.Stepping) { f.Position = f.Plant; continue; }
                anyStepping = true;
                f.StepTime += dt;
                float s = Mathf.Clamp01(f.StepTime / f.StepDuration);
                // Fast lift, swing, then a firm plant.
                float e = s * s * (3f - 2f * s);
                f.Lift = Mathf.Sin(s * Mathf.PI);
                f.Position = Vector3.Lerp(f.From, f.To, e) + Vector3.up * (f.Lift * tune.StepHeight);
                if (s >= 1f)
                {
                    f.Stepping = false;
                    f.Lift = 0f;
                    f.Position = f.Plant = f.To;
                    Footfall?.Invoke(i, Mathf.Clamp01(0.4f + speed01));
                }
            }
            if (anyStepping) return;

            // Pick the pair that lags furthest behind; step it if it lags enough, or tidy up
            // after standing still for a moment.
            idleTime = velocity.sqrMagnitude < 0.25f ? idleTime + dt : 0f;
            float best = 0f;
            int bestPair = -1;
            for (int p = 0; p < 2; p++)
            {
                float err = 0f;
                foreach (int i in Pairs[p])
                    err = Mathf.Max(err, Flat(Feet[i].Plant - Home(root, i, 1f)).magnitude);
                // Alternate pairs when both lag about the same.
                if (p == lastPair) err *= 0.8f;
                if (err > best) { best = err; bestPair = p; }
            }
            float trigger = idleTime > 0.3f ? 0.15f : tune.StepTrigger * Mathf.Lerp(1f, 0.7f, speed01);
            if (bestPair < 0 || best < trigger) return;

            lastPair = bestPair;
            foreach (int i in Pairs[bestPair])
            {
                var f = Feet[i];
                f.From = f.Plant;
                // Land ahead: where home will be halfway through the next step.
                f.To = Home(root, i, 1f, Flat(velocity) * (duration * 1.5f));
                f.StepTime = 0f;
                f.StepDuration = duration;
                f.Stepping = true;
            }
        }

        static Vector3 Flat(Vector3 v) => new Vector3(v.x, 0f, v.z);

        /// <summary>The ground under a point, ignoring the mech itself.</summary>
        public static Vector3 Ground(Vector3 p, Transform self)
        {
            var hits = Physics.RaycastAll(p + Vector3.up * 6f, Vector3.down, 14f, ~0, QueryTriggerInteraction.Ignore);
            float best = float.MaxValue;
            Vector3 point = new Vector3(p.x, self.position.y, p.z);
            foreach (var h in hits)
            {
                if (h.collider.transform.IsChildOf(self) || h.collider is CharacterController) continue;
                if (h.distance < best) { best = h.distance; point = h.point; }
            }
            return point;
        }
    }
}
