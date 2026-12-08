#if UNITY_EDITOR
using System.IO;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace NizamEQanoon.Unity.Editor
{
    // Rebuilds the runtime-loadable asset wrapper whenever the authored FBX is reimported.
    public sealed class CreateJudgePrefab : AssetPostprocessor
    {
        private const string Model = "Assets/Art/Characters/Judge/Judge.fbx";
        private const string Prefab = "Assets/Resources/Prefabs/Characters/JudgePrefab.prefab";
        private const string Controller = "Assets/Resources/Prefabs/Characters/Judge.controller";
        private const string BaseColor = "Assets/Art/Characters/Judge/Textures/JudgeHero_BaseColor.png";
        private const string MaterialPath = "Assets/Resources/Art/Characters/Judge/JudgeHero.mat";

        private static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            foreach (var path in imported) if (path == Model) { Build(); break; }
        }

        [MenuItem("Nizam e Qanoon/Rebuild Judge Prefab")]
        public static void Build()
        {
            TripoCast.ConfigureImporters();
            // A Humanoid re-rig from Tripo Studio replaces the 13-bone auto-rig when present (see TripoCast).
            var rigged = TripoCast.Model("Judge"); var riggedAvatar = rigged != null ? TripoCast.AvatarFor("Judge") : null;
            if (rigged != null && riggedAvatar == null) { Debug.LogWarning($"Judge: {TripoCast.RiggedPath("Judge")} has no valid Humanoid avatar; keeping the original rig."); rigged = null; }
            var model = rigged != null ? rigged : AssetDatabase.LoadAssetAtPath<GameObject>(Model); if (model == null) return;
            Directory.CreateDirectory(Path.GetDirectoryName(Prefab));
            Directory.CreateDirectory(Path.GetDirectoryName(MaterialPath));
            AssetDatabase.DeleteAsset(Controller);
            var controller = AnimatorController.CreateAnimatorControllerAtPath(Controller);
            var stateMachine = controller.layers[0].stateMachine;
            var root = new GameObject("JudgePrefab");
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(model, root.transform);
            if (rigged != null) { TripoCast.RemoveNestedAnimators(instance); TripoCast.MatchOriginalHeight(instance, "Judge", Model); TripoCast.ApplyMaterial(instance, "Judge"); }
            var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(BaseColor);
            if (texture != null && rigged == null) // Tripo re-rigs keep their own imported materials
            {
                var material = AssetDatabase.LoadAssetAtPath<Material>(MaterialPath);
                if (material == null)
                {
                    material = new Material(Shader.Find("Standard")) { name = "JudgeHero" };
                    AssetDatabase.CreateAsset(material, MaterialPath);
                }
                material.SetTexture("_MainTex", texture); material.color = Color.white; EditorUtility.SetDirty(material);
                foreach (var renderer in root.GetComponentsInChildren<SkinnedMeshRenderer>()) renderer.sharedMaterial = material;
            }
            root.AddComponent<CourtroomCharacterController>();
            var animator = root.AddComponent<Animator>(); animator.runtimeAnimatorController = controller;
            if (riggedAvatar != null) { animator.avatar = riggedAvatar; animator.applyRootMotion = false; }
            // Tripo re-rig: the judge presides seated, so every presiding state uses the seated clip.
            // Otherwise: procedurally authored, seated presiding clips; FBX holds are the last fallback.
            var sculptIdle = rigged != null ? HumanoidSculptPose.Idle("Judge", instance, riggedAvatar) : null;
            var clasped = rigged != null && HumanoidSculptPose.HandsClasped("Judge");
            var authored = rigged != null ? SeatedHumanoidClips(sculptIdle) : CourtroomMotionLibrary.Build("Judge", root.transform, presidesSeated: true);
            if (authored != null)
                foreach (var pair in authored) { var state = stateMachine.AddState(pair.Key); state.motion = pair.Value; }
            else foreach (var clip in AssetDatabase.LoadAllAssetsAtPath(Model))
                if (clip is AnimationClip value && !value.name.StartsWith("__preview__"))
                {
                    var logicalName = value.name.Contains("|") ? value.name.Substring(value.name.IndexOf('|') + 1) : value.name;
                    var state = stateMachine.AddState(logicalName); state.motion = value;
                }
            if (rigged != null && authored != null)
            {
                if (clasped) HumanoidSculptPose.AddArmsHoldLayer(controller, sculptIdle);
                HumanoidGestureLibrary.AddGestureLayer(controller, "Judge");
                // Idle/Sit on the gesture layer: head raised toward the court instead of looking at the lap.
                var gestures = controller.layers[controller.layers.Length - 1].stateMachine; var presiding = HumanoidGestureLibrary.PresidingHead();
                foreach (var name in new[] { "Judge_Idle", "Judge_Sit", "Judge_Gavel" }) { var state = gestures.AddState(name); state.motion = presiding; state.writeDefaultValues = false; }
                foreach (var child in gestures.states) if (child.state.name == HumanoidGestureLibrary.EmptyState) { child.state.motion = presiding; }
            }
            root.AddComponent<JudgeAnimationBinding>();
            PrefabUtility.SaveAsPrefabAsset(root, Prefab);
            Object.DestroyImmediate(root);
        }

        // Presiding states for the Humanoid re-rig. Idle is added first so it becomes the default state.
        private static System.Collections.Generic.Dictionary<string, AnimationClip> SeatedHumanoidClips(AnimationClip standing)
        {
            var pool = TripoCast.Clips("Judge");
            pool.TryGetValue("Judge_Sit", out var seated);
            if (seated == null) seated = standing;
            if (seated == null) { Debug.LogWarning("Judge: the Tripo re-rig has no sit or idle animation; keeping the original rig clips."); return null; }
            var clips = new System.Collections.Generic.Dictionary<string, AnimationClip>();
            foreach (var action in new[] { "Idle", "Sit", "Speak", "Listen", "Gesture", "Gavel" }) clips["Judge_" + action] = seated;
            clips["Judge_Stand"] = standing != null ? standing : seated;
            if (pool.TryGetValue("Judge_Walk", out var walk)) clips["Judge_Walk"] = walk;
            return clips;
        }
    }
}
#endif
