using NUnit.Framework;
using UnityEngine;

namespace NizamEQanoon.Unity.Tests
{
    public class CaseLibraryClientTests
    {
        private const string CaseListJson = "[{\"case_id\":\"ahmed_appeal\",\"title\":\"Ahmed Khan v. The State (criminal appeal)\",\"builtin\":true,\"case_type\":\"criminal_appeal_conviction\",\"review_status\":\"Fictional teaching case\",\"created_at\":null},"
            + "{\"case_id\":\"user_0123456789ab\",\"title\":\"Rashid Ali v. The State (robbery appeal)\",\"builtin\":false,\"case_type\":\"criminal_appeal_conviction\",\"review_status\":\"Unreviewed practice case built by the user\",\"created_at\":\"2026-10-02T10:00:00+00:00\"}]";

        // The shape GET /cases/{id} returns for a user-built case (service/app/cases.py), trimmed.
        private const string UserCaseJson = "{\"case_id\":\"user_0123456789ab\",\"title\":\"Rashid Ali v. The State <b>robbery</b>\",\"packet_version\":\"user-1.0.0\","
            + "\"overview\":\"# Rashid Ali v. The State\\n\\n**Unreviewed practice case**\\n\\n- Court: Lahore High Court\\n- Appellant: Rashid Ali\\n\\nRashid Ali appeals his conviction for robbery.\\n\","
            + "\"record\":\"# Agreed record\\n\\n## Facts\\n\\n- [record.photograph] The officer showed Usman a photograph before the parade.\\n\\n## Trial finding\\n\\n- [record.trial_finding] Convicted under section 392 PPC.\\n\\n## Grounds of appeal\\n\\n- [record.ground_1] The parade identification is worthless.\\n\","
            + "\"issues\":[{\"id\":\"identification\",\"question\":\"Is the parade identification safe?\"},{\"id\":\"motive\",\"question\":\"Was there a motive?\"},{\"id\":\"relief\",\"question\":\"Which disposition?\"}],"
            + "\"authorities\":[],\"reviewer_approved\":false,\"builtin\":false,\"review_status\":\"Unreviewed practice case built by the user: practice only.\",\"material_issues\":[\"identification\"]}";

        [Test]
        public void TheCaseListIsReadFromTheTopLevelArray()
        {
            var cases = BackendClient.ParseCaseList(CaseListJson);
            Assert.AreEqual(2, cases.Length);
            Assert.IsTrue(cases[0].builtin);
            Assert.AreEqual("user_0123456789ab", cases[1].case_id);
            Assert.IsFalse(cases[1].builtin);
            Assert.AreEqual(0, BackendClient.ParseCaseList("[]").Length);
        }

        [Test]
        public void ChoiceLabelsMarkTheCurrentCaseAndItsKind()
        {
            var cases = BackendClient.ParseCaseList(CaseListJson);
            StringAssert.Contains("BUILT-IN APPEAL", CourtroomPresentation.CaseChoiceLabel(cases[0], "user_0123456789ab"));
            StringAssert.DoesNotContain("CURRENT", CourtroomPresentation.CaseChoiceLabel(cases[0], "user_0123456789ab"));
            StringAssert.EndsWith("YOUR PRACTICE CASE  ·  CURRENT", CourtroomPresentation.CaseChoiceLabel(cases[1], "user_0123456789ab"));
            var longTitle = new CaseListingData { case_id = "user_x", title = new string('a', 90) };
            StringAssert.Contains("…", CourtroomPresentation.CaseChoiceLabel(longTitle, null));
        }

        [Test]
        public void AUserCaseSummaryIsRecognisedAndTheBuiltInIsNot()
        {
            Assert.IsTrue(JsonUtility.FromJson<CaseSummary>(UserCaseJson).IsUserCase);
            Assert.IsFalse(JsonUtility.FromJson<CaseSummary>("{\"case_id\":\"ahmed_appeal\",\"overview\":\"x\",\"reviewer_approved\":false}").IsUserCase);
        }

        [Test]
        public void TheCaseFileShowsTheUsersRecordIssuesAndLabel()
        {
            var text = CaseFileFormatter.Format(JsonUtility.FromJson<CaseSummary>(UserCaseJson));
            StringAssert.Contains("PRACTICE CASE", text);
            StringAssert.Contains("RASHID ALI V. THE STATE ‹B›ROBBERY‹/B›", text, "typed tags are shown as text, never as markup");
            StringAssert.Contains("Rashid Ali appeals his conviction for robbery.", text);
            StringAssert.Contains("Court: Lahore High Court  ·  Appellant: Rashid Ali", text);
            StringAssert.Contains("<b>photograph</b>: The officer showed Usman a photograph before the parade.", text);
            StringAssert.Contains("<color=#9AA7B0>TRIAL FINDING</color>\nConvicted under section 392 PPC.", text);
            // The Case File tabs split on these headings, in this order.
            var record = text.IndexOf("<b>TRIAL RECORD</b>", System.StringComparison.Ordinal);
            var witness = text.IndexOf("<b>CURRENT WITNESS</b>", System.StringComparison.Ordinal);
            var task = text.IndexOf("<b>YOUR TASK</b>", System.StringComparison.Ordinal);
            Assert.That(record > text.IndexOf("ISSUES FOR DECISION", System.StringComparison.Ordinal) && witness > record && task > witness);
            Assert.That(text.IndexOf("<b>photograph</b>", System.StringComparison.Ordinal) > record);
            StringAssert.Contains("01  Is the parade identification safe?\n", text);
            StringAssert.Contains("02  Was there a motive? <color=#9AA7B0>(not material)</color>", text);
            StringAssert.DoesNotContain("Which disposition?", text, "relief follows from the issues and is not argued on its own");
            StringAssert.DoesNotContain("[record.", text);
            StringAssert.Contains("not legal advice", text);
        }

        [Test]
        public void TheDiaryPanelNamesAUserCase()
        {
            var diary = new CaseDiaryData { diary_id = "d1", case_id = "user_0123456789ab", user_side = "appellant", status = "in_hearing", round = "opening" };
            StringAssert.Contains("PRACTICE CASE (UNREVIEWED)</b>\nRASHID ALI V. THE STATE  |  you appear for the appellant", CaseDiaryFormatter.Format(diary, "Rashid Ali v. The State"));
            StringAssert.Contains("AHMED KHAN v. THE STATE", CaseDiaryFormatter.Format(diary));
        }

        [Test]
        public void TheCourtOpensAUserCaseUnderItsOwnName()
        {
            var host = new GameObject("Opening test");
            try
            {
                var opening = host.AddComponent<CourtroomOpeningSequence>();
                Assert.AreEqual(CourtroomOpeningSequence.OpeningLine, opening.SpokenOpening);
                opening.UseCase("Rashid Ali v. The State");
                StringAssert.Contains("practice hearing in Rashid Ali v. The State", opening.SpokenOpening);
                StringAssert.DoesNotContain("Ahmed", opening.SpokenOpening);
                opening.UseCase("  ");
                StringAssert.Contains("Rashid Ali", opening.SpokenOpening, "a blank title keeps the case already set");
            }
            finally { Object.DestroyImmediate(host); }
        }

        [Test]
        public void DiaryKeysAreSeparatePerCase()
        {
            Assert.AreEqual(CourtroomSimulation.DiaryPrefsKey, CourtroomSimulation.DiaryKeyFor("ahmed_appeal"));
            Assert.AreEqual(CourtroomSimulation.DiaryPrefsKey, CourtroomSimulation.DiaryKeyFor(null));
            Assert.AreEqual(CourtroomSimulation.DiaryPrefsKey + ".user_0123456789ab", CourtroomSimulation.DiaryKeyFor("user_0123456789ab"));
        }
    }
}
