using System;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

/// <summary>
/// Builds the courtroom as the Android app that the Nizam-e-Qanoon app opens.
/// Batch: Unity -batchmode -quit -projectPath unity -buildTarget Android -executeMethod BuildNomosphereAndroid.Build
/// SDK, NDK and JDK come from NQ_ANDROID_SDK, NQ_ANDROID_NDK and NQ_ANDROID_JDK when set.
/// The device reaches the courtroom service on its own 127.0.0.1 through: adb reverse tcp:8100 tcp:8100
/// </summary>
public static class BuildNomosphereAndroid
{
    public const string PackageName = "pk.nizam.nomosphere";
    private const string Output = "Builds/nomosphere.apk";

    public static void Build()
    {
#if UNITY_ANDROID
        Point("NQ_ANDROID_SDK", path => UnityEditor.Android.AndroidExternalToolsSettings.sdkRootPath = path);
        Point("NQ_ANDROID_NDK", path => UnityEditor.Android.AndroidExternalToolsSettings.ndkRootPath = path);
        Point("NQ_ANDROID_JDK", path => UnityEditor.Android.AndroidExternalToolsSettings.jdkRootPath = path);
#endif
        PlayerSettings.productName = "Nomosphere";
        PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.Android, PackageName);
        PlayerSettings.SetScriptingBackend(NamedBuildTarget.Android, ScriptingImplementation.IL2CPP);
        PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
        // The courtroom service is plain HTTP on the developer's own machine.
        PlayerSettings.insecureHttpOption = InsecureHttpOption.AlwaysAllowed;
        PlayerSettings.Android.forceInternetPermission = true;
        PlayerSettings.defaultInterfaceOrientation = UIOrientation.LandscapeLeft;

        var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
        {
            scenes = new[] { "Assets/Scenes/CourtroomPrototype.unity" },
            locationPathName = Output,
            target = BuildTarget.Android,
        });
        var summary = report.summary;
        Debug.Log($"NQ_BUILD result={summary.result} errors={summary.totalErrors} bytes={summary.totalSize} output={Output}");
        if (Application.isBatchMode) EditorApplication.Exit(summary.result == BuildResult.Succeeded ? 0 : 1);
    }

    private static void Point(string variable, Action<string> assign)
    {
        var path = Environment.GetEnvironmentVariable(variable);
        if (!string.IsNullOrEmpty(path)) assign(path);
    }
}
