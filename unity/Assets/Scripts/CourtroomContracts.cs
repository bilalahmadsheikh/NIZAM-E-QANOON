using System;
using System.Collections.Generic;

namespace NizamEQanoon.Unity
{
    public enum CourtroomEventType
    {
        CourtStart, StudentSpeak, JudgeSpeak, LawyerSpeak, WitnessCalled, WitnessSpeak,
        Objection, JudgeRuling, EvidencePresented, ArgumentStarted, ArgumentEnded, Verdict,
        CourtAdjourned, WitnessReturned, SystemNotice, CustomExhibitPresented, WitnessFlagged
    }

    // Asset-facing actions, deliberately independent of model rigs and animation clips.
    public enum CourtroomAnimationAction { Idle, Speak, Listen, Stand, Sit, Gesture, Walk, Gavel, React }
    public enum CourtroomCameraTarget { Judge, Defence, Prosecution, Witness, Accused, WideCourtroom, Evidence }
    public enum CourtroomCharacterRole { Judge, DefenceLawyer, Prosecutor, Witness, Accused }
    public enum CourtroomCharacterState { Seated, Standing, Walking, Speaking, Listening, Waiting }
    public enum CourtroomPositionId { JudgeSeat, DefenceSeat, ProsecutorSeat, WitnessSeat, WitnessStand, AccusedSeat, ClerkSeat, DefenceStanding, ProsecutorStanding, AccusedStanding, CourtEntrance, EvidencePresentation, CrossExamination, Rostrum }

    public static class CourtroomCharacterIds
    {
        public const string Judge = "judge_01";
        public const string Defence = "defence_01";
        public const string Prosecution = "prosecutor_01";
        public const string Witness = "witness_01";
        public const string Accused = "accused_01";
        public const string System = "system";
        public const string Narrator = "narrator_01"; // the prologue's storyteller (D-412)
        public const string Clerk = "clerk_01";       // the naib court, who calls the court to order

        public static string FromBackendSpeaker(string speaker) => speaker == "judge" ? Judge : speaker == "state_counsel" ? Prosecution : Defence;
        public static string DisplayName(string id) => id == Judge ? "THE COURT" : id == Prosecution ? "STATE COUNSEL" : id == Defence ? "YOU" : id == Witness ? "WITNESS" : id == Accused ? "ACCUSED" : id == Narrator ? "NARRATOR" : id == Clerk ? "NAIB COURT" : "SYSTEM";
    }

    [Serializable]
    public class CourtroomEvent
    {
        public CourtroomEventType type;
        public string speakerId;
        public string text;
        public CourtroomAnimationAction animation;
        public CourtroomCameraTarget camera;
        public Dictionary<string, string> metadata;

        public CourtroomEvent(CourtroomEventType type, string speakerId, string text, CourtroomCameraTarget camera, CourtroomAnimationAction animation = CourtroomAnimationAction.Speak, Dictionary<string, string> metadata = null)
        {
            this.type = type;
            this.speakerId = speakerId;
            this.text = text;
            this.camera = camera;
            this.animation = animation;
            this.metadata = metadata ?? new Dictionary<string, string>();
        }
    }

    // This adapter is intentionally client-side: the existing service remains the legal authority.
    public static class CourtroomEventAdapter
    {
        public static CourtroomEvent FromReply(AgentReply reply)
        {
            var isJudge = reply.speaker == "judge";
            return new CourtroomEvent(isJudge ? CourtroomEventType.JudgeSpeak : CourtroomEventType.LawyerSpeak,
                CourtroomCharacterIds.FromBackendSpeaker(reply.speaker), reply.text,
                isJudge ? CourtroomCameraTarget.Judge : CourtroomCameraTarget.Prosecution);
        }
    }

    [Serializable] public class BackendConfig { public string baseUrl; public string caseId; public string userSide; public string mode; }
    [Serializable] public class CaseIssueData { public string id; public string question; }
    [Serializable]
    public class CaseSummary
    {
        public string case_id; public string overview; public bool reviewer_approved;
        // User-built practice cases (GET /cases/{id}) also carry these; the built-in appeal's summary leaves them empty.
        public string title; public string record; public string review_status; public bool builtin; public CaseIssueData[] issues; public string[] material_issues;
        public bool IsUserCase => !builtin && !string.IsNullOrEmpty(review_status);
    }
    [Serializable] public class AgentReply { public string speaker; public string text; public string banner; }
    [Serializable] public class ApiError { public string detail; }
    [Serializable] public class TranscriptTurn { public string speaker; public string text; public TranscriptTurn(string speaker, string text) { this.speaker = speaker; this.text = text; } }
    [Serializable] public class RespondRequest { public string case_id; public string user_side; public string round; public string prompt_version; public TranscriptTurn[] transcript; }
    [Serializable] public class ScoreItem { public string transcript_quote; public string issue; public string explanation; public string reference_id; public string improvement; }
    [Serializable] public class Scorecard { public ScoreItem[] items; public string banner; }
    [Serializable] public class PracticeHistory { public string summary; }
    [Serializable] public class TrialAction { public string type; public string text; public string subtype; public string evidence_id; public string filename; }
    [Serializable] public class TrialEventMetadata { public string evidence_id; public string outcome; public string ground; public string question_id; public string awaiting; public string headline; public string beat; }
    [Serializable] public class TrialEvent { public string type; public string speaker_id; public string text; public TrialEventMetadata metadata; }
    [Serializable] public class TrialEvidence { public string id; public string title; public string kind; public string summary; public string metadata_text; public bool inspected; public bool presented; }
    [Serializable] public class TrialObjective { public string id; public string text; public bool complete; }
    [Serializable] public class TrialPerformanceMetric { public string category; public int score; }
    [Serializable] public class TrialActionOption { public string type; public string label; public string[] subtypes; }
    [Serializable] public class CustomExhibit { public string filename; public string caption; }
    [Serializable] public class AuthorityInfo { public string id; public string title; public string citation; public string proposition; }
    [Serializable] public class TrialState { public string session_id; public string stage; public string current_turn; public string witness_state; public string difficulty; public TrialActionOption[] available_actions; public TrialObjective[] objectives; public TrialEvidence[] evidence; public TrialPerformanceMetric[] performance; public TrialEvent[] events; public TrialEvent[] history; public bool history_truncated; public TrialEvent feedback; public int score; public bool witness_flagged; public string witness_flag_reason; public CustomExhibit[] custom_exhibits; public string examination_phase; public TrialPendingQuestion pending_question; public TrialObjectionEntry[] objection_record; public TrialJudgment judgment; public TrialStory story;
        // JsonUtility never leaves a class field null: an absent question arrives as an empty object.
        public bool HasPendingQuestion => pending_question != null && !string.IsNullOrEmpty(pending_question.id); }
    // A question State counsel or the Court has put, waiting on the player's objection or silence (D-409).
    [Serializable] public class TrialPendingQuestion { public string id; public string asked_by; public string phase; public string text; public int window_seconds; }
    [Serializable] public class TrialObjectionEntry { public string question_id; public string question; public string phase; public string by; public string ground; public string outcome; public string authority_id; }
    // The trial's judgment (D-412): acquittal, life or death, what decided it, and every authority as its record holds it.
    [Serializable] public class TrialJudgment { public string outcome; public string headline; public string order; public string[] paragraphs; public TrialJudgmentFinding[] findings; public string[] angles; public string[] angle_labels; public int doubt; public int acquit_at; public int life_at; public TrialJudgmentAuthority[] authorities;
        public bool IsGiven => !string.IsNullOrEmpty(outcome); }
    [Serializable] public class TrialJudgmentFinding { public string text; public string effect; public int points; public string source; }
    [Serializable] public class TrialJudgmentAuthority { public string id; public string title; public string detail; public string text; public string record_id; }
    // The prologue the narrator tells before the court sits, and the opening of court (D-412).
    [Serializable] public class TrialStory { public string court; public string title; public string caption; public TrialStoryBeat[] beats; public string clerk; public string opening;
        public string charge; public string plea; public string plea_recorded; // D-414: CrPC ss.265-D, 265-E
        public TrialBriefing briefing; public string resumed; // D-414: the trial's case file; a saved hearing's opening
        public bool IsTold => beats != null && beats.Length > 0; }
    [Serializable] public class TrialStoryBeat { public string kicker; public string text; }
    [Serializable] public class TrialBriefing { public string summary; public string[] record; public string[] disputes; public string witness; public string task; }
}
