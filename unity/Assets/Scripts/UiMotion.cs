using System.Collections;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Shared, reusable tween presets so panels/buttons animate consistently instead of each
    // call site hand-rolling its own coroutine. Uses unscaled time so UI motion keeps working
    // even when Time.timeScale is paused (see VoiceWaitsForPlaybackAtChangedPitchWithPausedGameTime).
    public static class UiMotion
    {
        private const string ReduceMotionKey = "NizamEQanoon.ReduceMotion";
        public const float DefaultDuration = .22f;

        public static bool ReduceMotion
        {
            get => PlayerPrefs.GetInt(ReduceMotionKey, 0) == 1;
            set { PlayerPrefs.SetInt(ReduceMotionKey, value ? 1 : 0); PlayerPrefs.Save(); }
        }

        public static IEnumerator FadeCanvasGroup(CanvasGroup group, float from, float to, float duration = DefaultDuration)
        {
            if (group == null) yield break;
            if (ReduceMotion || duration <= 0f) { group.alpha = to; yield break; }
            group.alpha = from;
            var elapsed = 0f;
            while (elapsed < duration)
            {
                elapsed += Time.unscaledDeltaTime;
                group.alpha = Mathf.Lerp(from, to, Mathf.Clamp01(elapsed / duration));
                yield return null;
            }
            group.alpha = to;
        }

        public static IEnumerator ScalePulse(RectTransform target, float peakScale, float duration = DefaultDuration)
        {
            if (target == null || ReduceMotion) yield break;
            var baseScale = Vector3.one;
            var half = duration * .5f;
            var elapsed = 0f;
            while (elapsed < half)
            {
                elapsed += Time.unscaledDeltaTime;
                target.localScale = Vector3.Lerp(baseScale, Vector3.one * peakScale, Mathf.Clamp01(elapsed / half));
                yield return null;
            }
            elapsed = 0f;
            while (elapsed < half)
            {
                elapsed += Time.unscaledDeltaTime;
                target.localScale = Vector3.Lerp(Vector3.one * peakScale, baseScale, Mathf.Clamp01(elapsed / half));
                yield return null;
            }
            target.localScale = baseScale;
        }
    }
}
