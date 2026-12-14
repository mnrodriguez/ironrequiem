using System.Collections.Generic;
using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// Builds everything out of primitives until real art exists. Materials come from
    /// Resources/IR_Lit and IR_LitEmissive (created by the editor setup) so the shaders
    /// survive into Android builds; in the editor it falls back to Shader.Find.
    /// </summary>
    public static class Prims
    {
        static Material litBase, glowBase;
        static readonly Dictionary<Color, Material> litCache = new Dictionary<Color, Material>();
        static readonly Dictionary<Color, Material> glowCache = new Dictionary<Color, Material>();
        static Texture2D disc, ring, white;

        // The project enters Play mode without a domain reload, so statics survive between runs
        // while the materials they point at are destroyed. Clear them at the start of each run.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ResetStatics()
        {
            litBase = glowBase = null;
            litCache.Clear();
            glowCache.Clear();
            disc = ring = white = null;
        }

        static void Init()
        {
            if (litBase != null) return;
            litBase = Resources.Load<Material>("IR_Lit");
            glowBase = Resources.Load<Material>("IR_LitEmissive");
            if (litBase == null)
            {
                var shader = Shader.Find("Universal Render Pipeline/Lit");
                if (shader == null) shader = Shader.Find("Standard");
                litBase = new Material(shader);
            }
            if (glowBase == null)
            {
                glowBase = new Material(litBase);
                glowBase.EnableKeyword("_EMISSION");
            }
        }

        static void SetBaseColor(Material m, Color c)
        {
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", c);
            if (m.HasProperty("_Color")) m.SetColor("_Color", c);
        }

        public static Material Lit(Color c)
        {
            Init();
            if (litCache.TryGetValue(c, out var m) && m != null) return m;
            m = new Material(litBase);
            SetBaseColor(m, c);
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", 0.25f);
            litCache[c] = m;
            return m;
        }

        public static Material Glow(Color c, float intensity = 2.5f)
        {
            Init();
            var key = new Color(c.r, c.g, c.b, intensity);
            if (glowCache.TryGetValue(key, out var m) && m != null) return m;
            m = new Material(glowBase);
            SetBaseColor(m, c * 0.4f);
            m.EnableKeyword("_EMISSION");
            m.SetColor("_EmissionColor", c * intensity);
            glowCache[key] = m;
            return m;
        }

        /// <summary>Creates a primitive child. Its collider is removed unless keepCollider is set.</summary>
        public static GameObject Part(PrimitiveType type, Transform parent, Vector3 localPos, Vector3 scale,
            Material mat, bool keepCollider = false, string name = null)
        {
            var go = GameObject.CreatePrimitive(type);
            if (name != null) go.name = name;
            if (!keepCollider) Object.DestroyImmediate(go.GetComponent<Collider>());
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localScale = scale;
            var r = go.GetComponent<Renderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
            return go;
        }

        public static Texture2D Disc => disc != null ? disc : (disc = MakeCircle(false));
        public static Texture2D Ring => ring != null ? ring : (ring = MakeCircle(true));

        public static Texture2D White
        {
            get
            {
                if (white != null) return white;
                white = new Texture2D(2, 2);
                white.SetPixels(new[] { Color.white, Color.white, Color.white, Color.white });
                white.Apply();
                return white;
            }
        }

        static Texture2D MakeCircle(bool hollow)
        {
            const int size = 128;
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            var px = new Color[size * size];
            float r = size * 0.5f - 1f;
            for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++)
            {
                float d = Vector2.Distance(new Vector2(x + 0.5f, y + 0.5f), new Vector2(size * 0.5f, size * 0.5f));
                float a = Mathf.Clamp01(r - d);
                if (hollow) a *= Mathf.Clamp01(d - (r - 6f));
                px[y * size + x] = new Color(1f, 1f, 1f, a);
            }
            tex.SetPixels(px);
            tex.Apply();
            return tex;
        }
    }
}
