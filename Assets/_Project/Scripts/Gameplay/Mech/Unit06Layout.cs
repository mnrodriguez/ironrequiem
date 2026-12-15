using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// Measurements of the UNIT-06 wheel-walker, in metres, in the mech's own frame (x right,
    /// y up, z forward, origin on the ground under the hull). The rest pose is wheel mode with
    /// the turret facing forward. ArtSource/Mech/build_unit06.py uses the same numbers, so keep
    /// the two in step when changing one.
    /// </summary>
    public static class Unit06Layout
    {
        // Legs: index 0 front-left, 1 front-right, 2 rear-left, 3 rear-right.
        public static readonly string[] LegNames = { "FL", "FR", "RL", "RR" };
        public static float SideX(int leg) => leg % 2 == 0 ? -1f : 1f;
        public static float SideZ(int leg) => leg < 2 ? 1f : -1f;

        public const float HipX = 1.5f, HipZ = 1.9f;
        public const float ThighLength = 2.3f;
        public const float ShinWheel = 1.4f, ShinWalk = 3.6f;   // the shin telescopes
        public const float WheelRadius = 0.85f;
        public const float WheelOutset = 0.7f;                  // wheel sits outboard of the shin
        public const float FootHeightWalk = 1.0f;               // wheel centre above ground when walking

        // Leg angles, measured from straight down, for each mode's stance.
        public const float ThighWheel = 58f, ShinAngleWheel = 8f;
        public const float ThighWalk = 112f, ShinAngleWalk = 14f;

        /// <summary>Legs splay out to the corners: the yaw of each leg's plane.</summary>
        public static float LegYaw(int leg) => SideX(leg) * (90f - SideZ(leg) * 32f);

        /// <summary>Direction of a leg segment pitched <paramref name="fromDown"/> degrees up from straight down.</summary>
        public static Vector3 SegmentDir(float fromDown, float yaw) => Quaternion.Euler(-fromDown, yaw, 0f) * Vector3.down;

        public static float RideHeight(float thigh, float shinAngle, float shinLen, float footHeight) =>
            footHeight + Mathf.Cos(thigh * Mathf.Deg2Rad) * ThighLength + Mathf.Cos(shinAngle * Mathf.Deg2Rad) * shinLen;

        /// <summary>Height of the hip plane above the ground in wheel mode (the rest pose) and walking mode.</summary>
        public static readonly float RideWheel = RideHeight(ThighWheel, ShinAngleWheel, ShinWheel, WheelRadius);
        public static readonly float RideWalk = RideHeight(ThighWalk, ShinAngleWalk, ShinWalk, FootHeightWalk);

        /// <summary>Hip position relative to the hip plane's centre.</summary>
        public static Vector3 Hip(int leg) => new Vector3(SideX(leg) * HipX, 0f, SideZ(leg) * HipZ);

        /// <summary>Ankle (end of the shin) relative to the hip plane's centre, for a mode's angles.</summary>
        public static Vector3 Ankle(int leg, float thigh, float shinAngle, float shinLen)
        {
            float yaw = LegYaw(leg);
            return Hip(leg) + SegmentDir(thigh, yaw) * ThighLength + SegmentDir(shinAngle, yaw) * shinLen;
        }

        /// <summary>Where the foot meets the ground relative to the hip plane's centre (y is ignored).</summary>
        public static Vector3 FootHome(int leg, float t)
        {
            var wheel = Ankle(leg, ThighWheel, ShinAngleWheel, ShinWheel);
            var walk = Ankle(leg, ThighWalk, ShinAngleWalk, ShinWalk);
            var p = Vector3.Lerp(wheel, walk, t) + new Vector3(SideX(leg) * WheelOutset, 0f, 0f);
            p.y = 0f;
            return p;
        }

        // Hull, turret and weapons, relative to the hip plane's centre.
        public const float HullY = 0.75f;
        public static readonly Vector3 TurretPivot = new Vector3(0f, 2.55f, 0.4f);
        public static readonly Vector3 GunPivot = new Vector3(0f, 0.05f, 1.0f);    // relative to the turret
        public static readonly Vector3 GunMuzzle = new Vector3(0f, 0f, 4.15f);      // relative to the gun pivot
        public static readonly Vector3 MissileBox = new Vector3(0.95f, 0.7f, -0.4f); // relative to the turret
        public static Vector3 SidePod(float side) => new Vector3(side * 2.15f, 1.65f, -0.2f);
        public static Vector3 Engine(float side, int upper) => new Vector3(side * 1.25f, upper == 1 ? 1.1f : 0.3f, -2.9f);
        public const float EngineLength = 1.5f;

        // Armour shells: five plates per leg. In wheel mode they wrap the thigh (positions in the
        // thigh's frame: -y runs down the thigh to the knee); in walking mode they slide down
        // and close round the wheel into a solid foot (positions in the wheel's frame).
        public static readonly Vector3[] ShellSize =
        {
            new Vector3(1.15f, 1.9f, 0.16f),   // front
            new Vector3(1.15f, 1.9f, 0.16f),   // rear
            new Vector3(1.15f, 0.16f, 2.05f),  // top
            new Vector3(0.14f, 1.6f, 1.2f),    // right side
            new Vector3(0.14f, 1.6f, 1.2f),    // left side
        };
        public static readonly Vector3[] ShellStowedPos =
        {
            new Vector3(0f, -1.25f, 0.53f), new Vector3(0f, -1.25f, -0.53f), new Vector3(0f, -1.1f, 0.7f),
            new Vector3(0.46f, -1.2f, 0f), new Vector3(-0.46f, -1.2f, 0f),
        };
        public static readonly Vector3[] ShellStowedEuler =
        {
            Vector3.zero, Vector3.zero, new Vector3(90f, 0f, 0f), Vector3.zero, Vector3.zero,
        };
        public static readonly Vector3[] ShellDeployedPos =
        {
            new Vector3(0f, -0.05f, 0.95f), new Vector3(0f, -0.05f, -0.95f), new Vector3(0f, 0.98f, 0f),
            new Vector3(0.58f, -0.1f, 0f), new Vector3(-0.58f, -0.1f, 0f),
        };

        /// <summary>The thigh's own frame in the rest pose.</summary>
        public static Quaternion ThighRestFrame(int leg) => Quaternion.Euler(-ThighWheel, LegYaw(leg), 0f);
        public static Quaternion ShinRestFrame(int leg) => Quaternion.Euler(-ShinAngleWheel, LegYaw(leg), 0f);
    }
}
