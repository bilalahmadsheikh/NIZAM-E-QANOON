using System.Collections;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Editor-only visual feedback for environment iteration; never ships in release builds.
    public sealed class CourtroomVisualCapture : MonoBehaviour
    {
        private const int CaptureWidth = 1536;
        private const int CaptureHeight = 1024;

        private void Start() { StartCoroutine(Capture()); }

        private static IEnumerator Capture()
        {
            yield return new WaitForSeconds(2f);
            yield return new WaitForEndOfFrame();
            var camera = Camera.main;
            if (camera == null) yield break;
            var renderTexture = new RenderTexture(CaptureWidth, CaptureHeight, 24);
            var authoredEnvironment = GameObject.Find("Courtroom Modern - Authored")?.transform;
            var hidden = new System.Collections.Generic.List<Renderer>();
            var preview = new GameObject("Courtroom preview camera").AddComponent<Camera>();
            var previousActive = RenderTexture.active;
            Texture2D texture = null;
            try
            {
                if (authoredEnvironment != null)
                    foreach (var renderer in FindObjectsByType<Renderer>(FindObjectsSortMode.None))
                        if (renderer.enabled && !renderer.transform.IsChildOf(authoredEnvironment)) { renderer.enabled = false; hidden.Add(renderer); } // restore only what this hid
                preview.transform.SetPositionAndRotation(camera.transform.position, camera.transform.rotation);
                preview.CopyFrom(camera); preview.targetTexture = renderTexture; preview.Render(); RenderTexture.active = renderTexture;
                texture = new Texture2D(CaptureWidth, CaptureHeight, TextureFormat.RGB24, false); texture.ReadPixels(new Rect(0, 0, CaptureWidth, CaptureHeight), 0, 0); texture.Apply();
                System.IO.File.WriteAllBytes(System.IO.Path.Combine(Application.persistentDataPath, "courtroom-preview.png"), texture.EncodeToPNG());
            }
            finally
            {
                foreach (var renderer in hidden) if (renderer != null) renderer.enabled = true;
                RenderTexture.active = previousActive; Destroy(preview.gameObject); Destroy(renderTexture); if (texture != null) Destroy(texture);
            }
            Debug.Log("Courtroom visual preview saved.");
        }
    }
}
