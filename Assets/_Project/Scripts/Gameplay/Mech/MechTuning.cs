using System;
using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// Every feel value of the player mech in one place. It shows on the Player Mech object's
    /// Inspector in Play mode, so it can be tweaked live; copy good values back here.
    /// </summary>
    [Serializable]
    public class MechTuning
    {
        [Header("Ground movement")]
        [Tooltip("m/s² while speeding up.")] public float Acceleration = 10f;
        [Tooltip("m/s² while slowing down or changing direction.")] public float Braking = 14f;
        [Tooltip("Speed multiplier when walking backward.")] public float BackwardSpeed = 0.6f;
        [Tooltip("Speed multiplier when strafing sideways.")] public float StrafeSpeed = 0.85f;
        [Tooltip("Small surge and slow-down in step with the footfalls.")] public float StrideSurge = 0.07f;

        [Header("Legs heading")]
        [Tooltip("Degrees per second the legs turn at walking speed.")] public float TurnRateSlow = 150f;
        [Tooltip("Degrees per second the legs turn at full speed.")] public float TurnRateFast = 95f;
        [Tooltip("Degrees per second² the legs take to reach their turn rate.")] public float TurnAcceleration = 600f;
        [Tooltip("How far the legs may point away from the aim while strafing.")] public float MaxLegTwist = 75f;
        [Tooltip("Standing still, the legs step around once the aim is this far off.")] public float TurnInPlaceAngle = 70f;

        [Header("Torso servo")]
        [Tooltip("Max traverse speed of the torso, degrees per second.")] public float TorsoTraverse = 220f;
        public float TorsoFrequency = 1.6f;
        [Tooltip("Below 1 the torso overshoots and settles.")] public float TorsoDamping = 0.5f;
        public float ArmFrequency = 2.6f;
        public float ArmDamping = 0.6f;

        [Header("Gait")]
        [Tooltip("Gait cycles per second (two steps each) at walking pace.")] public float CadenceSlow = 0.9f;
        [Tooltip("Gait cycles per second at full speed.")] public float CadenceFast = 1.75f;
        public float StepHeightSlow = 0.35f;
        public float StepHeightFast = 0.75f;
        [Tooltip("Height of the hips when standing. Lower means more bent knees.")] public float StandHeight = 2.95f;
        [Tooltip("Hip bob in metres while walking.")] public float StrideBob = 0.14f;
        [Tooltip("Sideways hip sway toward the planted foot.")] public float StrideSway = 0.12f;

        [Header("Body springs")]
        public float HipFrequency = 2.2f;
        [Tooltip("Below 1 the hips bounce after a footfall or landing.")] public float HipDamping = 0.42f;
        public float LeanFrequency = 1.4f;
        public float LeanDamping = 0.4f;
        [Tooltip("Degrees of lean per m/s² of speed change.")] public float LeanPerAccel = 1.1f;
        [Tooltip("Forward lean at full speed, degrees.")] public float SpeedLean = 4f;

        [Header("Footfall feedback")]
        public float FootfallDip = 1.0f;
        public float FootfallCameraKick = 1.6f;
        public float FootfallShake = 0.06f;

        [Header("Boost jump")]
        [Tooltip("Crouch before take-off, seconds.")] public float WindUpTime = 0.2f;
        public float WindUpCrouch = 0.6f;
        public float JumpVelocity = 10f;
        public float BoostSpeedMultiplier = 2.4f;
        public float AirControl = 6f;
        public float Gravity = -28f;
        [Tooltip("Seconds of sluggish control after a landing.")] public float LandingRecovery = 0.3f;
        public float LandingCrouchPerSpeed = 0.35f;
    }
}
