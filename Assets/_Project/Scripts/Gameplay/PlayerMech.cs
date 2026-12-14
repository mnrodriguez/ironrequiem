using System;
using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// The pilot's HF-6 "DIRGE": a heavy humanoid walker with arm weapons and back thrusters for
    /// long boost jumps. Movement has mass: it accelerates and brakes over time, the legs turn at
    /// a limited rate and step procedurally, the torso twists toward the aim on a servo, and the
    /// hips ride on springs. Stats come from the pilot's implants; feel comes from <see cref="Tuning"/>.
    /// </summary>
    [RequireComponent(typeof(CharacterController))]
    public class PlayerMech : MonoBehaviour, IDamageable
    {
        public Team Team => Team.Player;
        public bool Alive => Armor > 0f;

        public float Armor { get; private set; }
        public float MaxArmor => stats.MaxArmor;
        public float Fuel { get; private set; }
        public float MaxFuel => stats.BoostFuel;
        public float DamageTaken { get; private set; }
        public bool ControlsLocked { get; set; }
        public bool Grounded => cc.isGrounded;

        public event Action Died;

        [Tooltip("Live-tweakable feel values. Changes made in Play mode reset when you stop.")]
        public MechTuning Tuning = new MechTuning();

        enum MoveState { Ground, WindUp, Air }

        PilotStats stats;
        CharacterController cc;
        CameraRig rig;
        MissionController mission;
        MechRig body;
        MechGait gait;

        MoveState state;
        float stateTime, groundLostTime, recovery, boostHoldTime, fireCooldown, thrust, barrelSpeed;
        bool boostLatched, walkingBackward, turningInPlace, leftArmNext;
        Vector3 velocity;
        float heading, headingVel, torsoServo;
        SecondOrder hipSpring, swaySpring, torsoSpring, headYawSpring, armPitchSpring;
        SecondOrder3 leanSpring;
        readonly SecondOrder[] recoil = new SecondOrder[2];

        const float ReferenceSpeed = 7f;
        const float JumpFuelCost = 30f;
        const float ThrustFuelPerSecond = 35f;
        const float FuelRegenPerSecond = 28f;
        static readonly Color DustColor = new Color(0.42f, 0.4f, 0.37f);

        public static PlayerMech Create(Vector3 position, float yaw, PilotState pilot, CameraRig rig, MissionController mission)
        {
            var go = new GameObject("Player Mech");
            go.transform.SetPositionAndRotation(position, Quaternion.Euler(0f, yaw, 0f));
            var cc = go.AddComponent<CharacterController>();
            cc.height = 5.6f;
            cc.radius = 1.5f;
            cc.center = new Vector3(0f, 2.8f, 0f);
            cc.stepOffset = 0.8f;
            var mech = go.AddComponent<PlayerMech>();
            mech.Init(pilot, rig, mission, yaw);
            return mech;
        }

        void Init(PilotState pilot, CameraRig cameraRig, MissionController m, float yaw)
        {
            cc = GetComponent<CharacterController>();
            rig = cameraRig;
            mission = m;
            stats = pilot.Stats;
            Armor = stats.MaxArmor;
            Fuel = stats.BoostFuel;
            heading = yaw;

            body = MechRig.Build(transform, Mathf.Clamp01(pilot.Humanity / 100f), Tuning.StandHeight);
            gait = new MechGait(transform.position, transform.rotation);
            gait.Footfall += OnFootfall;

            hipSpring = new SecondOrder(Tuning.HipFrequency, Tuning.HipDamping, 0f, Tuning.StandHeight);
            swaySpring = new SecondOrder(1.8f, 0.6f, 0f, 0f);
            leanSpring = new SecondOrder3(Tuning.LeanFrequency, Tuning.LeanDamping, 0f, Vector3.zero);
            torsoSpring = new SecondOrder(Tuning.TorsoFrequency, Tuning.TorsoDamping, 0f, 0f);
            headYawSpring = new SecondOrder(3.5f, 0.7f, 0f, 0f);
            armPitchSpring = new SecondOrder(Tuning.ArmFrequency, Tuning.ArmDamping, 0f, 0f);
            for (int i = 0; i < 2; i++) recoil[i] = new SecondOrder(5f, 0.45f, 0f, 0f);

            // Spawned in the air (the finale's carrier drop), it notices within a few frames and falls.
            state = MoveState.Ground;
            Pose(0f);
        }

        void Update()
        {
            if (!Alive) return;
            float dt = Time.deltaTime;
            if (dt <= 0f) return;
            MechInput.Poll();

            Vector2 input = Vector2.zero;
            bool boostPressed = false;
            if (!ControlsLocked)
            {
                rig.Look(MechInput.LookDegrees);
                input = MechInput.Move;
                boostPressed = MechInput.Boost;
            }
            var camYaw = rig.YawRotation;
            var wishDir = camYaw * new Vector3(input.x, 0f, input.y);

            UpdateState(dt, wishDir, camYaw, boostPressed);
            UpdateVelocity(dt, wishDir, boostPressed);

            float fallSpeed = -velocity.y;
            cc.Move(velocity * dt);
            if (state == MoveState.Air && cc.isGrounded && stateTime > 0.1f) Land(fallSpeed);
            if (state != MoveState.Air && cc.isGrounded && velocity.y < 0f) velocity.y = -2f;

            UpdateHeading(dt, wishDir);
            Pose(dt);
            if (!ControlsLocked) HandleFire(dt);
            else SpinBarrels(dt, false);
        }

        // ------------------------------------------------------------------ movement

        void UpdateState(float dt, Vector3 wishDir, Quaternion camYaw, bool boostPressed)
        {
            bool boostEdge = boostPressed && !boostLatched;
            boostLatched = boostPressed;
            stateTime += dt;
            recovery = Mathf.Max(0f, recovery - dt);

            switch (state)
            {
                case MoveState.Ground:
                    groundLostTime = cc.isGrounded ? 0f : groundLostTime + dt;
                    if (groundLostTime > 0.15f)
                    {
                        // Walked off a ledge.
                        SetState(MoveState.Air);
                        boostHoldTime = 1f;
                    }
                    else if (boostEdge && Fuel >= JumpFuelCost * 0.5f)
                    {
                        Fuel = Mathf.Max(0f, Fuel - JumpFuelCost);
                        SetState(MoveState.WindUp);
                    }
                    break;

                case MoveState.WindUp:
                    if (stateTime >= Tuning.WindUpTime) Launch(wishDir, camYaw);
                    break;
            }
        }

        void SetState(MoveState s)
        {
            state = s;
            stateTime = 0f;
        }

        void Launch(Vector3 wishDir, Quaternion camYaw)
        {
            var dir = wishDir.sqrMagnitude > 0.01f ? wishDir.normalized : camYaw * Vector3.forward;
            velocity = dir * stats.Speed * Tuning.BoostSpeedMultiplier;
            velocity.y = Tuning.JumpVelocity;
            boostHoldTime = 0f;
            thrust = 1.4f;
            hipSpring.Velocity += 3f;
            rig.Shake(0.35f);
            rig.Impulse(Vector3.down * 3f);
            rig.KickFov(8f);
            foreach (var f in gait.Feet) FxBurst.Dust(f.Position, 2.4f, DustColor, 0.6f);
            SetState(MoveState.Air);
        }

        void Land(float fallSpeed)
        {
            float k = Mathf.Clamp01((fallSpeed - 4f) / 22f);
            hipSpring.Velocity -= Tuning.LandingCrouchPerSpeed * Mathf.Min(fallSpeed, 30f);
            leanSpring.AddVelocity(new Vector3(20f + 40f * k, 0f, 0f));
            recovery = Tuning.LandingRecovery * (0.6f + k);
            rig.Shake(0.25f + 0.7f * k);
            rig.Impulse(Vector3.down * (3f + 8f * k));
            gait.Land(transform.position, transform.rotation);
            foreach (var f in gait.Feet) FxBurst.Dust(f.Position, 2f + 3f * k, DustColor, 0.6f + 0.3f * k);
            SetState(MoveState.Ground);
        }

        void UpdateVelocity(float dt, Vector3 wishDir, bool boostPressed)
        {
            var planar = new Vector3(velocity.x, 0f, velocity.z);
            var before = planar;
            bool boosting = false;

            switch (state)
            {
                case MoveState.Ground:
                {
                    float surge = 1f + Tuning.StrideSurge * gait.Surge;
                    var target = wishDir * stats.Speed * DirectionalSpeed(wishDir) * surge;
                    bool speedingUp = target.sqrMagnitude > planar.sqrMagnitude && Vector3.Dot(target, planar) >= 0f;
                    float accel = speedingUp ? Tuning.Acceleration : Tuning.Braking;
                    if (recovery > 0f) accel *= 0.25f;
                    planar = Vector3.MoveTowards(planar, target, accel * dt);
                    Fuel = Mathf.Min(MaxFuel, Fuel + FuelRegenPerSecond * dt);
                    velocity.y += Tuning.Gravity * dt;
                    break;
                }
                case MoveState.WindUp:
                    planar = Vector3.MoveTowards(planar, Vector3.zero, Tuning.Braking * dt);
                    velocity.y = -2f;
                    break;

                case MoveState.Air:
                {
                    // Weak air control; holding boost burns fuel to glide further.
                    var airTarget = wishDir * stats.Speed * Tuning.BoostSpeedMultiplier;
                    planar = Vector3.MoveTowards(planar, airTarget, Tuning.AirControl * dt);
                    boostHoldTime += dt;
                    if (boostPressed && Fuel > 0f && boostHoldTime > 0.15f)
                    {
                        Fuel = Mathf.Max(0f, Fuel - ThrustFuelPerSecond * dt);
                        velocity.y = Mathf.Max(velocity.y, -1.5f) + 18f * dt;
                        boosting = true;
                    }
                    velocity.y += Tuning.Gravity * dt;
                    break;
                }
            }

            velocity.x = planar.x;
            velocity.z = planar.z;

            // Inertia lean: any change of speed tips the frame toward its direction of travel
            // (driving forward when speeding up, nose-diving when braking), and the lean spring
            // rocks back past upright before it settles when the mech stops.
            float accelMag = ((planar - before) / dt).magnitude;
            var travel = planar.sqrMagnitude > 0.01f ? planar.normalized : before.sqrMagnitude > 0.01f ? before.normalized : Vector3.zero;
            var lean = Quaternion.Inverse(transform.rotation) * travel * (accelMag * Tuning.LeanPerAccel);
            float speed01 = planar.magnitude / ReferenceSpeed;
            lean += Quaternion.Inverse(transform.rotation) * travel * (Tuning.SpeedLean * speed01);
            float pitch = state == MoveState.Air
                ? Mathf.Clamp(-velocity.y * 0.5f, -8f, 8f)
                : Mathf.Clamp(lean.z, -12f, 12f);
            float roll = Mathf.Clamp(-lean.x, -10f, 10f);
            leanSpring.SetParams(Tuning.LeanFrequency, Tuning.LeanDamping, 0f);
            leanSpring.Update(dt, new Vector3(pitch, 0f, roll));

            // Thruster flame.
            float thrustTarget = 0f;
            if (state == MoveState.WindUp) thrustTarget = 0.35f;
            else if (state == MoveState.Air) thrustTarget = boosting ? 1f : velocity.y > 2f ? 0.6f : 0f;
            thrust = Mathf.MoveTowards(thrust, thrustTarget, 6f * dt);
            body.SetThrust(thrust);
        }

        /// <summary>Full speed forward, slower strafing, slowest backing up.</summary>
        float DirectionalSpeed(Vector3 wishDir)
        {
            if (wishDir.sqrMagnitude < 0.01f) return 1f;
            float off = Mathf.Abs(Mathf.DeltaAngle(rig.Yaw, Mathf.Atan2(wishDir.x, wishDir.z) * Mathf.Rad2Deg));
            return off < 90f
                ? Mathf.Lerp(1f, Tuning.StrafeSpeed, Mathf.InverseLerp(45f, 90f, off))
                : Mathf.Lerp(Tuning.StrafeSpeed, Tuning.BackwardSpeed, Mathf.InverseLerp(90f, 150f, off));
        }

        /// <summary>
        /// The legs turn toward the direction of travel at a limited, accelerating rate, but never
        /// more than MaxLegTwist from the aim: strafing crabs sideways, backing up walks backward.
        /// </summary>
        void UpdateHeading(float dt, Vector3 wishDir)
        {
            float aimYaw = rig.Yaw;
            float target = heading;
            var planar = new Vector3(velocity.x, 0f, velocity.z);
            var dir = wishDir.sqrMagnitude > 0.01f ? wishDir : planar.sqrMagnitude > 1f ? planar : Vector3.zero;

            if (dir != Vector3.zero)
            {
                float diff = Mathf.DeltaAngle(aimYaw, Mathf.Atan2(dir.x, dir.z) * Mathf.Rad2Deg);
                if (walkingBackward ? Mathf.Abs(diff) > 95f : Mathf.Abs(diff) > 115f) walkingBackward = true;
                else walkingBackward = false;
                if (walkingBackward) diff = Mathf.DeltaAngle(0f, diff + 180f);
                target = aimYaw + Mathf.Clamp(diff, -Tuning.MaxLegTwist, Tuning.MaxLegTwist);
                turningInPlace = false;
            }
            else
            {
                float off = Mathf.DeltaAngle(heading, aimYaw);
                if (Mathf.Abs(off) > Tuning.TurnInPlaceAngle) turningInPlace = true;
                if (turningInPlace)
                {
                    target = aimYaw;
                    if (Mathf.Abs(off) < 6f) turningInPlace = false;
                }
            }

            float speed01 = Mathf.Clamp01(planar.magnitude / ReferenceSpeed);
            float rate = Mathf.Lerp(Tuning.TurnRateSlow, Tuning.TurnRateFast, speed01);
            if (dir == Vector3.zero) rate = Mathf.Min(rate, 100f); // turning in place is a stepping shuffle
            if (state == MoveState.Air) rate *= 0.35f;
            float err = Mathf.DeltaAngle(heading, target);
            float desired = Mathf.Clamp(err * 5f, -rate, rate);
            headingVel = Mathf.MoveTowards(headingVel, desired, Tuning.TurnAcceleration * dt);
            heading = Mathf.Repeat(heading + headingVel * dt, 360f);
            transform.rotation = Quaternion.Euler(0f, heading, 0f);
        }

        // ------------------------------------------------------------------ animation

        void Pose(float dt)
        {
            var headingRot = transform.rotation;
            var actual = cc.velocity;
            actual.y = 0f;
            float speed01 = actual.magnitude / ReferenceSpeed;

            if (dt > 0f)
            {
                if (state == MoveState.Air)
                    gait.UpdateAir(dt, body.Hips[0].position, body.Hips[1].position, headingRot);
                else
                    // Use the real velocity so the feet don't moonwalk against walls.
                    gait.UpdateGrounded(dt, transform.position, headingRot, actual, speed01, Tuning);
            }

            // Hips: stance height, minus crouches, plus the stride bob, on a bouncy spring.
            float bob = 0f, sway = 0f;
            foreach (var f in gait.Feet)
            {
                bob += f.Lift;
                sway -= f.Side * f.Lift; // shift over the planted foot
            }
            float walk = Mathf.Clamp01(speed01 * 1.5f);
            float crouch = 0.15f * Mathf.Clamp01(speed01);
            if (state == MoveState.WindUp)
            {
                float t = Mathf.Clamp01(stateTime / Mathf.Max(0.01f, Tuning.WindUpTime));
                crouch += Tuning.WindUpCrouch * t * t * (3f - 2f * t);
            }
            float groundOffset = 0f;
            if (state != MoveState.Air)
            {
                float feetY = (gait.Feet[0].Plant.y + gait.Feet[1].Plant.y) * 0.5f;
                groundOffset = Mathf.Clamp(feetY - transform.position.y, -1f, 0.6f);
            }
            float hipTarget = Tuning.StandHeight - crouch + bob * Tuning.StrideBob * walk + groundOffset;

            hipSpring.SetParams(Tuning.HipFrequency, Tuning.HipDamping, 0f);
            float hipY = dt > 0f ? hipSpring.Update(dt, hipTarget) : hipSpring.Value;
            float swayX = dt > 0f ? swaySpring.Update(dt, sway * Tuning.StrideSway * walk) : 0f;
            var lean = leanSpring.Value;
            body.Pelvis.localPosition = new Vector3(swayX, hipY, 0f);
            body.Pelvis.localRotation = Quaternion.Euler(lean.x * 0.5f, 0f, lean.z * 0.5f - swayX * 15f);

            // Torso servo: traverses at a fixed top speed, then settles with a little overshoot.
            float aimYaw = rig.Yaw;
            float desiredTwist = Mathf.Clamp(Mathf.DeltaAngle(heading, aimYaw), -115f, 115f);
            torsoServo = Mathf.MoveTowards(torsoServo, desiredTwist, Tuning.TorsoTraverse * dt);
            torsoSpring.SetParams(Tuning.TorsoFrequency, Tuning.TorsoDamping, 0f);
            float twist = dt > 0f ? torsoSpring.Update(dt, torsoServo) : torsoSpring.Value;
            body.Waist.localRotation = Quaternion.Euler(lean.x * 0.5f, twist, lean.z * 0.5f);

            // Arms pitch toward the aim point; the head tracks faster than the torso.
            var shoulderHeight = body.Shoulders[1].position;
            var toAim = rig.AimPoint - shoulderHeight;
            float aimPitch = -Mathf.Atan2(toAim.y, new Vector2(toAim.x, toAim.z).magnitude) * Mathf.Rad2Deg;
            armPitchSpring.SetParams(Tuning.ArmFrequency, Tuning.ArmDamping, 0f);
            float armPitch = dt > 0f ? armPitchSpring.Update(dt, Mathf.Clamp(aimPitch, -35f, 40f) - lean.x) : 0f;
            float headYaw = dt > 0f ? headYawSpring.Update(dt, Mathf.Clamp(Mathf.DeltaAngle(heading + twist, aimYaw), -30f, 30f)) : 0f;
            body.Head.localRotation = Quaternion.Euler(Mathf.Clamp(aimPitch, -20f, 20f) * 0.6f, headYaw, 0f);
            for (int i = 0; i < 2; i++)
            {
                body.Shoulders[i].localRotation = Quaternion.Euler(armPitch, 0f, 0f);
                float kick = dt > 0f ? recoil[i].Update(dt, 0f) : 0f;
                body.Forearms[i].localPosition = new Vector3(0f, 0f, -kick);
            }

            // Legs: IK from each hip to its foot, knees bending forward.
            var pole = headingRot * Vector3.forward;
            for (int i = 0; i < 2; i++)
            {
                var f = gait.Feet[i];
                var ankle = f.Position + f.Rotation * Vector3.up * MechRig.AnkleHeight;
                body.SolveLeg(i, ankle, f.Rotation, pole);
            }
        }

        void OnFootfall(MechFoot f, float strength)
        {
            hipSpring.Velocity -= Tuning.FootfallDip * strength;
            rig.Impulse(Vector3.down * Tuning.FootfallCameraKick * strength);
            rig.Shake(Tuning.FootfallShake * strength);
            FxBurst.Dust(f.Plant + f.PlantRot * new Vector3(0f, 0.1f, 0.3f), 0.8f + 1.4f * strength, DustColor, 0.5f);
        }

        // ------------------------------------------------------------------ weapons

        void HandleFire(float dt)
        {
            bool fire = MechInput.Fire;
            SpinBarrels(dt, fire);
            fireCooldown -= dt;
            if (!fire || fireCooldown > 0f) return;
            fireCooldown = 1f / stats.FireRate;
            leftArmNext = !leftArmNext;
            int arm = leftArmNext ? 0 : 1;
            var muzzle = body.Muzzles[arm];
            var target = mission.AimAssist(rig.transform.position, rig.transform.forward, rig.AimPoint);
            var dir = (target - muzzle.position).normalized;
            dir += UnityEngine.Random.insideUnitSphere * 0.015f;
            Projectile.Fire(muzzle.position, dir, 70f, stats.Damage, Team.Player, new Color(1f, 0.8f, 0.35f), 0.35f);
            FxBurst.Spawn(muzzle.position, 0.9f, new Color(1f, 0.7f, 0.3f), 0.08f);
            recoil[arm].Velocity += 5f;
            rig.Shake(0.06f);
        }

        void SpinBarrels(float dt, bool firing)
        {
            barrelSpeed = Mathf.MoveTowards(barrelSpeed, firing ? 1400f : 0f, (firing ? 3000f : 900f) * dt);
            if (body.Barrels != null) body.Barrels.Rotate(0f, 0f, barrelSpeed * dt, Space.Self);
        }

        public void TakeDamage(float amount, Vector3 point)
        {
            // No damage while scripted sequences run (carrier drop, reactor overload).
            if (!Alive || ControlsLocked) return;
            Armor -= amount;
            DamageTaken += amount;
            rig.Shake(0.35f);
            // Hits rock the frame away from the impact.
            var away = Quaternion.Inverse(transform.rotation) * (transform.position - point);
            leanSpring.AddVelocity(new Vector3(Mathf.Sign(away.z) * 25f, 0f, -Mathf.Sign(away.x) * 15f));
            GameManager.Instance.Atmos.Hurt(0.45f);
            if (Armor <= 0f)
            {
                Armor = 0f;
                FxBurst.Spawn(transform.position + Vector3.up * 3f, 9f, new Color(1f, 0.5f, 0.2f), 0.8f);
                rig.Shake(1.2f);
                body.SetThrust(0f);
                body.Waist.gameObject.SetActive(false);
                Died?.Invoke();
            }
        }
    }
}
