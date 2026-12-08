using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomAnimationBinding : MonoBehaviour
    {
        [SerializeField] private string clipPrefix;
        private Animator animator;
        private bool locomoting;
        public string LastClipName { get; private set; }
        private void Awake() => animator = GetComponent<Animator>();
        public void Configure(string prefix) => clipPrefix = prefix;
        public void Play(CourtroomAnimationAction action)
        {
            locomoting = false;
            var suffix = action == CourtroomAnimationAction.Speak ? "Speak" : action == CourtroomAnimationAction.Listen ? "Listen" : action == CourtroomAnimationAction.Stand ? "Stand" : action == CourtroomAnimationAction.Sit ? "Sit" : action == CourtroomAnimationAction.Walk ? "Walk" : action == CourtroomAnimationAction.Gesture ? "Gesture" : "Idle";
            LastClipName = clipPrefix + "_" + suffix;
            if (animator != null) animator.Play(LastClipName, 0, 0f);
            CourtroomGestureLayer.Play(animator, LastClipName);
        }

        public void SetLocomotion(float normalizedSpeed)
        {
            LastClipName = clipPrefix + "_Locomotion";
            if (animator == null) return;
            animator.SetFloat("Speed", Mathf.Clamp01(normalizedSpeed), .08f, Time.deltaTime);
            if (locomoting) return;
            animator.CrossFade(LastClipName, .12f, 0); locomoting = true;
            CourtroomGestureLayer.Play(animator, null); // arms swing with the walk, not a gesture
        }

        public void SetLocomotion(bool walking) => SetLocomotion(walking ? 1f : 0f);
    }
}
