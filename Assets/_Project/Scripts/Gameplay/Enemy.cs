using UnityEngine;

namespace IronRequiem
{
    public enum EnemyKind { Drone, Walker, Pylon }

    /// <summary>
    /// Invader units. Drones rush in and detonate, walkers keep their distance and shell you,
    /// pylons are static shield generators in the final mission.
    /// </summary>
    public class Enemy : MonoBehaviour, IDamageable
    {
        public Team Team => Team.Enemy;
        public bool Alive => hp > 0f;
        public EnemyKind Kind { get; private set; }
        public Vector3 AimCenter => transform.position + Vector3.up * (Kind == EnemyKind.Drone ? 1.8f : Kind == EnemyKind.Pylon ? 5f : 2.2f);

        MissionController mission;
        CharacterController cc;
        Transform body;
        float hp, scale, fireCooldown, strafeSign = 1f, strafeTimer, punch, bobPhase;

        static readonly Color Red = new Color(1f, 0.12f, 0.08f);

        public static Enemy Create(EnemyKind kind, Vector3 pos, MissionController mission, float scale)
        {
            var go = new GameObject(kind.ToString());
            go.transform.position = pos;
            var e = go.AddComponent<Enemy>();
            e.Kind = kind;
            e.mission = mission;
            e.scale = scale;
            e.bobPhase = Random.value * 10f;
            e.fireCooldown = Random.Range(1f, 2.5f);
            e.Build();
            return e;
        }

        void Build()
        {
            var shell = Prims.Lit(new Color(0.08f, 0.07f, 0.09f));
            var plate = Prims.Lit(new Color(0.22f, 0.18f, 0.24f));
            var eye = Prims.Glow(Red, 4f);
            body = new GameObject("Body").transform;
            body.SetParent(transform, false);

            switch (Kind)
            {
                case EnemyKind.Drone:
                    hp = 18f * scale;
                    cc = gameObject.AddComponent<CharacterController>();
                    cc.height = 1.6f; cc.radius = 0.8f; cc.center = new Vector3(0f, 1.8f, 0f);
                    body.localPosition = new Vector3(0f, 1.8f, 0f);
                    Prims.Part(PrimitiveType.Sphere, body, Vector3.zero, Vector3.one * 1.3f, shell);
                    Prims.Part(PrimitiveType.Cube, body, new Vector3(0f, 0f, 0f), new Vector3(2.6f, 0.12f, 0.5f), plate);
                    Prims.Part(PrimitiveType.Sphere, body, new Vector3(0f, 0.05f, 0.55f), Vector3.one * 0.45f, eye);
                    break;

                case EnemyKind.Walker:
                    hp = 55f * scale;
                    cc = gameObject.AddComponent<CharacterController>();
                    cc.height = 3.4f; cc.radius = 1.1f; cc.center = new Vector3(0f, 1.7f, 0f);
                    foreach (var s in new[] { -1f, 1f })
                    {
                        var leg = Prims.Part(PrimitiveType.Cube, body, new Vector3(0.9f * s, 1.1f, 0f), new Vector3(0.35f, 2.2f, 0.35f), shell);
                        leg.transform.localRotation = Quaternion.Euler(0f, 0f, 14f * s);
                    }
                    Prims.Part(PrimitiveType.Cube, body, new Vector3(0f, 2.6f, 0f), new Vector3(1.8f, 1.0f, 2.2f), plate);
                    Prims.Part(PrimitiveType.Cube, body, new Vector3(0f, 2.7f, 1.15f), new Vector3(1.0f, 0.18f, 0.1f), eye);
                    var gun = Prims.Part(PrimitiveType.Cylinder, body, new Vector3(0f, 2.1f, 1.1f), new Vector3(0.3f, 0.8f, 0.3f), shell);
                    gun.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
                    break;

                case EnemyKind.Pylon:
                    hp = 260f * scale;
                    var box = gameObject.AddComponent<CapsuleCollider>();
                    box.height = 10f; box.radius = 1.6f; box.center = new Vector3(0f, 5f, 0f);
                    Prims.Part(PrimitiveType.Cylinder, body, new Vector3(0f, 0.5f, 0f), new Vector3(4.5f, 0.5f, 4.5f), shell);
                    Prims.Part(PrimitiveType.Cylinder, body, new Vector3(0f, 5f, 0f), new Vector3(2.2f, 5f, 2.2f), plate);
                    Prims.Part(PrimitiveType.Sphere, body, new Vector3(0f, 10.6f, 0f), Vector3.one * 2.4f, eye);
                    break;
            }
        }

        void Update()
        {
            var player = mission.Player;
            punch = Mathf.MoveTowards(punch, 0f, Time.deltaTime * 4f);
            body.localScale = Vector3.one * (1f + punch);
            if (player == null || !player.Alive || mission.Ended) return;

            var toPlayer = player.transform.position - transform.position;
            toPlayer.y = 0f;
            float dist = toPlayer.magnitude;
            var dir = dist > 0.01f ? toPlayer / dist : transform.forward;
            float dt = Time.deltaTime;

            switch (Kind)
            {
                case EnemyKind.Drone:
                {
                    body.localPosition = new Vector3(0f, 1.8f + Mathf.Sin(Time.time * 4f + bobPhase) * 0.25f, 0f);
                    transform.rotation = Quaternion.RotateTowards(transform.rotation, Quaternion.LookRotation(dir), 360f * dt);
                    // Drones hover: no gravity, the collider floats at body height.
                    cc.Move(dir * 6.5f * Mathf.Lerp(1f, 1.2f, scale - 1f) * dt);
                    if (dist < 2.8f)
                    {
                        player.TakeDamage(10f * scale, transform.position);
                        Kill();
                    }
                    break;
                }
                case EnemyKind.Walker:
                {
                    transform.rotation = Quaternion.RotateTowards(transform.rotation, Quaternion.LookRotation(dir), 120f * dt);
                    strafeTimer -= dt;
                    if (strafeTimer <= 0f) { strafeTimer = Random.Range(1.5f, 3.5f); strafeSign = Random.value < 0.5f ? -1f : 1f; }
                    Vector3 move = dist > 16f ? dir : dist < 9f ? -dir * 0.6f : Vector3.Cross(Vector3.up, dir) * strafeSign * 0.6f;
                    cc.Move((move * 3f + Vector3.down * 2f) * dt);
                    FireAtPlayer(player, dist < 40f ? 2.0f / Mathf.Sqrt(scale) : 99f, 7f * scale, 24f);
                    break;
                }
                case EnemyKind.Pylon:
                    body.Rotate(0f, 20f * dt, 0f);
                    FireAtPlayer(player, dist < 45f ? 2.6f : 99f, 9f * scale, 20f);
                    break;
            }
        }

        void FireAtPlayer(PlayerMech player, float interval, float damage, float speed)
        {
            fireCooldown -= Time.deltaTime;
            if (fireCooldown > 0f) return;
            fireCooldown = interval * Random.Range(0.8f, 1.2f);
            var origin = Kind == EnemyKind.Pylon ? transform.position + Vector3.up * 10.6f : transform.position + Vector3.up * 2.1f + transform.forward * 1.6f;
            var target = player.transform.position + Vector3.up * 2.2f;
            var dir = (target - origin).normalized + Random.insideUnitSphere * 0.03f;
            Projectile.Fire(origin, dir, speed, damage, Team.Enemy, Red, 0.6f);
        }

        public void TakeDamage(float amount, Vector3 point)
        {
            if (!Alive) return;
            hp -= amount;
            punch = 0.15f;
            if (hp <= 0f) Kill();
        }

        void Kill()
        {
            hp = 0f;
            float size = Kind == EnemyKind.Pylon ? 14f : Kind == EnemyKind.Walker ? 6f : 4f;
            FxBurst.Spawn(AimCenter, size, new Color(1f, 0.45f, 0.15f), Kind == EnemyKind.Pylon ? 1f : 0.45f);
            mission.OnEnemyKilled(this);
            Destroy(gameObject);
        }
    }
}
