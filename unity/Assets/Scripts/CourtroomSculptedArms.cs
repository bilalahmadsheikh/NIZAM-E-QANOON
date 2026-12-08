using System.Collections.Generic;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // For characters sculpted with hands clasped (witness, defence counsel, judge): Humanoid retargeting reproduces the
    // sculpted arm pose only approximately, which pulls the joined hands apart and tears the mesh. After animation,
    // this restores every bone from the clavicles down (arms, hands, fingers) to its exact bind-pose rotation, taken
    // from the skin's bind poses, so the hands stay exactly as sculpted while the body moves.
    [DefaultExecutionOrder(10000)]
    public sealed class CourtroomSculptedArms : MonoBehaviour
    {
        private readonly List<(Transform bone, Quaternion local)> locked = new List<(Transform, Quaternion)>();

        private void Awake()
        {
            var animator = GetComponent<Animator>();
            var skin = GetComponentInChildren<SkinnedMeshRenderer>();
            if (animator == null || !animator.isHuman || skin == null) return;
            var bindWorld = new Dictionary<Transform, Quaternion>(); // rotations in mesh space at bind time
            var bones = skin.bones; var bindposes = skin.sharedMesh.bindposes;
            for (var i = 0; i < bones.Length; i++) if (bones[i] != null) bindWorld[bones[i]] = bindposes[i].inverse.rotation;
            foreach (var side in new[] { HumanBodyBones.LeftShoulder, HumanBodyBones.RightShoulder })
            {
                var root = animator.GetBoneTransform(side);
                if (root == null) root = animator.GetBoneTransform(side == HumanBodyBones.LeftShoulder ? HumanBodyBones.LeftUpperArm : HumanBodyBones.RightUpperArm);
                if (root == null) continue;
                foreach (var bone in root.GetComponentsInChildren<Transform>(true))
                    if (bindWorld.TryGetValue(bone, out var world) && bone.parent != null && bindWorld.TryGetValue(bone.parent, out var parentWorld))
                        locked.Add((bone, Quaternion.Inverse(parentWorld) * world));
            }
        }

        private void LateUpdate()
        {
            foreach (var (bone, local) in locked) bone.localRotation = local;
        }
    }
}
