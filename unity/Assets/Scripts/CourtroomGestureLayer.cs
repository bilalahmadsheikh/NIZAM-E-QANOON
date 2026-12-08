using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Humanoid (Tripo re-rigged) characters carry an upper-body "Gestures" layer: speaking/listening arms and head
    // play over the body clip. Characters without the layer are unaffected.
    public static class CourtroomGestureLayer
    {
        private const string LayerName = "Gestures";
        private const string EmptyState = "None";

        public static void Play(Animator animator, string stateName)
        {
            if (animator == null || animator.runtimeAnimatorController == null) return;
            var layer = animator.GetLayerIndex(LayerName);
            if (layer < 0) return;
            var target = !string.IsNullOrEmpty(stateName) && animator.HasState(layer, Animator.StringToHash(stateName)) ? stateName : EmptyState;
            animator.CrossFade(target, .25f, layer);
        }
    }
}
