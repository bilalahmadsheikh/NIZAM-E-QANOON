// Local file-queue bridge for Codex. Commands are intentionally allowlisted.
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEditor.TestTools.TestRunner.Api;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using TMPro;

namespace NizamEQanoon.Unity.Editor
{
    [InitializeOnLoad]
    public static class CodexUnityBridge
    {
        [Serializable] private sealed class Request { public string id; public string command; public string payload; }
        [Serializable] private sealed class Response { public bool ok; public string result; public string error; }
        [Serializable] private sealed class CaptureResult { public string artifact_path; public string camera; public int width; public int height; }
        [Serializable] private sealed class ProjectStatus { public string unity_version; public string active_scene; public bool is_playing; public bool is_paused; public bool is_compiling; public float time_scale; public float realtime_since_startup; public bool is_npc_speaking; public string voice_diagnostics; public string opening_diagnostics; public int console_sequence; }
        [Serializable] private sealed class ConsoleResult { public int sequence; public List<ConsoleEntry> entries = new List<ConsoleEntry>(); }
        [Serializable] private sealed class ConsoleEntry { public int sequence; public string type; public string message; public string stack_trace; }
        [Serializable] private sealed class SceneResult { public string active_scene; public List<SceneObject> objects = new List<SceneObject>(); }
        [Serializable] private sealed class SceneObject { public string name; public string path; public string position; public string[] components; }
        [Serializable] private sealed class CameraPayload { public string anchor_name; public Vector3 position; public Vector3 look_at; public bool lock_controller; }
        [Serializable] private sealed class UiControlResult { public List<UiButton> buttons = new List<UiButton>(); public List<UiInput> inputs = new List<UiInput>(); }
        [Serializable] private sealed class UiButton { public string path; public string label; public bool interactable; }
        [Serializable] private sealed class UiInput { public string path; public string text; public bool interactable; }
        [Serializable] private sealed class UiTextResult { public List<UiText> values = new List<UiText>(); }
        [Serializable] private sealed class UiText { public string path; public string text; }
        [Serializable] private sealed class UiPathPayload { public string path; public string text; }

        private static readonly string Root = Path.Combine(Directory.GetParent(Application.dataPath).FullName, "Library", "CodexUnityBridge");
        private static readonly string Requests = Path.Combine(Root, "requests");
        private static readonly string Responses = Path.Combine(Root, "responses");
        private static readonly List<ConsoleEntry> ConsoleEntries = new List<ConsoleEntry>();
        private static readonly List<PendingCapture> PendingCaptures = new List<PendingCapture>();
        private static int consoleSequence;

        static CodexUnityBridge()
        {
            Directory.CreateDirectory(Requests); Directory.CreateDirectory(Responses);
            EditorApplication.update += Poll;
            Application.logMessageReceivedThreaded += RecordConsole;
            if (SessionState.GetBool("Codex.PlayModeTests", false))
                ScriptableObject.CreateInstance<TestRunnerApi>().RegisterCallbacks(new TestResults(Path.Combine(Root, "test-results", "quality-playmode.xml")));
            Debug.Log("Codex Unity visual QA bridge initialized.");
        }

        private static void RecordConsole(string message, string stackTrace, LogType type)
        {
            lock (ConsoleEntries)
            {
                ConsoleEntries.Add(new ConsoleEntry { sequence = ++consoleSequence, type = type.ToString(), message = message, stack_trace = stackTrace });
                if (ConsoleEntries.Count > 500) ConsoleEntries.RemoveAt(0);
            }
        }

        private static void Poll()
        {
            CompleteCaptures();
            foreach (var file in Directory.GetFiles(Requests, "*.json"))
            {
                var processing = file + ".processing";
                try { File.Move(file, processing); Execute(ReadRequest(processing)); }
                catch (Exception exception) { WriteError(Path.GetFileNameWithoutExtension(file), exception.Message); }
                finally { if (File.Exists(processing)) File.Delete(processing); }
                break; // One command per update keeps Editor/main-thread operations deterministic.
            }
        }

        private static string ReadRequest(string path)
        {
            IOException last = null;
            for (var attempt = 0; attempt < 8; attempt++)
            {
                try { return File.ReadAllText(path); }
                catch (IOException exception) { last = exception; System.Threading.Thread.Sleep(25); }
            }
            throw last ?? new IOException("Could not read bridge request.");
        }

        private static void Execute(string raw)
        {
            var request = JsonUtility.FromJson<Request>(raw);
            if (request == null || string.IsNullOrWhiteSpace(request.id) || string.IsNullOrWhiteSpace(request.command)) throw new InvalidOperationException("Invalid bridge request.");
            if (request.command == "capture") { StartCapture(request); return; }
            var result = request.command switch
            {
                "project_status" => JsonUtility.ToJson(ProjectState()),
                "inspect_scene" => JsonUtility.ToJson(InspectScene()),
                "console" => JsonUtility.ToJson(GetConsole(request.payload)),
                "run" => Run(request.payload),
                "set_camera_view" => SetCameraView(request.payload),
                "list_ui_controls" => JsonUtility.ToJson(ListUiControls()),
                "read_ui_text" => JsonUtility.ToJson(ReadUiText()),
                "click_ui" => ClickUi(request.payload),
                "set_input_text" => SetInputText(request.payload),
                "execute_editor_action" => EditorAction(request.payload),
                "run_editmode_tests" => RunEditModeTests(),
                "run_playmode_tests" => RunPlayModeTests(),
                "reset_failed_test_run" => ResetFailedTestRun(),
                "sample_performance" => JsonUtility.ToJson(new TestPath { result_path = UnityEngine.Object.FindFirstObjectByType<NizamEQanoon.Unity.CourtroomRuntimeMonitor>().SamplePerformance() }),
                "render_budget" => JsonUtility.ToJson(RenderBudget()),
                "inspect_lods" => InspectLods(),
                "inspect_atlas_materials" => InspectAtlasMaterials(),
                "set_lod_level" => SetLodLevel(request.payload),
                "build_windows_player" => BuildWindowsPlayer(),
                "set_game_resolution" => SetGameResolution(request.payload),
                _ => throw new InvalidOperationException("Command is not allowlisted: " + request.command),
            };
            Write(request.id, result);
        }

        [Serializable] private sealed class ResolutionPayload { public int width; public int height; }
        private static string SetGameResolution(string payload)
        {
            var data = JsonUtility.FromJson<ResolutionPayload>(payload);
            if (data == null || data.width < 640 || data.width > 3840 || data.height < 480 || data.height > 2160)
                throw new InvalidOperationException("Resolution must be within 640x480 and 3840x2160.");
            // Editor-only QA hook: Unity exposes Game View sizes internally, so keep reflection here.
            var assembly = typeof(UnityEditor.Editor).Assembly;
            var viewType = assembly.GetType("UnityEditor.GameView", true);
            var view = EditorWindow.GetWindow(viewType);
            var sizesType = assembly.GetType("UnityEditor.GameViewSizes", true);
            var flags = System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.FlattenHierarchy;
            var sizes = sizesType.GetProperty("instance", flags).GetValue(null);
            var group = sizesType.GetProperty("currentGroup", flags).GetValue(sizes);
            var groupType = group.GetType();
            var sizeType = assembly.GetType("UnityEditor.GameViewSize", true);
            var count = (int)groupType.GetMethod("GetTotalCount").Invoke(group, null);
            var index = count;
            for (var i = 0; i < count; i++)
            {
                var item = groupType.GetMethod("GetGameViewSize").Invoke(group, new object[] { i });
                if ((int)sizeType.GetProperty("width").GetValue(item) == data.width && (int)sizeType.GetProperty("height").GetValue(item) == data.height) { index = i; break; }
            }
            if (index == count)
            {
                var fixedSize = Enum.Parse(assembly.GetType("UnityEditor.GameViewSizeType", true), "FixedResolution");
                groupType.GetMethod("AddCustomSize").Invoke(group, new[] { Activator.CreateInstance(sizeType, fixedSize, data.width, data.height, "Courtroom QA") });
            }
            viewType.GetProperty("selectedSizeIndex", flags).SetValue(view, index);
            view.Repaint();
            return JsonUtility.ToJson(data);
        }

        private static SceneResult InspectScene()
        {
            var result = new SceneResult { active_scene = SceneManager.GetActiveScene().path };
            foreach (var root in SceneManager.GetActiveScene().GetRootGameObjects()) AddObject(root.transform, result.objects, root.name);
            return result;
        }

        private static ProjectStatus ProjectState()
        {
            var voice = UnityEngine.Object.FindFirstObjectByType<NizamEQanoon.Unity.CourtroomVoiceController>();
            var opening = UnityEngine.Object.FindFirstObjectByType<NizamEQanoon.Unity.CourtroomOpeningSequence>();
            return new ProjectStatus
            {
                unity_version = Application.unityVersion,
                active_scene = SceneManager.GetActiveScene().path,
                is_playing = EditorApplication.isPlaying,
                is_paused = EditorApplication.isPaused,
                is_compiling = EditorApplication.isCompiling,
                time_scale = Time.timeScale,
                realtime_since_startup = Time.realtimeSinceStartup,
                is_npc_speaking = voice != null && voice.IsNpcSpeaking,
                voice_diagnostics = voice == null ? "Voice controller unavailable." : voice.DevelopmentDiagnostics,
                opening_diagnostics = opening == null ? "Opening sequence unavailable." : opening.Diagnostics,
                console_sequence = consoleSequence,
            };
        }

        private static void AddObject(Transform transform, List<SceneObject> output, string path)
        {
            var components = new List<string>(); foreach (var component in transform.GetComponents<Component>()) if (component != null) components.Add(component.GetType().Name);
            output.Add(new SceneObject { name = transform.name, path = path, position = transform.position.ToString("F3"), components = components.ToArray() });
            for (var index = 0; index < transform.childCount; index++) AddObject(transform.GetChild(index), output, path + "/" + transform.GetChild(index).name);
        }

        private static ConsoleResult GetConsole(string payload)
        {
            var cursor = JsonUtility.FromJson<ConsolePayload>(payload)?.after_sequence ?? 0;
            lock (ConsoleEntries) return new ConsoleResult { sequence = consoleSequence, entries = ConsoleEntries.FindAll(item => item.sequence > cursor) };
        }
        [Serializable] private sealed class ConsolePayload { public int after_sequence; }

        private static string Run(string payload)
        {
            var data = JsonUtility.FromJson<RunPayload>(payload); if (data == null) throw new InvalidOperationException("Missing run state.");
            if (data.state == "play") EditorApplication.isPlaying = true;
            else if (data.state == "stop") EditorApplication.isPlaying = false;
            else throw new InvalidOperationException("Unsupported run state.");
            return "{\"requested_state\":\"" + data.state + "\"}";
        }
        [Serializable] private sealed class RunPayload { public string state; public int timeout_seconds; }

        private static string SetCameraView(string payload)
        {
            var data = JsonUtility.FromJson<CameraPayload>(payload); var camera = Camera.main;
            if (camera == null) throw new InvalidOperationException("Camera.main is unavailable. Enter Play Mode before setting a runtime view.");
            if (!string.IsNullOrWhiteSpace(data.anchor_name))
            {
                var anchor = GameObject.Find(data.anchor_name); if (anchor == null) throw new InvalidOperationException("Camera anchor was not found: " + data.anchor_name);
                camera.transform.position = anchor.transform.position;
            }
            else camera.transform.position = data.position;
            if (data.look_at != Vector3.zero) camera.transform.LookAt(data.look_at);
            if (data.lock_controller)
            {
                // enabled=false is not enough: event/opening code still calls Focus/SnapFocus directly. Pin every frame.
                var controller = UnityEngine.Object.FindFirstObjectByType<NizamEQanoon.Unity.CourtroomCameraController>();
                if (controller != null) controller.HardLock(camera.transform.position, data.look_at != Vector3.zero ? data.look_at : camera.transform.position + camera.transform.forward);
            }
            else UnityEngine.Object.FindFirstObjectByType<NizamEQanoon.Unity.CourtroomCameraController>()?.ClearHardLock();
            return "{\"camera\":\"" + camera.name + "\",\"hard_locked\":" + (data.lock_controller ? "true" : "false") + "}";
        }

        [Serializable] private sealed class PendingCapture { public string id; public string path; public string camera; public int width; public int height; public double deadline; public List<GameObject> hiddenUi; }
        private static void StartCapture(Request request)
        {
            var data = JsonUtility.FromJson<CapturePayload>(request.payload);
            var camera = string.IsNullOrWhiteSpace(data?.camera_name) ? Camera.main : GameObject.Find(data.camera_name)?.GetComponent<Camera>();
            if (camera == null) throw new InvalidOperationException("Requested camera is unavailable. Enter Play Mode before capture.");
            var label = data?.label ?? "capture";
            var directory = Path.Combine(Root, "captures"); Directory.CreateDirectory(directory);
            var path = Path.Combine(directory, DateTime.UtcNow.ToString("yyyyMMddTHHmmssfff") + "-" + SafeName(label) + ".png");
            var hiddenUi = new List<GameObject>();
            if (data != null && data.hide_ui)
                foreach (var canvas in UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None))
                    if (canvas.gameObject.activeInHierarchy) { hiddenUi.Add(canvas.gameObject); canvas.gameObject.SetActive(false); }
            // Optional: a supersize.txt next to the captures folder (e.g. "2") renders at that multiple of the Game view.
            var superSize = 1;
            var superSizeFile = Path.Combine(Root, "supersize.txt");
            if (File.Exists(superSizeFile) && int.TryParse(File.ReadAllText(superSizeFile).Trim(), out var parsed)) superSize = Mathf.Clamp(parsed, 1, 4);
            ScreenCapture.CaptureScreenshot(path, superSize);
            PendingCaptures.Add(new PendingCapture { id = request.id, path = path, camera = camera.name, width = Screen.width * superSize, height = Screen.height * superSize, deadline = EditorApplication.timeSinceStartup + 8d, hiddenUi = hiddenUi });
        }

        private static void CompleteCaptures()
        {
            for (var index = PendingCaptures.Count - 1; index >= 0; index--)
            {
                var pending = PendingCaptures[index];
                if (File.Exists(pending.path) && new FileInfo(pending.path).Length > 0)
                {
                    RestoreUi(pending.hiddenUi); Write(pending.id, JsonUtility.ToJson(new CaptureResult { artifact_path = pending.path, camera = pending.camera, width = pending.width, height = pending.height })); PendingCaptures.RemoveAt(index); continue;
                }
                if (EditorApplication.timeSinceStartup > pending.deadline) { RestoreUi(pending.hiddenUi); WriteError(pending.id, "Game View screenshot timed out."); PendingCaptures.RemoveAt(index); }
            }
        }
        private static void RestoreUi(List<GameObject> hiddenUi) { if (hiddenUi != null) foreach (var item in hiddenUi) if (item != null) item.SetActive(true); }
        [Serializable] private sealed class CapturePayload { public string camera_name; public string label; public bool hide_ui; }

        private static UiControlResult ListUiControls()
        {
            var result = new UiControlResult();
            foreach (var button in UnityEngine.Object.FindObjectsByType<Button>(FindObjectsSortMode.None))
            {
                if (!button.gameObject.activeInHierarchy) continue;
                result.buttons.Add(new UiButton { path = HierarchyPath(button.transform), label = button.GetComponentInChildren<TMP_Text>()?.text ?? button.name, interactable = button.interactable });
            }
            foreach (var input in UnityEngine.Object.FindObjectsByType<TMP_InputField>(FindObjectsSortMode.None))
            {
                if (!input.gameObject.activeInHierarchy) continue;
                result.inputs.Add(new UiInput { path = HierarchyPath(input.transform), text = input.text, interactable = input.interactable });
            }
            return result;
        }

        private static UiTextResult ReadUiText()
        {
            var result = new UiTextResult();
            foreach (var text in UnityEngine.Object.FindObjectsByType<TMP_Text>(FindObjectsSortMode.None)) if (text.gameObject.activeInHierarchy && !string.IsNullOrWhiteSpace(text.text)) result.values.Add(new UiText { path = HierarchyPath(text.transform), text = text.text });
            return result;
        }

        private static string ClickUi(string payload)
        {
            var data = JsonUtility.FromJson<UiPathPayload>(payload); var button = FindUi<Button>(data?.path);
            if (button == null || !button.gameObject.activeInHierarchy || !button.interactable) throw new InvalidOperationException("Visible interactable button not found: " + data?.path);
            button.onClick.Invoke(); return "{\"clicked\":\"" + data.path + "\"}";
        }

        private static string SetInputText(string payload)
        {
            var data = JsonUtility.FromJson<UiPathPayload>(payload); var input = FindUi<TMP_InputField>(data?.path);
            if (input == null || !input.gameObject.activeInHierarchy || !input.interactable) throw new InvalidOperationException("Visible interactable input not found: " + data?.path);
            input.text = data.text; input.onValueChanged.Invoke(data.text); return "{\"updated\":\"" + data.path + "\"}";
        }

        private static T FindUi<T>(string path) where T : Component
        {
            if (string.IsNullOrWhiteSpace(path)) return null;
            foreach (var item in UnityEngine.Object.FindObjectsByType<T>(FindObjectsSortMode.None)) if (HierarchyPath(item.transform) == path) return item;
            return null;
        }

        private static string HierarchyPath(Transform transform)
        {
            var path = transform.name; while (transform.parent != null) { transform = transform.parent; path = transform.name + "/" + path; } return path;
        }

        private static string EditorAction(string payload)
        {
            var data = JsonUtility.FromJson<ActionPayload>(payload);
            if (data.action == "refresh_assets") AssetDatabase.Refresh();
            else if (data.action == "rebuild_judge_prefab") CreateJudgePrefab.Build();
            else if (data.action == "rebuild_cast_prefabs") CreateCastPrefabs.Build();
            else if (data.action == "save_open_scenes") EditorSceneManager.SaveOpenScenes();
            else if (data.action == "open_courtroom_scene") EditorSceneManager.OpenScene("Assets/Scenes/CourtroomPrototype.unity");
            else throw new InvalidOperationException("Editor action is not allowlisted.");
            return "{\"action\":\"" + data.action + "\"}";
        }
        [Serializable] private sealed class ActionPayload { public string action; }

        private static string RunEditModeTests()
        {
            if (EditorApplication.isPlaying || EditorApplication.isCompiling) throw new InvalidOperationException("Stop Play Mode and finish compilation before running tests.");
            var path = Path.Combine(Root, "test-results", "quality-editmode.xml");
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            var api = ScriptableObject.CreateInstance<TestRunnerApi>();
            var callback = new TestResults(path);
            api.RegisterCallbacks(callback);
            try { api.Execute(new ExecutionSettings(new Filter { testMode = TestMode.EditMode }) { runSynchronously = true }); }
            finally { api.UnregisterCallbacks(callback); UnityEngine.Object.DestroyImmediate(api); }
            return JsonUtility.ToJson(new TestPath { result_path = path });
        }

        private static string BuildWindowsPlayer()
        {
            if (EditorApplication.isPlaying || EditorApplication.isCompiling) throw new InvalidOperationException("Stop Play Mode and finish compilation before building.");
            var directory = Path.Combine(Directory.GetParent(Application.dataPath).FullName, "Builds", "Quality-" + DateTime.UtcNow.ToString("yyyyMMddTHHmmss"));
            var executable = Path.Combine(directory, "Courtroom.exe");
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions { scenes = new[] { "Assets/Scenes/CourtroomPrototype.unity" }, locationPathName = executable, target = BuildTarget.StandaloneWindows64, options = BuildOptions.None });
            if (report.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded) throw new InvalidOperationException("Windows build failed: " + report.summary.result);
            return JsonUtility.ToJson(new TestPath { result_path = executable });
        }

        [Serializable] private sealed class RenderCost { public int renderers; public long triangles; public int shadowLights; public int batches; public int renderedTriangles; public List<MeshCost> largestMeshes = new List<MeshCost>(); }
        [Serializable] private sealed class MeshCost { public string name; public long triangles; public int materials; public bool readable; public int meshId; public int materialId; }
        private static RenderCost RenderBudget()
        {
            var result = new RenderCost { batches = UnityStats.batches, renderedTriangles = UnityStats.triangles };
            foreach (var renderer in UnityEngine.Object.FindObjectsByType<Renderer>(FindObjectsSortMode.None))
            {
                result.renderers++;
                var mesh = renderer is SkinnedMeshRenderer skinned ? skinned.sharedMesh : renderer.GetComponent<MeshFilter>()?.sharedMesh;
                if (mesh != null)
                {
                    long triangles = 0;
                    for (var index = 0; index < mesh.subMeshCount; index++) triangles += (long)mesh.GetIndexCount(index) / 3;
                    result.triangles += triangles;
                    result.largestMeshes.Add(new MeshCost { name = renderer.name, triangles = triangles, materials = renderer.sharedMaterials.Length, readable = mesh.isReadable, meshId = mesh.GetInstanceID(), materialId = renderer.sharedMaterial != null ? renderer.sharedMaterial.GetInstanceID() : 0 });
                }
            }
            foreach (var light in UnityEngine.Object.FindObjectsByType<Light>(FindObjectsSortMode.None)) if (light.enabled && light.shadows != LightShadows.None) result.shadowLights++;
            result.largestMeshes.Sort((a, b) => b.triangles.CompareTo(a.triangles));
            if (result.largestMeshes.Count > 20) result.largestMeshes.RemoveRange(20, result.largestMeshes.Count - 20);
            return result;
        }

        [Serializable] private sealed class AtlasMaterials { public List<AtlasMaterial> materials = new List<AtlasMaterial>(); }
        [Serializable] private sealed class AtlasMaterial { public string name; public Color color; public float smoothness; public float metallic; public Vector2 tiling; public Vector2 normalTiling; public float normalStrength; public string albedo; public string normal; }
        private static string InspectAtlasMaterials()
        {
            var result = new AtlasMaterials();
            var seen = new HashSet<string>();
            foreach (var renderer in UnityEngine.Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None))
                foreach (var material in renderer.sharedMaterials)
                {
                    if (material == null || !seen.Add(material.name)) continue;
                    if (!(material.name.Contains("Dark_Satin_Teak") || material.name.Contains("Pale_Stone") || material.name.Contains("Warm_Cream_Plaster") || material.name.Contains("Dark_Aged_Bronze"))) continue;
                    result.materials.Add(new AtlasMaterial { name = material.name, color = material.color, smoothness = material.GetFloat("_Glossiness"), metallic = material.GetFloat("_Metallic"), tiling = material.mainTextureScale, normalTiling = material.GetTextureScale("_BumpMap"), normalStrength = material.GetFloat("_BumpScale"), albedo = material.mainTexture?.name, normal = material.GetTexture("_BumpMap")?.name });
                }
            return JsonUtility.ToJson(result);
        }

        [Serializable] private sealed class LodInspection { public float bias; public List<LodCost> groups = new List<LodCost>(); }
        [Serializable] private sealed class LodCost { public string name; public float size; public float[] thresholds; public long[] triangles; }
        [Serializable] private sealed class LodLevelPayload { public int level; }
        private static string InspectLods()
        {
            var result = new LodInspection { bias = QualitySettings.lodBias };
            foreach (var group in UnityEngine.Object.FindObjectsByType<LODGroup>(FindObjectsSortMode.None))
            {
                var levels = group.GetLODs();
                var cost = new LodCost { name = group.name, size = group.size, thresholds = new float[levels.Length], triangles = new long[levels.Length] };
                for (var i = 0; i < levels.Length; i++)
                {
                    cost.thresholds[i] = levels[i].screenRelativeTransitionHeight;
                    foreach (var renderer in levels[i].renderers)
                    {
                        var mesh = renderer is SkinnedMeshRenderer skinned ? skinned.sharedMesh : renderer.GetComponent<MeshFilter>()?.sharedMesh;
                        if (mesh != null) for (var sub = 0; sub < mesh.subMeshCount; sub++) cost.triangles[i] += (long)mesh.GetIndexCount(sub) / 3;
                    }
                }
                result.groups.Add(cost);
            }
            return JsonUtility.ToJson(result);
        }
        private static string SetLodLevel(string payload)
        {
            var level = JsonUtility.FromJson<LodLevelPayload>(payload).level;
            if (level < -1 || level > 2) throw new ArgumentOutOfRangeException("level");
            foreach (var group in UnityEngine.Object.FindObjectsByType<LODGroup>(FindObjectsSortMode.None)) group.ForceLOD(level);
            return InspectLods();
        }

        [Serializable] private sealed class TestPath { public string result_path; }
        private static string RunPlayModeTests()
        {
            if (EditorApplication.isPlaying || EditorApplication.isCompiling || SessionState.GetBool("Codex.PlayModeTests", false)) throw new InvalidOperationException("Stop Play Mode and finish any active test run first.");
            var path = Path.Combine(Root, "test-results", "quality-playmode.xml");
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            SessionState.SetBool("Codex.PlayModeTests", true);
            var api = ScriptableObject.CreateInstance<TestRunnerApi>();
            api.RegisterCallbacks(new TestResults(path));
            api.Execute(new ExecutionSettings(new Filter { testMode = TestMode.PlayMode }));
            return JsonUtility.ToJson(new TestPath { result_path = path });
        }
        private static string ResetFailedTestRun()
        {
            if (EditorApplication.isPlaying || EditorApplication.isCompiling) throw new InvalidOperationException("Cannot reset a running Editor session.");
            SessionState.SetBool("Codex.PlayModeTests", false);
            return "{}";
        }

        private sealed class TestResults : IErrorCallbacks
        {
            private readonly string path;
            public TestResults(string value) { path = value; }
            public void RunFinished(ITestResultAdaptor result) { TestRunnerApi.SaveResultToFile(result, path); if (path.EndsWith("quality-playmode.xml")) SessionState.SetBool("Codex.PlayModeTests", false); }
            public void RunStarted(ITestAdaptor test) { }
            public void TestStarted(ITestAdaptor test) { }
            public void TestFinished(ITestResultAdaptor result) { }
            public void OnError(string message) { SessionState.SetBool("Codex.PlayModeTests", false); }
        }

        private static string SafeName(string input) { foreach (var character in Path.GetInvalidFileNameChars()) input = input.Replace(character, '-'); return input.Replace(' ', '-'); }
        private static void Write(string id, string result) { WriteResponse(id, new Response { ok = true, result = result }); }
        private static void WriteError(string id, string error) { WriteResponse(id, new Response { ok = false, error = error }); }
        private static void WriteResponse(string id, Response response)
        {
            Directory.CreateDirectory(Responses); var temporary = Path.Combine(Responses, id + ".tmp"); var target = Path.Combine(Responses, id + ".json");
            File.WriteAllText(temporary, JsonUtility.ToJson(response)); if (File.Exists(target)) File.Delete(target); File.Move(temporary, target);
        }
    }
}

