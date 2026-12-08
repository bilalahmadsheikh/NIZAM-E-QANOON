using System;
using System.IO;
using System.Collections;
using System.Collections.Generic;
using System.Text;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Persists the Unity-side execution trail independently of the Python service.
    public sealed class CourtroomRuntimeMonitor : MonoBehaviour
    {
        [Serializable]
        private sealed class MonitorEntry
        {
            public string timestamp;
            public string runId;
            public int sequence;
            public string eventName;
            public string logType;
            public string message;
            public string stackTrace;
            public string courtroomEventType;
            public string speakerId;
            public string animation;
            public string camera;
        }

        private static readonly object WriteLock = new object();
        private string path;
        private string runId;
        private int sequence;
        private bool stopped;

        public string LogPath => path;
        private bool samplingPerformance;

        [Serializable]
        private sealed class PerformanceSample
        {
            public bool editor;
            public string cpu;
            public string gpu;
            public int width;
            public int height;
            public int frames;
            public float seconds;
            public float averageFps;
            public float p95FrameMs;
            public float p99FrameMs;
            public float worstFrameMs;
            public long allocatedMemoryBytes;
        }

        public string SamplePerformance()
        {
            if (samplingPerformance) throw new InvalidOperationException("A performance sample is already running.");
            var output = Path.ChangeExtension(path, "performance-" + DateTime.UtcNow.ToString("HHmmss") + ".json");
            StartCoroutine(CollectPerformance(output));
            return output;
        }

        private IEnumerator CollectPerformance(string output)
        {
            samplingPerformance = true;
            var frames = new List<float>();
            var began = Time.realtimeSinceStartup;
            while (Time.realtimeSinceStartup - began < 30f)
            {
                yield return null;
                frames.Add(Time.unscaledDeltaTime * 1000f);
            }
            var seconds = Time.realtimeSinceStartup - began;
            frames.Sort();
            var sample = new PerformanceSample
            {
                editor = Application.isEditor, cpu = SystemInfo.processorType, gpu = SystemInfo.graphicsDeviceName,
                width = Screen.width, height = Screen.height, frames = frames.Count, seconds = seconds,
                averageFps = frames.Count / seconds,
                p95FrameMs = frames[Mathf.Clamp(Mathf.CeilToInt(frames.Count * .95f) - 1, 0, frames.Count - 1)],
                p99FrameMs = frames[Mathf.Clamp(Mathf.CeilToInt(frames.Count * .99f) - 1, 0, frames.Count - 1)],
                worstFrameMs = frames[frames.Count - 1],
                allocatedMemoryBytes = UnityEngine.Profiling.Profiler.GetTotalAllocatedMemoryLong()
            };
            File.WriteAllText(output, JsonUtility.ToJson(sample, true));
            samplingPerformance = false;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void StartForPlaySession()
        {
            if (FindFirstObjectByType<CourtroomRuntimeMonitor>() != null) return;
            var monitor = new GameObject("Courtroom Runtime Monitor").AddComponent<CourtroomRuntimeMonitor>();
            DontDestroyOnLoad(monitor.gameObject);
        }

        private void Awake()
        {
            runId = DateTime.UtcNow.ToString("yyyyMMddTHHmmssZ") + "-" + Guid.NewGuid().ToString("N").Substring(0, 8);
            var directory = Path.Combine(Application.persistentDataPath, "courtroom-monitor");
            Directory.CreateDirectory(directory);
            path = Path.Combine(directory, "unity-" + runId + ".jsonl");
            Application.logMessageReceivedThreaded += CaptureUnityLog;
            Write("unity.session.started", "Unity Play session started.");
            Debug.Log("Courtroom monitor recording to " + path);
            if (!Application.isEditor && Array.IndexOf(Environment.GetCommandLineArgs(), "-courtroom-profile") >= 0) StartCoroutine(ProfileStandalone());
        }

        private IEnumerator ProfileStandalone()
        {
            yield return new WaitForSecondsRealtime(5f);
            var begin = GameObject.Find("Courtroom UI/Case File Home/Continue Case");
            if (begin == null) { Debug.LogError("Profile could not find the hearing start button."); Application.Quit(1); yield break; }
            begin.GetComponent<UnityEngine.UI.Button>().onClick.Invoke();
            yield return new WaitForSecondsRealtime(15f);
            ScreenCapture.CaptureScreenshot(Path.ChangeExtension(path, ".png"));
            yield return new WaitForSecondsRealtime(2f);
            var output = SamplePerformance();
            while (samplingPerformance) yield return null;
            Debug.Log("Standalone performance sample saved to " + output);
            Application.Quit();
        }

        private void OnApplicationQuit() => Stop();

        private void OnDestroy() => Stop();

        public void RecordEvent(CourtroomEvent courtroomEvent)
        {
            if (courtroomEvent == null) return;
            Write(
                "courtroom.event",
                courtroomEvent.text,
                courtroomEvent.type.ToString(),
                courtroomEvent.speakerId,
                courtroomEvent.animation.ToString(),
                courtroomEvent.camera.ToString()
            );
        }

        public static void RecordCourtroomEvent(CourtroomEvent courtroomEvent)
        {
            var monitor = FindFirstObjectByType<CourtroomRuntimeMonitor>();
            if (monitor != null) monitor.RecordEvent(courtroomEvent);
        }

        private void CaptureUnityLog(string condition, string stackTrace, LogType type)
        {
            Write("unity.console", condition, logType: type.ToString(), stackTrace: stackTrace);
        }

        private void Stop()
        {
            if (stopped) return;
            stopped = true;
            Write("unity.session.stopped", "Unity Play session stopped.");
            Application.logMessageReceivedThreaded -= CaptureUnityLog;
        }

        private void Write(
            string eventName,
            string message,
            string courtroomEventType = null,
            string speakerId = null,
            string animation = null,
            string camera = null,
            string logType = null,
            string stackTrace = null)
        {
            if (string.IsNullOrEmpty(path)) return;
            lock (WriteLock)
            {
                var entry = new MonitorEntry
                {
                    timestamp = DateTime.UtcNow.ToString("O"),
                    runId = runId,
                    sequence = ++sequence,
                    eventName = eventName,
                    logType = logType,
                    message = message,
                    stackTrace = stackTrace,
                    courtroomEventType = courtroomEventType,
                    speakerId = speakerId,
                    animation = animation,
                    camera = camera,
                };
                File.AppendAllText(path, JsonUtility.ToJson(entry) + Environment.NewLine, Encoding.UTF8);
            }
        }
    }
}
