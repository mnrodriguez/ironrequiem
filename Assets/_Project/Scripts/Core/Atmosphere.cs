using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace IronRequiem
{
    /// <summary>
    /// Camera, light, fog and post-processing. The world loses its colour as the pilot loses humanity.
    /// </summary>
    public class Atmosphere : MonoBehaviour
    {
        public Camera Cam { get; private set; }
        Light sun;
        ColorAdjustments colorAdjust;
        Vignette vignette;
        float hurt;

        void Awake()
        {
            Cam = Camera.main;
            if (Cam == null)
            {
                var camGo = new GameObject("Main Camera") { tag = "MainCamera" };
                Cam = camGo.AddComponent<Camera>();
                camGo.AddComponent<AudioListener>();
            }
            DontDestroyOnLoad(Cam.gameObject);
            Cam.fieldOfView = 60f;
            Cam.nearClipPlane = 0.3f;
            Cam.farClipPlane = 200f;

            foreach (var l in FindObjectsByType<Light>(FindObjectsSortMode.None))
                if (l.type == LightType.Directional) { sun = l; break; }
            if (sun == null)
            {
                sun = new GameObject("Sun").AddComponent<Light>();
                sun.type = LightType.Directional;
            }
            DontDestroyOnLoad(sun.gameObject);
            sun.shadows = LightShadows.Soft;
            sun.transform.rotation = Quaternion.Euler(48f, -35f, 0f);

            var volGo = new GameObject("PostFX");
            DontDestroyOnLoad(volGo);
            var vol = volGo.AddComponent<Volume>();
            vol.isGlobal = true;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            vol.sharedProfile = profile;
            colorAdjust = profile.Add<ColorAdjustments>(true);
            vignette = profile.Add<Vignette>(true);
            vignette.intensity.Override(0.32f);
            vignette.color.Override(Color.black);

            var camData = Cam.GetUniversalAdditionalCameraData();
            if (camData != null) camData.renderPostProcessing = true;
        }

        public void ApplyMenu(float humanity)
        {
            Cam.clearFlags = CameraClearFlags.SolidColor;
            Cam.backgroundColor = new Color(0.03f, 0.03f, 0.04f);
            RenderSettings.fog = false;
            SetHumanity(humanity);
        }

        public void ApplyMission(MissionDef def, float humanity)
        {
            Cam.clearFlags = CameraClearFlags.SolidColor;
            Cam.backgroundColor = def.Sky;
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.Linear;
            RenderSettings.fogColor = def.Sky;
            RenderSettings.fogStartDistance = 30f;
            RenderSettings.fogEndDistance = 110f;
            RenderSettings.ambientMode = AmbientMode.Flat;
            RenderSettings.ambientLight = Color.Lerp(def.Sky, Color.gray, 0.35f) * 0.9f;
            sun.color = def.Sun;
            sun.intensity = def.IsFinal ? 0.8f : 1.2f;
            SetHumanity(humanity);
        }

        /// <summary>100 humanity = full colour, 0 = nearly grey, harsh contrast.</summary>
        public void SetHumanity(float humanity)
        {
            float h = Mathf.Clamp01(humanity / 100f);
            colorAdjust.saturation.Override(Mathf.Lerp(-85f, 5f, h));
            colorAdjust.contrast.Override(Mathf.Lerp(35f, 8f, h));
        }

        public void Hurt(float amount) => hurt = Mathf.Clamp01(hurt + amount);

        void Update()
        {
            hurt = Mathf.MoveTowards(hurt, 0f, Time.deltaTime * 1.5f);
            vignette.color.Override(Color.Lerp(Color.black, new Color(0.6f, 0f, 0f), hurt));
            vignette.intensity.Override(0.32f + hurt * 0.25f);
        }
    }
}
