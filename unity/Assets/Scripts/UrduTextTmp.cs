using TMPro;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // The TextMeshPro side of UrduText: measures candidate lines with the panel's own font and width, and registers the
    // Noto Naskh Arabic font asset (the one the fixed Urdu labels use) as a global fallback once, so Urdu letters in any
    // panel are drawn while its Latin text keeps the panel's font.
    public static class UrduTextTmp
    {
        private const string FontResource = "Fonts & Materials/NotoNaskhArabic SDF";
        private static bool fallbackChecked;

        /// <summary>The text to give <paramref name="target"/>: unchanged when it holds no Urdu.</summary>
        public static string ForTarget(TMP_Text target, string richText)
        {
            if (target == null || !UrduText.HasUrdu(richText)) return richText;
            EnsureFallback();
            var width = target.rectTransform.rect.width - target.margin.x - target.margin.z;
            return UrduText.ForPanel(richText, line => target.GetPreferredValues(line, float.PositiveInfinity, float.PositiveInfinity).x, width);
        }

        private static void EnsureFallback()
        {
            if (fallbackChecked) return;
            fallbackChecked = true;
            var urdu = Resources.Load<TMP_FontAsset>(FontResource);
            var fallbacks = TMP_Settings.fallbackFontAssets;
            if (urdu == null || fallbacks == null) { Debug.LogWarning($"Urdu font asset {FontResource} or the TMP fallback list is missing; Urdu replies will not render."); return; }
            if (!fallbacks.Contains(urdu)) fallbacks.Add(urdu);
        }
    }
}
