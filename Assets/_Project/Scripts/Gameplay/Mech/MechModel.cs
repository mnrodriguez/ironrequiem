using System;
using System.Collections.Generic;
using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// Moves the rigid parts of an art model (made by ArtSource/Mech/build_dirge.py) onto the
    /// procedural rig. Each mesh in the model sits under an empty named after the joint that moves
    /// it; the mesh keeps its pose relative to that joint, so the rig animates it without skinning.
    /// Works whatever axis conversion the FBX importer applied: poses are taken in the model root's
    /// space, and the model is turned or mirrored if its forward or right side came in flipped.
    /// </summary>
    public static class MechModel
    {
        /// <summary>Marks a renderer that came from the model, so the blockout cleanup keeps it.</summary>
        public class Part : MonoBehaviour { }

        public static bool Attach(MechRig rig, GameObject prefab, Func<string, Material> materialFor)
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
            if (!nodes.TryGetValue("Barrels", out var barrels) || !nodes.TryGetValue("ShoulderR", out var shoulderR))
            {
                Debug.LogWarning("Mech model is missing its joint empties; using the blockout.");
                UnityEngine.Object.Destroy(instance);
                return false;
            }

            var toRoot = Matrix4x4.TRS(root.position, Quaternion.identity, Vector3.one).inverse;
            Vector3 P(Transform t) => toRoot.MultiplyPoint3x4(t.position);

            // The rotary cannon points forward (+Z) from the right shoulder (+X). Turn or mirror the
            // model if the importer brought it in the other way round.
            var correction = Matrix4x4.identity;
            if ((P(barrels) - P(shoulderR)).z < 0f) correction = Matrix4x4.Rotate(Quaternion.Euler(0f, 180f, 0f));
            var mirror = Matrix4x4.Scale(new Vector3(-1f, 1f, 1f));
            bool mirrored = correction.MultiplyPoint3x4(P(shoulderR)).x < 0f;
            if (mirrored) correction = mirror * correction;

            int attached = 0;
            var parts = new List<(Transform part, Transform joint, Matrix4x4 pose)>();
            foreach (var kv in nodes)
            {
                var node = kv.Value;
                var nodePos = correction.MultiplyPoint3x4(P(node));
                foreach (Transform child in node)
                {
                    if (child.GetComponent<MeshRenderer>() == null) continue;
                    var pose = correction * toRoot * child.localToWorldMatrix;
                    if (mirrored) pose *= mirror; // a proper rotation; the mirror goes into the scale
                    pose = Matrix4x4.Translate(-nodePos) * pose;
                    parts.Add((child, rig.JointsByName[kv.Key], pose));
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
                attached++;
            }

            UnityEngine.Object.Destroy(instance);
            return attached > 0;
        }
    }
}
