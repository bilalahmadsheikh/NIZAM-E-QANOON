#if UNITY_EDITOR
using System.IO;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.TextCore.LowLevel;

namespace NizamEQanoon.Unity.Editor
{
    // Builds the dynamic TMP font asset used for Urdu labels (CourtroomUrduLabels) from the bundled Noto Naskh Arabic
    // font. It lives under a Resources "Fonts & Materials" folder so a <font="NotoNaskhArabic SDF"> tag can find it.
    [InitializeOnLoad]
    public static class UrduFontAssetSetup
    {
        private const string SourceFont = "Assets/Resources/Fonts/NotoNaskhArabic-Regular.ttf";
        private const string Target = "Assets/Resources/Fonts & Materials/NotoNaskhArabic SDF.asset";

        static UrduFontAssetSetup() => EditorApplication.delayCall += Ensure;

        [MenuItem("Nizam e Qanoon/Rebuild Urdu Font Asset")]
        public static void Rebuild() { AssetDatabase.DeleteAsset(Target); Ensure(); }

        private static void Ensure()
        {
            if (AssetDatabase.LoadAssetAtPath<TMP_FontAsset>(Target) != null) return;
            var font = AssetDatabase.LoadAssetAtPath<Font>(SourceFont);
            if (font == null) { Debug.LogWarning($"Urdu font missing at {SourceFont}; Urdu UI labels will not render."); return; }
            Directory.CreateDirectory(Path.GetDirectoryName(Target));
            var asset = TMP_FontAsset.CreateFontAsset(font, 90, 9, GlyphRenderMode.SDFAA, 1024, 1024, AtlasPopulationMode.Dynamic, true);
            asset.name = "NotoNaskhArabic SDF";
            AssetDatabase.CreateAsset(asset, Target);
            asset.atlasTextures[0].name = "NotoNaskhArabic SDF Atlas"; AssetDatabase.AddObjectToAsset(asset.atlasTextures[0], asset);
            asset.material.name = "NotoNaskhArabic SDF Material"; AssetDatabase.AddObjectToAsset(asset.material, asset);
            AssetDatabase.SaveAssets();
            Debug.Log($"Created Urdu TMP font asset at {Target}.");
        }
    }
}
#endif
