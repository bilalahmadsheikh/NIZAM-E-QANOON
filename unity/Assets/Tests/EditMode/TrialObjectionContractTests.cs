using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using NUnit.Framework;
using UnityEngine;

namespace NizamEQanoon.Unity.Tests
{
    // Witness examination and objections (D-409): the trial state as the service sends it, and the labels the player sees.
    public class TrialObjectionContractTests
    {
        private const string PendingJson = "{\"session_id\":\"s1\",\"stage\":\"examination\",\"examination_phase\":\"chief\","
            + "\"pending_question\":{\"id\":\"chief.identity_leading\",\"asked_by\":\"state_counsel\",\"phase\":\"chief\","
            + "\"text\":\"You saw the appellant clearly, did you not?\",\"window_seconds\":15},"
            + "\"objection_record\":[{\"question_id\":\"chief.residents_hearsay\",\"question\":\"What did the residents tell you?\","
            + "\"phase\":\"chief\",\"by\":\"defence\",\"ground\":\"HEARSAY\",\"outcome\":\"sustained\",\"authority_id\":\"QSO-71\"}]}";

        [Test]
        public void APendingQuestionAndTheObjectionRecordArriveIntact()
        {
            var state = JsonUtility.FromJson<TrialState>(PendingJson);
            Assert.IsTrue(state.HasPendingQuestion);
            Assert.AreEqual("chief", state.examination_phase);
            Assert.AreEqual("state_counsel", state.pending_question.asked_by);
            Assert.AreEqual(15, state.pending_question.window_seconds);
            Assert.AreEqual(1, state.objection_record.Length);
            Assert.AreEqual("sustained", state.objection_record[0].outcome);
            Assert.AreEqual("QSO-71", state.objection_record[0].authority_id);
        }

        // The judgment and the prologue (D-412) as the service sends them.
        private const string JudgedJson = "{\"session_id\":\"s1\",\"stage\":\"complete\",\"judgment\":{\"outcome\":\"acquitted\","
            + "\"headline\":\"Not guilty: acquitted\",\"order\":\"The accused is acquitted under section 265-H(1).\",\"paragraphs\":[\"The burden lay on the prosecution.\"],"
            + "\"findings\":[{\"text\":\"She could not see his face.\",\"effect\":\"defence\",\"points\":3,\"source\":\"testimony\"}],"
            + "\"angles\":[\"identification\"],\"angle_labels\":[\"The identification cannot be trusted\"],\"doubt\":10,\"acquit_at\":8,\"life_at\":4,"
            + "\"authorities\":[{\"id\":\"SC-NAVEED-2021\",\"title\":\"Naveed Asghar v. The State\",\"detail\":\"PLD 2021 SC 600\",\"text\":\"\",\"record_id\":\"ce4ca3e5\"}]},"
            + "\"story\":{\"court\":\"COURT OF THE ADDITIONAL SESSIONS JUDGE, LAHORE\",\"title\":\"THE STATE v. AHMED KHAN\",\"caption\":\"SESSIONS TRIAL\","
            + "\"beats\":[{\"kicker\":\"THE WITNESS\",\"text\":\"One witness.\"}],\"clerk\":\"Order!\",\"opening\":\"Please be seated.\"},"
            + "\"events\":[{\"type\":\"Verdict\",\"speaker_id\":\"judge_01\",\"text\":\"Acquitted.\",\"metadata\":{\"outcome\":\"acquitted\",\"headline\":\"Not guilty: acquitted\",\"doubt\":\"10\"}}]}";

        [Test]
        public void TheJudgmentAndThePrologueArriveIntact()
        {
            var state = JsonUtility.FromJson<TrialState>(JudgedJson);
            Assert.IsTrue(state.judgment.IsGiven);
            Assert.AreEqual("acquitted", state.judgment.outcome);
            Assert.AreEqual(10, state.judgment.doubt); Assert.AreEqual(8, state.judgment.acquit_at); Assert.AreEqual(4, state.judgment.life_at);
            Assert.AreEqual(3, state.judgment.findings[0].points);
            Assert.AreEqual("PLD 2021 SC 600", state.judgment.authorities[0].detail);
            Assert.IsTrue(state.story.IsTold);
            Assert.AreEqual("THE WITNESS", state.story.beats[0].kicker);
            Assert.AreEqual("Not guilty: acquitted", state.events[0].metadata.headline);
        }

        [Test]
        public void AHearingWithoutAJudgmentOrAStoryReadsAsNeither()
        {
            var state = JsonUtility.FromJson<TrialState>("{\"session_id\":\"s1\",\"stage\":\"examination\"}");
            Assert.IsFalse(state.judgment != null && state.judgment.IsGiven);
            Assert.IsFalse(state.story != null && state.story.IsTold);
        }

        [Test]
        public void TheNarratorAndTheClerkSpeakAndOnlyTheyReadNotices()
        {
            Assert.IsTrue(CourtroomVoiceController.IsVoiced(CourtroomEventType.Verdict));
            Assert.IsTrue(CourtroomVoiceController.IsVoiced(CourtroomEventType.WitnessCalled));
            Assert.AreEqual("NARRATOR", CourtroomCharacterIds.DisplayName(CourtroomCharacterIds.Narrator));
            Assert.AreEqual("NAIB COURT", CourtroomCharacterIds.DisplayName(CourtroomCharacterIds.Clerk));
        }

        [Test]
        public void NoQuestionPendingReadsAsNoneThoughJsonUtilityFillsTheField()
        {
            var state = JsonUtility.FromJson<TrialState>("{\"session_id\":\"s1\",\"stage\":\"examination\",\"examination_phase\":\"cross\",\"pending_question\":null}");
            Assert.IsNotNull(state.pending_question);
            Assert.IsFalse(state.HasPendingQuestion);
        }

        [Test]
        public void EveryGroundTheServiceOffersHasAPlainLabelAndAnUrduLabel()
        {
            var urduKeys = File.ReadAllLines(Path.Combine(Application.dataPath, "Scripts", "CourtroomUrduLabels.cs"))
                .Select(line => Regex.Match(line, "^\\s*\\[\"(.+?)\"\\] = ")).Where(match => match.Success).Select(match => match.Groups[1].Value).ToList();
            foreach (var ground in new[] { "LEADING", "HEARSAY", "SPECULATION", "IRRELEVANT", "ARGUMENTATIVE", "BEYOND_SCOPE" })
            {
                var label = CourtroomTrialController.GroundLabel(ground);
                Assert.AreNotEqual(ground, label, ground);
                CollectionAssert.Contains(urduKeys, $"Objection: {label}", ground);
            }
            CollectionAssert.Contains(urduKeys, "LET IT STAND");
        }

        [Test]
        public void ThePlayersObjectionWindowRunsFromThreeSecondsToNoLimit()
        {
            Assert.AreEqual(3, CourtroomPresentation.ObjectionSecondsFor(0f));
            Assert.AreEqual(30, CourtroomPresentation.ObjectionSecondsFor(.95f));
            Assert.AreEqual(30, CourtroomPresentation.ObjectionSecondsFor(.97f));
            Assert.AreEqual(0, CourtroomPresentation.ObjectionSecondsFor(1f)); // no limit: the clock waits for the player
            Assert.AreEqual("No limit", CourtroomPresentation.ObjectionWindowLabel(0));
            foreach (var seconds in new[] { 3, 6, 12, 30 })
                Assert.AreEqual(seconds, CourtroomPresentation.ObjectionSecondsFor(CourtroomPresentation.ObjectionSliderValue(seconds)), seconds.ToString());
            Assert.AreEqual(0, CourtroomPresentation.ObjectionSecondsFor(CourtroomPresentation.ObjectionSliderValue(0)));
            var had = PlayerPrefs.HasKey(CourtroomPresentation.ObjectionSecondsKey); var kept = PlayerPrefs.GetInt(CourtroomPresentation.ObjectionSecondsKey, 0);
            try
            {
                PlayerPrefs.DeleteKey(CourtroomPresentation.ObjectionSecondsKey);
                Assert.AreEqual(6, CourtroomPresentation.ObjectionSeconds(6), "the default is six seconds");
                Assert.AreEqual(0, CourtroomPresentation.ObjectionSeconds(0), "a question sent without a window stays without one");
                PlayerPrefs.SetInt(CourtroomPresentation.ObjectionSecondsKey, 20);
                Assert.AreEqual(20, CourtroomPresentation.ObjectionSeconds(6), "the player's setting wins");
            }
            finally { if (had) PlayerPrefs.SetInt(CourtroomPresentation.ObjectionSecondsKey, kept); else PlayerPrefs.DeleteKey(CourtroomPresentation.ObjectionSecondsKey); }
        }

        [Test]
        public void ASpeakerIsNamedOnceWhenTheRoleIsTheName()
        {
            Assert.AreEqual("STATE COUNSEL", CourtroomPresentation.SpeakerLine(CourtroomCharacterIds.Prosecution));
            Assert.AreEqual("WITNESS", CourtroomPresentation.SpeakerLine(CourtroomCharacterIds.Witness));
            Assert.AreEqual("THE COURT  ·  Presiding Judge", CourtroomPresentation.SpeakerLine(CourtroomCharacterIds.Judge));
            Assert.AreEqual("YOU  ·  Defence Counsel", CourtroomPresentation.SpeakerLine(CourtroomCharacterIds.Defence));
        }

        [Test]
        public void TheSidePanelNamesTheAccusedsExaminationAndTheSummingUpWhileTheyPlay()
        {
            StringAssert.Contains("THE ACCUSED IS EXAMINED", CourtroomPresentation.BeatHeading("statement_342"));
            StringAssert.Contains("SUMMING UP", CourtroomPresentation.BeatHeading("summing_up"));
            Assert.IsNull(CourtroomPresentation.BeatHeading("judgment"));
            Assert.IsNull(CourtroomPresentation.BeatHeading(null));
        }

        [Test]
        public void TheTrialCaseFileIsTheTrialsOwnAndSplitsIntoItsTabs()
        {
            var story = new TrialStory { title = "THE STATE v. AHMED KHAN", court = "COURT OF THE ADDITIONAL SESSIONS JUDGE, LAHORE", caption = "SESSIONS TRIAL",
                briefing = new TrialBriefing { summary = "Charged under section 302.", record = new[] { "Motive: a debt.", "A line with no label." },
                    disputes = new[] { "Is the chain complete?" }, witness = "Sana Tariq (PW-1).", task = "You appear for the accused." } };
            var text = CaseFileFormatter.FormatTrial(story);
            int At(string heading) => text.IndexOf($"<b>{heading}</b>", System.StringComparison.Ordinal);
            Assert.That(At("CASE SUMMARY"), Is.LessThan(At("TRIAL RECORD")));
            Assert.That(At("TRIAL RECORD"), Is.LessThan(At("KEY DISPUTES")));
            Assert.That(At("KEY DISPUTES"), Is.LessThan(At("CURRENT WITNESS")));
            Assert.That(At("CURRENT WITNESS"), Is.LessThan(At("YOUR TASK")));
            StringAssert.Contains("<b>Motive</b>: a debt.", text);
            StringAssert.Contains("01  Is the chain complete?", text);
            StringAssert.DoesNotContain("APPEAL", text.ToUpperInvariant());
            Assert.IsNull(CaseFileFormatter.FormatTrial(new TrialStory { title = "X" }));
        }

        [Test]
        public void AToggleShowsEveryOptionAndOnlyTheCurrentOneInBrass()
        {
            var text = CourtroomPresentation.Segments(new[] { "LOW", "MEDIUM", "HARD" }, 1);
            StringAssert.Contains("<b><color=#D4A557>MEDIUM</color></b>", text);
            Assert.AreEqual(1, Regex.Matches(text, "#D4A557").Count);
            foreach (var option in new[] { "LOW", "HARD" }) StringAssert.Contains(">" + option + "<", text);
        }
    }
}
