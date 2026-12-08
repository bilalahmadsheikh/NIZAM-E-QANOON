using UnityEditor;
using UnityEditor.SceneManagement;

namespace NizamEQanoon.Unity.Editor
{
    public static class CaptureCourtroomPreview
    {
        private static double startedAt;

        [MenuItem("Nizam e Qanoon/Start Runtime Preview #&g")]
        public static void StartRuntimePreview() => EditorApplication.isPlaying = true;

        [MenuItem("Nizam e Qanoon/Stop Runtime Preview #&s")]
        public static void StopRuntimePreview() => EditorApplication.isPlaying = false;

        [MenuItem("Nizam e Qanoon/Capture Courtroom Preview")]
        public static void Run()
        {
            EditorSceneManager.OpenScene("Assets/Scenes/CourtroomPrototype.unity");
            EditorApplication.playModeStateChanged += OnPlayModeChanged;
            EditorApplication.isPlaying = true;
        }

        private static void OnPlayModeChanged(PlayModeStateChange state)
        {
            if (state == PlayModeStateChange.EnteredPlayMode) { startedAt = EditorApplication.timeSinceStartup; EditorApplication.update += StopAfterPreview; }
            if (state != PlayModeStateChange.EnteredEditMode) return;
            EditorApplication.playModeStateChanged -= OnPlayModeChanged;
            EditorApplication.Exit(0);
        }

        private static void StopAfterPreview()
        {
            if (EditorApplication.timeSinceStartup - startedAt < 2d) return;
            EditorApplication.update -= StopAfterPreview;
            EditorApplication.isPlaying = false;
        }
    }
}
