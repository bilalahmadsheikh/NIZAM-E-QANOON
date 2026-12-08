using System.Diagnostics;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;
using Debug = UnityEngine.Debug;

/// <summary>
/// Pressing Play starts the Kaggle-backed courtroom service.
/// The launcher does nothing if it is already connected and reuses a queued or running job.
/// </summary>
[InitializeOnLoad]
public static class KaggleBackendOnPlay
{
    private const string MenuPath = "Nizam e Qanoon/Start Kaggle Backend On Play";
    private const string PrefKey = "NQ.StartKaggleOnPlay";

    static KaggleBackendOnPlay() => EditorApplication.playModeStateChanged += OnPlayModeChanged;

    [MenuItem(MenuPath)]
    private static void Toggle() => EditorPrefs.SetBool(PrefKey, !EditorPrefs.GetBool(PrefKey, true));

    [MenuItem(MenuPath, true)]
    private static bool Validate()
    {
        Menu.SetChecked(MenuPath, EditorPrefs.GetBool(PrefKey, true));
        return true;
    }

    private static void OnPlayModeChanged(PlayModeStateChange change)
    {
        // Batch runs and test scenes must never spend GPU quota.
        if (change != PlayModeStateChange.EnteredPlayMode || Application.isBatchMode) return;
        // The courtroom builds itself in any scene, even an unsaved one; only test-runner scenes are skipped.
        if (!EditorPrefs.GetBool(PrefKey, true) || SceneManager.GetActiveScene().name.StartsWith("InitTestScene")) return;

        var script = Path.GetFullPath(Path.Combine(Application.dataPath, "../../ml/courtroom_corpus/kaggle/live_backend/start_live.py"));
        if (!File.Exists(script)) { Debug.LogWarning("Kaggle launcher not found: " + script); return; }
        var python = Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.LocalApplicationData),
            "Programs/Python/Python312/python.exe");
        if (!File.Exists(python)) python = "python";

        // A visible window shows queue progress; closing it stops the local service.
        Process.Start(new ProcessStartInfo("cmd.exe", $"/k \"set PYTHONUTF8=1&& \"{python}\" \"{script}\" --ensure\"") { UseShellExecute = true });
        Debug.Log("Starting the Kaggle backend. Watch the console window; the court can reply once http://127.0.0.1:8100/ready says ready.");
    }
}
