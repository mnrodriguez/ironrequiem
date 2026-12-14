using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// Builds one battlefield out of primitives and runs it.
    /// Normal missions: destroy N hostiles, then reach the extraction beacon.
    /// Final mission: drop from a carrier into the citadel, destroy three shield pylons, walk the reactor into the core.
    /// </summary>
    public class MissionController : MonoBehaviour
    {
        public MissionDef Def { get; private set; }
        public PlayerMech Player { get; private set; }
        public CameraRig Rig { get; private set; }
        public int Kills { get; private set; }
        public bool ExtractionOpen { get; private set; }
        public Vector3 ExtractionPoint { get; private set; }
        public bool Ended { get; private set; }
        public bool Succeeded { get; private set; }
        public float DetonationProgress { get; private set; }
        public int PylonsLeft { get; private set; }
        public bool Dropping { get; private set; }

        const float ArenaHalf = 60f;
        static readonly Vector3 CorePosition = new Vector3(0f, 0f, 28f);

        GameManager gm;
        PilotState pilot;
        readonly List<Enemy> enemies = new List<Enemy>();
        readonly List<GameObject> spawned = new List<GameObject>();
        float spawnTimer = 2f;
        GameObject shield, carrier;

        public string Objective
        {
            get
            {
                if (Def.IsFinal)
                {
                    if (Dropping) return "CARRIER DROP";
                    if (DetonationProgress > 0f) return "REACTOR OVERLOAD";
                    return PylonsLeft > 0 ? $"DESTROY SHIELD PYLONS  {3 - PylonsLeft}/3" : "REACH THE CORE";
                }
                return ExtractionOpen ? "REACH EXTRACTION" : $"DESTROY HOSTILES  {Kills}/{Def.KillTarget}";
            }
        }

        public Vector3? ObjectiveMarker
        {
            get
            {
                if (Def.IsFinal) return PylonsLeft > 0 ? (Vector3?)null : CorePosition + Vector3.up * 8f;
                return ExtractionOpen ? ExtractionPoint + Vector3.up * 4f : (Vector3?)null;
            }
        }

        public void Begin(MissionDef def, PilotState p, GameManager manager)
        {
            Def = def;
            pilot = p;
            gm = manager;
            gm.Atmos.ApplyMission(def, p.Humanity);

            var oldState = Random.state;
            Random.InitState(def.Seed);
            BuildArena();
            if (def.IsFinal) BuildCitadel();
            Random.state = oldState;

            var cam = gm.Atmos.Cam;
            Rig = cam.GetComponent<CameraRig>();
            if (Rig == null) Rig = cam.gameObject.AddComponent<CameraRig>();
            Rig.Yaw = 0f;
            Rig.Pitch = 10f;

            var start = new Vector3(0f, 0.1f, -ArenaHalf + 12f);
            if (def.IsFinal) start.y = 45f;
            Player = PlayerMech.Create(start, 0f, p, Rig, this);
            Player.transform.SetParent(transform, true);
            Player.Died += OnPlayerDied;
            Rig.Target = Player.transform;

            if (def.IsFinal) StartCoroutine(CarrierDrop());
        }

        // ---------------------------------------------------------------- world building

        GameObject Static(PrimitiveType type, Vector3 pos, Vector3 scale, Material mat, bool collider = true)
        {
            var go = Prims.Part(type, transform, pos, scale, mat, collider);
            go.isStatic = true;
            return go;
        }

        void BuildArena()
        {
            bool final = Def.IsFinal;
            var groundColor = final ? new Color(0.09f, 0.07f, 0.1f) : new Color(0.2f, 0.19f, 0.17f);
            var ground = Static(PrimitiveType.Plane, Vector3.zero, new Vector3(ArenaHalf / 5f, 1f, ArenaHalf / 5f), Prims.Lit(groundColor));
            ground.name = "Ground";

            // Invisible boundary walls.
            for (int i = 0; i < 4; i++)
            {
                var wall = new GameObject("Bound");
                wall.transform.SetParent(transform, false);
                var col = wall.AddComponent<BoxCollider>();
                bool x = i < 2;
                float s = i % 2 == 0 ? 1f : -1f;
                wall.transform.position = x ? new Vector3(ArenaHalf * s, 10f, 0f) : new Vector3(0f, 10f, ArenaHalf * s);
                col.size = x ? new Vector3(2f, 20f, ArenaHalf * 2f) : new Vector3(ArenaHalf * 2f, 20f, 2f);
            }

            // Ruined blocks: the broken city, or alien spires inside the citadel.
            var ember = Prims.Glow(new Color(1f, 0.4f, 0.1f), 3f);
            var start = new Vector3(0f, 0f, -ArenaHalf + 12f);
            for (int i = 0; i < Def.RuinCount; i++)
            {
                var pos = new Vector3(Random.Range(-ArenaHalf + 6f, ArenaHalf - 6f), 0f, Random.Range(-ArenaHalf + 6f, ArenaHalf - 6f));
                if (Vector3.Distance(pos, start) < 14f) continue;
                if (final && Vector3.Distance(pos, CorePosition) < 26f) continue;

                float w = Random.Range(3f, 9f), d = Random.Range(3f, 9f), h = Random.Range(2.5f, final ? 22f : 16f);
                float grey = Random.Range(0.18f, 0.34f);
                var color = final ? new Color(grey * 0.5f, grey * 0.35f, grey * 0.6f) : new Color(grey, grey * 0.97f, grey * 0.92f);
                var block = Static(PrimitiveType.Cube, pos + Vector3.up * h * 0.5f, new Vector3(w, h, d), Prims.Lit(color));
                block.transform.rotation = Quaternion.Euler(Random.Range(-4f, 4f), Random.Range(0f, 90f), Random.Range(-4f, 4f));
                block.name = "Ruin";

                if (Random.value < 0.4f)
                    Static(PrimitiveType.Cube, pos + new Vector3(Random.Range(-w, w) * 0.6f, 0.2f, Random.Range(-d, d) * 0.6f),
                        new Vector3(1.2f, 0.4f, 1.2f), ember, false);
            }
        }

        void BuildCitadel()
        {
            var hull = Prims.Lit(new Color(0.06f, 0.05f, 0.07f));
            var core = Prims.Glow(new Color(1f, 0.15f, 0.1f), 5f);
            Static(PrimitiveType.Cylinder, CorePosition + Vector3.up * 2f, new Vector3(16f, 2f, 16f), hull);
            Static(PrimitiveType.Cylinder, CorePosition + Vector3.up * 14f, new Vector3(6f, 10f, 6f), hull);
            Static(PrimitiveType.Sphere, CorePosition + Vector3.up * 6f, Vector3.one * 7f, core, false);

            shield = Static(PrimitiveType.Sphere, CorePosition + Vector3.up * 4f, Vector3.one * 24f,
                Prims.Glow(new Color(0.6f, 0.1f, 0.6f), 1.2f));
            shield.name = "Shield";

            PylonsLeft = 3;
            for (int i = 0; i < 3; i++)
            {
                float a = (i / 3f) * Mathf.PI * 2f + Mathf.PI;
                var pos = CorePosition + new Vector3(Mathf.Sin(a), 0f, Mathf.Cos(a)) * 30f;
                pos.x = Mathf.Clamp(pos.x, -ArenaHalf + 8f, ArenaHalf - 8f);
                pos.z = Mathf.Clamp(pos.z, -ArenaHalf + 8f, ArenaHalf - 8f);
                var pylon = Enemy.Create(EnemyKind.Pylon, pos, this, Def.EnemyScale);
                pylon.transform.SetParent(transform, true);
                enemies.Add(pylon);
            }
        }

        IEnumerator CarrierDrop()
        {
            Dropping = true;
            Player.ControlsLocked = true;
            var hull = Prims.Lit(new Color(0.15f, 0.16f, 0.18f));
            var lights = Prims.Glow(new Color(1f, 0.8f, 0.4f), 4f);
            carrier = new GameObject("Carrier");
            carrier.transform.SetParent(transform, false);
            carrier.transform.position = Player.transform.position + Vector3.up * 6f;
            Prims.Part(PrimitiveType.Cube, carrier.transform, Vector3.zero, new Vector3(6f, 2f, 14f), hull);
            Prims.Part(PrimitiveType.Cube, carrier.transform, new Vector3(0f, 0.3f, 0f), new Vector3(20f, 0.4f, 4f), hull);
            Prims.Part(PrimitiveType.Cube, carrier.transform, new Vector3(0f, -1.05f, 6.5f), new Vector3(4f, 0.2f, 0.4f), lights);

            yield return null;
            while (!Player.Grounded && Player.Alive)
            {
                carrier.transform.position += new Vector3(0f, 4f, 22f) * Time.deltaTime;
                yield return null;
            }
            Rig.Shake(1.2f);
            FxBurst.Spawn(Player.transform.position, 7f, new Color(1f, 0.6f, 0.3f), 0.4f);
            Player.ControlsLocked = false;
            Dropping = false;
            float t = 0f;
            while (t < 4f && carrier != null)
            {
                t += Time.deltaTime;
                carrier.transform.position += new Vector3(0f, 8f, 30f) * Time.deltaTime;
                yield return null;
            }
            if (carrier != null) Destroy(carrier);
        }

        // ---------------------------------------------------------------- loop

        void Update()
        {
            if (Ended || Player == null) return;

            if (!Dropping) SpawnEnemies();

            if (Def.IsFinal)
            {
                if (PylonsLeft <= 0 && DetonationProgress <= 0f &&
                    Vector3.Distance(Flat(Player.transform.position), Flat(CorePosition)) < 13f)
                    StartCoroutine(Detonate());
            }
            else if (ExtractionOpen && Vector3.Distance(Flat(Player.transform.position), Flat(ExtractionPoint)) < 5f)
            {
                StartCoroutine(Finish(true, 1.5f));
            }
        }

        void SpawnEnemies()
        {
            spawnTimer -= Time.deltaTime;
            int mobile = 0;
            foreach (var e in enemies) if (e.Kind != EnemyKind.Pylon) mobile++;
            if (spawnTimer > 0f || mobile >= Def.MaxAlive) return;
            spawnTimer = Def.SpawnInterval * Random.Range(0.7f, 1.3f);

            for (int attempt = 0; attempt < 8; attempt++)
            {
                var ring = Random.insideUnitCircle.normalized * Random.Range(32f, 48f);
                var pos = Player.transform.position + new Vector3(ring.x, 0f, ring.y);
                pos.x = Mathf.Clamp(pos.x, -ArenaHalf + 4f, ArenaHalf - 4f);
                pos.z = Mathf.Clamp(pos.z, -ArenaHalf + 4f, ArenaHalf - 4f);
                pos.y = 0.05f;
                if (Vector3.Distance(pos, Player.transform.position) < 20f) continue;
                if (Physics.CheckSphere(pos + Vector3.up * 2.2f, 1.6f, ~0, QueryTriggerInteraction.Ignore)) continue;

                var kind = Random.value < Def.WalkerChance ? EnemyKind.Walker : EnemyKind.Drone;
                var e = Enemy.Create(kind, pos, this, Def.EnemyScale);
                e.transform.SetParent(transform, true);
                enemies.Add(e);
                return;
            }
        }

        public void OnEnemyKilled(Enemy e)
        {
            enemies.Remove(e);
            Rig.Shake(e.Kind == EnemyKind.Pylon ? 1f : 0.2f);
            if (e.Kind == EnemyKind.Pylon)
            {
                PylonsLeft--;
                if (PylonsLeft <= 0 && shield != null)
                {
                    FxBurst.Spawn(shield.transform.position, 30f, new Color(0.8f, 0.3f, 1f), 0.8f);
                    Destroy(shield);
                }
                return;
            }

            Kills++;
            if (!Def.IsFinal && !ExtractionOpen && Kills >= Def.KillTarget) OpenExtraction();
        }

        void OpenExtraction()
        {
            ExtractionOpen = true;
            // Pick the corner furthest from the pilot: one last run through the fire.
            Vector3 best = Vector3.zero;
            float bestDist = -1f;
            foreach (var c in new[] { new Vector3(1, 0, 1), new Vector3(-1, 0, 1), new Vector3(1, 0, -1), new Vector3(-1, 0, -1) })
            {
                var p = c * (ArenaHalf - 10f);
                float dist = Vector3.Distance(p, Player.transform.position);
                if (dist > bestDist) { bestDist = dist; best = p; }
            }
            ExtractionPoint = best;
            var beacon = Static(PrimitiveType.Cylinder, best + Vector3.up * 30f, new Vector3(1.2f, 30f, 1.2f),
                Prims.Glow(new Color(0.3f, 1f, 0.5f), 4f), false);
            beacon.name = "Extraction Beacon";
            Static(PrimitiveType.Cylinder, best + Vector3.up * 0.05f, new Vector3(10f, 0.05f, 10f),
                Prims.Glow(new Color(0.2f, 0.8f, 0.4f), 1.5f), false);
        }

        void OnPlayerDied()
        {
            StartCoroutine(Finish(false, 3f));
        }

        IEnumerator Detonate()
        {
            Player.ControlsLocked = true;
            const float duration = 4f;
            float t = 0f;
            while (t < duration)
            {
                t += Time.deltaTime;
                DetonationProgress = Mathf.Clamp01(t / duration);
                Rig.Shake(0.3f + DetonationProgress);
                yield return null;
            }
            yield return Finish(true, 0.5f);
        }

        IEnumerator Finish(bool success, float delay)
        {
            if (Ended) yield break;
            Ended = true;
            Succeeded = success;
            if (Player != null) Player.ControlsLocked = true;
            yield return new WaitForSeconds(delay);
            float fraction = Player != null ? Player.DamageTaken / Mathf.Max(1f, Player.MaxArmor) : 1f;
            gm.OnMissionEnded(success, success ? fraction : 1f);
        }

        /// <summary>Gentle aim assist for touch: snaps to an enemy close to the centre of the screen.</summary>
        public Vector3 AimAssist(Vector3 origin, Vector3 forward, Vector3 fallback)
        {
            float maxAngle = MechInput.TouchMode ? 7f : 3f;
            float best = maxAngle;
            Vector3 result = fallback;
            foreach (var e in enemies)
            {
                if (e == null || !e.Alive) continue;
                var to = e.AimCenter - origin;
                if (to.magnitude > 90f) continue;
                float angle = Vector3.Angle(forward, to);
                if (angle < best) { best = angle; result = e.AimCenter; }
            }
            return result;
        }

        static Vector3 Flat(Vector3 v) => new Vector3(v.x, 0f, v.z);

        void OnDestroy()
        {
            if (Rig != null) Rig.Target = null;
        }
    }
}
