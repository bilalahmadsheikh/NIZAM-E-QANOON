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
    }
}
