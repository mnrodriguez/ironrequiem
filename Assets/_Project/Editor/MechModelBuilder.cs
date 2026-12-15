using System.Diagnostics;
using System.IO;
using UnityEditor;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace IronRequiem.EditorTools
{
    /// <summary>
    /// Runs Blender headless on ArtSource/Mech/build_unit06.py to (re)build the UNIT-06 model into
    /// Assets/_Project/Resources/Mech/UNIT06.fbx, with preview renders of wheel and walking mode
    /// in ArtSource/Mech/previews.
    /// Blender must be installed; set its path in the menu if it isn't on the PATH.
    /// </summary>
    public static class MechModelBuilder
    {
        const string BlenderPathKey = "IronRequiem.BlenderPath";
        const string Script = "ArtSource/Mech/build_unit06.py";
        const string FbxPath = "Assets/_Project/Resources/Mech/UNIT06.fbx";
        // The earlier humanoid model, no longer used.
        const string OldFbxPath = "Assets/_Project/Resources/Mech/DIRGE.fbx";
        const string PreviewDir = "ArtSource/Mech/previews";

        [MenuItem("Iron Requiem/Build Mech Model (Blender)")]
        public static void Build() => Run(false);

        [MenuItem("Iron Requiem/Build Mech Model + Preview Renders (Blender)")]
        public static void BuildWithRenders() => Run(true);

        [MenuItem("Iron Requiem/Set Blender Path...")]
        public static void SetBlenderPath()
        {
            string path = EditorUtility.OpenFilePanel("Blender executable", "/", "");
            if (!string.IsNullOrEmpty(path)) EditorPrefs.SetString(BlenderPathKey, path);
        }

        static void Run(bool renders)
        {
            string projectRoot = Path.GetDirectoryName(Application.dataPath);
            string blender = EditorPrefs.GetString(BlenderPathKey, "blender");
            Directory.CreateDirectory(Path.Combine(projectRoot, Path.GetDirectoryName(FbxPath)));
            string args = $"-b -P \"{Script}\" -- --fbx \"{FbxPath}\"";
            if (renders) args += $" --render \"{PreviewDir}\" --modes 0,1";

            var psi = new ProcessStartInfo(blender, args)
            {
                WorkingDirectory = projectRoot,
                UseShellExecute = false,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                CreateNoWindow = true,
            };
            try
            {
                EditorUtility.DisplayProgressBar("Iron Requiem", renders ? "Blender: building mech and rendering previews..." : "Blender: building mech...", 0.5f);
                using (var p = Process.Start(psi))
                {
                    string output = p.StandardOutput.ReadToEnd();
                    string errors = p.StandardError.ReadToEnd();
                    p.WaitForExit();
                    if (p.ExitCode != 0 || !File.Exists(Path.Combine(projectRoot, FbxPath)))
                    {
                        Debug.LogError($"[Iron Requiem] Blender failed (exit {p.ExitCode}).\n{output}\n{errors}");
                        return;
                    }
                    Debug.Log("[Iron Requiem] Mech model built.\n" + output);
                }
            }
            catch (System.ComponentModel.Win32Exception)
            {
                Debug.LogError("[Iron Requiem] Couldn't start Blender. Install it, or use Iron Requiem > Set Blender Path...");
                return;
            }
            finally
            {
                EditorUtility.ClearProgressBar();
            }
            if (File.Exists(Path.Combine(projectRoot, OldFbxPath))) AssetDatabase.DeleteAsset(OldFbxPath);
            AssetDatabase.ImportAsset(FbxPath, ImportAssetOptions.ForceUpdate);
            if (renders) EditorUtility.RevealInFinder(Path.Combine(projectRoot, PreviewDir));
        }
    }
}
