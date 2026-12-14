using UnityEngine;

namespace IronRequiem
{
    /// <summary>Over-the-shoulder chase camera with wall collision and a centre-screen aim ray.</summary>
    public class CameraRig : MonoBehaviour
    {
        public Transform Target;
        public float Yaw;
        public float Pitch = 10f;
        public Vector3 AimPoint { get; private set; }

        const float PivotHeight = 4.4f;
        const float Distance = 8f;
        static readonly Vector3 Shoulder = new Vector3(1.6f, 0f, 0f);
        float shake;

        public void Look(Vector2 degrees)
        {
            Yaw += degrees.x;
            Pitch = Mathf.Clamp(Pitch - degrees.y, -25f, 55f);
        }

        public void Shake(float amount) => shake = Mathf.Max(shake, amount);

        public Quaternion YawRotation => Quaternion.Euler(0f, Yaw, 0f);

        void LateUpdate()
        {
            if (Target == null) return;
            var rot = Quaternion.Euler(Pitch, Yaw, 0f);
            var pivot = Target.position + Vector3.up * PivotHeight;
            var desired = pivot + rot * (Shoulder + Vector3.back * Distance);

            var offset = desired - pivot;
            float dist = offset.magnitude;
            if (NearestHit(pivot, offset / dist, dist, 0.35f, out var hitDist))
                desired = pivot + offset / dist * Mathf.Max(0.5f, hitDist - 0.2f);

            shake = Mathf.MoveTowards(shake, 0f, Time.deltaTime * 2f);
            transform.SetPositionAndRotation(desired + Random.insideUnitSphere * shake * 0.4f, rot);

            AimPoint = NearestHit(transform.position, transform.forward, 150f, 0f, out var aimDist)
                ? transform.position + transform.forward * aimDist
                : transform.position + transform.forward * 150f;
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
