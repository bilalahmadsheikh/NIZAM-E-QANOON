using UnityEngine;
using UnityEngine.Rendering.PostProcessing;

namespace NizamEQanoon.Unity
{
    [DisallowMultipleComponent, RequireComponent(typeof(Camera))]
    public sealed class CourtroomSceneFinish : MonoBehaviour
    {
        // Layer 30 is reserved for this volume; the camera's culling mask is unchanged.
        const int VolumeLayer = 30;
        PostProcessLayer layer;
        PostProcessVolume volume;
        PostProcessProfile profile;

        void Awake()
        {
            var resources = Resources.Load<PostProcessResources>("CourtroomPostProcessResources");
            if (resources == null)
            {
                Debug.LogError("Courtroom post-process resources are missing.", this);
                enabled = false;
                return;
            }
            var camera = GetComponent<Camera>();
            camera.allowHDR = true;
            layer = gameObject.AddComponent<PostProcessLayer>();
            layer.Init(resources);
            layer.volumeLayer = 1 << VolumeLayer;
            layer.volumeTrigger = transform;
            layer.antialiasingMode = PostProcessLayer.Antialiasing.SubpixelMorphologicalAntialiasing;
            layer.subpixelMorphologicalAntialiasing.quality = SubpixelMorphologicalAntialiasing.Quality.High;

            profile = ScriptableObject.CreateInstance<PostProcessProfile>();
            profile.name = "Courtroom warm civic finish (runtime)";
            var bloom = profile.AddSettings<Bloom>();
            bloom.enabled.Override(true);
            bloom.intensity.Override(.18f);
            bloom.threshold.Override(1.15f);
            bloom.diffusion.Override(4f);
            bloom.fastMode.Override(true);

            var grade = profile.AddSettings<ColorGrading>();
            grade.enabled.Override(true);
            grade.gradingMode.Override(GradingMode.HighDefinitionRange);
            grade.tonemapper.Override(Tonemapper.Neutral);
            grade.postExposure.Override(.65f);
            grade.temperature.Override(3f);
            grade.saturation.Override(-2f);
            grade.contrast.Override(18f);

            var vignette = profile.AddSettings<Vignette>();
            vignette.enabled.Override(true);
            vignette.intensity.Override(.16f);
            vignette.smoothness.Override(.35f);
            vignette.roundness.Override(1f);

            var occlusion = profile.AddSettings<AmbientOcclusion>();
            occlusion.enabled.Override(true);
            occlusion.mode.Override(AmbientOcclusionMode.ScalableAmbientObscurance);
            occlusion.quality.Override(AmbientOcclusionQuality.Medium);
            occlusion.intensity.Override(.7f);
            occlusion.radius.Override(.35f);
            occlusion.ambientOnly.Override(false);

            var holder = new GameObject("Courtroom scene finish") { layer = VolumeLayer };
            holder.transform.SetParent(transform, false);
            volume = holder.AddComponent<PostProcessVolume>();
            volume.isGlobal = true;
            volume.priority = 10f;
            volume.sharedProfile = profile;
        }

        void OnEnable()
        {
            if (layer != null) layer.enabled = true;
            if (volume != null) volume.enabled = true;
        }

        void OnDisable()
        {
            if (layer != null) layer.enabled = false;
            if (volume != null) volume.enabled = false;
        }

        void OnDestroy()
        {
            if (volume != null) Destroy(volume.gameObject);
            if (layer != null) Destroy(layer);
            if (profile == null) return;
            foreach (var setting in profile.settings) Destroy(setting);
            Destroy(profile);
        }
    }
}
