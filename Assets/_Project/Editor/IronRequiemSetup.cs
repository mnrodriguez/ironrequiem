using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace IronRequiem.EditorTools
{
    /// <summary>
    /// One-click project setup so the repo needs no hand-made binary assets:
    /// URP mobile pipeline asset, base materials, Android player settings and the Main scene.
    /// Runs automatically the first time the project is opened, and from the menu
    /// "Iron Requiem/Run Project Setup" at any time.
    /// </summary>
    [InitializeOnLoad]
    public static class IronRequiemSetup
    {
        const string Root = "Assets/_Project";
        const string SettingsDir = Root + "/Settings";
        const string ResourcesDir = Root + "/Resources";
        const string ScenesDir = Root + "/Scenes";
        const string RendererPath = SettingsDir + "/IronRequiem_Mobile_Renderer.asset";
        const string PipelinePath = SettingsDir + "/IronRequiem_Mobile_URP.asset";
        const string ScenePath = ScenesDir + "/Main.unity";
        const string DoneKey = "IronRequiem.SetupDone";

        static IronRequiemSetup()
        {
            EditorApplication.delayCall += () =>
            {
                if (EditorApplication.isPlayingOrWillChangePlaymode) return;
                bool missing = !File.Exists(PipelinePath) || !File.Exists(ScenePath) ||
                               !File.Exists(ResourcesDir + "/IR_Lit.mat");
                if (missing && !SessionState.GetBool(DoneKey, false))
                {
                    SessionState.SetBool(DoneKey, true);
                    RunSetup();
                }
            };
        }

        [MenuItem("Iron Requiem/Run Project Setup")]
        public static void RunSetup()
        {
            EnsureFolder(SettingsDir);
            EnsureFolder(ResourcesDir);
            EnsureFolder(ScenesDir);

            SetupRenderPipeline();
            SetupMaterials();
            SetupPlayerSettings();
            SetupScene();
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();

            if (EditorUserBuildSettings.activeBuildTarget != BuildTarget.Android)
            {
                Debug.Log("[Iron Requiem] Switching build target to Android...");
                if (!EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.Android, BuildTarget.Android))
                    Debug.LogWarning("[Iron Requiem] Could not switch to Android. Is Android Build Support installed?");
            }
            Debug.Log("[Iron Requiem] Project setup complete. Open " + ScenePath + " and press Play.");
        }

        [MenuItem("Iron Requiem/Clear Save Data")]
        static void ClearSave()
        {
            PilotState.ClearSave();
            Debug.Log("[Iron Requiem] Save data cleared.");
        }

        static void EnsureFolder(string path)
        {
            if (AssetDatabase.IsValidFolder(path)) return;
            var parent = Path.GetDirectoryName(path).Replace('\\', '/');
            EnsureFolder(parent);
            AssetDatabase.CreateFolder(parent, Path.GetFileName(path));
        }

        static void SetupRenderPipeline()
        {
            var urp = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(PipelinePath);
            if (urp == null)
            {
                var rendererData = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(RendererPath);
                if (rendererData == null)
                {
                    rendererData = ScriptableObject.CreateInstance<UniversalRendererData>();
                    AssetDatabase.CreateAsset(rendererData, RendererPath);
                }
                urp = UniversalRenderPipelineAsset.Create(rendererData);
                AssetDatabase.CreateAsset(urp, PipelinePath);
            }

            // Mobile-friendly defaults.
            urp.renderScale = 1f;
            urp.msaaSampleCount = 2;
            urp.supportsHDR = false;
            urp.shadowDistance = 60f;
            urp.shadowCascadeCount = 1;
            EditorUtility.SetDirty(urp);

            GraphicsSettings.defaultRenderPipeline = urp;
            int current = QualitySettings.GetQualityLevel();
            for (int i = 0; i < QualitySettings.names.Length; i++)
            {
                QualitySettings.SetQualityLevel(i, false);
                QualitySettings.renderPipeline = urp;
            }
            QualitySettings.SetQualityLevel(current, false);
        }

        static void SetupMaterials()
        {
            var lit = Shader.Find("Universal Render Pipeline/Lit");
            if (lit == null)
            {
                Debug.LogError("[Iron Requiem] URP Lit shader not found. Is the Universal RP package installed?");
                return;
            }
            CreateMaterial("IR_Lit", lit, false);
            CreateMaterial("IR_LitEmissive", lit, true);
        }

        static void CreateMaterial(string name, Shader shader, bool emissive)
        {
            var path = $"{ResourcesDir}/{name}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null) return;
            var mat = new Material(shader) { name = name };
            mat.SetColor("_BaseColor", Color.gray);
            if (emissive)
            {
                mat.EnableKeyword("_EMISSION");
                mat.SetColor("_EmissionColor", Color.white);
                mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeIndirectEmission;
            }
            AssetDatabase.CreateAsset(mat, path);
        }

        static void SetupPlayerSettings()
        {
            PlayerSettings.companyName = "mnrodriguez";
            PlayerSettings.productName = "Iron Requiem";
            PlayerSettings.colorSpace = ColorSpace.Linear;

            var android = NamedBuildTarget.Android;
            PlayerSettings.SetApplicationIdentifier(android, "com.mnrodriguez.ironrequiem");
            PlayerSettings.SetScriptingBackend(android, ScriptingImplementation.IL2CPP);
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
            PlayerSettings.Android.minSdkVersion = (AndroidSdkVersions)28;
            PlayerSettings.bundleVersion = "0.1.0";
            PlayerSettings.Android.bundleVersionCode = 1;

            PlayerSettings.defaultInterfaceOrientation = UIOrientation.AutoRotation;
            PlayerSettings.allowedAutorotateToLandscapeLeft = true;
            PlayerSettings.allowedAutorotateToLandscapeRight = true;
            PlayerSettings.allowedAutorotateToPortrait = false;
            PlayerSettings.allowedAutorotateToPortraitUpsideDown = false;
        }

        static void SetupScene()
        {
            if (!File.Exists(ScenePath))
            {
                if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
                var scene = EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);
                new GameObject("Iron Requiem Bootstrap").AddComponent<GameBootstrap>();
                EditorSceneManager.SaveScene(scene, ScenePath);
            }
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
        }
    }
}
