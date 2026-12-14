using UnityEngine;

namespace IronRequiem
{
    public enum Team { Player, Enemy }

    public interface IDamageable
    {
        Team Team { get; }
        bool Alive { get; }
        void TakeDamage(float amount, Vector3 point);
    }

    /// <summary>A bright sphere that swells and collapses. Stand-in for explosions and impacts.</summary>
    public class FxBurst : MonoBehaviour
    {
        float t, life, size;
        bool flat;

        public static void Spawn(Vector3 pos, float size, Color color, float life = 0.35f)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            Object.DestroyImmediate(go.GetComponent<Collider>());
            go.name = "Fx";
            go.transform.position = pos;
            go.transform.localScale = Vector3.one * size * 0.3f;
            var r = go.GetComponent<Renderer>();
            r.sharedMaterial = Prims.Glow(color, 4f);
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var fx = go.AddComponent<FxBurst>();
            fx.size = size;
            fx.life = life;
        }

        /// <summary>A dull, unlit puff of dust, for footfalls and landings.</summary>
        public static void Dust(Vector3 pos, float size, Color color, float life = 0.5f)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            Object.DestroyImmediate(go.GetComponent<Collider>());
            go.name = "Dust";
            go.transform.position = pos;
            go.transform.localScale = new Vector3(1f, 0.35f, 1f) * size * 0.3f;
            var r = go.GetComponent<Renderer>();
            r.sharedMaterial = Prims.Lit(color);
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var fx = go.AddComponent<FxBurst>();
            fx.size = size;
            fx.life = life;
            fx.flat = true;
        }

        void Update()
        {
            t += Time.deltaTime;
            float k = t / life;
            if (k >= 1f) { Destroy(gameObject); return; }
            float scale = size * (0.3f + k) * (1f - k * k);
            transform.localScale = flat ? new Vector3(scale, scale * 0.35f, scale) : Vector3.one * scale;
        }
    }

    public class Projectile : MonoBehaviour
    {
        Team team;
        float damage, speed, life = 3f, radius;
        Vector3 dir;
        Color color;

        public static void Fire(Vector3 pos, Vector3 dir, float speed, float damage, Team team, Color color, float size)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            Object.DestroyImmediate(go.GetComponent<Collider>());
            go.name = "Shot";
            go.transform.position = pos;
            go.transform.rotation = Quaternion.LookRotation(dir);
            go.transform.localScale = new Vector3(size, size, size * 3f);
            var r = go.GetComponent<Renderer>();
            r.sharedMaterial = Prims.Glow(color, 5f);
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var p = go.AddComponent<Projectile>();
            p.team = team;
            p.dir = dir.normalized;
            p.speed = speed;
            p.damage = damage;
            p.color = color;
            p.radius = size * 0.6f;
        }

        void Update()
        {
            float step = speed * Time.deltaTime;
            var hits = Physics.SphereCastAll(transform.position, radius, dir, step, ~0, QueryTriggerInteraction.Ignore);
            float best = float.MaxValue;
            RaycastHit? first = null;
            IDamageable target = null;
            foreach (var h in hits)
            {
                var d = h.collider.GetComponentInParent<IDamageable>();
                if (d != null && d.Team == team) continue; // pass through allies
                if (h.distance < best) { best = h.distance; first = h; target = d; }
            }
            if (first.HasValue)
            {
                var point = first.Value.point == Vector3.zero ? transform.position : first.Value.point;
                if (target != null && target.Alive) target.TakeDamage(damage, point);
                FxBurst.Spawn(point, 0.9f, color, 0.15f);
                Destroy(gameObject);
                return;
            }
            transform.position += dir * step;
            life -= Time.deltaTime;
            if (life <= 0f) Destroy(gameObject);
        }
    }
}
