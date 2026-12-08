#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace NizamEQanoon.Unity.Editor
{
    // Upper-body gesture layer for the Humanoid (Tripo re-rigged) cast. Tripo's presets have no "speaking" motion,
    // so Speak / Listen / Gesture are authored here as Humanoid muscle curves and played on a masked layer over
    // whatever the body is doing (standing idle, or the judge's seated pose). Muscle clips are model-independent.
    public static class HumanoidGestureLibrary
    {
        private const string Directory_ = "Assets/Resources/Animations/Humanoid";
        public const string LayerName = "Gestures";
        public const string EmptyState = "None";

        // Head-only for everyone: the sculpted meshes (clasped hands, shawls, jackets) tear when muscle curves move the
        // arms, so speaking/listening read through nods and turns while the body keeps the base layer's pose.
        public static void AddGestureLayer(AnimatorController controller, string role)
        {
            Directory.CreateDirectory(Directory_);
            var mask = HumanoidSculptPose.Mask("HeadOnly.mask", AvatarMaskBodyPart.Head);
            var machine = new AnimatorStateMachine { name = LayerName };
            AssetDatabase.AddObjectToAsset(machine, controller);
            controller.AddLayer(new AnimatorControllerLayer { name = LayerName, defaultWeight = 1f, avatarMask = mask, stateMachine = machine });
            // Write Defaults off: an empty or partial state must leave the layers below untouched instead of
            // resetting the masked bones to the import pose.
            machine.defaultState = machine.AddState(EmptyState); machine.defaultState.writeDefaultValues = false;
            foreach (var clip in Clips()) { var state = machine.AddState(role + "_" + clip.name.Replace("Humanoid_", "")); state.motion = clip; state.writeDefaultValues = false; }
        }

        // Tripo's seated pose looks down at the lap; a presiding judge faces the court. Used as the judge's idle/sit head.
        public static AnimationClip PresidingHead() => Build("Presiding", 6f, (c, t) =>
        {
            c["Neck Nod Down-Up"] = .25f; c["Head Nod Down-Up"] = .35f + .03f * Wave(t, 6f); c["Head Turn Left-Right"] = .06f * Wave(t, 12f);
        });

        private static List<AnimationClip> Clips()
        {
            var clips = new List<AnimationClip>
            {
                Build("Speak", 3f, (c, t) =>
                {
                    var beat = Wave(t, 1.5f); var sweep = Wave(t, 3f);
                    c["Head Nod Down-Up"] = -.12f + .12f * beat; c["Head Turn Left-Right"] = .15f * sweep; c["Neck Nod Down-Up"] = -.05f + .05f * beat;
                }),
                Build("Listen", 6f, (c, t) =>
                {
                    var nod = t < 2f ? Mathf.Sin(t * Mathf.PI) : 0f; // one slow acknowledging nod per loop
                    c["Head Nod Down-Up"] = -.05f - .35f * nod; c["Head Tilt Left-Right"] = .18f; c["Head Turn Left-Right"] = .08f * Wave(t, 6f);
                }),
                Build("Gesture", 2.5f, (c, t) =>
                {
                    c["Head Nod Down-Up"] = -.08f + .08f * Wave(t, 1.25f); c["Head Turn Left-Right"] = .12f * Wave(t, 2.5f);
                }),
            };
            return clips;
        }

        private static float Wave(float t, float period) => Mathf.Sin(t * Mathf.PI * 2f / period);

        private static AnimationClip Build(string name, float length, Action<Dictionary<string, float>, float> pose)
        {
            var path = $"{Directory_}/Humanoid_{name}.anim";
            var clip = new AnimationClip { name = "Humanoid_" + name, frameRate = 30f };
            var curves = new Dictionary<string, AnimationCurve>();
            const float sampleRate = 15f; var keys = Mathf.RoundToInt(length * sampleRate);
            for (var key = 0; key <= keys; key++)
            {
                var time = key / sampleRate; var values = new Dictionary<string, float>();
                pose(values, key == keys ? 0f : time);
                foreach (var pair in values)
                {
                    if (Array.IndexOf(HumanTrait.MuscleName, pair.Key) < 0) throw new ArgumentException("Unknown Humanoid muscle: " + pair.Key);
                    if (!curves.TryGetValue(pair.Key, out var curve)) curves[pair.Key] = curve = new AnimationCurve();
                    curve.AddKey(time, pair.Value);
                }
            }
            foreach (var pair in curves)
            {
                for (var i = 0; i < pair.Value.length; i++) pair.Value.SmoothTangents(i, 0f);
                clip.SetCurve("", typeof(Animator), pair.Key, pair.Value);
            }
            var settings = AnimationUtility.GetAnimationClipSettings(clip); settings.loopTime = true; AnimationUtility.SetAnimationClipSettings(clip, settings);
            AssetDatabase.DeleteAsset(path); AssetDatabase.CreateAsset(clip, path);
            return clip;
        }
    }
}
#endif
