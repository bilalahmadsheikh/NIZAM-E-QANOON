// Drives a built player from files, for visual QA without the mouse or the editor (D-410). Off unless the player is
// started with  -nq-automation <folder> ; then it reads one request at a time from <folder>/requests and writes the
// answer to <folder>/responses. Commands are allowlisted, as in the editor's CodexUnityBridge: ui, click, set_input,
// capture, wait_idle, camera, frame, skip, directing, hud, navprobe. Frames are captured from the game's own back buffer, so the window may sit behind others.
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomAutomation : MonoBehaviour
    {
        [Serializable] private sealed class Request { public string id; public string command; public string path; public string text; public string name; }
        [Serializable] private sealed class Response { public string id; public bool ok; public string error; public string result; }
        [Serializable] private sealed class UiState { public List<UiItem> buttons = new List<UiItem>(); public List<UiItem> inputs = new List<UiItem>(); public List<UiItem> texts = new List<UiItem>(); }
        [Serializable] private sealed class UiItem { public string path; public string text; public bool interactable; }

        private string requests, responses, captures;
        private bool busy;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Install()
        {
            var args = Environment.GetCommandLineArgs();
            var index = Array.IndexOf(args, "-nq-automation");
            if (index < 0 || index + 1 >= args.Length) return;
            var host = new GameObject("Courtroom Automation"); DontDestroyOnLoad(host);
            host.AddComponent<CourtroomAutomation>().Open(args[index + 1]);
        }

        private void Open(string folder)
        {
            requests = Path.Combine(folder, "requests"); responses = Path.Combine(folder, "responses"); captures = Path.Combine(folder, "captures");
            Directory.CreateDirectory(requests); Directory.CreateDirectory(responses); Directory.CreateDirectory(captures);
            Application.runInBackground = true;
            Debug.Log("Courtroom automation reading " + requests);
        }

        private void Update()
        {
            if (busy || requests == null) return;
            var files = Directory.GetFiles(requests, "*.json");
            if (files.Length == 0) return;
            Array.Sort(files, StringComparer.Ordinal);
            var file = files[0]; Request request;
            try { request = JsonUtility.FromJson<Request>(File.ReadAllText(file)); File.Delete(file); }
            catch (IOException) { return; } // still being written; read it next frame
            StartCoroutine(Execute(request ?? new Request { id = Path.GetFileNameWithoutExtension(file) }));
        }

        private IEnumerator Execute(Request request)
        {
            busy = true;
            var response = new Response { id = request.id, ok = true };
            string capturePath = null;
            try
            {
                switch (request.command)
                {
                    case "ui": response.result = JsonUtility.ToJson(ReadUi()); break;
                    case "click": Click(request.path); response.result = request.path; break;
                    case "set_input": SetInput(request.path, request.text); response.result = request.path; break;
                    case "capture":
                        var name = string.IsNullOrWhiteSpace(request.name) ? request.id : request.name;
                        if (name.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0) throw new ArgumentException("capture name must be a plain file name");
                        capturePath = Path.Combine(captures, name + ".png");
                        if (File.Exists(capturePath)) File.Delete(capturePath);
                        ScreenCapture.CaptureScreenshot(capturePath);
                        break;
                    case "wait_idle": break;
                    case "camera": // text: a CourtroomCameraTarget name; name: how many alternate views to step through
                        var cameras = FindFirstObjectByType<CourtroomCameraController>();
                        if (cameras == null || !Enum.TryParse<CourtroomCameraTarget>(request.text, out var cameraTarget)) throw new ArgumentException("camera target unknown: " + request.text);
                        cameras.SnapFocus(cameraTarget);
                        for (var step = int.TryParse(request.name, out var steps) ? steps : 0; step > 0; step--) cameras.CycleView();
                        response.result = cameras.CurrentViewLabel;
                        break;
                    case "frame": // text: "px,py,pz;lx,ly,lz" - a camera position and the point it looks at
                        var parts = (request.text ?? string.Empty).Split(';');
                        if (parts.Length != 2) throw new ArgumentException("frame needs px,py,pz;lx,ly,lz");
                        FindFirstObjectByType<CourtroomCameraController>().Frame(string.IsNullOrWhiteSpace(request.name) ? "Trial frame" : request.name, Vector(parts[0]), Vector(parts[1]), false);
                        response.result = request.text; break;
                    case "hud": // text: on | off - hide the interface to judge a camera framing
                        foreach (var canvas in FindObjectsByType<Canvas>(FindObjectsSortMode.None)) if (canvas.isRootCanvas) canvas.enabled = request.text != "off";
                        response.result = request.text; break;
                    case "navprobe": response.result = NavProbe(); break;
                    case "skip": FindFirstObjectByType<CourtroomTrialController>()?.SkipBeat(); break;
                    case "directing": response.result = (FindFirstObjectByType<CourtroomTrialController>()?.IsDirecting ?? false) ? "true" : "false"; break;
                    default: throw new ArgumentException("unknown command: " + request.command);
                }
            }
            catch (Exception exception) { response.ok = false; response.error = exception.Message; }
            if (capturePath != null && response.ok)
            {
                var deadline = Time.realtimeSinceStartup + 10f;
                while (!File.Exists(capturePath) && Time.realtimeSinceStartup < deadline) yield return null;
                yield return new WaitForSecondsRealtime(.2f); // the file is written at the end of a frame; let it close
                response.ok = File.Exists(capturePath); response.result = capturePath; if (!response.ok) response.error = "capture was not written";
            }
            else yield return null;
            var target = Path.Combine(responses, request.id + ".json");
            File.WriteAllText(target + ".tmp", JsonUtility.ToJson(response));
            if (File.Exists(target)) File.Delete(target);
            File.Move(target + ".tmp", target);
            busy = false;
        }

        // Which courtroom marks lie on the walkable surface, and which carved furniture covers each one that does not.
        private static string NavProbe()
        {
            var lines = new List<string>(); var obstacles = FindObjectsByType<UnityEngine.AI.NavMeshObstacle>(FindObjectsSortMode.None);
            lines.Add("obstacles: " + obstacles.Length);
            foreach (var obstacle in obstacles) lines.Add($"obstacle {obstacle.name} active={obstacle.isActiveAndEnabled} c{obstacle.transform.TransformPoint(obstacle.center):F2} s{obstacle.transform.TransformVector(obstacle.size):F2}");
            foreach (var marker in FindObjectsByType<Transform>(FindObjectsSortMode.None))
            {
                if (!marker.name.StartsWith("Position ", StringComparison.Ordinal) && !Enum.TryParse<CourtroomPositionId>(marker.name, out _)) continue;
                var onMesh = UnityEngine.AI.NavMesh.SamplePosition(marker.position, out var hit, 3f, UnityEngine.AI.NavMesh.AllAreas);
                var covering = new List<string>();
                foreach (var obstacle in obstacles)
                {
                    var centre = obstacle.transform.TransformPoint(obstacle.center); var size = Vector3.Scale(obstacle.size, obstacle.transform.lossyScale);
                    if (Mathf.Abs(marker.position.x - centre.x) <= Mathf.Abs(size.x) / 2f && Mathf.Abs(marker.position.z - centre.z) <= Mathf.Abs(size.z) / 2f) covering.Add(obstacle.name + " " + size.ToString("F1"));
                }
                var route = "";
                var entrance = GameObject.Find(nameof(CourtroomPositionId.CourtEntrance));
                if (onMesh && entrance != null && UnityEngine.AI.NavMesh.SamplePosition(entrance.transform.position, out var from, 3f, UnityEngine.AI.NavMesh.AllAreas))
                {
                    var path = new UnityEngine.AI.NavMeshPath(); UnityEngine.AI.NavMesh.CalculatePath(from.position, hit.position, UnityEngine.AI.NavMesh.AllAreas, path);
                    var end = path.corners.Length > 0 ? path.corners[path.corners.Length - 1] : from.position;
                    var near = new List<string>();
                    foreach (var obstacle in obstacles) { var c = obstacle.transform.TransformPoint(obstacle.center); var s = obstacle.transform.TransformVector(obstacle.size); if (Mathf.Abs(end.x - c.x) <= Mathf.Abs(s.x) / 2f + .5f && Mathf.Abs(end.z - c.z) <= Mathf.Abs(s.z) / 2f + .5f) near.Add(obstacle.name + " c" + c.ToString("F1") + " s" + s.ToString("F1")); }
                    route = $" route={path.status} ends {end:F2} near: {string.Join(", ", near)}";
                }
                lines.Add($"{marker.name} {marker.position:F2} onMesh={onMesh} {(onMesh ? hit.position.ToString("F2") : "")}{route}");
            }
            return string.Join("\n", lines);
        }

        private static Vector3 Vector(string value)
        {
            var axes = value.Split(',');
            if (axes.Length != 3) throw new ArgumentException("a vector needs three numbers: " + value);
            return new Vector3(float.Parse(axes[0], System.Globalization.CultureInfo.InvariantCulture), float.Parse(axes[1], System.Globalization.CultureInfo.InvariantCulture), float.Parse(axes[2], System.Globalization.CultureInfo.InvariantCulture));
        }

        private static UiState ReadUi()
        {
            var state = new UiState();
            foreach (var button in FindObjectsByType<Button>(FindObjectsSortMode.None))
                if (button.gameObject.activeInHierarchy) state.buttons.Add(new UiItem { path = PathOf(button.transform), text = button.GetComponentInChildren<TMP_Text>()?.text ?? button.name, interactable = button.interactable });
            foreach (var input in FindObjectsByType<TMP_InputField>(FindObjectsSortMode.None))
                if (input.gameObject.activeInHierarchy) state.inputs.Add(new UiItem { path = PathOf(input.transform), text = input.text, interactable = input.interactable });
            foreach (var text in FindObjectsByType<TMP_Text>(FindObjectsSortMode.None))
                if (text.gameObject.activeInHierarchy && !string.IsNullOrWhiteSpace(text.text) && text.GetComponentInParent<Button>() == null) state.texts.Add(new UiItem { path = PathOf(text.transform), text = text.text });
            return state;
        }

        private static void Click(string path)
        {
            var button = Find<Button>(path);
            if (button == null || !button.gameObject.activeInHierarchy || !button.interactable) throw new InvalidOperationException("no visible, enabled button at " + path);
            button.onClick.Invoke();
        }

        private static void SetInput(string path, string text)
        {
            var input = Find<TMP_InputField>(path);
            if (input == null || !input.gameObject.activeInHierarchy || !input.interactable) throw new InvalidOperationException("no visible, enabled input at " + path);
            input.text = text ?? string.Empty; input.onValueChanged.Invoke(input.text);
        }

        private static T Find<T>(string path) where T : Component
        {
            if (string.IsNullOrWhiteSpace(path)) return null;
            foreach (var item in FindObjectsByType<T>(FindObjectsSortMode.None)) if (PathOf(item.transform) == path) return item;
            return null;
        }

        private static string PathOf(Transform transform)
        {
            var path = transform.name;
            while (transform.parent != null) { transform = transform.parent; path = transform.name + "/" + path; }
            return path;
        }
    }
}
