using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

namespace NizamEQanoon.Unity.Tests
{
    // Voice/input reliability regressions: behaviour when the controller is disabled or deactivated
    // while the court is speaking. Uses synthetic audio only; no physical microphone or speaker.
    public class CourtroomVoiceReliabilityTests
    {
        private const BindingFlags Flags = BindingFlags.Instance | BindingFlags.NonPublic;

        private static CourtroomVoiceController BuildController(GameObject root, out CourtroomAudioManager audio, ITextToSpeechService tts)
        {
            if (Object.FindFirstObjectByType<AudioListener>() == null) root.AddComponent<AudioListener>();
            var simulation = new CourtroomSimulation(new NoopBackend());
            var ui = root.AddComponent<CourtroomPresentation>(); ui.Initialize(simulation);
            audio = root.AddComponent<CourtroomAudioManager>(); audio.Initialize();
            var voice = root.AddComponent<CourtroomVoiceController>();
            voice.Initialize(simulation, root.AddComponent<CourtroomEventDispatcher>(), ui,
                root.AddComponent<CourtroomAnimationController>(), audio, () => true);
            typeof(CourtroomVoiceController).GetField("tts", Flags).SetValue(voice, tts);
            return voice;
        }

        private static void Dispatch(CourtroomVoiceController voice, string text)
        {
            typeof(CourtroomVoiceController).GetMethod("OnCourtroomEvent", Flags).Invoke(voice, new object[]
            {
                new CourtroomEvent(CourtroomEventType.JudgeSpeak, CourtroomCharacterIds.Judge, text, CourtroomCameraTarget.Judge)
            });
        }

        [UnityTest]
        public IEnumerator DisablingControllerDuringCourtSpeechStopsAudioAndClearsSpeakingState()
        {
            var root = new GameObject("Voice disable during speech");
            var clip = AudioClip.Create("Synthetic court line", 16000, 1, 16000, false);
            try
            {
                var voice = BuildController(root, out var audio, new HeldSpeech { Clip = clip });
                Dispatch(voice, "The court is speaking.");

                var deadline = Time.realtimeSinceStartup + 3f;
                while (!(voice.IsNpcSpeaking && audio.IsVoicePlaying) && Time.realtimeSinceStartup < deadline) yield return null;
                Assert.IsTrue(voice.IsNpcSpeaking, "Court speech must actually start before the disable.");
                Assert.IsTrue(audio.IsVoicePlaying, "The shared voice channel must actually be playing.");

                voice.enabled = false;
                yield return null;
                yield return null;

                Assert.IsFalse(voice.IsNpcSpeaking, "Disable must clear the speaking flag so the turn is not blocked.");
                Assert.IsFalse(audio.IsVoicePlaying, "Disable must stop the shared voice channel it started.");
                var queue = (System.Collections.ICollection)typeof(CourtroomVoiceController)
                    .GetField("npcSpeechQueue", Flags).GetValue(voice);
                Assert.AreEqual(0, queue.Count, "Disable must drop any queued court lines.");
                Assert.IsTrue(clip == null, "Disable must release the synthesis clip it owned.");

                voice.enabled = true;
                Assert.IsTrue(voice.IsPlayerTurn, "The player's turn must be available again after re-enable.");
            }
            finally
            {
                Object.Destroy(root);
                if (clip != null) Object.Destroy(clip);
            }
            yield return null;
        }

        [UnityTest]
        public IEnumerator CourtSpeechEventsWhileDisabledAreIgnoredWithoutError()
        {
            var root = new GameObject("Voice event while disabled");
            try
            {
                var voice = BuildController(root, out _, new HeldSpeech { Clip = null });
                voice.enabled = false;
                yield return null;

                Dispatch(voice, "Ignored while the adapter is off.");
                yield return null;

                Assert.IsFalse(voice.IsNpcSpeaking);
                var queue = (System.Collections.ICollection)typeof(CourtroomVoiceController)
                    .GetField("npcSpeechQueue", Flags).GetValue(voice);
                Assert.AreEqual(0, queue.Count, "A disabled adapter must not queue court speech.");
            }
            finally { Object.Destroy(root); }
            yield return null;
        }

        // Hands the controller a caller-owned clip, matching HttpTextToSpeechService ownership transfer.
        private sealed class HeldSpeech : ITextToSpeechService
        {
            public AudioClip Clip;
            public IEnumerator Speak(SpeechRequest request, System.Action<AudioClip> success, System.Action<string> failure)
            {
                yield return null;
                success(Clip);
            }
        }

        private sealed class NoopBackend : ICourtroomBackend
        {
            public string CaseId => "test";
            public string UserSide => "appellant";
            public IEnumerator LoadCase(System.Action<CaseSummary> success, System.Action<string> failure) { yield break; }
            public IEnumerator Respond(RespondRequest body, System.Action<AgentReply> success, System.Action<string> failure) { yield break; }
            public IEnumerator GetPracticeHistory(System.Action<PracticeHistory> success, System.Action<string> failure) { success(new PracticeHistory { summary = "No practice yet." }); yield break; }
            public IEnumerator GetScorecard(RespondRequest body, System.Action<Scorecard> success, System.Action<string> failure) { success(new Scorecard { items = System.Array.Empty<ScoreItem>() }); yield break; }
            public IEnumerator GetAuthority(string authorityId, System.Action<AuthorityInfo> success, System.Action<string> failure) { yield break; }
        }
    }
}
