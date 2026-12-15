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
        [Header("Wheel mode: fast, car-like")]
        [Tooltip("Top speed as a multiple of the pilot's Speed stat.")] public float WheelSpeed = 2.0f;
        [Tooltip("m/s² while speeding up.")] public float WheelAcceleration = 9f;
        [Tooltip("m/s² while braking or reversing.")] public float WheelBraking = 14f;
        [Tooltip("Speed multiplier when reversing.")] public float ReverseSpeed = 0.45f;
        [Tooltip("Degrees per second the hull can turn at low speed.")] public float WheelTurnSlow = 75f;
        [Tooltip("Degrees per second the hull can turn at top speed.")] public float WheelTurnFast = 55f;
        [Tooltip("How quickly sideways sliding is cancelled. Lower drifts more.")] public float Grip = 6f;
        [Tooltip("Front wheel steering angle at full turn, degrees.")] public float SteerAngle = 28f;
        [Tooltip("Body roll out of a turn, degrees at full turn and speed.")] public float TurnRoll = 6f;

        [Header("Walking mode: slow, stable, can strafe")]
        [Tooltip("Top speed as a multiple of the pilot's Speed stat.")] public float WalkSpeed = 0.7f;
        public float WalkAcceleration = 8f;
        public float WalkBraking = 12f;
        [Tooltip("Degrees per second the hull turns toward the aim.")] public float WalkTurnRate = 70f;
        [Tooltip("Steps per second for each pair of legs at walking pace.")] public float CadenceSlow = 0.9f;
        [Tooltip("Steps per second at full walking speed.")] public float CadenceFast = 1.5f;
        public float StepHeight = 0.7f;
        [Tooltip("A foot steps once it is this far from where it should be.")] public float StepTrigger = 0.6f;
        [Tooltip("Hull bob in metres while walking.")] public float StrideBob = 0.12f;
        [Tooltip("Damage taken in walking mode, as a fraction (the shells close round the wheels).")] public float WalkDamageTaken = 0.7f;

        [Header("Transformation")]
        [Tooltip("Seconds to change mode.")] public float TransformTime = 1.3f;
        [Tooltip("Speed allowed while transforming, as a fraction of the current mode's top speed.")] public float TransformSpeed = 0.3f;

        [Header("Turret")]
        [Tooltip("Turret traverse speed, degrees per second.")] public float TurretTraverse = 170f;
        public float TurretFrequency = 2.2f;
        [Tooltip("Below 1 the turret overshoots and settles.")] public float TurretDamping = 0.55f;
        public float GunFrequency = 3f;
        public float GunDamping = 0.65f;
        [Tooltip("Random spread of shots in wheel mode (walking is steadier).")] public float WheelSpread = 0.02f;
        public float WalkSpread = 0.008f;

        [Header("Body springs")]
        public float RideFrequency = 2.0f;
        [Tooltip("Below 1 the hull bounces on its suspension.")] public float RideDamping = 0.45f;
        public float LeanFrequency = 1.5f;
        public float LeanDamping = 0.45f;
        [Tooltip("Degrees of lean per m/s² of speed change.")] public float LeanPerAccel = 0.6f;

        [Header("Boost jump")]
        [Tooltip("Crouch before take-off, seconds.")] public float WindUpTime = 0.2f;
        public float WindUpCrouch = 0.5f;
        public float JumpVelocity = 10f;
        public float BoostSpeedMultiplier = 1.6f;
        public float AirControl = 5f;
        public float Gravity = -28f;
        [Tooltip("Seconds of sluggish control after a landing.")] public float LandingRecovery = 0.3f;
        public float LandingCrouchPerSpeed = 0.3f;
    }
}
