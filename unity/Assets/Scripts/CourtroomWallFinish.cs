using UnityEngine;

namespace NizamEQanoon.Unity
{
    // The courtroom model's side walls (SideWall_-1 / SideWall_1) ship with a flat, textureless
    // white material embedded in the shared CourtroomEnvironment.fbx, which reads as a rendering
    // defect next to the room's otherwise detailed wood finishes. Re-extracting/editing the FBX's
    // embedded materials would touch every other surface baked into that same file, so this instead
    // retints only these two named renderers at runtime with a plain warm plaster tone - additive,
    // self-contained, and does not modify the shared asset or any other object in the scene.
    //
    // The courtroom geometry is not present yet at AfterSceneLoad (confirmed: 0 renderers found at
    // that point) - it is built into the scene later at runtime, so this polls for a few frames
    // until the target renderers actually exist rather than checking once too early.
    public sealed class CourtroomWallFinish : MonoBehaviour
    {
        private static readonly string[] TargetNames = { "SideWall_-1", "SideWall_1" };
        private const int MaxFrames = 600; // ~10s at 60fps, generous for a slow scene build

        private Material plaster;
        private int matched;
        private int framesWaited;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Bootstrap()
        {
            new GameObject("CourtroomWallFinish").AddComponent<CourtroomWallFinish>();
        }

        private void Update()
        {
            framesWaited++;
            matched = 0;
            foreach (var renderer in FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None))
            {
                var isTarget = false;
                foreach (var name in TargetNames)
                {
                    if (renderer.name != name) continue;
                    isTarget = true;
                    break;
                }
                if (!isTarget) continue;
                if (plaster == null)
                {
                    plaster = new Material(Shader.Find("Standard")) { color = new Color(.80f, .76f, .68f) };
                    plaster.SetFloat("_Glossiness", .12f);
                }
                renderer.material = plaster;
                matched++;
            }
            if (matched >= TargetNames.Length)
            {
                Debug.Log($"CourtroomWallFinish: retinted {matched} wall(s) after {framesWaited} frame(s).");
                Destroy(gameObject);
            }
            else if (framesWaited >= MaxFrames)
            {
                Debug.LogWarning($"CourtroomWallFinish: gave up after {framesWaited} frames, found {matched}/{TargetNames.Length} target wall(s).");
                Destroy(gameObject);
            }
        }
    }
}
