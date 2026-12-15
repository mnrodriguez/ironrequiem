using System;
using System.Collections.Generic;
using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// Moves the rigid parts of an art model (made by ArtSource/Mech/build_unit06.py) onto the
    /// procedural rig. The model is built in the rig's rest pose, with each mesh under an empty
    /// named after the joint that moves it; each mesh keeps its rest pose relative to that joint,
    /// so the rig animates it without skinning. Works whatever axis conversion the FBX importer
    /// applied: poses are taken relative to the model root, and the model is turned or mirrored
    /// if its forward or right side came in flipped.
    /// </summary>
    public static class MechModel
    {
        /// <summary>Marks a renderer that came from the model, so the blockout cleanup keeps it.</summary>
        public class Part : MonoBehaviour { }

        public static bool Attach(Unit06Rig rig, GameObject prefab, Func<string, Material> materialFor)
        {
            var instance = UnityEngine.Object.Instantiate(prefab);
            instance.SetActive(false);
            // Work in the instance's world space as instantiated: the importer may put the
            // axis conversion on the root itself, and that is part of standing the model upright.
            var root = instance.transform;

            var nodes = new Dictionary<string, Transform>();
            foreach (var t in root.GetComponentsInChildren<Transform>(true))
                if (rig.JointsByName.ContainsKey(t.name) && !nodes.ContainsKey(t.name))
                    nodes[t.name] = t;
            if (!nodes.TryGetValue("Turret", out var turret) || !nodes.TryGetValue("Gun", out var gun) || !nodes.TryGetValue("Hip_FR", out var hipFR))
            {
                Debug.LogWarning("Mech model is missing its joint empties; using the blockout.");
                UnityEngine.Object.Destroy(instance);
                return false;
            }

            var toRoot = Matrix4x4.TRS(root.position, Quaternion.identity, Vector3.one).inverse;
            Vector3 P(Transform t) => toRoot.MultiplyPoint3x4(t.position);

            // The gun pivot sits ahead (+Z) of the turret pivot, the front-right hip on the right (+X).
            var correction = Matrix4x4.identity;
            if ((P(gun) - P(turret)).z < 0f) correction = Matrix4x4.Rotate(Quaternion.Euler(0f, 180f, 0f));
            var mirror = Matrix4x4.Scale(new Vector3(-1f, 1f, 1f));
            bool mirrored = correction.MultiplyPoint3x4(P(hipFR)).x < 0f;
            if (mirrored) correction = mirror * correction;

            var parts = new List<(Transform part, Transform joint, Matrix4x4 pose)>();
            foreach (var kv in nodes)
            {
                var joint = rig.JointsByName[kv.Key];
                var jointRest = rig.RestPosition(joint);
                foreach (Transform child in kv.Value)
                {
                    if (child.GetComponent<MeshRenderer>() == null) continue;
                    var pose = correction * toRoot * child.localToWorldMatrix;
                    if (mirrored) pose *= mirror; // a proper rotation; the mirror goes into the scale
                    // Rest rotations of the rig's joints are identity, so only the position is relative.
                    pose = Matrix4x4.Translate(-jointRest) * pose;
                    parts.Add((child, joint, pose));
                }
            }

            foreach (var (part, joint, pose) in parts)
            {
                part.SetParent(joint, false);
                part.localPosition = pose.GetColumn(3);
                part.localRotation = pose.rotation;
                var scale = pose.lossyScale;
                if (mirrored) scale.x = -scale.x;
                part.localScale = scale;
                part.gameObject.SetActive(true);

                var r = part.GetComponent<MeshRenderer>();
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                    mats[i] = materialFor(mats[i] != null ? mats[i].name : "Hull");
                r.sharedMaterials = mats;
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
                part.gameObject.AddComponent<Part>();
            }

            UnityEngine.Object.Destroy(instance);
            return parts.Count > 0;
        }
    }
}
