#if UNITY_EDITOR
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace NizamEQanoon.Unity.Editor
{
    // The cast meshes were sculpted standing, several with hands clasped or shawls draped from the arms to the body.
    // Tripo's stock idle swings the arms and tears that geometry, so the standing idle is built from each character's
    // own sculpted pose (its bind pose, captured as Humanoid muscles) with subtle breathing and head movement.
    // Clasped characters also get an arms layer that holds the sculpted arms while walking or sitting.
    public static class HumanoidSculptPose
    {
        private const string Folder = "Assets/Resources/Animations/Humanoid";
        public const string ArmsLayerName = "SculptedArms";

        public static AnimationClip Idle(string role, GameObject riggedInstance, Avatar avatar)
        {
            // Capture the sculpt from the bind pose, then put the prefab's transforms back as imported.
            var saved = riggedInstance.GetComponentsInChildren<Transform>(true).Select(t => (t, t.localPosition, t.localRotation, t.localScale)).ToList();
            ApplyBindPose(riggedInstance);
            var handler = new HumanPoseHandler(avatar, riggedInstance.transform);
            var pose = new HumanPose(); handler.GetHumanPose(ref pose);
            foreach (var (t, position, rotation, scale) in saved) { t.localPosition = position; t.localRotation = rotation; t.localScale = scale; }
            var index = new Dictionary<string, int>();
            for (var i = 0; i < HumanTrait.MuscleCount; i++) index[HumanTrait.MuscleName[i]] = i;
            var clip = new AnimationClip { name = role + "_SculptIdle", frameRate = 30f };
            const float length = 8f, rate = 10f; var keys = Mathf.RoundToInt(length * rate);
            var muscleCurves = new AnimationCurve[HumanTrait.MuscleCount];
            for (var i = 0; i < muscleCurves.Length; i++) muscleCurves[i] = new AnimationCurve();
            var rootT = new[] { new AnimationCurve(), new AnimationCurve(), new AnimationCurve() };
            var rootQ = new[] { new AnimationCurve(), new AnimationCurve(), new AnimationCurve(), new AnimationCurve() };
            for (var key = 0; key <= keys; key++)
            {
                var t = key == keys ? 0f : key / rate; var time = key / rate;
                var breath = Mathf.Sin(t * Mathf.PI * 2f / 4f); var drift = Mathf.Sin(t * Mathf.PI * 2f / 8f);
                var muscles = (float[])pose.muscles.Clone();
                void Add(string name, float delta) { if (index.TryGetValue(name, out var i)) muscles[i] += delta; }
                Add("Spine Front-Back", .012f * breath); Add("Chest Front-Back", .02f * breath);
                Add("Head Nod Down-Up", .02f * breath); Add("Head Turn Left-Right", .07f * drift); Add("Neck Turn Left-Right", .03f * drift);
                for (var i = 0; i < muscles.Length; i++) muscleCurves[i].AddKey(time, muscles[i]);
                var body = pose.bodyPosition + Vector3.up * (.002f * breath);
                rootT[0].AddKey(time, body.x); rootT[1].AddKey(time, body.y); rootT[2].AddKey(time, body.z);
                rootQ[0].AddKey(time, pose.bodyRotation.x); rootQ[1].AddKey(time, pose.bodyRotation.y); rootQ[2].AddKey(time, pose.bodyRotation.z); rootQ[3].AddKey(time, pose.bodyRotation.w);
            }
            for (var i = 0; i < muscleCurves.Length; i++) clip.SetCurve("", typeof(Animator), CurveName(HumanTrait.MuscleName[i]), muscleCurves[i]);
            for (var i = 0; i < 3; i++) clip.SetCurve("", typeof(Animator), "RootT." + "xyz"[i], rootT[i]);
            for (var i = 0; i < 4; i++) clip.SetCurve("", typeof(Animator), "RootQ." + "xyzw"[i], rootQ[i]);
            var settings = AnimationUtility.GetAnimationClipSettings(clip); settings.loopTime = true; AnimationUtility.SetAnimationClipSettings(clip, settings);
            Directory.CreateDirectory(Folder); var path = $"{Folder}/{clip.name}.anim";
            AssetDatabase.DeleteAsset(path); AssetDatabase.CreateAsset(clip, path);
            return clip;
        }

        // The exported FBX's default pose is an animation frame, not the sculpt; the skin's bind poses are the sculpt.
        private static void ApplyBindPose(GameObject instance)
        {
            foreach (var skin in instance.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                var bones = skin.bones; var bindposes = skin.sharedMesh.bindposes;
                var order = new List<int>(); for (var i = 0; i < bones.Length; i++) if (bones[i] != null) order.Add(i);
                order.Sort((a, b) => Depth(bones[a]).CompareTo(Depth(bones[b]))); // parents before children
                foreach (var i in order)
                {
                    var world = skin.transform.localToWorldMatrix * bindposes[i].inverse;
                    bones[i].SetPositionAndRotation(world.GetColumn(3), world.rotation);
                }
            }
        }

        private static int Depth(Transform t) { var depth = 0; for (; t.parent != null; t = t.parent) depth++; return depth; }

        // Finger muscles are named "Left Index 1 Stretched" but animated as "LeftHand.Index.1 Stretched".
        private static string CurveName(string muscle)
        {
            foreach (var side in new[] { "Left", "Right" })
                foreach (var finger in new[] { "Thumb", "Index", "Middle", "Ring", "Little" })
                {
                    var prefix = side + " " + finger + " ";
                    if (!muscle.StartsWith(prefix)) continue;
                    return $"{side}Hand.{finger}.{muscle.Substring(prefix.Length)}"; // "...Index.1 Stretched" / "...Index.Spread"
                }
            return muscle;
        }

        // Sculpts whose hands are joined in front (witness, defence counsel) or rest on the lap (judge): moving their
        // arms tears the hand/shawl geometry, so the arms keep their sculpted pose. The bind-pose hand spacing cannot
        // tell "clasped" from "at the sides" (both ~0.25 model units), so this is decided per character from inspection.
        private static readonly string[] ClaspedRoles = { "Witness", "DefenceLawyer", "Judge" };
        public static bool HandsClasped(string role) => System.Array.IndexOf(ClaspedRoles, role) >= 0;

        public static void AddArmsHoldLayer(AnimatorController controller, AnimationClip sculptIdle)
        {
            var mask = Mask("Arms.mask", AvatarMaskBodyPart.LeftArm, AvatarMaskBodyPart.RightArm, AvatarMaskBodyPart.LeftFingers, AvatarMaskBodyPart.RightFingers);
            var machine = new AnimatorStateMachine { name = ArmsLayerName };
            AssetDatabase.AddObjectToAsset(machine, controller);
            controller.AddLayer(new AnimatorControllerLayer { name = ArmsLayerName, defaultWeight = 1f, avatarMask = mask, stateMachine = machine });
            machine.defaultState = machine.AddState("Sculpted Arms"); machine.defaultState.motion = sculptIdle; machine.defaultState.writeDefaultValues = false;
        }

        public static AvatarMask Mask(string file, params AvatarMaskBodyPart[] active)
        {
            var path = Folder + "/" + file; Directory.CreateDirectory(Folder);
            var mask = AssetDatabase.LoadAssetAtPath<AvatarMask>(path);
            if (mask == null) { mask = new AvatarMask(); AssetDatabase.CreateAsset(mask, path); }
            for (var part = AvatarMaskBodyPart.Root; part < AvatarMaskBodyPart.LastBodyPart; part++) mask.SetHumanoidBodyPartActive(part, System.Array.IndexOf(active, part) >= 0);
            EditorUtility.SetDirty(mask);
            return mask;
        }
    }
}
#endif
