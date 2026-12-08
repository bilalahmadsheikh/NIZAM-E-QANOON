using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEngine;

namespace NizamEQanoon.Unity.Tests
{
    public class CaseDiaryClientTests
    {
        [Test]
        public void ResumingAnAdjournedDiaryUnlocksThePresentationAgain()
        {
            var root = new GameObject("Diary resume UI regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            var simulation = new CourtroomSimulation(new FakeDiaryBackend(), useCaseDiary: true);
            try
            {
                ui.Initialize(simulation); ui.ConfigureMode(false);
                simulation.EventRaised += ui.Present;
                Drain(simulation.LoadCase());
                Drain(simulation.Submit("The identification is unsafe."));
                Drain(simulation.Adjourn());
                var input = GameObject.Find("Courtroom UI/Student Input").GetComponent<TMPro.TMP_InputField>();
                Assert.IsFalse(input.interactable);
                Assert.AreEqual("HEARING ADJOURNED", GameObject.Find("Courtroom UI/Turn Banner").GetComponent<TMPro.TMP_Text>().text);
                Drain(simulation.Resume());
                Assert.IsTrue(simulation.CanSubmit);
                Assert.IsTrue(input.interactable, "An adjournment must not leave the resumed hearing permanently complete.");
                Assert.IsFalse(GameObject.Find("Courtroom UI").transform.Find("Case Outcome").gameObject.activeSelf, "Resuming must dismiss the old adjournment notice.");
            }
            finally
            {
                simulation.EventRaised -= ui.Present;
                UnityEngine.Object.DestroyImmediate(GameObject.Find("Courtroom UI"));
                UnityEngine.Object.DestroyImmediate(root);
            }
        }

        private string savedDiary;

        private static readonly string[] PracticeCaseIds = { "user_aaaaaaaaaaaa", "user_bbbbbbbbbbbb", "user_cccccccccccc" };

        [SetUp]
        public void RememberSavedCase()
        {
            savedDiary = PlayerPrefs.GetString(CourtroomSimulation.DiaryPrefsKey, null); PlayerPrefs.DeleteKey(CourtroomSimulation.DiaryPrefsKey);
            foreach (var caseId in PracticeCaseIds) PlayerPrefs.DeleteKey(CourtroomSimulation.DiaryKeyFor(caseId));
        }

        [TearDown]
        public void RestoreSavedCase()
        {
            foreach (var caseId in PracticeCaseIds) PlayerPrefs.DeleteKey(CourtroomSimulation.DiaryKeyFor(caseId));
            if (string.IsNullOrEmpty(savedDiary)) PlayerPrefs.DeleteKey(CourtroomSimulation.DiaryPrefsKey);
            else PlayerPrefs.SetString(CourtroomSimulation.DiaryPrefsKey, savedDiary);
        }

        [Test]
        public void EachCaseKeepsItsOwnDiaryAcrossSessions()
        {
            var backend = new FakeDiaryBackend();
            Drain(new CourtroomSimulation(backend, useCaseDiary: true).LoadCase());              // the built-in appeal: d1
            backend.CaseId = "user_aaaaaaaaaaaa";
            var practice = new CourtroomSimulation(backend, useCaseDiary: true);
            var events = new List<CourtroomEvent>(); practice.EventRaised += events.Add;
            Drain(practice.LoadCase());                                                          // the practice case: d2
            Assert.AreEqual(2, backend.created);
            Assert.AreEqual("d2", PlayerPrefs.GetString(CourtroomSimulation.DiaryKeyFor("user_aaaaaaaaaaaa")));
            Assert.AreEqual("d1", PlayerPrefs.GetString(CourtroomSimulation.DiaryPrefsKey), "the built-in appeal keeps its diary under the original key");
            Assert.IsTrue(practice.Case.IsUserCase);
            Assert.IsTrue(events.Any(item => item.type == CourtroomEventType.SystemNotice && item.text.Contains("Unreviewed practice case")));

            backend.CaseId = "ahmed_appeal";
            var back = new CourtroomSimulation(backend, useCaseDiary: true);
            Drain(back.LoadCase());
            Assert.AreEqual(2, backend.created, "returning to a case continues its own diary");
            Assert.AreEqual("d1", back.Diary.diary_id);
        }

        [Test]
        public void ADiarySavedForAnotherCaseIsNotReused()
        {
            var backend = new FakeDiaryBackend();
            Drain(new CourtroomSimulation(backend, useCaseDiary: true).LoadCase());              // d1 belongs to the built-in appeal
            backend.CaseId = "user_bbbbbbbbbbbb";
            PlayerPrefs.SetString(CourtroomSimulation.DiaryKeyFor(backend.CaseId), "d1");        // a stale or copied preference
            var simulation = new CourtroomSimulation(backend, useCaseDiary: true);
            Drain(simulation.LoadCase());
            Assert.AreEqual("d2", simulation.Diary.diary_id);
            Assert.AreEqual("user_bbbbbbbbbbbb", simulation.Diary.case_id);
        }

        [Test]
        public void ThePreviewNamesTheCaseWithoutOpeningADiary()
        {
            var backend = new FakeDiaryBackend { CaseId = "user_cccccccccccc" };
            var simulation = new CourtroomSimulation(backend, useCaseDiary: true);
            Drain(simulation.PreviewCase());
            Assert.AreEqual("Rashid Ali v. The State", simulation.Case.title);
            Assert.AreEqual(0, backend.created);
            Assert.IsNull(simulation.Diary);
        }

        [Test]
        public void ANewAppealOpensADiaryAndRemembersItForTheNextSession()
        {
            var backend = new FakeDiaryBackend();
            var simulation = new CourtroomSimulation(backend, useCaseDiary: true);
            Drain(simulation.LoadCase());
            Assert.AreEqual(1, backend.created);
            Assert.AreEqual("d1", PlayerPrefs.GetString(CourtroomSimulation.DiaryPrefsKey));
            Assert.IsTrue(simulation.CanSubmit);

            var next = new CourtroomSimulation(backend, useCaseDiary: true);
            Drain(next.LoadCase());
            Assert.AreEqual(1, backend.created, "the saved case continues instead of starting a new one");
        }

        [Test]
        public void SubmissionsRaiseTheBenchAndStateRepliesAndClosingDeliversTheVerdict()
        {
            var backend = new FakeDiaryBackend();
            var simulation = new CourtroomSimulation(backend, useCaseDiary: true);
            var events = new List<CourtroomEvent>(); simulation.EventRaised += events.Add;
            Drain(simulation.LoadCase());
            backend.withState = true;
            Drain(simulation.Submit("The identification is unsafe."));
            CollectionAssert.AreEqual(new[] { CourtroomEventType.StudentSpeak, CourtroomEventType.JudgeSpeak, CourtroomEventType.LawyerSpeak },
                events.Skip(1).Select(item => item.type).ToArray());
            backend.withState = false; backend.closeAfterNext = true; events.Clear();
            Drain(simulation.Submit("Closing: allow the appeal."));
            Assert.AreEqual(1, backend.verdicts);
            Assert.IsTrue(simulation.IsComplete);
            var verdict = events.Last(item => item.type == CourtroomEventType.Verdict);
            StringAssert.StartsWith("The appeal is allowed.", verdict.text);
            Assert.IsFalse(simulation.CanSubmit);
        }

        [Test]
        public void AFailedTurnIsRetriedWithTheSameSubmission()
        {
            var backend = new FakeDiaryBackend { failNextTurn = true };
            var simulation = new CourtroomSimulation(backend, useCaseDiary: true);
            Drain(simulation.LoadCase());
            Drain(simulation.Submit("The recovery is from a shared storeroom."));
            Assert.IsTrue(simulation.CanRetry);
            Drain(simulation.Retry());
            CollectionAssert.AreEqual(new[] { "The recovery is from a shared storeroom.", "The recovery is from a shared storeroom." }, backend.submitted);
            Assert.IsFalse(simulation.CanRetry);
            Assert.AreEqual(2, simulation.Diary.turns.Length);
        }

        [Test]
        public void AdjourningAndReopeningTheAppLaterResumesWithTheRecap()
        {
            var backend = new FakeDiaryBackend();
            var simulation = new CourtroomSimulation(backend, useCaseDiary: true);
            Drain(simulation.LoadCase());
            Drain(simulation.Submit("The identification is unsafe."));
            Assert.IsTrue(simulation.CanAdjourn);
            Drain(simulation.Adjourn());
            Assert.AreEqual("adjourned", simulation.Diary.status);
            Assert.IsFalse(simulation.CanSubmit);

            var nextSession = new CourtroomSimulation(backend, useCaseDiary: true);
            var events = new List<CourtroomEvent>(); nextSession.EventRaised += events.Add;
            Drain(nextSession.LoadCase());
            Assert.AreEqual(1, backend.resumed);
            Assert.IsTrue(events.Any(item => item.type == CourtroomEventType.JudgeSpeak && item.text.StartsWith("Hearing 2.")));
            Assert.IsTrue(nextSession.CanSubmit);
        }

        [Test]
        public void TheStatelessPathIsUnchangedWhenTheDiaryIsNotRequested()
        {
            var simulation = new CourtroomSimulation(new FakeDiaryBackend(), useCaseDiary: false);
            Assert.IsFalse(simulation.UsesCaseDiary);
        }

        [Test]
        public void TheCaseDiaryPanelShowsTheJudgmentIssuesRegisterAndConcessions()
        {
            var text = CaseDiaryFormatter.Format(FakeDiaryBackend.Decided());
            StringAssert.Contains("<b>JUDGMENT</b>", text);
            StringAssert.Contains("The appeal is allowed.", text);
            StringAssert.Contains("<b>Identification</b>: NOT ESTABLISHED", text);
            StringAssert.Contains("YOUR SUBMISSIONS", text);
            StringAssert.Contains("A-1", text);
            StringAssert.Contains("OPPOSING SUBMISSIONS", text);
            StringAssert.Contains("C-1  Opponent", text);
            StringAssert.Contains("Hearing 1: opened 2026-09-27, adjourned 2026-09-27 to the next date", text);
            StringAssert.Contains("‹script›", text, "counsel's words are shown as text, never as markup");
            StringAssert.DoesNotContain("<script>", text);
            StringAssert.Contains("Not legal advice", text);
        }

        private static void Drain(IEnumerator operation)
        {
            while (operation.MoveNext()) if (operation.Current is IEnumerator nested) Drain(nested);
        }

        private sealed class FakeDiaryBackend : ICourtroomBackend, ICaseDiaryBackend
        {
            public string CaseId { get; set; } = "ahmed_appeal";
            public string UserSide => "appellant";
            public int created, resumed, verdicts;
            public bool withState, closeAfterNext, failNextTurn;
            public readonly List<string> submitted = new List<string>();
            private readonly Dictionary<string, CaseDiaryData> diaries = new Dictionary<string, CaseDiaryData>();

            public IEnumerator LoadCase(Action<CaseSummary> success, Action<string> failure)
            {
                success(CaseId == "ahmed_appeal" ? new CaseSummary { case_id = CaseId, reviewer_approved = true }
                    : new CaseSummary { case_id = CaseId, title = "Rashid Ali v. The State", review_status = "Unreviewed practice case built by the user." });
                yield break;
            }
            public IEnumerator Respond(RespondRequest body, Action<AgentReply> success, Action<string> failure) { failure("the diary path must not use /session/respond"); yield break; }
            public IEnumerator GetAuthority(string authorityId, Action<AuthorityInfo> success, Action<string> failure) { yield break; }
            public IEnumerator GetScorecard(RespondRequest body, Action<Scorecard> success, Action<string> failure) { yield break; }
            public IEnumerator GetPracticeHistory(Action<PracticeHistory> success, Action<string> failure) { yield break; }

            public IEnumerator CreateDiary(string userSide, Action<CaseDiaryData> success, Action<string> failure)
            {
                created++; var diary = new CaseDiaryData { diary_id = "d" + created, case_id = CaseId, user_side = userSide, status = "in_hearing", round = "opening",
                    hearings = new[] { new DiaryHearingData { number = 1, opened_at = "2026-09-27T10:00:00+00:00" } }, turns = new DiaryTurnData[0], verdict = new VerdictData() };
                diaries[diary.diary_id] = diary; success(diary); yield break;
            }

            public IEnumerator GetDiary(string diaryId, bool wait, Action<CaseDiaryData> success, Action<string> failure, Action notFound)
            {
                if (diaries.TryGetValue(diaryId, out var diary)) success(diary); else notFound(); yield break;
            }

            public IEnumerator SubmitDiaryTurn(string diaryId, string text, bool advance, string speakerName, Action<DiaryUpdateData> success, Action<string> failure)
            {
                submitted.Add(text);
                if (failNextTurn) { failNextTurn = false; failure("the model timed out"); yield break; }
                var diary = diaries[diaryId];
                var turns = new List<DiaryTurnData> { new DiaryTurnData { speaker = "student", text = text }, new DiaryTurnData { speaker = "judge", text = "Counsel, what else identifies Ahmed?" } };
                if (withState) turns.Add(new DiaryTurnData { speaker = "state_counsel", text = "The State submits." });
                diary.turns = diary.turns.Concat(turns).ToArray();
                if (closeAfterNext) diary.status = "arguments_closed";
                success(new DiaryUpdateData { diary = diary, new_turns = turns.ToArray() }); yield break;
            }

            public IEnumerator AdjournDiary(string diaryId, string note, Action<CaseDiaryData> success, Action<string> failure)
            {
                var diary = diaries[diaryId]; diary.status = "adjourned"; success(diary); yield break;
            }

            public IEnumerator ResumeDiary(string diaryId, Action<DiaryUpdateData> success, Action<string> failure)
            {
                resumed++; var diary = diaries[diaryId]; diary.status = "in_hearing";
                diary.hearings = diary.hearings.Concat(new[] { new DiaryHearingData { number = 2, opened_at = "2026-09-28T10:00:00+00:00" } }).ToArray();
                var recap = new DiaryTurnData { speaker = "judge", kind = "recap", text = "Hearing 2. When the Court last rose..." };
                diary.turns = diary.turns.Concat(new[] { recap }).ToArray();
                success(new DiaryUpdateData { diary = diary, new_turns = new[] { recap } }); yield break;
            }

            public IEnumerator DeliverVerdict(string diaryId, Action<CaseDiaryData> success, Action<string> failure)
            {
                verdicts++; var diary = diaries[diaryId]; diary.status = "decided"; diary.verdict = Decided().verdict; success(diary); yield break;
            }

            public static CaseDiaryData Decided() => new CaseDiaryData
            {
                diary_id = "d1", user_side = "appellant", status = "decided", round = "closing_order",
                hearings = new[] { new DiaryHearingData { number = 1, opened_at = "2026-09-27T10:00:00+00:00", closed_at = "2026-09-27T11:00:00+00:00", adjournment_note = "to the next date" } },
                issues = new[] { new DiaryIssueData { issue_id = "identification", status = "not_established", history = new[] { new DiaryIssueChangeData { reason = "Poor lighting; no parade.", argument_ids = new[] { "A-1" } } } },
                                 new DiaryIssueData { issue_id = "recovery", status = "open", history = new DiaryIssueChangeData[0] } },
                arguments = new[] { new DiaryArgumentData { id = "A-1", side = "appellant", issue_id = "identification", status = "answered", answered_by = new[] { "S-1" }, quote = "Her statement <script> recorded poor lighting." },
                                    new DiaryArgumentData { id = "S-1", side = "state", issue_id = "identification", status = "unanswered", quote = "The State submits." } },
                concessions = new[] { new DiaryConcessionData { id = "C-1", side = "state", issue_id = "identification", quote = "It accepts that poor lighting prevented facial identification." } },
                bench_questions = new DiaryBenchQuestionData[0],
                verdict = new VerdictData { outcome = "acquittal", order = "The appeal is allowed. The conviction and sentence are set aside and the appellant is acquitted of the charge.",
                    provision = "section 423(1)(b) CrPC", explanation = "A material link was not established.",
                    reasons = new[] { new VerdictReasonData { issue_id = "identification", text = "Unsafe (A-1).", method = "model" } }, feedback = new[] { "Issues decided in your favour: Identification." } },
            };
        }
    }
}
