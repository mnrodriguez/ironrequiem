using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// Over-the-shoulder chase camera with wall collision and a centre-screen aim ray.
    /// It trails the mech with a little lag (softer vertically, so footsteps don't bounce the
    /// view), takes spring impulses for footfalls and landings, smooth noise shake, and FOV kicks.
    /// </summary>
    public class CameraRig : MonoBehaviour
    {
        public Transform Target;
        public float Yaw;
        public float Pitch = 10f;
        public Vector3 AimPoint { get; private set; }

        const float PivotHeight = 6.2f;
        const float Distance = 14f;
        static readonly Vector3 Shoulder = new Vector3(3.5f, 0f, 0f);

        Camera cam;
        float baseFov = -1f, fovKick, trauma, noiseSeed;
        Transform followed;
        Vector3 follow, followVel, kick, kickVel;

        public void Look(Vector2 degrees)
        {
            Yaw += degrees.x;
            Pitch = Mathf.Clamp(Pitch - degrees.y, -25f, 55f);
        }

        /// <summary>Random shake that fades out. 0.1 is a rattle, 1 is an explosion.</summary>
        public void Shake(float amount) => trauma = Mathf.Min(1.5f, Mathf.Max(trauma, amount));

        /// <summary>Kicks the camera with a velocity (m/s) that springs back.</summary>
        public void Impulse(Vector3 velocity) => kickVel += velocity;

        /// <summary>Widens the field of view briefly, in degrees.</summary>
        public void KickFov(float degrees) => fovKick = Mathf.Max(fovKick, degrees);

        public Quaternion YawRotation => Quaternion.Euler(0f, Yaw, 0f);

        void Awake() => noiseSeed = Random.value * 100f;

        void LateUpdate()
        {
            if (Target == null) return;
            float dt = Time.deltaTime;
            if (cam == null)
            {
                cam = GetComponent<Camera>();
                if (cam != null) baseFov = cam.fieldOfView;
            }

            var tp = Target.position;
            if (followed != Target || (tp - follow).sqrMagnitude > 400f)
            {
                followed = Target;
                follow = tp;
                followVel = kick = kickVel = Vector3.zero;
            }
            follow.x = Mathf.SmoothDamp(follow.x, tp.x, ref followVel.x, 0.07f);
            follow.z = Mathf.SmoothDamp(follow.z, tp.z, ref followVel.z, 0.07f);
            follow.y = Mathf.SmoothDamp(follow.y, tp.y, ref followVel.y, 0.2f);

            // Damped spring for impulses.
            if (dt > 0f)
            {
                kickVel += (-kick * 110f - kickVel * 12f) * dt;
                kick += kickVel * dt;
            }

            var rot = Quaternion.Euler(Pitch, Yaw, 0f);
            var pivot = follow + Vector3.up * PivotHeight;
            var desired = pivot + rot * (Shoulder + Vector3.back * Distance);

            var offset = desired - pivot;
            float dist = offset.magnitude;
            if (NearestHit(pivot, offset / dist, dist, 0.35f, out var hitDist))
                desired = pivot + offset / dist * Mathf.Max(0.5f, hitDist - 0.2f);

            // Aim from the steady pose so shake never moves the crosshair's target.
            AimPoint = NearestHit(desired, rot * Vector3.forward, 150f, 0f, out var aimDist)
                ? desired + rot * Vector3.forward * aimDist
                : desired + rot * Vector3.forward * 150f;

            trauma = Mathf.MoveTowards(trauma, 0f, dt * 1.8f);
            float t = Time.time * 18f + noiseSeed;
            var n = new Vector3(Mathf.PerlinNoise(t, 0.3f), Mathf.PerlinNoise(0.7f, t), Mathf.PerlinNoise(t, t * 0.5f)) * 2f - Vector3.one;
            var shakePos = n * trauma * 0.35f;
            var shakeRot = Quaternion.Euler(n.y * trauma * 2.5f, n.x * trauma * 2.5f, n.z * trauma * 3f);
            transform.SetPositionAndRotation(desired + kick + shakePos, rot * shakeRot);

            if (cam != null)
            {
                fovKick = Mathf.MoveTowards(fovKick, 0f, dt * 10f);
                cam.fieldOfView = baseFov + fovKick;
            }
        }

        /// <summary>Closest hit that is not the player's own mech.</summary>
        bool NearestHit(Vector3 origin, Vector3 dir, float maxDist, float radius, out float distance)
        {
            distance = maxDist;
            var hits = radius > 0f
                ? Physics.SphereCastAll(origin, radius, dir, maxDist, ~0, QueryTriggerInteraction.Ignore)
                : Physics.RaycastAll(origin, dir, maxDist, ~0, QueryTriggerInteraction.Ignore);
            bool found = false;
            foreach (var h in hits)
            {
                if (Target != null && h.collider.transform.IsChildOf(Target)) continue;
                if (h.distance <= 0f) continue;
                if (h.distance < distance) { distance = h.distance; found = true; }
            }
            return found;
        }
    }
}
