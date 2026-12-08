using System;
using System.Collections;

namespace NizamEQanoon.Unity
{
    // Wire contracts for the backend case diary (simulation/service/app/diary.py): an appeal argued over several hearings
    // with an argument register, concessions, an issue record, bench notes and a rule-based verdict.
    public interface ICaseDiaryBackend
    {
        IEnumerator CreateDiary(string userSide, Action<CaseDiaryData> success, Action<string> failure);
        IEnumerator GetDiary(string diaryId, bool wait, Action<CaseDiaryData> success, Action<string> failure, Action notFound);
        IEnumerator SubmitDiaryTurn(string diaryId, string text, bool advance, string speakerName, Action<DiaryUpdateData> success, Action<string> failure);
        IEnumerator AdjournDiary(string diaryId, string note, Action<CaseDiaryData> success, Action<string> failure);
        IEnumerator ResumeDiary(string diaryId, Action<DiaryUpdateData> success, Action<string> failure);
        IEnumerator DeliverVerdict(string diaryId, Action<CaseDiaryData> success, Action<string> failure);
    }

    [Serializable] public class DiaryTurnData { public string speaker; public string speaker_name; public string kind; public string text; public string round; public int hearing; public string at; public string[] citations; }
    [Serializable] public class DiaryCounselData { public string name; public string side; public string role; }
    [Serializable] public class DiaryHearingData { public int number; public string opened_at; public string closed_at; public string adjournment_note; }
    [Serializable] public class DiaryArgumentData { public string id; public string side; public string issue_id; public string claim; public string quote; public string method; public string status; public string[] authority_ids; public string[] answered_by; public int turn; public int hearing; }
    [Serializable] public class DiaryConcessionData { public string id; public string side; public string issue_id; public string quote; public int turn; public int hearing; }
    [Serializable] public class DiaryIssueChangeData { public int turn; public int hearing; public string from_status; public string to_status; public string reason; public string method; public string[] argument_ids; }
    [Serializable] public class DiaryIssueData { public string issue_id; public string question; public string status; public DiaryIssueChangeData[] history; }
    [Serializable] public class DiaryBenchQuestionData { public string id; public string issue_id; public string text; public string status; public int turn; public int hearing; public string[] answered_by; }
    [Serializable] public class VerdictFindingData { public string issue_id; public string question; public string status; public string recorded_reason; public string[] basis; }
    [Serializable] public class VerdictReasonData { public string issue_id; public string text; public string method; }
    [Serializable] public class VerdictData { public string outcome; public string order; public string provision; public string rule; public string explanation; public string rules_id; public string rules_version; public string review_status; public string delivered_at; public VerdictFindingData[] findings; public VerdictReasonData[] reasons; public string[] feedback; }

    [Serializable]
    public class CaseDiaryData
    {
        public string diary_id; public string case_id; public string user_side; public string status; public string round; public int turn_seconds; public string turn_deadline; public string created_at; public string updated_at;
        public DiaryHearingData[] hearings; public DiaryTurnData[] turns; public DiaryCounselData[] team; public DiaryArgumentData[] arguments; public DiaryConcessionData[] concessions;
        public DiaryIssueData[] issues; public DiaryBenchQuestionData[] bench_questions; public int[] indexed_turns; public VerdictData verdict;
        // JsonUtility never leaves a nested serializable object null, so "no verdict yet" is an empty one.
        public bool HasVerdict => verdict != null && !string.IsNullOrEmpty(verdict.outcome);
        public int HearingNumber => hearings == null || hearings.Length == 0 ? 1 : hearings[hearings.Length - 1].number;
        public string NextCounselName
        {
            get
            {
                var counsel = team == null ? Array.Empty<DiaryCounselData>() : Array.FindAll(team, member => member.side == user_side);
                if (counsel.Length == 0) return string.Empty;
                var submitted = turns == null ? 0 : Array.FindAll(turns, turn => turn.speaker == "student").Length;
                return counsel[submitted % counsel.Length].name;
            }
        }
    }

    [Serializable] public class DiaryUpdateData { public CaseDiaryData diary; public DiaryTurnData[] new_turns; public bool indexing_pending; }
    [Serializable] public class CreateDiaryBody { public string user_side; public string case_id; }

    // The cases a hearing can be argued on (GET /cases): the built-in appeal and the user's own practice cases, which are
    // built in the browser case builder (GET /builder) from a guided form or an uploaded case file.
    public interface ICaseLibraryBackend
    {
        string BuilderUrl { get; }
        IEnumerator ListCases(Action<CaseListingData[]> success, Action<string> failure);
    }

    [Serializable] public class CaseListingData { public string case_id; public string title; public bool builtin; public string case_type; public string review_status; public string created_at; }
    [Serializable] public class CaseListingList { public CaseListingData[] items; }
    [Serializable] public class DiaryTurnBody { public string text; public bool advance = true; public string speaker_name; }
    [Serializable] public class AdjournBody { public string note; }
}
