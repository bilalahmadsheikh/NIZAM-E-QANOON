using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Deliberately only enabled on actors that are currently moving or framed by the camera.
    [RequireComponent(typeof(Animator))]
    public sealed class CourtroomFootIk : MonoBehaviour
    {
        public bool IsMovementActive { get; set; }
        public bool IsFocused { get; set; }
        private bool IsActive => IsMovementActive || IsFocused;
        private Animator animator;
        private void Awake() => animator = GetComponent<Animator>();
        private void OnAnimatorIK(int layerIndex)
        {
            if (!IsActive || animator == null) { SetWeight(AvatarIKGoal.LeftFoot, 0); SetWeight(AvatarIKGoal.RightFoot, 0); return; }
            Place(AvatarIKGoal.LeftFoot); Place(AvatarIKGoal.RightFoot);
        }
        private void Place(AvatarIKGoal foot)
        {
            var origin = animator.GetIKPosition(foot) + Vector3.up * .35f;
            if (!Physics.Raycast(origin, Vector3.down, out var hit, .8f)) { SetWeight(foot, 0); return; }
            animator.SetIKPositionWeight(foot, 1); animator.SetIKRotationWeight(foot, 1);
            animator.SetIKPosition(foot, hit.point + Vector3.up * .03f);
            animator.SetIKRotation(foot, Quaternion.FromToRotation(Vector3.up, hit.normal) * transform.rotation);
        }
        private void SetWeight(AvatarIKGoal foot, float value) { animator.SetIKPositionWeight(foot, value); animator.SetIKRotationWeight(foot, value); }
    }
}
