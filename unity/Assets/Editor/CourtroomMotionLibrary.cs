#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace NizamEQanoon.Unity.Editor
{
    // Authors the cast's animation clips procedurally from each character's own skeleton.
    //
    // The FBX clips are static holds, so every character stood frozen and nobody could sit. The rigs are a
    // 13-bone auto-rig (Hips/Spine/Chest/Neck/Head, Upper/Fore arms, Upper/Lower legs; no hands, feet or
    // clavicles), which rules out Humanoid retargeting. The meshes were sculpted standing with arms at the
    // sides, and that sculpted pose *is* the bind pose, even though the arm bones themselves stick out sideways.
    // So every motion here is a relative rotation from the bind pose, expressed in character space
    // (R right, U up, F forward): e.g. "upper arm swings 35 degrees forward about R".
    public static class CourtroomMotionLibrary
    {
        private const float SampleRate = 15f; // keys per second; curves interpolate smoothly between them
        private const string OutputRoot = "Assets/Resources/Animations/Characters";
        private static readonly string[] Required = { "Hips", "Spine", "Chest", "Neck", "Head", "LeftUpperArm", "LeftForeArm", "RightUpperArm", "RightForeArm", "LeftUpperLeg", "LeftLowerLeg", "RightUpperLeg", "RightLowerLeg" };

        // Returns logical clip name ("Accused_Sit") -> clip, or null when the rig is not the supported biped.
        // presidesSeated: the judge idles, speaks, listens and gestures from the chair (and has a gavel beat).
        public static Dictionary<string, AnimationClip> Build(string role, Transform animatorRoot, bool presidesSeated = false)
        {
            var rig = Rig.Find(animatorRoot);
            if (rig == null) { Debug.LogWarning($"{role}: skeleton is not the 13-bone courtroom biped; keeping FBX clips."); return null; }
            var directory = OutputRoot + "/" + role; Directory.CreateDirectory(directory);
            Action<Pose, float, float> body = presidesSeated ? (p, t, phase) => Sit(p, t + phase) : (Action<Pose, float, float>)Standing;
            var motions = new List<(string name, float length, Action<Pose, float> pose)>
            {
                ("Idle", 4f, (p, t) => body(p, t, 0f)),
                ("Stand", 4f, (p, t) => Standing(p, t, 1.7f)),
                ("Walk", 1.1f, Walk),
                ("Sit", 4f, Sit),
                ("Speak", 3f, (p, t) => Speak(p, t, body)),
                ("Listen", 6f, (p, t) => Listen(p, t, body)),
                ("Gesture", 2.5f, (p, t) => Gesture(p, t, body)),
            };
            if (presidesSeated) motions.Add(("Gavel", 1.2f, Gavel));
            var clips = new Dictionary<string, AnimationClip>();
            foreach (var motion in motions)
            {
                var clip = Bake(rig, animatorRoot, motion.length, motion.pose);
                clip.name = role + "_" + motion.name;
                var path = directory + "/" + clip.name + ".anim";
                AssetDatabase.DeleteAsset(path); AssetDatabase.CreateAsset(clip, path);
                clips[clip.name] = clip;
            }
            rig.Restore();
            return clips;
        }

        // ---- Motions ---------------------------------------------------------------------------------------

        private static float Wave(float t, float period, float offset = 0f) => Mathf.Sin((t + offset) * Mathf.PI * 2f / period);

        private static void Standing(Pose p, float t, float phase)
        {
            var breath = Wave(t, 4f, phase); var sway = Wave(t, 8f, phase);
            p.HipsOffset = p.R * (.01f * sway) + p.U * (.003f * breath);
            p.Turn("Hips", p.F, 1f * sway);
            p.Turn("Spine", p.R, .6f * breath); p.Turn("Spine", p.F, -.8f * sway);
            p.Turn("Chest", p.R, 1.2f * breath);
            p.Turn("Head", p.U, 3f * Wave(t, 8f, phase + 1f)); p.Turn("Head", p.R, -1f + .8f * breath);
            p.Turn("LeftUpperArm", p.R, -1.2f * breath); p.Turn("RightUpperArm", p.R, -1.2f * breath);
        }

        private static void Walk(Pose p, float t)
        {
            var phase = t / 1.1f * Mathf.PI * 2f; var swing = 22f * Mathf.Sin(phase);
            p.HipsOffset = p.U * (-.022f * Mathf.Abs(Mathf.Cos(phase))) + p.R * (.01f * Mathf.Sin(phase));
            p.Turn("Hips", p.U, 4f * Mathf.Sin(phase));
            p.Turn("Spine", p.U, -3.5f * Mathf.Sin(phase)); p.Turn("Spine", p.R, 2f);
            p.Turn("Head", p.U, -1.5f * Mathf.Sin(phase));
            // Thigh forward is a negative turn about R; the knee then flexes back (positive) during the swing phase.
            p.Turn("LeftUpperLeg", p.R, -swing); p.Turn("LeftLowerLeg", p.R, KneeFlex(phase));
            p.Turn("RightUpperLeg", p.R, swing); p.Turn("RightLowerLeg", p.R, KneeFlex(phase + Mathf.PI));
            p.Turn("LeftUpperArm", p.R, .55f * swing); p.Turn("LeftForeArm", p.R, -8f - 4f * Mathf.Sin(phase));
            p.Turn("RightUpperArm", p.R, -.55f * swing); p.Turn("RightForeArm", p.R, -8f + 4f * Mathf.Sin(phase));
        }

        private static float KneeFlex(float phase) => 5f + 45f * Mathf.Pow(Mathf.Max(0f, Mathf.Cos(phase - .5f)), 2f);

        private static void Sit(Pose p, float t)
        {
            var breath = Wave(t, 4f);
            // Hip joints settle ~0.53 m up (a 0.47 m chair); thighs run forward to knees just ahead of the root, shins near vertical.
            const float seatHipHeight = .53f;
            var rise = seatHipHeight - p.Rest.KneeHeight;
            var thighAngle = 90f - Mathf.Asin(Mathf.Clamp(rise / p.Rest.ThighLength, -1f, 1f)) * Mathf.Rad2Deg; // from hanging to near-horizontal
            var reach = Mathf.Sqrt(Mathf.Max(.01f, p.Rest.ThighLength * p.Rest.ThighLength - rise * rise));
            p.HipsOffset = p.U * (seatHipHeight - p.Rest.HipHeight + .003f * breath) + p.F * (.05f - reach);
            p.Turn("Spine", p.R, -3f + .6f * breath); p.Turn("Chest", p.R, 2f + 1.2f * breath);
            p.Turn("Head", p.U, 2.5f * Wave(t, 8f, 2f)); p.Turn("Head", p.R, 2f);
            foreach (var side in new[] { "Left", "Right" })
            {
                p.Turn(side + "UpperLeg", p.R, -thighAngle);
                p.Turn(side + "LowerLeg", p.R, thighAngle - 6f);
                // Hands come forward to rest on the thighs.
                p.Turn(side + "UpperArm", p.R, -28f - 1f * breath);
                p.Turn(side + "ForeArm", p.R, -38f);
            }
        }

        private static void Speak(Pose p, float t, Action<Pose, float, float> body)
        {
            body(p, t, .4f);
            var beat = Wave(t, 1.5f); var sweep = Wave(t, 3f);
            p.Turn("Head", p.R, 3f * beat); p.Turn("Head", p.U, 5f * sweep);
            p.Turn("Chest", p.U, 2f * sweep);
            // Right hand explains in front of the body.
            p.Turn("RightUpperArm", p.R, -30f - 6f * beat); p.Turn("RightUpperArm", p.F, 8f + 5f * sweep);
            p.Turn("RightForeArm", p.R, -45f - 12f * beat);
        }

        private static void Listen(Pose p, float t, Action<Pose, float, float> body)
        {
            body(p, t, 2.3f);
            var nod = t < 2f ? Mathf.Max(0f, Mathf.Sin(t * Mathf.PI)) : 0f; // one slow acknowledging nod per loop
            p.Turn("Head", p.F, 4f); p.Turn("Head", p.R, 7f * nod);
        }

        private static void Gesture(Pose p, float t, Action<Pose, float, float> body)
        {
            body(p, t, 1f);
            var open = .5f + .5f * Wave(t, 2.5f);
            p.Turn("LeftUpperArm", p.R, -28f); p.Turn("LeftUpperArm", p.F, -(8f + 10f * open)); p.Turn("LeftForeArm", p.R, -40f);
            p.Turn("RightUpperArm", p.R, -28f); p.Turn("RightUpperArm", p.F, 8f + 10f * open); p.Turn("RightForeArm", p.R, -40f);
            p.Turn("Head", p.R, 2.5f * Wave(t, 1.25f));
        }

        private static void Gavel(Pose p, float t)
        {
            Sit(p, t);
            var lift = Mathf.Clamp01(Wave(t, 1.2f) * 1.4f);
            p.Turn("RightUpperArm", p.R, -20f - 35f * lift);
            p.Turn("RightForeArm", p.R, -30f - 45f * lift);
        }

        // ---- Solver ----------------------------------------------------------------------------------------

        private sealed class RestData { public float HipHeight, KneeHeight, ThighLength; }

        private sealed class Pose
        {
            public Vector3 R, U, F; public RestData Rest; public Vector3 HipsOffset;
            public readonly Dictionary<string, Quaternion> Turns = new Dictionary<string, Quaternion>();
            // Accumulates a character-space rotation for a bone (applied after its parents have moved).
            public void Turn(string bone, Vector3 axis, float degrees) => Turns[bone] = Quaternion.AngleAxis(degrees, axis) * (Turns.TryGetValue(bone, out var q) ? q : Quaternion.identity);
        }

        private sealed class Rig
        {
            private static readonly string[] Order = { "Hips", "Spine", "Chest", "Neck", "Head", "LeftUpperArm", "LeftForeArm", "RightUpperArm", "RightForeArm", "LeftUpperLeg", "LeftLowerLeg", "RightUpperLeg", "RightLowerLeg" };
            public readonly Dictionary<string, Transform> Bones = new Dictionary<string, Transform>();
            private readonly Dictionary<Transform, (Vector3 position, Quaternion rotation)> rest = new Dictionary<Transform, (Vector3, Quaternion)>();
            private RestData restData; private Vector3 right, forward;
            private Transform root;

            public static Rig Find(Transform root)
            {
                var rig = new Rig { root = root };
                foreach (var transform in root.GetComponentsInChildren<Transform>(true))
                    if (Array.IndexOf(Required, transform.name) >= 0 && !rig.Bones.ContainsKey(transform.name)) rig.Bones[transform.name] = transform;
                if (rig.Bones.Count != Required.Length) return null;
                foreach (var bone in rig.Bones.Values) rig.rest[bone] = (bone.localPosition, bone.localRotation);
                rig.right = rig.Bones["RightLowerLeg"].position - rig.Bones["LeftLowerLeg"].position; rig.right.y = 0f; rig.right.Normalize();
                rig.forward = Vector3.Cross(rig.right, Vector3.up);
                rig.restData = new RestData
                {
                    HipHeight = rig.Bones["Hips"].position.y - root.position.y,
                    KneeHeight = rig.Bones["RightLowerLeg"].position.y - root.position.y,
                    ThighLength = Vector3.Distance(rig.Bones["RightUpperLeg"].position, rig.Bones["RightLowerLeg"].position),
                };
                return rig;
            }

            public void Restore() { foreach (var pair in rest) { pair.Key.localPosition = pair.Value.position; pair.Key.localRotation = pair.Value.rotation; } }
            public Pose NewPose() { Restore(); return new Pose { R = right, U = Vector3.up, F = forward, Rest = restData }; }

            public void Apply(Pose pose)
            {
                Restore();
                Bones["Hips"].position += pose.HipsOffset;
                foreach (var name in Order)
                    if (pose.Turns.TryGetValue(name, out var turn)) { var bone = Bones[name]; bone.rotation = turn * bone.rotation; }
            }
        }

        private static AnimationClip Bake(Rig rig, Transform animatorRoot, float length, Action<Pose, float> define)
        {
            var clip = new AnimationClip { frameRate = 30f };
            var keys = Mathf.RoundToInt(length * SampleRate);
            var rotationCurves = new Dictionary<Transform, AnimationCurve[]>();
            var hipsCurves = new[] { new AnimationCurve(), new AnimationCurve(), new AnimationCurve() };
            foreach (var bone in rig.Bones.Values) rotationCurves[bone] = new[] { new AnimationCurve(), new AnimationCurve(), new AnimationCurve(), new AnimationCurve() };
            for (var key = 0; key <= keys; key++)
            {
                var time = key / SampleRate;
                var pose = rig.NewPose();
                define(pose, key == keys ? 0f : time); // the last key repeats the first for a seamless loop
                rig.Apply(pose);
                foreach (var pair in rotationCurves)
                {
                    var q = pair.Key.localRotation;
                    pair.Value[0].AddKey(time, q.x); pair.Value[1].AddKey(time, q.y); pair.Value[2].AddKey(time, q.z); pair.Value[3].AddKey(time, q.w);
                }
                var hips = rig.Bones["Hips"].localPosition;
                hipsCurves[0].AddKey(time, hips.x); hipsCurves[1].AddKey(time, hips.y); hipsCurves[2].AddKey(time, hips.z);
            }
            foreach (var pair in rotationCurves)
            {
                var path = AnimationUtility.CalculateTransformPath(pair.Key, animatorRoot);
                for (var i = 0; i < 4; i++) clip.SetCurve(path, typeof(Transform), "localRotation." + "xyzw"[i], Smooth(pair.Value[i]));
            }
            var hipsPath = AnimationUtility.CalculateTransformPath(rig.Bones["Hips"], animatorRoot);
            for (var i = 0; i < 3; i++) clip.SetCurve(hipsPath, typeof(Transform), "localPosition." + "xyz"[i], Smooth(hipsCurves[i]));
            clip.EnsureQuaternionContinuity();
            var settings = AnimationUtility.GetAnimationClipSettings(clip); settings.loopTime = true; AnimationUtility.SetAnimationClipSettings(clip, settings);
            return clip;
        }

        private static AnimationCurve Smooth(AnimationCurve curve)
        {
            for (var i = 0; i < curve.length; i++) curve.SmoothTangents(i, 0f);
            return curve;
        }
    }
}
#endif
