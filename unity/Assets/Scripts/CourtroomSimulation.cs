using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomSimulation
    {
        private static readonly string[] Rounds = { "opening", "grounds", "bench", "response_rebuttal", "closing_order" };
        private readonly ICourtroomBackend backend;
        private readonly List<TranscriptTurn> transcript = new List<TranscriptTurn>();
        private int roundIndex;
        private bool loaded;
        private bool busy;
        private bool responseFailed;
        private bool loadFailed;
        private bool lastRequestSucceeded;
        private string pendingPromptVersion;
        private bool scorecardFailed;
        private string scorecardCacheKey;
        public Scorecard Scorecard { get; private set; }
        public bool IsComplete => diaryBackend != null ? Diary != null && Diary.status == "decided" : roundIndex >= Rounds.Length;

        // Case diary: when the backend keeps the case (appellate mode), the hearing, its memory and the verdict live on
        // the server, so a case continues across sessions; otherwise the stateless /session/respond path is used.
        public const string DiaryPrefsKey = "NizamEQanoon.CaseDiary";
        private readonly ICaseDiaryBackend diaryBackend;
        private string pendingSubmission;
        public CaseDiaryData Diary { get; private set; }
        public bool UsesCaseDiary => diaryBackend != null;
        public event Action DiaryChanged;
        public bool CanAdjourn => Diary != null && !busy && Diary.status == "in_hearing";  // also before the first submission: the clock can run out then, and adjourning is the way out
        public bool CanResume => Diary != null && !busy && Diary.status == "adjourned";
        public bool CanDeliverVerdict => Diary != null && !busy && Diary.status == "arguments_closed";

        public event Action<CourtroomEvent> EventRaised;
        public event Action StateChanged;
        public bool CanSubmit => diaryBackend != null
            ? loaded && !busy && !responseFailed && Diary != null && Diary.status == "in_hearing"
            : loaded && !busy && !responseFailed && roundIndex < Rounds.Length;
        public bool CanRetry => !busy && (scorecardFailed || (loaded && responseFailed && (!string.IsNullOrWhiteSpace(pendingPromptVersion) || pendingSubmission != null)) || (!loaded && loadFailed));
        public string CurrentStage => diaryBackend != null && Diary != null
            ? (Diary.status == "in_hearing" ? Diary.round : Diary.status == "arguments_closed" ? "closing_order" : Diary.status == "decided" ? "complete" : "adjourned")
            : roundIndex < Rounds.Length ? Rounds[roundIndex] : "adjourned";
        public long LastBackendMilliseconds { get; private set; }

        /// <summary>The case being heard (built-in appeal or a user-built practice case), once loaded.</summary>
        public CaseSummary Case { get; private set; }
        public string CaseId => backend.CaseId;
        public ICaseLibraryBackend Library => backend as ICaseLibraryBackend;

        /// <summary>Each case remembers its own diary; the built-in appeal keeps the original key.</summary>
        public static string DiaryKeyFor(string caseId) =>
            string.IsNullOrEmpty(caseId) || caseId == BackendClient.DefaultCaseId ? DiaryPrefsKey : DiaryPrefsKey + "." + caseId;

        public CourtroomSimulation(ICourtroomBackend backend, bool useCaseDiary = false)
        {
            this.backend = backend;
            diaryBackend = useCaseDiary ? backend as ICaseDiaryBackend : null;
        }

        public IEnumerator GetAuthority(string authorityId, Action<AuthorityInfo> success, Action<string> failure) => backend.GetAuthority(authorityId, success, failure);
        public IEnumerator GetPracticeHistory(Action<PracticeHistory> success, Action<string> failure) => backend.GetPracticeHistory(success, failure);

        public IEnumerator LoadCase()
        {
            busy = true;
            loadFailed = false;
            CaseSummary summary = null;
            yield return backend.LoadCase(caseInfo => summary = caseInfo, message => { loadFailed = true; Error(message); });
            Case = summary;
            if (summary != null && diaryBackend != null) yield return OpenDiary();
            if (summary != null && !loadFailed)
            {
                loaded = true;
                if (diaryBackend == null || Diary.turns == null || Diary.turns.Length == 0)
                    Raise(new CourtroomEvent(CourtroomEventType.CourtStart, CourtroomCharacterIds.Judge, "The appeal record is loaded. Begin with the relief you seek and your grounds of appeal.", CourtroomCameraTarget.Judge, CourtroomAnimationAction.Gavel));
                if (summary.IsUserCase) Raise(new CourtroomEvent(CourtroomEventType.SystemNotice, CourtroomCharacterIds.System, summary.review_status, CourtroomCameraTarget.WideCourtroom, CourtroomAnimationAction.Idle));
                else if (!summary.reviewer_approved) Raise(new CourtroomEvent(CourtroomEventType.SystemNotice, CourtroomCharacterIds.System, "Educational prototype: legal packet review is pending.", CourtroomCameraTarget.WideCourtroom, CourtroomAnimationAction.Idle));
            }
            busy = false;
            NotifyStateChanged();
        }

        /// <summary>Fetch the case summary for the menus before the hearing begins (opens no diary; silent if offline).</summary>
        public IEnumerator PreviewCase()
        {
            if (Case != null) yield break;
            CaseSummary summary = null;
            yield return backend.LoadCase(value => summary = value, _ => { });
            if (summary != null && Case == null) { Case = summary; NotifyStateChanged(); }
        }

        // Continue the saved case (a new hearing if it was adjourned) or open a new one.
        private IEnumerator OpenDiary()
        {
            var key = DiaryKeyFor(backend.CaseId);
            var diaryId = PlayerPrefs.GetString(key, string.Empty);
            string failure = null; var missing = string.IsNullOrEmpty(diaryId);
            if (!missing) yield return diaryBackend.GetDiary(diaryId, false, value => SetDiary(value), value => failure = value, () => missing = true);
            if (!missing && Diary != null && !string.IsNullOrEmpty(Diary.case_id) && Diary.case_id != backend.CaseId) { missing = true; Diary = null; }  // saved for another case
            if (missing) yield return diaryBackend.CreateDiary(backend.UserSide, value => { SetDiary(value); PlayerPrefs.SetString(key, value.diary_id); PlayerPrefs.Save(); }, value => failure = value);
            if (failure != null || Diary == null) { loadFailed = true; Error(failure ?? "the case diary could not be opened"); yield break; }
            if (Diary.status == "adjourned") yield return Resume();
            else if (Diary.turns != null && Diary.turns.Length > 0)
            {
                var last = Diary.turns[Diary.turns.Length - 1];
                if (last.speaker != "student") RaiseTurn(last);
                if (Diary.HasVerdict) RaiseVerdict();
            }
        }

        public IEnumerator Adjourn(string note = null)
        {
            if (!CanAdjourn) yield break;
            busy = true; NotifyStateChanged();
            string failure = null;
            yield return diaryBackend.AdjournDiary(Diary.diary_id, note, value => SetDiary(value), value => failure = value);
            busy = false;
            if (failure != null) Error(failure);
            else Raise(new CourtroomEvent(CourtroomEventType.CourtAdjourned, CourtroomCharacterIds.Judge, $"The Court rises. The appeal stands adjourned after hearing {Diary.HearingNumber}; the case diary keeps every submission for the next date.", CourtroomCameraTarget.Judge, CourtroomAnimationAction.Gavel));
            NotifyStateChanged();
        }

        public IEnumerator Resume()
        {
            if (Diary == null || Diary.status != "adjourned") yield break;
            busy = true; NotifyStateChanged();
            string failure = null; DiaryUpdateData update = null;
            yield return diaryBackend.ResumeDiary(Diary.diary_id, value => update = value, value => failure = value);
            busy = false;
            if (update == null) { Error(failure); NotifyStateChanged(); yield break; }
            SetDiary(update.diary);
            foreach (var turn in update.new_turns ?? Array.Empty<DiaryTurnData>()) RaiseTurn(turn);
            NotifyStateChanged();
        }

        public IEnumerator DeliverVerdict()
        {
            if (!CanDeliverVerdict) yield break;
            busy = true; NotifyStateChanged();
            string failure = null;
            yield return diaryBackend.DeliverVerdict(Diary.diary_id, value => SetDiary(value), value => failure = value);
            busy = false;
            if (failure != null) Error(failure); else RaiseVerdict();
            NotifyStateChanged();
        }

        public IEnumerator RefreshDiary()
        {
            if (Diary == null || busy) yield break;
            yield return diaryBackend.GetDiary(Diary.diary_id, true, value => SetDiary(value), Error, null);
        }

        /// <summary>Leave the saved case; the next hearing starts a fresh diary.</summary>
        public static void ForgetDiary(string caseId = null) { PlayerPrefs.DeleteKey(DiaryKeyFor(caseId)); PlayerPrefs.Save(); }

        private IEnumerator SubmitToDiary(string text)
        {
            DiaryUpdateData update = null; string failure = null;
            var stopwatch = Stopwatch.StartNew();
            yield return diaryBackend.SubmitDiaryTurn(Diary.diary_id, text, true, Diary.NextCounselName, value => update = value, value => failure = value);
            stopwatch.Stop(); LastBackendMilliseconds = stopwatch.ElapsedMilliseconds;
            if (update == null) { responseFailed = true; pendingSubmission = text; Error(failure); yield break; }
            responseFailed = false; pendingSubmission = null;
            SetDiary(update.diary);
            var replies = update.new_turns ?? Array.Empty<DiaryTurnData>();
            for (var index = 1; index < replies.Length; index++) RaiseTurn(replies[index]);  // index 0 is counsel's own submission
            if (Diary.status == "arguments_closed")
            {
                Raise(new CourtroomEvent(CourtroomEventType.SystemNotice, CourtroomCharacterIds.System, "Arguments are closed. The Court will now deliver its judgment.", CourtroomCameraTarget.Judge, CourtroomAnimationAction.Idle));
                busy = false;
                yield return DeliverVerdict();
            }
        }

        private void SetDiary(CaseDiaryData value) { Diary = value; DiaryChanged?.Invoke(); }

        private void RaiseTurn(DiaryTurnData turn)
        {
            if (turn == null || turn.speaker == "student") return;
            Raise(CourtroomEventAdapter.FromReply(new AgentReply { speaker = turn.speaker, text = turn.text }));
        }

        private void RaiseVerdict()
        {
            var verdict = Diary.verdict;
            Raise(new CourtroomEvent(CourtroomEventType.Verdict, CourtroomCharacterIds.Judge, $"{verdict.order} ({verdict.provision}.) {verdict.explanation}", CourtroomCameraTarget.Judge, CourtroomAnimationAction.Gavel));
        }

        public IEnumerator Submit(string text)
        {
            if (!CanSubmit || string.IsNullOrWhiteSpace(text)) yield break;
            busy = true;
            responseFailed = false;
            Raise(new CourtroomEvent(CourtroomEventType.StudentSpeak, CourtroomCharacterIds.Defence, text.Trim(), CourtroomCameraTarget.Defence));
            if (diaryBackend != null)
            {
                NotifyStateChanged();
                yield return SubmitToDiary(text.Trim());
                busy = false; NotifyStateChanged();
                yield break;
            }
            transcript.Add(new TranscriptTurn("student", text.Trim()));
            yield return Request("judge_v1");
            if (!lastRequestSucceeded) { busy = false; NotifyStateChanged(); yield break; }
            yield return AdvanceAfterJudgeReply();
            busy = false;
            NotifyStateChanged();
        }

        public IEnumerator Retry()
        {
            if (!CanRetry) yield break;
            if (loadFailed) { yield return LoadCase(); yield break; }
            busy = true;
            if (scorecardFailed) { yield return RequestScorecard(); busy = false; NotifyStateChanged(); yield break; }
            if (diaryBackend != null && pendingSubmission != null)
            {
                // The backend saves nothing when a turn fails, so the same submission is simply sent again.
                yield return SubmitToDiary(pendingSubmission);
                busy = false; NotifyStateChanged();
                yield break;
            }
            var promptVersion = pendingPromptVersion;
            yield return Request(promptVersion);
            if (lastRequestSucceeded && promptVersion == "judge_v1") yield return AdvanceAfterJudgeReply();
            busy = false;
            NotifyStateChanged();
        }

        private IEnumerator AdvanceAfterJudgeReply()
        {
            if (roundIndex == Rounds.Length - 1)
            {
                roundIndex++;
                Raise(new CourtroomEvent(CourtroomEventType.CourtAdjourned, CourtroomCharacterIds.Judge, "The Court reserves its order. Your practice feedback will appear in Case File.", CourtroomCameraTarget.Judge, CourtroomAnimationAction.Gavel));
                yield return RequestScorecard();
            }
            else
            {
                roundIndex++;
                // Mirrors the current Flutter client: State counsel opens round four only for an appellant.
                if (roundIndex == 3 && backend.UserSide == "appellant") yield return Request("state_v1");
            }
        }

        private IEnumerator RequestScorecard()
        {
            scorecardFailed = false;
            yield return backend.GetScorecard(new RespondRequest { case_id = backend.CaseId, user_side = backend.UserSide, round = "closing_order", prompt_version = "judge_v1", transcript = transcript.ToArray() },
                value => { Scorecard = value; if (scorecardCacheKey != null) { PlayerPrefs.SetString(scorecardCacheKey, JsonUtility.ToJson(value)); PlayerPrefs.Save(); } }, message => { scorecardFailed = true; Error("Feedback unavailable. Retry to request feedback without repeating your closing. " + message); });
        }

        public IEnumerator ReviewTrial(TrialEvent[] events, string sessionId = null)
        {
            if (busy) yield break;
            scorecardCacheKey = string.IsNullOrEmpty(sessionId) ? null : "NizamEQanoon.Scorecard." + sessionId;
            roundIndex = Rounds.Length;
            if (scorecardCacheKey != null && PlayerPrefs.HasKey(scorecardCacheKey))
            {
                try { Scorecard = JsonUtility.FromJson<Scorecard>(PlayerPrefs.GetString(scorecardCacheKey)); }
                catch (ArgumentException) { PlayerPrefs.DeleteKey(scorecardCacheKey); }
                if (Scorecard?.items != null) { NotifyStateChanged(); yield break; }
            }
            transcript.Clear();
            foreach (var item in events ?? Array.Empty<TrialEvent>())
                if (item.type == "StudentSpeak") transcript.Add(new TranscriptTurn("student", item.text));
            if (transcript.Count == 0) yield break;
            if (transcript.Count > 60) transcript.RemoveRange(0, transcript.Count - 60);
            roundIndex = Rounds.Length; busy = true;
            yield return RequestScorecard();
            busy = false; NotifyStateChanged();
        }

        private IEnumerator Request(string promptVersion)
        {
            AgentReply reply = null;
            string failure = null;
            pendingPromptVersion = promptVersion;
            lastRequestSucceeded = false;
            var stopwatch = Stopwatch.StartNew();
            yield return backend.Respond(new RespondRequest { case_id = backend.CaseId, user_side = backend.UserSide, round = Rounds[roundIndex], prompt_version = promptVersion, transcript = transcript.ToArray() }, value => reply = value, value => failure = value);
            stopwatch.Stop(); LastBackendMilliseconds = stopwatch.ElapsedMilliseconds;
            if (reply == null) { responseFailed = true; Error(failure); yield break; }
            transcript.Add(new TranscriptTurn(reply.speaker, reply.text));
            pendingPromptVersion = null;
            responseFailed = false;
            lastRequestSucceeded = true;
            Raise(CourtroomEventAdapter.FromReply(reply));
            if (!string.IsNullOrWhiteSpace(reply.banner)) Raise(new CourtroomEvent(CourtroomEventType.SystemNotice, CourtroomCharacterIds.System, reply.banner, CourtroomCameraTarget.WideCourtroom, CourtroomAnimationAction.Idle));
        }

        private void Error(string message) => Raise(new CourtroomEvent(CourtroomEventType.SystemNotice, CourtroomCharacterIds.System, $"Backend unavailable: {message}", CourtroomCameraTarget.WideCourtroom, CourtroomAnimationAction.Idle));
        private void Raise(CourtroomEvent courtroomEvent) { UnityEngine.Debug.Log($"Courtroom event: {courtroomEvent.type} ({courtroomEvent.speakerId})"); EventRaised?.Invoke(courtroomEvent); }
        private void NotifyStateChanged() => StateChanged?.Invoke();
    }
}
