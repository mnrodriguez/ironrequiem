using System;
using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// The pilot's mech: a heavy ground walker with twin arm cannons and back thrusters for long boost jumps.
    /// Its stats come from the pilot's implants.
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

        PilotStats stats;
        CharacterController cc;
        CameraRig rig;
        MissionController mission;
        Transform legs, torso, leftMuzzle, rightMuzzle;
        GameObject[] flames;
        Vector3 velocity;
        float fireCooldown, walkCycle, boostHoldTime;
        bool leftBarrel, boostLatched;

        const float Gravity = -28f;
        const float JumpVelocity = 10f;
        const float BoostSpeedMultiplier = 2.4f;
        const float JumpFuelCost = 30f;
        const float ThrustFuelPerSecond = 35f;
        const float FuelRegenPerSecond = 28f;

        public static PlayerMech Create(Vector3 position, float yaw, PilotState pilot, CameraRig rig, MissionController mission)
        {
            var go = new GameObject("Player Mech");
            go.transform.SetPositionAndRotation(position, Quaternion.Euler(0f, yaw, 0f));
            var cc = go.AddComponent<CharacterController>();
            cc.height = 3.8f;
            cc.radius = 1.2f;
            cc.center = new Vector3(0f, 1.9f, 0f);
            cc.stepOffset = 0.6f;
            var mech = go.AddComponent<PlayerMech>();
            mech.Init(pilot, rig, mission);
            return mech;
        }

        void Init(PilotState pilot, CameraRig cameraRig, MissionController m)
        {
            cc = GetComponent<CharacterController>();
            rig = cameraRig;
            mission = m;
            stats = pilot.Stats;
            Armor = stats.MaxArmor;
            Fuel = stats.BoostFuel;
            BuildVisual(pilot);
        }

        void BuildVisual(PilotState pilot)
        {
            // Paint turns from soldier olive to gunmetal as the pilot turns to metal.
            float h = Mathf.Clamp01(pilot.Humanity / 100f);
            var hull = Prims.Lit(Color.Lerp(new Color(0.32f, 0.33f, 0.36f), new Color(0.36f, 0.4f, 0.3f), h));
            var dark = Prims.Lit(new Color(0.12f, 0.12f, 0.13f));
            var eye = Prims.Glow(Color.Lerp(new Color(1f, 0.15f, 0.1f), new Color(0.3f, 0.8f, 1f), h), 3f);
            var flame = Prims.Glow(new Color(1f, 0.55f, 0.2f), 6f);

            legs = new GameObject("Legs").transform;
            legs.SetParent(transform, false);
            Prims.Part(PrimitiveType.Cube, legs, new Vector3(0f, 1.75f, 0f), new Vector3(1.5f, 0.5f, 1.0f), dark);
            foreach (var side in new[] { -1f, 1f })
            {
                var leg = new GameObject(side < 0 ? "LegL" : "LegR").transform;
                leg.SetParent(legs, false);
                leg.localPosition = new Vector3(0.6f * side, 1.6f, 0f);
                Prims.Part(PrimitiveType.Cube, leg, new Vector3(0f, -0.45f, 0.05f), new Vector3(0.5f, 1.0f, 0.65f), hull);
                Prims.Part(PrimitiveType.Cube, leg, new Vector3(0f, -1.15f, -0.1f), new Vector3(0.55f, 0.8f, 0.7f), dark);
                Prims.Part(PrimitiveType.Cube, leg, new Vector3(0f, -1.5f, 0.15f), new Vector3(0.7f, 0.2f, 1.1f), hull);
            }

            torso = new GameObject("Torso").transform;
            torso.SetParent(transform, false);
            torso.localPosition = new Vector3(0f, 2.0f, 0f);
            Prims.Part(PrimitiveType.Cube, torso, new Vector3(0f, 0.75f, 0f), new Vector3(2.1f, 1.4f, 1.5f), hull);
            Prims.Part(PrimitiveType.Cube, torso, new Vector3(0f, 1.25f, 0.55f), new Vector3(0.9f, 0.45f, 0.55f), dark);
            Prims.Part(PrimitiveType.Cube, torso, new Vector3(0f, 1.3f, 0.84f), new Vector3(0.7f, 0.14f, 0.05f), eye);
            Prims.Part(PrimitiveType.Cube, torso, new Vector3(0f, 0.9f, -0.95f), new Vector3(1.4f, 1.0f, 0.5f), dark);

            flames = new GameObject[2];
            for (int i = 0; i < 2; i++)
            {
                float side = i == 0 ? -1f : 1f;
                Prims.Part(PrimitiveType.Cylinder, torso, new Vector3(0.45f * side, 0.6f, -1.25f), new Vector3(0.4f, 0.35f, 0.4f), dark);
                flames[i] = Prims.Part(PrimitiveType.Cylinder, torso, new Vector3(0.45f * side, -0.1f, -1.25f), new Vector3(0.28f, 0.5f, 0.28f), flame);
                flames[i].SetActive(false);

                var shoulder = Prims.Part(PrimitiveType.Cube, torso, new Vector3(1.35f * side, 1.05f, 0f), new Vector3(0.7f, 0.7f, 0.9f), hull);
                shoulder.name = side < 0 ? "ShoulderL" : "ShoulderR";
                var gun = Prims.Part(PrimitiveType.Cylinder, torso, new Vector3(1.35f * side, 0.55f, 0.8f), new Vector3(0.38f, 0.9f, 0.38f), dark);
                gun.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
                var muzzle = new GameObject("Muzzle").transform;
                muzzle.SetParent(torso, false);
                muzzle.localPosition = new Vector3(1.35f * side, 0.55f, 1.8f);
                if (side < 0) leftMuzzle = muzzle; else rightMuzzle = muzzle;
            }
        }

        void Update()
        {
            if (!Alive) return;
            MechInput.Poll();
            if (ControlsLocked)
            {
                ApplyGravityOnly();
                return;
            }

            rig.Look(MechInput.LookDegrees);
            var input = MechInput.Move;
            var camYaw = rig.YawRotation;
            var wishDir = camYaw * new Vector3(input.x, 0f, input.y);

            // Boost: tap to leap, hold to keep the thrusters burning.
            bool boostPressed = MechInput.Boost;
            bool boosting = false;
            if (boostPressed && !boostLatched && cc.isGrounded && Fuel >= JumpFuelCost * 0.5f)
            {
                Fuel -= JumpFuelCost;
                var dir = wishDir.sqrMagnitude > 0.01f ? wishDir.normalized : camYaw * Vector3.forward;
                velocity = dir * stats.Speed * BoostSpeedMultiplier;
                velocity.y = JumpVelocity;
                boostHoldTime = 0f;
                rig.Shake(0.4f);
                boosting = true;
            }
            boostLatched = boostPressed;

            if (cc.isGrounded)
            {
                var target = wishDir * stats.Speed;
                velocity.x = Mathf.MoveTowards(velocity.x, target.x, 40f * Time.deltaTime);
                velocity.z = Mathf.MoveTowards(velocity.z, target.z, 40f * Time.deltaTime);
                if (velocity.y < 0f) velocity.y = -2f;
                Fuel = Mathf.Min(MaxFuel, Fuel + FuelRegenPerSecond * Time.deltaTime);
            }
            else
            {
                // Air control is limited; holding boost burns fuel to glide further.
                var airTarget = wishDir * stats.Speed * BoostSpeedMultiplier;
                velocity.x = Mathf.MoveTowards(velocity.x, airTarget.x, 6f * Time.deltaTime);
                velocity.z = Mathf.MoveTowards(velocity.z, airTarget.z, 6f * Time.deltaTime);
                boostHoldTime += Time.deltaTime;
                if (boostPressed && Fuel > 0f && boostHoldTime > 0.15f)
                {
                    Fuel = Mathf.Max(0f, Fuel - ThrustFuelPerSecond * Time.deltaTime);
                    velocity.y = Mathf.Max(velocity.y, -1.5f) + 18f * Time.deltaTime;
                    boosting = true;
                }
            }
            velocity.y += Gravity * Time.deltaTime;

            bool wasGrounded = cc.isGrounded;
            cc.Move(velocity * Time.deltaTime);
            if (!wasGrounded && cc.isGrounded) rig.Shake(0.5f);

            foreach (var f in flames) f.SetActive(boosting || !cc.isGrounded && velocity.y > 2f);

            AnimateAndAim(wishDir);
            HandleFire();
        }

        void ApplyGravityOnly()
        {
            velocity.x = velocity.z = 0f;
            velocity.y = cc.isGrounded ? -2f : velocity.y + Gravity * Time.deltaTime;
            cc.Move(velocity * Time.deltaTime);
        }

        void AnimateAndAim(Vector3 wishDir)
        {
            // Body faces the camera direction (strafe); legs face where it walks.
            var aimFlat = rig.AimPoint - transform.position;
            aimFlat.y = 0f;
            var facing = Quaternion.Euler(0f, rig.Yaw, 0f);
            transform.rotation = Quaternion.RotateTowards(transform.rotation, facing, 240f * Time.deltaTime);

            if (wishDir.sqrMagnitude > 0.01f && cc.isGrounded)
            {
                var legRot = Quaternion.LookRotation(wishDir);
                legs.rotation = Quaternion.RotateTowards(legs.rotation, legRot, 360f * Time.deltaTime);
                walkCycle += Time.deltaTime * stats.Speed * 1.4f;
            }
            float bob = cc.isGrounded ? Mathf.Abs(Mathf.Sin(walkCycle)) * 0.12f * Mathf.Clamp01(wishDir.magnitude) : 0f;
            torso.localPosition = new Vector3(0f, 2.0f - bob, 0f);

            if (aimFlat.sqrMagnitude > 1f)
            {
                var torsoAim = Quaternion.LookRotation(aimFlat);
                torso.rotation = Quaternion.RotateTowards(torso.rotation, torsoAim, 300f * Time.deltaTime);
            }
        }

        void HandleFire()
        {
            fireCooldown -= Time.deltaTime;
            if (!MechInput.Fire || fireCooldown > 0f) return;
            fireCooldown = 1f / stats.FireRate;
            leftBarrel = !leftBarrel;
            var muzzle = leftBarrel ? leftMuzzle : rightMuzzle;
            var target = mission.AimAssist(rig.transform.position, rig.transform.forward, rig.AimPoint);
            var dir = (target - muzzle.position).normalized;
            dir += UnityEngine.Random.insideUnitSphere * 0.015f;
            Projectile.Fire(muzzle.position, dir, 70f, stats.Damage, Team.Player, new Color(1f, 0.8f, 0.35f), 0.35f);
            FxBurst.Spawn(muzzle.position, 0.8f, new Color(1f, 0.7f, 0.3f), 0.08f);
            rig.Shake(0.08f);
        }

        public void TakeDamage(float amount, Vector3 point)
        {
            // No damage while scripted sequences run (carrier drop, reactor overload).
            if (!Alive || ControlsLocked) return;
            Armor -= amount;
            DamageTaken += amount;
            rig.Shake(0.35f);
            GameManager.Instance.Atmos.Hurt(0.45f);
            if (Armor <= 0f)
            {
                Armor = 0f;
                FxBurst.Spawn(transform.position + Vector3.up * 2f, 8f, new Color(1f, 0.5f, 0.2f), 0.8f);
                rig.Shake(1.2f);
                torso.gameObject.SetActive(false);
                Died?.Invoke();
            }
        }
    }
}
