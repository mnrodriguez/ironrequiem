using System;
using UnityEngine;
using L = IronRequiem.Unit06Layout;

namespace IronRequiem
{
    /// <summary>
    /// The pilot's UNIT-06: a wheel-walker that changes mode on the move.
    /// Wheel mode drives like a heavy car: fast, turns with its wheels, drifts a little.
    /// Walking mode closes armour shells round the wheels into feet: slow, can strafe, steadier
    /// aim and less damage taken. The turret aims wherever the camera looks, whatever the hull
    /// is doing, and fires once it has come round. Back thrusters give boost jumps in both modes.
    /// Stats come from the pilot's implants; feel comes from <see cref="Tuning"/>.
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

        /// <summary>True in walking mode (or on the way to it).</summary>
        public bool Walking => modeTarget == 1;
        /// <summary>0 = wheel mode, 1 = walking mode, in between while transforming.</summary>
        public float ModeBlend => modeT;
        public bool Transforming => modeT > 0f && modeT < 1f;

        public event Action Died;

        [Tooltip("Live-tweakable feel values. Changes made in Play mode reset when you stop.")]
        public MechTuning Tuning = new MechTuning();

        enum MoveState { Ground, WindUp, Air }

        PilotStats stats;
        CharacterController cc;
        CameraRig rig;
        MissionController mission;
        Unit06Rig body;
        QuadFeet feet;

        MoveState state;
        float stateTime, groundLostTime, recovery, boostHoldTime, fireCooldown, thrust;
        bool boostLatched, modeLatched, reversing;
        int modeTarget, shotCount;
        float modeT;
        Vector3 velocity;
        float heading, headingVel, steer, wheelSpin;
        float turretServo, gunKick;
        SecondOrder rideSpring, turretSpring, gunSpring, steerSpring;
        SecondOrder3 leanSpring;
        Vector3 gunRest;

        const float JumpFuelCost = 30f;
        const float ThrustFuelPerSecond = 35f;
        const float FuelRegenPerSecond = 28f;
        static readonly Color DustColor = new Color(0.42f, 0.4f, 0.37f);

        public static PlayerMech Create(Vector3 position, float yaw, PilotState pilot, CameraRig rig, MissionController mission)
        {
            var go = new GameObject("Player Mech");
            go.transform.SetPositionAndRotation(position, Quaternion.Euler(0f, yaw, 0f));
            var cc = go.AddComponent<CharacterController>();
            cc.height = 5.2f;
            cc.radius = 2.4f;
            cc.center = new Vector3(0f, 2.6f, 0f);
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

            body = Unit06Rig.Build(transform, Mathf.Clamp01(pilot.Humanity / 100f));
            gunRest = body.Gun.localPosition;
            feet = new QuadFeet();
            feet.Footfall += OnFootfall;
            feet.Snap(transform, 0f);

            rideSpring = new SecondOrder(Tuning.RideFrequency, Tuning.RideDamping, 0f, L.RideWheel);
            leanSpring = new SecondOrder3(Tuning.LeanFrequency, Tuning.LeanDamping, 0f, Vector3.zero);
            turretSpring = new SecondOrder(Tuning.TurretFrequency, Tuning.TurretDamping, 0f, 0f);
            gunSpring = new SecondOrder(Tuning.GunFrequency, Tuning.GunDamping, 0f, 0f);
            steerSpring = new SecondOrder(3f, 0.7f, 0f, 0f);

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
            bool boostPressed = false, modePressed = false;
            if (!ControlsLocked)
            {
                rig.Look(MechInput.LookDegrees);
                input = MechInput.Move;
                boostPressed = MechInput.Boost;
                modePressed = MechInput.ChangeMode;
            }
            var camYaw = rig.YawRotation;
            var wishDir = camYaw * new Vector3(input.x, 0f, input.y);

            UpdateMode(dt, modePressed);
            UpdateState(dt, wishDir, camYaw, boostPressed);
            UpdateVelocity(dt, wishDir, boostPressed);

            float fallSpeed = -velocity.y;
            cc.Move(velocity * dt);
            if (state == MoveState.Air && cc.isGrounded && stateTime > 0.1f) Land(fallSpeed);
            if (state != MoveState.Air && cc.isGrounded && velocity.y < 0f) velocity.y = -2f;

            Pose(dt);
            if (!ControlsLocked) HandleFire(dt);
        }

        // ------------------------------------------------------------------ mode

        void UpdateMode(float dt, bool modePressed)
        {
            bool edge = modePressed && !modeLatched;
            modeLatched = modePressed;
            if (edge && state == MoveState.Ground)
            {
                modeTarget = 1 - modeTarget;
                rig.Shake(0.12f);
            }
            float before = modeT;
            modeT = Mathf.MoveTowards(modeT, modeTarget, dt / Mathf.Max(0.1f, Tuning.TransformTime));
            if (modeT != before && (modeT == 0f || modeT == 1f))
            {
                // Locked: a heavy clunk as the shells seat.
                rideSpring.Velocity -= 1.5f;
                rig.Shake(0.22f);
                rig.Impulse(Vector3.down * 2.5f);
                for (int i = 0; i < 4; i++) FxBurst.Dust(feet.Feet[i].Position, 1.2f, DustColor, 0.5f);
                if (modeT == 1f) feet.Snap(transform, 1f);
                cc.stepOffset = modeT == 1f ? 1.4f : 0.8f;
            }
        }

        static float Ease(float t) => t * t * (3f - 2f * t);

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
                        SetState(MoveState.Air);
                        boostHoldTime = 1f;
                    }
                    else if (boostEdge && !Transforming && Fuel >= JumpFuelCost * 0.5f)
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
            var dir = wishDir.sqrMagnitude > 0.01f ? wishDir.normalized : transform.forward;
            var planar = new Vector3(velocity.x, 0f, velocity.z);
            var boost = dir * stats.Speed * Tuning.BoostSpeedMultiplier;
            velocity = planar.sqrMagnitude > boost.sqrMagnitude ? planar : boost;
            velocity.y = Tuning.JumpVelocity;
            boostHoldTime = 0f;
            thrust = 1.4f;
            rideSpring.Velocity += 3f;
            rig.Shake(0.35f);
            rig.Impulse(Vector3.down * 3f);
            rig.KickFov(8f);
            foreach (var f in feet.Feet) FxBurst.Dust(f.Position, 2.4f, DustColor, 0.6f);
            SetState(MoveState.Air);
        }

        void Land(float fallSpeed)
        {
            float k = Mathf.Clamp01((fallSpeed - 4f) / 22f);
            rideSpring.Velocity -= Tuning.LandingCrouchPerSpeed * Mathf.Min(fallSpeed, 30f);
            leanSpring.AddVelocity(new Vector3(15f + 30f * k, 0f, 0f));
            recovery = Tuning.LandingRecovery * (0.6f + k);
            rig.Shake(0.25f + 0.7f * k);
            rig.Impulse(Vector3.down * (3f + 8f * k));
            feet.Snap(transform, Ease(modeT));
            foreach (var f in feet.Feet) FxBurst.Dust(f.Position, 2f + 3f * k, DustColor, 0.6f + 0.3f * k);
            SetState(MoveState.Ground);
        }

        void UpdateVelocity(float dt, Vector3 wishDir, bool boostPressed)
        {
            var planar = new Vector3(velocity.x, 0f, velocity.z);
            var before = planar;
            bool boosting = false;
            float e = Ease(modeT);
            bool wheelPhysics = e < 0.5f;
            float top = stats.Speed * (wheelPhysics ? Tuning.WheelSpeed : Tuning.WalkSpeed);
            if (Transforming) top *= Tuning.TransformSpeed;

            switch (state)
            {
                case MoveState.Ground:
                    planar = wheelPhysics ? DriveWheels(dt, wishDir, planar, top) : DriveLegs(dt, wishDir, planar, top);
                    Fuel = Mathf.Min(MaxFuel, Fuel + FuelRegenPerSecond * dt);
                    velocity.y += Tuning.Gravity * dt;
                    break;

                case MoveState.WindUp:
                    planar = Vector3.MoveTowards(planar, planar * 0.6f, Tuning.WheelBraking * dt);
                    velocity.y = -2f;
                    TurnToward(dt, heading, 0f);
                    break;

                case MoveState.Air:
                {
                    // Weak air control; holding boost burns fuel to glide further.
                    var airTarget = wishDir * Mathf.Max(top, stats.Speed * Tuning.BoostSpeedMultiplier);
                    if (wishDir.sqrMagnitude > 0.01f) planar = Vector3.MoveTowards(planar, airTarget, Tuning.AirControl * dt);
                    boostHoldTime += dt;
                    if (boostPressed && Fuel > 0f && boostHoldTime > 0.15f)
                    {
                        Fuel = Mathf.Max(0f, Fuel - ThrustFuelPerSecond * dt);
                        velocity.y = Mathf.Max(velocity.y, -1.5f) + 18f * dt;
                        boosting = true;
                    }
                    velocity.y += Tuning.Gravity * dt;
                    TurnToward(dt, heading, 0f);
                    break;
                }
            }

            velocity.x = planar.x;
            velocity.z = planar.z;

            // Inertia lean: speeding up squats the back, braking dips the nose; a turn rolls the
            // hull outward on its suspension. The springs rock past level before they settle.
            var accel = (planar - before) / dt;
            var local = Quaternion.Inverse(transform.rotation) * accel;
            float speed = planar.magnitude;
            float pitch = state == MoveState.Air
                ? Mathf.Clamp(-velocity.y * 0.4f, -8f, 8f)
                : Mathf.Clamp(-local.z * Tuning.LeanPerAccel, -8f, 8f);
            float roll = Mathf.Clamp(local.x * Tuning.LeanPerAccel * 0.6f, -6f, 6f);
            if (wheelPhysics && state == MoveState.Ground)
                roll += Mathf.Clamp(headingVel / Mathf.Max(1f, Tuning.WheelTurnSlow), -1f, 1f) * Tuning.TurnRoll * Mathf.Clamp01(speed / Mathf.Max(1f, top));
            leanSpring.SetParams(Tuning.LeanFrequency, Tuning.LeanDamping, 0f);
            leanSpring.Update(dt, new Vector3(pitch, 0f, roll) * (1f - 0.5f * e));

            // Thruster flame.
            float thrustTarget = 0f;
            if (state == MoveState.WindUp) thrustTarget = 0.35f;
            else if (state == MoveState.Air) thrustTarget = boosting ? 1f : velocity.y > 2f ? 0.6f : 0f;
            thrust = Mathf.MoveTowards(thrust, thrustTarget, 6f * dt);
            body.SetThrust(thrust);
        }

        /// <summary>Car-like: the hull turns toward the stick and drives along its nose; sideways slip bleeds off.</summary>
        Vector3 DriveWheels(float dt, Vector3 wishDir, Vector3 planar, float top)
        {
            var fwd = transform.forward;
            float vf = Vector3.Dot(planar, fwd);
            var side = planar - fwd * vf;
            float target = 0f;
            float speed01 = Mathf.Clamp01(Mathf.Abs(vf) / Mathf.Max(1f, top));

            if (wishDir.sqrMagnitude > 0.01f)
            {
                float wishYaw = Mathf.Atan2(wishDir.x, wishDir.z) * Mathf.Rad2Deg;
                float diff = Mathf.DeltaAngle(heading, wishYaw);
                // Pull back on the stick to reverse instead of turning round.
                reversing = reversing ? Mathf.Abs(diff) > 100f : Mathf.Abs(diff) > 130f;
                if (reversing) diff = Mathf.DeltaAngle(0f, diff + 180f);
                float rate = Mathf.Lerp(Tuning.WheelTurnSlow, Tuning.WheelTurnFast, speed01);
                TurnToward(dt, heading + diff, rate);
                // Ease off in tight turns.
                float align = Mathf.Lerp(0.35f, 1f, Mathf.Clamp01(Mathf.Cos(diff * Mathf.Deg2Rad)));
                target = wishDir.magnitude * top * align * (reversing ? -Tuning.ReverseSpeed : 1f);
            }
            else TurnToward(dt, heading, 0f);

            bool speedingUp = Mathf.Abs(target) > Mathf.Abs(vf) && target * vf >= 0f;
            float accel = speedingUp ? Tuning.WheelAcceleration : Tuning.WheelBraking;
            if (recovery > 0f) accel *= 0.25f;
            vf = Mathf.MoveTowards(vf, target, accel * dt);
            side *= Mathf.Exp(-Tuning.Grip * dt);
            fwd = transform.forward;
            return fwd * vf + side;
        }

        /// <summary>Legs go any way the stick says; the hull swings round to face the aim.</summary>
        Vector3 DriveLegs(float dt, Vector3 wishDir, Vector3 planar, float top)
        {
            reversing = false;
            var target = wishDir * top;
            bool speedingUp = target.sqrMagnitude > planar.sqrMagnitude && Vector3.Dot(target, planar) >= 0f;
            float accel = speedingUp ? Tuning.WalkAcceleration : Tuning.WalkBraking;
            if (recovery > 0f) accel *= 0.25f;
            planar = Vector3.MoveTowards(planar, target, accel * dt);
            float off = Mathf.DeltaAngle(heading, rig.Yaw);
            bool moving = wishDir.sqrMagnitude > 0.01f;
            TurnToward(dt, moving || Mathf.Abs(off) > 40f ? rig.Yaw : heading, Tuning.WalkTurnRate);
            return planar;
        }

        void TurnToward(float dt, float targetYaw, float rate)
        {
            float err = Mathf.DeltaAngle(heading, targetYaw);
            float desired = Mathf.Clamp(err * 4f, -rate, rate);
            headingVel = Mathf.MoveTowards(headingVel, desired, 400f * dt);
            heading = Mathf.Repeat(heading + headingVel * dt, 360f);
            transform.rotation = Quaternion.Euler(0f, heading, 0f);
        }

        // ------------------------------------------------------------------ animation

        void Pose(float dt)
        {
            float e = Ease(modeT);
            var level = transform.rotation;
            var actual = cc.velocity;
            actual.y = 0f;
            float walkTop = stats.Speed * Tuning.WalkSpeed;

            if (dt > 0f)
            {
                if (state == MoveState.Air) feet.UpdateAir(transform, e, -0.4f); // legs tucked up a little
                else if (modeT >= 1f) feet.UpdateWalking(dt, transform, actual, Mathf.Clamp01(actual.magnitude / Mathf.Max(1f, walkTop)), Tuning);
                else feet.UpdateRolling(transform, e);
            }

            // Hull: ride height over the feet, suspension spring, terrain tilt, inertia lean, stride bob.
            float avgY = 0f, front = 0f, rear = 0f, left = 0f, right = 0f, bob = 0f;
            for (int i = 0; i < 4; i++)
            {
                var f = feet.Feet[i];
                float y = (f.Stepping ? f.From.y : f.Position.y) - transform.position.y;
                avgY += y * 0.25f;
                if (L.SideZ(i) > 0f) front += y * 0.5f; else rear += y * 0.5f;
                if (L.SideX(i) > 0f) right += y * 0.5f; else left += y * 0.5f;
                bob += f.Lift * 0.25f;
            }
            float crouch = 0f;
            if (state == MoveState.WindUp)
            {
                float w = Mathf.Clamp01(stateTime / Mathf.Max(0.01f, Tuning.WindUpTime));
                crouch = Tuning.WindUpCrouch * Ease(w);
            }
            float ride = Mathf.Lerp(L.RideWheel, L.RideWalk, e);
            float rideTarget = ride + (state == MoveState.Air ? 0f : Mathf.Clamp(avgY, -1.5f, 1.5f)) - crouch - bob * Tuning.StrideBob * 2f;
            rideSpring.SetParams(Tuning.RideFrequency, Tuning.RideDamping, 0f);
            float rideY = dt > 0f ? rideSpring.Update(dt, rideTarget) : rideSpring.Value;

            float terrainPitch = Mathf.Atan2(rear - front, 2f * L.HipZ + 1.5f) * Mathf.Rad2Deg;
            float terrainRoll = Mathf.Atan2(right - left, 2f * L.HipX + 3f) * Mathf.Rad2Deg;
            var lean = leanSpring.Value;
            body.Chassis.localPosition = new Vector3(0f, rideY, 0f);
            body.Chassis.localRotation = Quaternion.Euler(Mathf.Clamp(terrainPitch, -15f, 15f) + lean.x, 0f, Mathf.Clamp(terrainRoll, -12f, 12f) + lean.z);

            // Wheels steer with the turn (rear wheels counter-steer a little) and roll with the ground speed.
            float turn01 = Mathf.Clamp(headingVel / Mathf.Max(1f, Tuning.WheelTurnSlow), -1f, 1f);
            steer = dt > 0f ? steerSpring.Update(dt, turn01 * Tuning.SteerAngle * (reversing ? -1f : 1f)) : 0f;
            float vf = Vector3.Dot(actual, transform.forward);
            if (modeT < 1f && state != MoveState.Air) wheelSpin = Mathf.Repeat(wheelSpin + vf / L.WheelRadius * Mathf.Rad2Deg * dt * (1f - e), 360f);

            // Legs: IK to each foot; the shins telescope out for walking.
            float shinLen = Mathf.Lerp(L.ShinWheel, L.ShinWalk, e);
            float footH = Mathf.Lerp(L.WheelRadius, L.FootHeightWalk, e);
            for (int i = 0; i < 4; i++)
            {
                var f = feet.Feet[i];
                var ankle = f.Position + Vector3.up * footH - level * new Vector3(L.SideX(i) * L.WheelOutset, 0f, 0f);
                body.SolveLeg(i, ankle, shinLen);
                float s = (1f - e) * steer * (L.SideZ(i) > 0f ? 1f : -0.5f);
                body.PlaceWheel(i, level, s, wheelSpin);
                body.PlaceShells(i, modeT);
            }

            // Turret: traverses at a fixed top speed toward the aim, then settles with a little overshoot.
            float desired = Mathf.DeltaAngle(heading + lean.y, rig.Yaw);
            turretServo += Mathf.Clamp(Mathf.DeltaAngle(turretServo, desired), -Tuning.TurretTraverse * dt, Tuning.TurretTraverse * dt);
            turretSpring.SetParams(Tuning.TurretFrequency, Tuning.TurretDamping, 0f);
            float turretYaw = dt > 0f ? turretSpring.Update(dt, turretSpring.Value + Mathf.DeltaAngle(turretSpring.Value, turretServo)) : turretServo;

            var toAim = rig.AimPoint - body.Gun.position;
            float aimPitch = -Mathf.Atan2(toAim.y, new Vector2(toAim.x, toAim.z).magnitude) * Mathf.Rad2Deg;
            gunSpring.SetParams(Tuning.GunFrequency, Tuning.GunDamping, 0f);
            float gunPitch = dt > 0f ? gunSpring.Update(dt, Mathf.Clamp(aimPitch - body.Chassis.localEulerAngles.x.Wrap180(), -35f, 12f)) : 0f;
            body.SetTurret(turretYaw, gunPitch);
            gunKick = Mathf.MoveTowards(gunKick, 0f, 2.5f * dt);
            body.Gun.localPosition = gunRest - new Vector3(0f, 0f, gunKick);

            float podYaw = Mathf.Clamp(Mathf.DeltaAngle(heading, rig.Yaw), -25f, 25f);
            foreach (var pod in body.Pods) pod.localRotation = Quaternion.Euler(gunPitch * 0.8f, podYaw, 0f);
        }

        void OnFootfall(int leg, float strength)
        {
            rideSpring.Velocity -= 0.6f * strength;
            rig.Impulse(Vector3.down * 1.2f * strength);
            rig.Shake(0.05f * strength);
            FxBurst.Dust(feet.Feet[leg].Plant + Vector3.up * 0.1f, 0.8f + 1.2f * strength, DustColor, 0.5f);
        }

        // ------------------------------------------------------------------ weapons

        void HandleFire(float dt)
        {
            fireCooldown -= dt;
            if (!MechInput.Fire || fireCooldown > 0f) return;
            // The turret must have come round before it can fire.
            float aimErr = Mathf.Abs(Mathf.DeltaAngle(heading + body.Turret.localEulerAngles.y, rig.Yaw));
            if (aimErr > 30f) return;

            fireCooldown = 1f / stats.FireRate;
            float spread = Mathf.Lerp(Tuning.WheelSpread, Tuning.WalkSpread, Ease(modeT));
            var target = mission.AimAssist(rig.transform.position, rig.transform.forward, rig.AimPoint);
            shotCount++;

            var muzzle = body.Muzzle;
            var dir = (target - muzzle.position).normalized + UnityEngine.Random.insideUnitSphere * spread;
            Projectile.Fire(muzzle.position, dir, 85f, stats.Damage, Team.Player, new Color(1f, 0.8f, 0.35f), 0.4f);
            FxBurst.Spawn(muzzle.position, 1.1f, new Color(1f, 0.7f, 0.3f), 0.08f);
            gunKick = 0.45f;
            rig.Shake(0.07f);

            // Every fourth shot the flank pods add a missile, left and right in turn.
            if (shotCount % 4 == 0)
            {
                var pod = body.PodMuzzles[(shotCount / 4) % 2];
                var mdir = (target - pod.position).normalized + UnityEngine.Random.insideUnitSphere * spread * 2f;
                Projectile.Fire(pod.position, mdir, 55f, stats.Damage * 1.5f, Team.Player, new Color(1f, 0.45f, 0.15f), 0.6f);
                FxBurst.Spawn(pod.position, 1.4f, new Color(1f, 0.5f, 0.2f), 0.12f);
            }
        }

        public void TakeDamage(float amount, Vector3 point)
        {
            // No damage while scripted sequences run (carrier drop, reactor overload).
            if (!Alive || ControlsLocked) return;
            float e = Ease(modeT);
            amount *= Mathf.Lerp(1f, Tuning.WalkDamageTaken, e);
            Armor -= amount;
            DamageTaken += amount;
            rig.Shake(0.35f * (1f - 0.4f * e));
            // Hits rock the hull away from the impact; planted legs take most of it.
            var away = Quaternion.Inverse(transform.rotation) * (transform.position - point);
            leanSpring.AddVelocity(new Vector3(Mathf.Sign(away.z) * 18f, 0f, -Mathf.Sign(away.x) * 12f) * (1f - 0.6f * e));
            GameManager.Instance.Atmos.Hurt(0.45f);
            if (Armor <= 0f)
            {
                Armor = 0f;
                FxBurst.Spawn(transform.position + Vector3.up * 3f, 9f, new Color(1f, 0.5f, 0.2f), 0.8f);
                rig.Shake(1.2f);
                body.SetThrust(0f);
                body.Turret.gameObject.SetActive(false);
                Died?.Invoke();
            }
        }
    }

    static class AngleExt
    {
        public static float Wrap180(this float a) => Mathf.DeltaAngle(0f, a);
    }
}
