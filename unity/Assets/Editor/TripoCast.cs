#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace NizamEQanoon.Unity.Editor
{
    // Humanoid cast re-rigged in Tripo Studio. Clips from every <Role>Rigged.fbx form one shared pool: Humanoid
    // retargeting lets a "sit" authored on one character drive all of them.
    public static class TripoCast
    {
        public static string RiggedPath(string role) => $"Assets/Art/Characters/{role}/{role}Rigged.fbx";

        // Writes the Humanoid/clip settings into every <Role>Rigged.fbx importer and reimports when they changed, so
        // the settings persist in the .meta (an AssetPostprocessor alone does not guarantee that).
        public static void ConfigureImporters()
        {
            foreach (var path in AssetDatabase.FindAssets("Rigged t:Model", new[] { "Assets/Art/Characters" }).Select(AssetDatabase.GUIDToAssetPath))
            {
                if (!path.EndsWith("Rigged.fbx") || !(AssetImporter.GetAtPath(path) is ModelImporter importer)) continue;
                // Re-exporting a role from a different Tripo copy (e.g. its HD re-texture) renames the rig root, so the
                // saved Humanoid description names bones that no longer exist and avatar creation fails. Start that
                // model over from automatic mapping and its own takes.
                var model = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                var bones = model == null ? null : new HashSet<string>(model.GetComponentsInChildren<Transform>(true).Select(t => t.name));
                var skeleton = importer.humanDescription.skeleton;
                if (bones != null && skeleton != null && skeleton.Skip(1).Any(bone => !bones.Contains(bone.name)))
                {
                    importer.humanDescription = new HumanDescription(); importer.autoGenerateAvatarMappingIfUnspecified = true;
                    importer.clipAnimations = new ModelImporterClipAnimation[0]; importer.SaveAndReimport();
                    Debug.Log($"{path}: rig changed since the last import; Humanoid mapping regenerated.");
                }
                var changed = importer.animationType != ModelImporterAnimationType.Human;
                importer.animationType = ModelImporterAnimationType.Human; importer.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
                var clips = importer.clipAnimations.Length > 0 ? importer.clipAnimations : importer.defaultClipAnimations;
                foreach (var clip in clips)
                {
                    var lastFrame = clip.takeName.IndexOf("sit", StringComparison.OrdinalIgnoreCase) >= 0 ? Mathf.Min(clip.lastFrame, clip.firstFrame + 44f) : clip.lastFrame;
                    changed |= !clip.loopTime || !clip.lockRootRotation || !clip.lockRootHeightY || clip.keepOriginalPositionY || !clip.heightFromFeet || !clip.lockRootPositionXZ || !Mathf.Approximately(lastFrame, clip.lastFrame);
                    clip.loopTime = true; clip.lastFrame = lastFrame;
                    clip.lockRootRotation = true; clip.keepOriginalOrientation = true;
                    clip.lockRootHeightY = true; clip.keepOriginalPositionY = false; clip.heightFromFeet = true;
                    clip.lockRootPositionXZ = true; clip.keepOriginalPositionXZ = true;
                }
                if (!changed && importer.clipAnimations.Length > 0) continue;
                importer.clipAnimations = clips;
                importer.SaveAndReimport();
                Debug.Log($"{path}: Humanoid clip settings applied (sit trimmed to its upright stretch, height from feet).");
            }
        }

        public static GameObject Model(string role) => AssetDatabase.LoadAssetAtPath<GameObject>(RiggedPath(role));

        // Humanoid import gives the model its own empty Animator; the prefab root's Animator drives it instead.
        public static void RemoveNestedAnimators(GameObject riggedInstance)
        {
            foreach (var nested in riggedInstance.GetComponentsInChildren<Animator>(true)) Object.DestroyImmediate(nested);
        }

        // Tripo normalises models to ~1 m tall; scale the re-rig so it matches the original character's height.
        public static void MatchOriginalHeight(GameObject riggedInstance, string role, string originalPath)
        {
            var original = AssetDatabase.LoadAssetAtPath<GameObject>(originalPath);
            if (original == null) return;
            var probe = (GameObject)PrefabUtility.InstantiatePrefab(original);
            try
            {
                var target = MeshHeight(probe); var current = MeshHeight(riggedInstance);
                if (target > .1f && current > .01f) riggedInstance.transform.localScale *= target / current;
                Debug.Log($"{role}: Tripo re-rig scaled x{target / Mathf.Max(current, .0001f):0.000} to match {target:0.00} m.");
            }
            finally { Object.DestroyImmediate(probe); }
        }

        private static float MeshHeight(GameObject root)
        {
            var renderers = root.GetComponentsInChildren<Renderer>(true); if (renderers.Length == 0) return 0f;
            var bounds = renderers[0].bounds; foreach (var renderer in renderers) bounds.Encapsulate(renderer.bounds);
            return bounds.size.y;
        }

        // Standard material from the textures tripo_export.py saved beside the re-rig (the FBX carries none).
        public static void ApplyMaterial(GameObject riggedInstance, string role)
        {
            var folder = $"Assets/Art/Characters/{role}/Textures/";
            var baseColor = AssetDatabase.LoadAssetAtPath<Texture2D>(folder + role + "Rigged_BaseColor.png");
            if (baseColor == null) { Debug.LogWarning($"{role}: no {role}Rigged_BaseColor.png; the re-rig will render untextured."); return; }
            var directory = "Assets/Resources/Art/Characters/" + role; System.IO.Directory.CreateDirectory(directory);
            var path = directory + "/" + role + "RiggedHero.mat";
            var material = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (material == null) { material = new Material(Shader.Find("Standard")) { name = role + "RiggedHero" }; AssetDatabase.CreateAsset(material, path); }
            material.SetTexture("_MainTex", baseColor); material.color = Color.white; material.SetFloat("_Glossiness", .25f);
            var normal = AssetDatabase.LoadAssetAtPath<Texture2D>(folder + role + "Rigged_Normal.png");
            if (normal != null) { material.SetTexture("_BumpMap", normal); material.EnableKeyword("_NORMALMAP"); }
            EditorUtility.SetDirty(material); AssetDatabase.SaveAssetIfDirty(material);
            foreach (var renderer in riggedInstance.GetComponentsInChildren<Renderer>(true)) renderer.sharedMaterial = material;
        }

        public static Avatar AvatarFor(string role) => AssetDatabase.LoadAllAssetsAtPath(RiggedPath(role)).OfType<Avatar>().FirstOrDefault(a => a.isHuman);

        // Which Tripo presets stand in for each courtroom action, best first.
        private static readonly Dictionary<string, string[]> Wanted = new Dictionary<string, string[]>
        {
            ["Idle"] = new[] { "standing_relax", "idle", "wait" },
            ["Stand"] = new[] { "idle", "standing_relax", "wait" },
            ["Walk"] = new[] { "walk" },
            ["Sit"] = new[] { "sit" },
            ["Listen"] = new[] { "agree", "look_around", "wait", "idle" },
            ["Speak"] = new[] { "complain", "agree", "idle" },
            ["Gesture"] = new[] { "greet", "complain", "agree", "idle" },
        };

        // Logical clips for a role ("Accused_Sit" -> clip), preferring the role's own file, then any other rigged file.
        public static Dictionary<string, AnimationClip> Clips(string role)
        {
            var own = Pool(RiggedPath(role));
            var shared = new List<AnimationClip>();
            foreach (var path in AssetDatabase.FindAssets("Rigged t:Model", new[] { "Assets/Art/Characters" }).Select(AssetDatabase.GUIDToAssetPath))
                if (path.EndsWith("Rigged.fbx") && path != RiggedPath(role)) shared.AddRange(Pool(path));
            var result = new Dictionary<string, AnimationClip>();
            foreach (var pair in Wanted)
            {
                var clip = Find(own, pair.Value) ?? Find(shared, pair.Value);
                if (clip != null) result[role + "_" + pair.Key] = clip;
            }
            return result;
        }

        private static List<AnimationClip> Pool(string path) =>
            AssetDatabase.LoadAllAssetsAtPath(path).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview__") && c.isHumanMotion).ToList();

        private static AnimationClip Find(List<AnimationClip> clips, string[] keywords)
        {
            foreach (var keyword in keywords)
            {
                var match = clips.FirstOrDefault(c => c.name.IndexOf(keyword, StringComparison.OrdinalIgnoreCase) >= 0);
                if (match != null) return match;
            }
            return null;
        }
    }
}
#endif
