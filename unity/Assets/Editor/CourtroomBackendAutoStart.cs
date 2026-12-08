#if UNITY_EDITOR
using System;
using System.Diagnostics;
using System.IO;
using System.Net.Http;
using System.Text;
using System.Threading.Tasks;
using UnityEditor;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace NizamEQanoon.Unity.Editor
{
    /// <summary>
    /// Starts the simulation/service backend automatically when entering Play mode, if nothing is
    /// already listening on it. Never touches an already-running instance (someone may be running it
    /// deliberately in a specific mode) - it only fills the gap when the backend was simply forgotten.
    ///
    /// Also warms the local Piper TTS voices and the faster-whisper STT model right away. The judge's
    /// opening "All rise" line is the backend process's first-ever TTS call, and a cold Piper model
    /// load measured 20.95s on this machine (Assets/Scripts/CourtroomOpeningSequence.cs only waits
    /// 10s before giving up and moving on); the first real microphone question likewise pays an
    /// ~18.5s cold Whisper load. Without a warm-up both land on whichever real interaction happens
    /// first, which is exactly the state a demo starts from.
    /// </summary>
    [InitializeOnLoad]
    public static class CourtroomBackendAutoStart
    {
        private const string BaseUrl = "http://127.0.0.1:8100";
        // Every distinct Piper model VoiceConfig.json maps a character to; ryan-medium covers both
        // defence_01 and witness_01, so it only needs to be warmed once.
        private static readonly (string CharacterId, string Voice)[] VoicesToWarm =
        {
            ("judge_01", "en_US-lessac-medium"),
            ("witness_01", "en_US-ryan-medium"),
            ("prosecutor_01", "en_US-amy-medium"),
        };
        private static readonly HttpClient WarmClient = new HttpClient { Timeout = TimeSpan.FromSeconds(40) };

        static CourtroomBackendAutoStart()
        {
            EditorApplication.playModeStateChanged += OnPlayModeStateChanged;
        }

        private static void OnPlayModeStateChanged(PlayModeStateChange state)
        {
            if (Application.isBatchMode) return; // Test services are managed by the test operator.
            // The voice warm-up needs real wall-clock time to run (first-load Piper synthesis can take
            // 20+ seconds). ExitingEditMode fires just before Unity tears down and reloads the whole
            // AppDomain for Play mode, so a fire-and-forget task started there is destroyed mid-flight
            // before it can do anything - it must be started after the reload, on EnteredPlayMode.
            if (state == PlayModeStateChange.EnteredPlayMode)
            {
                _ = WarmVoicesAsync();
                return;
            }
            if (state != PlayModeStateChange.ExitingEditMode) return;
            if (IsBackendHealthy())
            {
                Debug.Log("Courtroom backend already running at 127.0.0.1:8100; not starting another instance.");
                return;
            }

            var simulationRoot = Path.GetFullPath(Path.Combine(Application.dataPath, "../../simulation"));
            if (!Directory.Exists(simulationRoot))
            {
                Debug.LogWarning($"Courtroom backend auto-start skipped: expected simulation directory at {simulationRoot} was not found. Start it manually.");
                return;
            }
            try
            {
                var startInfo = new ProcessStartInfo
                {
                    // The root backend venv is a different application and may lack Piper/Whisper.
                    FileName = Environment.GetEnvironmentVariable("NQ_UNITY_PYTHON") ?? "python",
                    Arguments = "-m uvicorn service.app.main:app --host 127.0.0.1 --port 8100",
                    WorkingDirectory = simulationRoot,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                };
                // A prior shell may have exported NQ_LLM_MODE=scripted for a demo/test run; do not
                // inherit that here, so this instance reads service/.env (normally NQ_LLM_MODE=google)
                // instead of silently launching a scripted-only backend for what should be a live session.
                startInfo.EnvironmentVariables.Remove("NQ_LLM_MODE");
                Process.Start(startInfo);
                Debug.Log("Courtroom backend launch requested using the project Python environment. The hearing shows Retry if startup fails.");
            }
            catch (Exception exc)
            {
                Debug.LogWarning($"Courtroom backend auto-start failed ({exc.Message}). Start it manually: cd simulation && python -m uvicorn service.app.main:app --host 127.0.0.1 --port 8100");
            }
        }

        private static bool IsBackendHealthy()
        {
            try
            {
                using var client = new HttpClient { Timeout = TimeSpan.FromMilliseconds(600) };
                using var response = client.GetAsync(BaseUrl + "/health").GetAwaiter().GetResult();
                return response.IsSuccessStatusCode;
            }
            catch
            {
                return false;
            }
        }

        private static async Task WarmVoicesAsync()
        {
            // Give a just-started uvicorn process a moment to bind before the first request.
            await Task.Delay(1500);
            bool voiceEnabled;
            try
            {
                using var readyResponse = await WarmClient.GetAsync(BaseUrl + "/voice/ready");
                voiceEnabled = readyResponse.IsSuccessStatusCode
                    && (await readyResponse.Content.ReadAsStringAsync()).Contains("\"enabled\":true");
            }
            catch (Exception exc)
            {
                Debug.LogWarning($"Courtroom voice warm-up skipped: could not reach /voice/ready ({exc.Message}).");
                return;
            }
            if (!voiceEnabled) return;

            foreach (var (characterId, voice) in VoicesToWarm)
            {
                try
                {
                    // A bare "." produces no phonemes and fails Piper synthesis outright ("no speech
                    // audio generated") - this needs real words to actually force the model to load.
                    var payload = $"{{\"text\":\"Ready.\",\"characterId\":\"{characterId}\",\"voice\":\"{voice}\",\"language\":\"en-PK\"}}";
                    using var content = new StringContent(payload, Encoding.UTF8, "application/json");
                    var stopwatch = Stopwatch.StartNew();
                    using var response = await WarmClient.PostAsync(BaseUrl + "/voice/tts", content);
                    stopwatch.Stop();
                    if (response.IsSuccessStatusCode)
                        Debug.Log($"Courtroom voice warm-up: {voice} loaded in {stopwatch.Elapsed.TotalSeconds:F1}s.");
                    else
                        Debug.LogWarning($"Courtroom voice warm-up: {voice} returned {(int)response.StatusCode}.");
                }
                catch (Exception exc)
                {
                    Debug.LogWarning($"Courtroom voice warm-up failed for {voice}: {exc.Message}.");
                }
            }

            await WarmSttAsync();
        }

        private static async Task WarmSttAsync()
        {
            try
            {
                // faster-whisper is also cold on its first request (measured ~18.5s on this machine).
                // A short silent WAV forces the same model load without needing real speech - the
                // service loads the model before it decides there is nothing to transcribe, so a
                // "no speech" (422) result here still means the warm-up did its job.
                var wav = BuildSilentWav(seconds: 1, sampleRate: 16000);
                using var content = new ByteArrayContent(wav);
                content.Headers.ContentType = new System.Net.Http.Headers.MediaTypeHeaderValue("audio/wav");
                var stopwatch = Stopwatch.StartNew();
                using var response = await WarmClient.PostAsync(BaseUrl + "/voice/stt", content);
                stopwatch.Stop();
                if (response.IsSuccessStatusCode || response.StatusCode == System.Net.HttpStatusCode.UnprocessableEntity)
                    Debug.Log($"Courtroom voice warm-up: speech recognition loaded in {stopwatch.Elapsed.TotalSeconds:F1}s.");
                else
                    Debug.LogWarning($"Courtroom voice warm-up: speech recognition returned {(int)response.StatusCode}.");
            }
            catch (Exception exc)
            {
                Debug.LogWarning($"Courtroom voice warm-up failed for speech recognition: {exc.Message}.");
            }
        }

        private static byte[] BuildSilentWav(int seconds, int sampleRate)
        {
            const short bitsPerSample = 16;
            const short channels = 1;
            var dataSize = seconds * sampleRate * channels * (bitsPerSample / 8);
            using var stream = new MemoryStream();
            using var writer = new BinaryWriter(stream);
            writer.Write(Encoding.ASCII.GetBytes("RIFF"));
            writer.Write(36 + dataSize);
            writer.Write(Encoding.ASCII.GetBytes("WAVE"));
            writer.Write(Encoding.ASCII.GetBytes("fmt "));
            writer.Write(16);
            writer.Write((short)1); // PCM
            writer.Write(channels);
            writer.Write(sampleRate);
            writer.Write(sampleRate * channels * (bitsPerSample / 8));
            writer.Write((short)(channels * (bitsPerSample / 8)));
            writer.Write(bitsPerSample);
            writer.Write(Encoding.ASCII.GetBytes("data"));
            writer.Write(dataSize);
            writer.Write(new byte[dataSize]); // silence
            writer.Flush();
            return stream.ToArray();
        }
    }
}
#endif
