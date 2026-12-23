using System;
using System.Collections;
using System.Diagnostics;
using System.Linq;
using System.Collections.Generic;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Voice is deliberately an input/output adapter: simulation remains the single turn authority.
    public sealed class CourtroomVoiceController : MonoBehaviour, ISpeechAnimationController
    {
        private CourtroomSimulation simulation;
        private CourtroomEventDispatcher dispatcher;
        private CourtroomPresentation presentation;
        private CourtroomAnimationController animations;
        private VoiceConfig config;
        private CourtroomAudioManager audioManager;
        private ISpeechToTextService stt;
        private ITextToSpeechService tts;
        private Func<bool> canCaptureText;
        private AudioClip recording;
        private AudioClip activeSpeechClip;
        private string microphone;
        private int recordedSamples;
        private float recordingStartedAt;
        private int transcriptionRequest;
        private readonly Queue<CourtroomEvent> npcSpeechQueue = new Queue<CourtroomEvent>();
        private readonly Stopwatch interactionStopwatch = new Stopwatch();
        public bool IsRecording { get; private set; }
        public bool IsNpcSpeaking { get; private set; }
        public bool IsSpeechRecognitionConfigured => stt != null;
        public string Transcript { get; private set; }
        public long SttMilliseconds { get; private set; }
        public long TtsMilliseconds { get; private set; }
        public long TotalVoiceMilliseconds { get; private set; }
        public bool IsPlayerTurn => (canCaptureText?.Invoke() ?? (simulation != null && simulation.CanSubmit)) && !IsNpcSpeaking;
        public string DevelopmentDiagnostics => $"Mic: {(IsRecording ? "recording" : "idle")} | Turn: {(IsPlayerTurn ? "PLAYER" : "NPC/WAIT")} | Transcript: {(string.IsNullOrWhiteSpace(Transcript) ? "none" : Transcript)}\nSTT: {SttMilliseconds} ms | Backend: {simulation?.LastBackendMilliseconds ?? 0} ms | TTS: {TtsMilliseconds} ms | Total: {TotalVoiceMilliseconds} ms | {Diagnostics}";
        public string Diagnostics { get; private set; } = "Voice: loading configuration";

        public void Initialize(CourtroomSimulation value, CourtroomEventDispatcher eventDispatcher, CourtroomPresentation ui, CourtroomAnimationController animation, CourtroomAudioManager audioManager, Func<bool> trialCanCaptureText = null)
        {
            simulation = value; dispatcher = eventDispatcher; presentation = ui; animations = animation; canCaptureText = trialCanCaptureText; config = CourtroomVoiceConfig.Load();
            this.audioManager = audioManager; stt = string.IsNullOrWhiteSpace(config.sttUrl) ? null : new HttpSpeechToTextService(config.sttUrl, config.sttModel, config.timeoutSeconds); tts = string.IsNullOrWhiteSpace(config.ttsUrl) ? null : new HttpTextToSpeechService(config.ttsUrl, config.ttsModel, config.timeoutSeconds);
            Diagnostics = $"Voice: STT {(string.IsNullOrWhiteSpace(config.sttUrl) ? "off" : "configured")}, TTS {(string.IsNullOrWhiteSpace(config.ttsUrl) ? "off" : "configured")}, {config.language}";
            dispatcher.Dispatched += OnCourtroomEvent;
        }

        private void OnDestroy() { if (dispatcher != null) dispatcher.Dispatched -= OnCourtroomEvent; ReleaseRecording(); StopNpcSpeech(); }

        private void OnDisable() { transcriptionRequest++; ReleaseRecording(); StopNpcSpeech(); VoiceStateChanged?.Invoke(); }

        // Disable and destroy must both abandon in-flight court speech. The audio channel lives on the
        // shared CourtroomAudioManager, so a coroutine stopped by deactivation would otherwise leave it
        // playing with IsNpcSpeaking stuck true, permanently blocking the player's turn on re-enable.
        private void StopNpcSpeech()
        {
            npcSpeechQueue.Clear();
            ReleaseSpeechClip();
            IsNpcSpeaking = false;
            if (interactionStopwatch.IsRunning) interactionStopwatch.Stop();
        }

        private void Update()
        {
            if (!IsRecording) return;
            if (!IsPlayerTurn)
            {
                ReleaseRecording();
                presentation?.SetVoiceStatus("Recording cancelled because the court's turn changed.");
                VoiceStateChanged?.Invoke();
                return;
            }
            if (!string.IsNullOrEmpty(microphone)) ObserveRecording(Microphone.GetPosition(microphone), Microphone.IsRecording(microphone), Time.realtimeSinceStartup - recordingStartedAt);
        }

        private void ObserveRecording(int position, bool deviceRecording, float elapsed)
        {
            recordedSamples = Mathf.Max(recordedSamples, position);
            if (deviceRecording || recording == null) return;
            if (recordedSamples > 0 || elapsed >= recording.length)
                EndRecording(recordedSamples > 0 && elapsed >= recording.length ? recording.samples : recordedSamples);
        }

        public event Action VoiceStateChanged;
        public void ToggleRecording() { if (IsRecording) EndRecording(); else BeginRecording(); }

        private void BeginRecording() { StartCoroutine(BeginRecordingWhenPermitted()); }
        private IEnumerator BeginRecordingWhenPermitted()
        {
            yield return null;
            if (!isActiveAndEnabled || IsRecording) yield break;
            if (!IsPlayerTurn) { presentation.SetVoiceStatus("Select Ask witness question or Submit closing before using voice input."); yield break; }
            if (stt == null) { presentation.SetVoiceStatus("Speech recognition is not configured. Type your submission instead."); yield break; }
#if UNITY_ANDROID || UNITY_IOS || UNITY_WEBGL
            if (!Application.HasUserAuthorization(UserAuthorization.Microphone))
            {
                yield return Application.RequestUserAuthorization(UserAuthorization.Microphone);
                if (!Application.HasUserAuthorization(UserAuthorization.Microphone)) { presentation.SetVoiceStatus("Microphone permission was not granted. You can type your response instead."); yield break; }
            }
#endif
            if (!isActiveAndEnabled || IsRecording || !IsPlayerTurn) yield break;
            var devices = Microphone.devices;
            if (devices == null || devices.Length == 0) { presentation.SetVoiceStatus("No microphone was found. Check microphone permission, then try again."); yield break; }
            microphone = devices[0];
            // Microphone.Start throws if the chosen device vanished between the devices query and here.
            try { recording = Microphone.Start(microphone, false, config.recordingSeconds, 16000); }
            catch (Exception exception) { recording = null; Diagnostics = $"Microphone.Start failed: {exception.Message}"; }
            IsRecording = recording != null;
            if (!IsRecording) microphone = null;
            recordedSamples = 0; recordingStartedAt = Time.realtimeSinceStartup;
            interactionStopwatch.Reset(); interactionStopwatch.Start();
            presentation.SetVoiceStatus(IsRecording ? "Recording… tap Stop to transcribe." : "Could not start the microphone. Check permission and try again.");
            VoiceStateChanged?.Invoke();
        }

        private void ReleaseRecording()
        {
            if (IsRecording && !string.IsNullOrEmpty(microphone)) Microphone.End(microphone);
            IsRecording = false;
            microphone = null;
            recordedSamples = 0;
            if (recording != null) Destroy(recording);
            recording = null;
        }

        private void EndRecording(int samples = -1)
        {
            byte[] wav = null;
            try
            {
                if (samples < 0)
                {
                    samples = Mathf.Max(recordedSamples, Microphone.GetPosition(microphone));
                    if (samples > 0 && recording != null && Time.realtimeSinceStartup - recordingStartedAt >= recording.length && !Microphone.IsRecording(microphone)) samples = recording.samples;
                }
                if (!string.IsNullOrEmpty(microphone)) Microphone.End(microphone);
                IsRecording = false;
                if (recording != null && samples >= 16000) wav = ToWav(recording, samples);
            }
            finally { ReleaseRecording(); VoiceStateChanged?.Invoke(); }
            if (wav == null) { presentation.SetVoiceStatus("That recording was too short. Hold for at least one second and try again."); return; }
            presentation.SetVoiceStatus("Transcribing your submission?"); StartCoroutine(Transcribe(wav));
        }

        private IEnumerator Transcribe(byte[] wav)
        {
            var request = ++transcriptionRequest; var draftRevision = presentation.DraftRevision;
            var stopwatch = Stopwatch.StartNew();
            string transcript = null; string error = null; yield return stt.Transcribe(wav, value => transcript = value, value => error = value); stopwatch.Stop(); SttMilliseconds = stopwatch.ElapsedMilliseconds;
            if (request != transcriptionRequest || presentation.DraftRevision != draftRevision || !IsPlayerTurn) { Diagnostics = "Late transcript ignored because the draft or turn changed."; yield break; }
            if (!string.IsNullOrWhiteSpace(error)) { Diagnostics = $"STT error after {SttMilliseconds} ms: {error}"; presentation.SetVoiceStatus(error == "empty transcript" ? "No speech was detected. You can type your response or try Speak again." : "Speech recognition could not reach the service. You can type your response and retry later."); yield break; }
            if (string.IsNullOrWhiteSpace(transcript)) { presentation.SetVoiceStatus("No clear speech was detected. Please try again or type your response."); yield break; }
            Transcript = transcript; Diagnostics = $"STT {SttMilliseconds} ms"; presentation.SetPlayerTranscript(transcript);
        }

        private void OnCourtroomEvent(CourtroomEvent courtroomEvent)
        {
            // Objections and the player's own counsel are voiced too, each part in its own voice (D-411); so are the verdict,
            // the call of the witness and the court's notices, read by the narrator (D-412).
            if (!IsVoiced(courtroomEvent.type)) return;
            // A notice is voiced only when the court's own storyteller or clerk says it (the oath); exhibit details and the
            // hearing's feedback also arrive as notices and stay silent.
            if (courtroomEvent.type == CourtroomEventType.SystemNotice && courtroomEvent.speakerId != CourtroomCharacterIds.Narrator && courtroomEvent.speakerId != CourtroomCharacterIds.Clerk) return;
            Enqueue(courtroomEvent);
        }

        public static bool IsVoiced(CourtroomEventType type) => type == CourtroomEventType.CourtStart || type == CourtroomEventType.JudgeSpeak || type == CourtroomEventType.LawyerSpeak
            || type == CourtroomEventType.WitnessSpeak || type == CourtroomEventType.JudgeRuling || type == CourtroomEventType.CourtAdjourned || type == CourtroomEventType.Objection
            || type == CourtroomEventType.StudentSpeak || type == CourtroomEventType.Verdict || type == CourtroomEventType.WitnessCalled || type == CourtroomEventType.SystemNotice;

        /// <summary>Speak a line that is not a courtroom event, such as the prologue's narration or the clerk's call (D-412).</summary>
        public void SpeakLine(string speakerId, string text)
        {
            if (string.IsNullOrWhiteSpace(text)) return;
            Enqueue(new CourtroomEvent(CourtroomEventType.SystemNotice, speakerId, text, CourtroomCameraTarget.WideCourtroom, CourtroomAnimationAction.Speak));
        }

        private void Enqueue(CourtroomEvent courtroomEvent)
        {
            if (tts == null || !isActiveAndEnabled) return;
            npcSpeechQueue.Enqueue(courtroomEvent);
            if (!IsNpcSpeaking) StartCoroutine(SpeakQueued());
        }

        private IEnumerator SpeakQueued()
        {
            IsNpcSpeaking = true; VoiceStateChanged?.Invoke();
            while (isActiveAndEnabled && npcSpeechQueue.Count > 0) yield return Speak(npcSpeechQueue.Dequeue());
            IsNpcSpeaking = false; VoiceStateChanged?.Invoke();
        }

        private IEnumerator Speak(CourtroomEvent courtroomEvent)
        {
            var profile = config.characterVoices == null ? null : config.characterVoices.FirstOrDefault(x => x.characterId == courtroomEvent.speakerId);
            var speech = new SpeechRequest { characterId = courtroomEvent.speakerId, text = courtroomEvent.text, voice = profile == null ? courtroomEvent.speakerId : profile.voice, language = config.language };
            lineSkipped = false; StartSpeech(courtroomEvent.speakerId); var stopwatch = Stopwatch.StartNew(); string error = null;
            yield return tts.Speak(speech, value => activeSpeechClip = value, value => error = value); stopwatch.Stop(); TtsMilliseconds = stopwatch.ElapsedMilliseconds;
            if (!isActiveAndEnabled) { ReleaseSpeechClip(); yield break; }
            var clip = activeSpeechClip;
            if (lineSkipped) Diagnostics = "TTS line skipped"; // skipped while it was synthesised: never play it over the next line
            else if (string.IsNullOrWhiteSpace(error) && clip != null) { CurrentLine = courtroomEvent.text; audioManager.PlayVoice(clip, profile == null ? 1f : profile.pitch); while (audioManager.IsVoicePlaying) yield return null; CurrentLine = null; Diagnostics = $"TTS {TtsMilliseconds} ms"; }
            else { Diagnostics = $"TTS error after {TtsMilliseconds} ms: {error ?? "empty audio"}"; presentation.SetVoiceStatus("Court audio could not play. Check the Game view audio icon and Windows output device."); }
            if (interactionStopwatch.IsRunning) { interactionStopwatch.Stop(); TotalVoiceMilliseconds = interactionStopwatch.ElapsedMilliseconds; }
            ReleaseSpeechClip();
            StopSpeech(courtroomEvent.speakerId);
        }

        // The director's skip (D-410): stop the line now playing, or drop it if it is still being synthesised.
        private bool lineSkipped;
        public void SkipCurrentLine() { if (!IsNpcSpeaking) return; lineSkipped = true; audioManager?.StopVoice(); }
        /// <summary>Drop every queued line and stop the one playing (the prologue skipped, D-412).</summary>
        public void ClearQueue() { npcSpeechQueue.Clear(); SkipCurrentLine(); }
        /// <summary>The text whose audio is playing now, or null between lines (the prologue's card follows it).</summary>
        public string CurrentLine { get; private set; }

        private void ReleaseSpeechClip()
        {
            if (activeSpeechClip == null) return;
            audioManager?.StopVoice();
            Destroy(activeSpeechClip);
            activeSpeechClip = null;
        }

        public void StartSpeech(string characterId) => animations.Play(characterId, CourtroomAnimationAction.Speak);
        public void StopSpeech(string characterId) => animations.Play(characterId, CourtroomAnimationAction.Listen);

        // PCM16 little-endian WAV keeps the provider boundary simple and requires no SDK or client secret.
        private static byte[] ToWav(AudioClip clip, int samples)
        {
            var channels = clip.channels; var data = new float[samples * channels]; clip.GetData(data, 0); var bytes = new byte[44 + data.Length * 2];
            Array.Copy(System.Text.Encoding.ASCII.GetBytes("RIFF"), 0, bytes, 0, 4); BitConverter.GetBytes(bytes.Length - 8).CopyTo(bytes, 4); Array.Copy(System.Text.Encoding.ASCII.GetBytes("WAVEfmt "), 0, bytes, 8, 8); BitConverter.GetBytes(16).CopyTo(bytes, 16); BitConverter.GetBytes((short)1).CopyTo(bytes, 20); BitConverter.GetBytes((short)channels).CopyTo(bytes, 22); BitConverter.GetBytes(clip.frequency).CopyTo(bytes, 24); BitConverter.GetBytes(clip.frequency * channels * 2).CopyTo(bytes, 28); BitConverter.GetBytes((short)(channels * 2)).CopyTo(bytes, 32); BitConverter.GetBytes((short)16).CopyTo(bytes, 34); Array.Copy(System.Text.Encoding.ASCII.GetBytes("data"), 0, bytes, 36, 4); BitConverter.GetBytes(data.Length * 2).CopyTo(bytes, 40);
            for (var i = 0; i < data.Length; i++) BitConverter.GetBytes((short)Mathf.Clamp(data[i] * short.MaxValue, short.MinValue, short.MaxValue)).CopyTo(bytes, 44 + i * 2); return bytes;
        }
    }
}
