using System;
using UnityEngine;

namespace IronRequiem
{
    /// <summary>One foot: planted in the world, or swinging toward its next spot.</summary>
    public class MechFoot
    {
        public int Index;
        public float Side;
        public Vector3 Plant;
        public Quaternion PlantRot = Quaternion.identity;
        public bool Swinging;
        public float T, Duration, Arc, Strength;
        public Vector3 From, Target;
        public Quaternion FromRot = Quaternion.identity;

        /// <summary>Where the sole is this frame.</summary>
        public Vector3 Position;
        public Quaternion Rotation = Quaternion.identity;

        /// <summary>0 on the ground, 1 at the top of a step.</summary>
        public float Lift => Swinging ? Mathf.Sin(Mathf.PI * Mathf.Clamp01(T)) : 0f;
    }

    /// <summary>
    /// Procedural stepping. Each foot stays planted in the world while the body walks over it,
    /// then lifts and swings to a spot ahead of the body. While moving, a gait clock sets the
    /// cadence (left at phase 0, right at 0.5); when stopped, the feet take settling steps to
    /// square up under the body.
    /// </summary>
    public class MechGait
    {
        public const float FootSpread = 0.9f;
        public readonly MechFoot[] Feet = { new MechFoot { Index = 0, Side = -1f }, new MechFoot { Index = 1, Side = 1f } };
        public float Phase;
        public bool Moving { get; private set; }

        /// <summary>Called when a foot lands, with a strength from 0 to 1.</summary>
        public event Action<MechFoot, float> Footfall;

        readonly RaycastHit[] hits = new RaycastHit[8];
        float settleTimer;

        public MechGait(Vector3 rootPos, Quaternion heading)
        {
            foreach (var f in Feet)
            {
                f.Plant = f.Position = Ground(Neutral(f, rootPos, heading), rootPos.y);
                f.PlantRot = f.Rotation = heading;
            }
        }

        public static Vector3 Neutral(MechFoot f, Vector3 rootPos, Quaternion heading) =>
            rootPos + heading * new Vector3(f.Side * FootSpread, 0f, 0f);

        /// <summary>Gentle surge in step with the footfalls, -1..1, peaking mid-stride.</summary>
        public float Surge => -Mathf.Cos(Phase * Mathf.PI * 4f);

        public void UpdateGrounded(float dt, Vector3 rootPos, Quaternion heading, Vector3 planarVel, float speed01, MechTuning tune)
        {
            float speed = planarVel.magnitude;
            float cadence = Mathf.Max(0.3f, Mathf.LerpUnclamped(tune.CadenceSlow, tune.CadenceFast, speed01));
            float cycle = 1f / cadence;
            float swingFrac = Mathf.Lerp(0.42f, 0.55f, Mathf.Clamp01(speed01));
            float swingTime = cycle * swingFrac;
            float stanceTime = cycle - swingTime;
            float arc = Mathf.LerpUnclamped(tune.StepHeightSlow, tune.StepHeightFast, Mathf.Clamp01(speed01));
            float strength = Mathf.Lerp(0.45f, 1f, Mathf.Clamp01(speed01));

            bool moving = speed > 0.5f;
            if (moving && !Moving)
            {
                // Lead with the foot that is furthest behind.
                var lagL = Vector3.Dot(Feet[0].Plant - Neutral(Feet[0], rootPos, heading), planarVel);
                var lagR = Vector3.Dot(Feet[1].Plant - Neutral(Feet[1], rootPos, heading), planarVel);
                int first = lagL <= lagR ? 0 : 1;
                Phase = first == 0 ? 0f : 0.5f;
                TryStartSwing(Feet[first], swingTime, arc, strength);
            }
            Moving = moving;

            if (moving)
            {
                float prev = Phase;
                Phase += dt * cadence;
                if (prev < 0.5f && Phase >= 0.5f) TryStartSwing(Feet[1], swingTime, arc, strength);
                if (Phase >= 1f)
                {
                    Phase -= 1f;
                    TryStartSwing(Feet[0], swingTime, arc, strength);
                }

                // Safety net: a foot left too far behind steps as soon as the other one is down.
                foreach (var f in Feet)
                {
                    if (f.Swinging || Other(f).Swinging) continue;
                    if (Flat(f.Plant - Neutral(f, rootPos, heading)).magnitude > 1.7f)
                        TryStartSwing(f, swingTime, arc, strength);
                }
            }
            else
            {
                // Settling: once stopped, step whichever foot is most out of place.
                settleTimer -= dt;
                if (settleTimer <= 0f && !Feet[0].Swinging && !Feet[1].Swinging)
                {
                    MechFoot worst = null;
                    float worstErr = 0.22f;
                    foreach (var f in Feet)
                    {
                        float err = Flat(f.Plant - Neutral(f, rootPos, heading)).magnitude
                                    + Quaternion.Angle(f.PlantRot, heading) / 90f;
                        if (err > worstErr) { worstErr = err; worst = f; }
                    }
                    if (worst != null)
                    {
                        // Big errors (turning in place) step briskly; small ones get one lazy shuffle.
                        bool big = worstErr > 0.6f;
                        TryStartSwing(worst, big ? 0.34f : 0.42f, tune.StepHeightSlow * (big ? 1f : 0.7f), big ? 0.45f : 0.3f);
                        settleTimer = big ? 0.36f : 0.5f;
                    }
                }
            }

            foreach (var f in Feet)
            {
                if (!f.Swinging)
                {
                    f.Position = f.Plant;
                    f.Rotation = f.PlantRot;
                    continue;
                }

                f.T += dt / f.Duration;
                float t = Mathf.Clamp01(f.T);
                var target = Neutral(f, rootPos, heading);
                if (moving)
                {
                    // Land ahead of the hip by half the distance the body travels during stance.
                    var lead = planarVel * ((1f - t) * f.Duration + stanceTime * 0.5f);
                    target += Vector3.ClampMagnitude(lead, 1.6f);
                }
                f.Target = Ground(target, rootPos.y);

                float e = t * t * (3f - 2f * t);
                var pos = Vector3.Lerp(f.From, f.Target, e);
                pos.y += f.Arc * Mathf.Sin(Mathf.PI * t);
                f.Position = pos;
                // Heel lifts first, toe comes up before the strike.
                float pitch = 40f * Mathf.Sin(Mathf.PI * t) * (1f - 2f * t);
                f.Rotation = Quaternion.Slerp(f.FromRot, heading, e) * Quaternion.Euler(pitch, 0f, 0f);

                if (f.T >= 1f)
                {
                    f.Swinging = false;
                    f.Plant = f.Position = f.Target;
                    f.PlantRot = f.Rotation = heading;
                    Footfall?.Invoke(f, f.Strength);
                }
            }
        }

        /// <summary>In the air the feet tuck up under the hips.</summary>
        public void UpdateAir(float dt, Vector3 leftHip, Vector3 rightHip, Quaternion heading)
        {
            Moving = false;
            float k = 1f - Mathf.Exp(-8f * dt);
            for (int i = 0; i < 2; i++)
            {
                var f = Feet[i];
                f.Swinging = false;
                var hip = i == 0 ? leftHip : rightHip;
                var tuck = hip + Vector3.down * 2.35f + heading * new Vector3(0f, 0f, i == 0 ? 0.45f : -0.3f);
                tuck.y -= MechRig.AnkleHeight;
                f.Position = Vector3.Lerp(f.Position, tuck, k);
                f.Rotation = Quaternion.Slerp(f.Rotation, heading * Quaternion.Euler(18f, 0f, 0f), k);
            }
        }

        /// <summary>Plants both feet where they are on touchdown.</summary>
        public void Land(Vector3 rootPos, Quaternion heading)
        {
            foreach (var f in Feet)
            {
                f.Swinging = false;
                f.Plant = f.Position = Ground(f.Position, rootPos.y);
                f.PlantRot = f.Rotation = heading;
            }
            settleTimer = 0.35f;
        }

        void TryStartSwing(MechFoot f, float duration, float arc, float strength)
        {
            if (f.Swinging) return;
            var other = Other(f);
            if (other.Swinging && other.T < 0.65f) return;
            f.Swinging = true;
            f.T = 0f;
            f.Duration = Mathf.Max(0.12f, duration);
            f.Arc = arc;
            f.Strength = strength;
            f.From = f.Plant;
            f.FromRot = f.PlantRot;
            f.Target = f.Plant;
        }

        MechFoot Other(MechFoot f) => Feet[1 - f.Index];

        static Vector3 Flat(Vector3 v) => new Vector3(v.x, 0f, v.z);

        /// <summary>Drops a point onto the ground below it, ignoring characters (the mech itself and enemies).</summary>
        Vector3 Ground(Vector3 p, float fallbackY)
        {
            var origin = new Vector3(p.x, Mathf.Max(p.y, fallbackY) + 3f, p.z);
            int n = Physics.RaycastNonAlloc(origin, Vector3.down, hits, 9f, ~0, QueryTriggerInteraction.Ignore);
            float best = float.MaxValue;
            float y = fallbackY;
            for (int i = 0; i < n; i++)
            {
                if (hits[i].collider is CharacterController) continue;
                if (hits[i].distance < best)
                {
                    best = hits[i].distance;
                    y = hits[i].point.y;
                }
            }
            return new Vector3(p.x, y, p.z);
        }
    }
}
