#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

namespace NizamEQanoon.Unity.Editor
{
    // Characters re-rigged in Tripo Studio are exported as Assets/Art/Characters/<Role>/<Role>Rigged.fbx.
    // They carry a full biped skeleton (hands, feet, clavicles), so they import as Humanoid: every clip
    // then retargets across the whole cast, and the looping motions (idle, walk, sit, nod) loop cleanly.
    public sealed class TripoRiggedImport : AssetPostprocessor
    {
        private static bool IsRigged(string path) => path.StartsWith("Assets/Art/Characters/") && path.EndsWith("Rigged.fbx");

        private void OnPreprocessTexture()
        {
            if (!assetPath.StartsWith("Assets/Art/Characters/") || !assetPath.Contains("Rigged_")) return;
            var importer = (TextureImporter)assetImporter;
            if (assetPath.EndsWith("Rigged_Normal.png")) importer.textureType = TextureImporterType.NormalMap;
            importer.anisoLevel = 4;
        }

        private void OnPreprocessModel()
        {
            if (!IsRigged(assetPath)) return;
            var importer = (ModelImporter)assetImporter;
            importer.animationType = ModelImporterAnimationType.Human;
            importer.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            importer.importAnimation = true;
            importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            importer.materialLocation = ModelImporterMaterialLocation.InPrefab;
            importer.isReadable = false;
        }

        private void OnPreprocessAnimation()
        {
            if (!IsRigged(assetPath)) return;
            var importer = (ModelImporter)assetImporter;
            var clips = importer.defaultClipAnimations;
            foreach (var clip in clips)
            {
                clip.loopTime = true;
                clip.lockRootRotation = true; clip.keepOriginalOrientation = true;
                // Height from the feet: seated clips then put the hips at chair height instead of sinking into the seat.
                clip.lockRootHeightY = true; clip.keepOriginalPositionY = false; clip.heightFromFeet = true;
                clip.lockRootPositionXZ = true; clip.keepOriginalPositionXZ = true; // walking is driven by the NavMesh agent
                // Tripo's "sit" sits upright for ~50 frames, then leans far forward over the knees and back again.
                // Keep only the upright stretch so a seated judge/accused never hunches over the bench.
                if (clip.takeName.IndexOf("sit", System.StringComparison.OrdinalIgnoreCase) >= 0)
                    clip.lastFrame = Mathf.Min(clip.lastFrame, clip.firstFrame + 44f);
            }
            importer.clipAnimations = clips;
        }
    }
}
#endif
