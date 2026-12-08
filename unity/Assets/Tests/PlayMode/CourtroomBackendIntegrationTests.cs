using System.Collections;
using System.Collections.Generic;
using NUnit.Framework;
using UnityEngine.TestTools;

namespace NizamEQanoon.Unity.Tests
{
    public class CourtroomBackendIntegrationTests
    {
        [UnityTest]
        public IEnumerator MapsAValidatedBackendReplyToPresentationEvents()
        {
            var events = new List<CourtroomEvent>();
            var simulation = new CourtroomSimulation(new RecordedBackend());
            simulation.EventRaised += events.Add;

            yield return simulation.LoadCase();
            Assert.IsTrue(events.Exists(item => item.type == CourtroomEventType.CourtStart));

            yield return simulation.Submit("The CDR is broad-area only and does not place Ahmed inside the office.");
            Assert.IsTrue(events.Exists(item => item.type == CourtroomEventType.StudentSpeak));
            Assert.IsTrue(events.Exists(item => item.type == CourtroomEventType.JudgeSpeak));
        }

        [UnityTest]
        public IEnumerator LocalTtsContractDownloadsAndDecodesAnAudioClip()
        {
            var clip = default(UnityEngine.AudioClip);
            string error = null;
            var voice = new HttpTextToSpeechService("http://127.0.0.1:8100/voice/tts", "piper-local", 30);

            yield return voice.Speak(
                new SpeechRequest { characterId = "judge_01", text = "Unity audio contract check.", voice = "en_US-lessac-medium", language = "en-PK" },
                value => clip = value,
                value => error = value);

            Assert.IsNull(error);
            Assert.IsNotNull(clip);
            Assert.Greater(clip.samples, 0);
            Assert.Greater(clip.frequency, 0);
        }

        // Play-mode verifies Unity's event mapping. HTTP behavior is covered by the service suite,
        // so this test must not depend on a live model/network response.
        private sealed class RecordedBackend : ICourtroomBackend
        {
            public string CaseId => "ahmed_appeal";
            public string UserSide => "appellant";

            public IEnumerator LoadCase(System.Action<CaseSummary> success, System.Action<string> failure)
            {
                success(new CaseSummary { case_id = CaseId, reviewer_approved = true });
                yield break;
            }

            public IEnumerator Respond(RespondRequest body, System.Action<AgentReply> success, System.Action<string> failure)
            {
                success(new AgentReply { speaker = "judge", text = "Counsel, address the evidentiary gap in the fixed record." });
                yield break;
            }
            public IEnumerator GetPracticeHistory(System.Action<PracticeHistory> success, System.Action<string> failure) { success(new PracticeHistory { summary = "No practice yet." }); yield break; }
            public IEnumerator GetScorecard(RespondRequest body, System.Action<Scorecard> success, System.Action<string> failure) { success(new Scorecard { items = System.Array.Empty<ScoreItem>() }); yield break; }
            public IEnumerator GetAuthority(string authorityId, System.Action<AuthorityInfo> success, System.Action<string> failure) { yield break; }
        }
    }
}
