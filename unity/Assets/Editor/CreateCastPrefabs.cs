#if UNITY_EDITOR
using System.IO;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace NizamEQanoon.Unity.Editor
{
    public static class CreateCastPrefabs
    {
        [MenuItem("Nizam e Qanoon/Rebuild Courtroom Cast")]
        public static void Build()
        {
            TripoCast.ConfigureImporters();
            foreach (var role in new[] { "DefenceLawyer", "Prosecutor", "Witness", "Accused", "CourtClerk", "PoliceOfficer", "AudienceMan", "AudienceWoman" }) Build(role);
            AssetDatabase.SaveAssets();
        }
        private static void Build(string role)
        {
            // A Humanoid re-rig from Tripo Studio replaces the 13-bone auto-rig when present (see TripoCast).
            var rigged = TripoCast.Model(role);
            var riggedAvatar = rigged != null ? TripoCast.AvatarFor(role) : null;
            if (rigged != null && riggedAvatar == null) { Debug.LogWarning($"{role}: {TripoCast.RiggedPath(role)} has no valid Humanoid avatar; keeping the original rig."); rigged = null; }
            var modelPath = rigged != null ? TripoCast.RiggedPath(role) : "Assets/Art/Characters/" + role + "/" + role + ".fbx";
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath); if (model == null) return;
            var directory = "Assets/Resources/Prefabs/Characters"; Directory.CreateDirectory(directory);
            var controllerPath = directory + "/" + role + ".controller"; AssetDatabase.DeleteAsset(controllerPath);
            var controller = AnimatorController.CreateAnimatorControllerAtPath(controllerPath); var stateMachine = controller.layers[0].stateMachine;
            var root = new GameObject(role + "Prefab"); var instance = (GameObject)PrefabUtility.InstantiatePrefab(model, root.transform);
            if (rigged != null) { TripoCast.RemoveNestedAnimators(instance); TripoCast.MatchOriginalHeight(instance, role, "Assets/Art/Characters/" + role + "/" + role + ".fbx"); TripoCast.ApplyMaterial(instance, role); }
            var texturePath = "Assets/Art/Characters/" + role + "/Textures/" + role + "_BaseColor.png";
            var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(texturePath) ?? AssetDatabase.LoadAssetAtPath<Texture2D>(texturePath.Replace(".png", ".jpg"));
            var materialDirectory = "Assets/Resources/Art/Characters/" + role; Directory.CreateDirectory(materialDirectory);
            var materialPath = materialDirectory + "/" + role + "Hero.mat";
            var material = AssetDatabase.LoadAssetAtPath<Material>(materialPath);
            if (material == null) { material = new Material(Shader.Find("Standard")) { name = role + "Hero" }; AssetDatabase.CreateAsset(material, materialPath); }
            if (texture != null)
            {
                material.SetTexture("_MainTex", texture); material.color = Color.white;
                if (role == "AudienceMan" || role == "AudienceWoman") material.enableInstancing = true;
            }
            else
            {
                // No authored texture on disk for this role (e.g. CourtClerk ships no Textures/ folder yet) -
                // fall back to a plain tinted material so the character reads as clothed rather than as
                // Unity's stark default-white "missing material" ghost.
                material.SetTexture("_MainTex", null); material.color = new Color(.18f, .2f, .24f);
            }
            EditorUtility.SetDirty(material);
            AssetDatabase.SaveAssetIfDirty(material);
            // Tripo re-rigs keep their own imported (possibly re-UV'd) materials.
            if (rigged == null) foreach (var renderer in root.GetComponentsInChildren<Renderer>()) renderer.sharedMaterial = material;
            var animated = role != "AudienceMan" && role != "AudienceWoman"; // the audience meshes are unrigged sculpts
            if (animated)
            {
                var animator = root.AddComponent<Animator>(); animator.runtimeAnimatorController = controller;
                if (riggedAvatar != null) { animator.avatar = riggedAvatar; animator.applyRootMotion = false; }
                root.AddComponent<CourtroomCharacterController>();
                var binding = root.AddComponent<CourtroomAnimationBinding>(); binding.Configure(role);
            }
            if (animated)
            {
                // Procedurally authored clips (breathing, walking, sitting, speaking); the FBX holds are only a fallback.
                var clips = rigged != null ? CompleteHumanoidClips(role, TripoCast.Clips(role)) : CourtroomMotionLibrary.Build(role, root.transform) ?? FbxClips(modelPath);
                AnimationClip sculptIdle = null; var clasped = false;
                if (rigged != null)
                {
                    // Standing states hold the sculpted pose (with breathing); Tripo supplies walking and sitting.
                    sculptIdle = HumanoidSculptPose.Idle(role, instance, riggedAvatar);
                    clasped = HumanoidSculptPose.HandsClasped(role);
                    foreach (var action in new[] { "Idle", "Stand", "Listen", "Speak", "Gesture" }) clips[role + "_" + action] = sculptIdle;
                }
                controller.AddParameter("Speed", AnimatorControllerParameterType.Float);
                var locomotion = new BlendTree { name = role + "_Locomotion", blendType = BlendTreeType.Simple1D, blendParameter = "Speed", useAutomaticThresholds = false };
                locomotion.AddChild(clips[role + "_Idle"], 0f); locomotion.AddChild(clips[role + "_Walk"], 1f);
                AssetDatabase.AddObjectToAsset(locomotion, controller);
                var locomotionState = stateMachine.AddState(role + "_Locomotion"); locomotionState.motion = locomotion;
                foreach (var pair in clips) if (pair.Key != role + "_Idle" && pair.Key != role + "_Walk") { var state = stateMachine.AddState(pair.Key); state.motion = pair.Value; }
                if (rigged != null)
                {
                    if (clasped) HumanoidSculptPose.AddArmsHoldLayer(controller, sculptIdle); // keep clasped hands/shawls intact while walking
                    HumanoidGestureLibrary.AddGestureLayer(controller, role); // head nods/turns over the body
                    Debug.Log($"{role}: Humanoid cast built (hands {(clasped ? "clasped: arms held as sculpted" : "free")}).");
                }
            }
            PrefabUtility.SaveAsPrefabAsset(root, directory + "/" + role + "Prefab.prefab"); Object.DestroyImmediate(root);
        }

        // Every state the runtime binding can request must exist; missing Tripo presets fall back to the idle.
        private static Dictionary<string, AnimationClip> CompleteHumanoidClips(string role, Dictionary<string, AnimationClip> clips)
        {
            clips.TryGetValue(role + "_Idle", out var idle);
            if (idle == null) clips.TryGetValue(role + "_Stand", out idle);
            foreach (var action in new[] { "Idle", "Stand", "Walk", "Sit", "Listen", "Speak", "Gesture" })
                if (!clips.ContainsKey(role + "_" + action))
                {
                    if (idle == null) throw new System.InvalidOperationException($"{role}: the Tripo re-rig has no idle-type animation to fall back on.");
                    Debug.LogWarning($"{role}: no Tripo animation for {action}; using the idle.");
                    clips[role + "_" + action] = idle;
                }
            return clips;
        }

        private static Dictionary<string, AnimationClip> FbxClips(string modelPath)
        {
            var clips = new Dictionary<string, AnimationClip>();
            foreach (var asset in AssetDatabase.LoadAllAssetsAtPath(modelPath))
                if (asset is AnimationClip clip && !clip.name.StartsWith("__preview__")) clips[clip.name.Contains("|") ? clip.name.Substring(clip.name.IndexOf('|') + 1) : clip.name] = clip;
            return clips;
        }
    }
}
#endif
