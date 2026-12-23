using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;

namespace NizamEQanoon.Unity
{
    // Renders the backend case diary as the Case Diary panel's rich text: judgment (once delivered), issue record, pending
    // bench questions, both sides' registered submissions, concessions and the hearing history. Pure, so EditMode-testable.
    public static class CaseDiaryFormatter
    {
        private const string Gold = "#E0B866", Green = "#8FD19E", Red = "#E88C7D", Muted = "#9AA7B0";

        /// <param name="caseTitle">A user-built practice case's title; null for the built-in appeal.</param>
        public static string Format(CaseDiaryData diary, string caseTitle = null)
        {
            if (diary == null) return "The case diary is loading.";
            var text = new StringBuilder();
            var hearing = diary.HearingNumber;
            var side = diary.user_side == "state" ? "State" : "appellant";
            if (string.IsNullOrEmpty(caseTitle)) text.Append($"<b>CASE DIARY  |  CRIMINAL APPEAL 247/2026</b>\nAHMED KHAN v. THE STATE  |  you appear for the {side}\n");
            else text.Append($"<b>CASE DIARY  |  PRACTICE CASE (UNREVIEWED)</b>\n{Plain(caseTitle).ToUpperInvariant()}  |  you appear for the {side}\n");
            text.Append($"<color={Muted}>Hearing {hearing}  ·  {StatusLabel(diary)}</color>\n");

            if (diary.HasVerdict) AppendVerdict(text, diary.verdict);

            text.Append("\n<b>ISSUES</b>\n");
            foreach (var issue in diary.issues ?? Array.Empty<DiaryIssueData>())
            {
                var last = issue.history != null && issue.history.Length > 0 ? issue.history[issue.history.Length - 1] : null;
                text.Append($"<color={IssueColour(issue.status)}>●</color> <b>{Label(issue.issue_id)}</b>: {IssueStatus(issue.status)}");
                if (last != null) text.Append($"\n   <size=90%><color={Muted}>{Plain(last.reason)} ({string.Join(", ", last.argument_ids ?? Array.Empty<string>())})</color></size>");
                text.Append('\n');
            }

            var open = (diary.bench_questions ?? Array.Empty<DiaryBenchQuestionData>()).Where(question => question.status == "open").ToList();
            if (open.Count > 0)
            {
                text.Append("\n<b>PENDING BENCH QUESTIONS</b>\n");
                foreach (var question in open) text.Append($"{question.id} ({Label(question.issue_id)}): {Plain(question.text)}\n");
            }

            var arguments = diary.arguments ?? Array.Empty<DiaryArgumentData>();
            AppendArguments(text, "YOUR SUBMISSIONS", arguments.Where(entry => entry.side == diary.user_side));
            AppendArguments(text, "OPPOSING SUBMISSIONS", arguments.Where(entry => entry.side != diary.user_side));
            if (arguments.Length == 0) text.Append("\n<color=" + Muted + ">No submissions are on the register yet. Each one you make is recorded with its exact words.</color>\n");

            var concessions = diary.concessions ?? Array.Empty<DiaryConcessionData>();
            if (concessions.Length > 0)
            {
                text.Append("\n<b>CONCESSIONS</b>  <size=85%><color=" + Muted + ">(bind the party that made them)</color></size>\n");
                foreach (var concession in concessions)
                    text.Append($"{concession.id}  {(concession.side == diary.user_side ? "You" : "Opponent")} · {Label(concession.issue_id)}: “{Plain(concession.quote)}”\n");
            }

            text.Append("\n<b>HEARINGS</b>\n");
            foreach (var item in diary.hearings ?? Array.Empty<DiaryHearingData>())
            {
                text.Append($"Hearing {item.number}: opened {Date(item.opened_at)}");
                if (!string.IsNullOrEmpty(item.closed_at)) text.Append($", adjourned {Date(item.closed_at)}{(string.IsNullOrWhiteSpace(item.adjournment_note) ? string.Empty : " " + Plain(item.adjournment_note))}");
                text.Append('\n');
            }
            text.Append($"\n<size=80%><color={Muted}>Practice case; outcomes follow draft decision rules pending legal review. Not legal advice.</color></size>");
            return text.ToString();
        }

        private static void AppendVerdict(StringBuilder text, VerdictData verdict)
        {
            var colour = verdict.outcome == "acquittal" ? Green : Red;
            // D-407: when counsel last argued in Urdu the verdict arrives in Urdu (its English kept by the service). Its
            // headings then carry their Urdu, and each reason's issue name sits on its own line, so the Urdu line holds
            // no tag in its middle (UrduText.ForPanel turns whole lines).
            var urdu = UrduText.HasUrdu(verdict.order) || UrduText.HasUrdu(verdict.explanation);
            text.Append(urdu ? "\n<b>JUDGMENT</b>\n<b>فیصلہ</b>\n" : "\n<b>JUDGMENT</b>\n");
            text.Append($"<color={colour}><b>{Plain(verdict.order)}</b></color>\n<size=90%>{Plain(verdict.provision)}  ·  {Plain(verdict.explanation)}</size>\n");
            foreach (var reason in verdict.reasons ?? Array.Empty<VerdictReasonData>())
            {
                if (urdu) text.Append($"\n<b>{UrduLabel(reason.issue_id)}</b>\n{Plain(reason.text)}\n");
                else text.Append($"\n<b>{Label(reason.issue_id)}.</b> {Plain(reason.text)}\n");
            }
            if (verdict.feedback != null && verdict.feedback.Length > 0)
            {
                text.Append(urdu ? "\n<b>FEEDBACK</b>\n<b>رائے</b>\n" : "\n<b>FEEDBACK</b>\n");
                foreach (var item in verdict.feedback) text.Append($"• {Plain(item)}\n");
            }
        }

        // The built-in appeal's issues and the practice packets' one issue, in Urdu (drafted, not yet read by a native
        // speaker or the lawyer); any other issue keeps its English name.
        private static readonly Dictionary<string, string> UrduIssues = new Dictionary<string, string>
        {
            ["chain"] = "واقعات کا تسلسل", ["identification"] = "شناخت", ["recovery"] = "برآمدگی",
            ["reasonable_doubt"] = "معقول شک", ["relief"] = "دادرسی", ["merits"] = "مقدمے کا میرٹ",
        };

        public static string UrduLabel(string id) => id != null && UrduIssues.TryGetValue(id, out var urdu) ? urdu : Label(id);

        private static void AppendArguments(StringBuilder text, string heading, IEnumerable<DiaryArgumentData> entries)
        {
            var list = entries.ToList();
            if (list.Count == 0) return;
            text.Append($"\n<b>{heading}</b>\n");
            foreach (var entry in list)
            {
                var status = entry.status == "answered" ? $"answered by {string.Join(", ", entry.answered_by ?? Array.Empty<string>())}" : "unanswered";
                text.Append($"{entry.id}  <color={Muted}>{Label(entry.issue_id)} · {status}</color>\n   “{Plain(entry.quote)}”\n");
            }
        }

        public static string StatusLabel(CaseDiaryData diary)
        {
            switch (diary.status)
            {
                case "in_hearing": return "in hearing  ·  " + RoundLabel(diary.round);
                case "adjourned": return "adjourned; resume to continue";
                case "arguments_closed": return "arguments closed; judgment pending";
                case "decided": return "decided";
                default: return diary.status ?? string.Empty;
            }
        }

        public static string RoundLabel(string round)
        {
            switch (round)
            {
                case "opening": return "opening submissions";
                case "grounds": return "grounds of appeal";
                case "bench": return "questions from the bench";
                case "response_rebuttal": return "State's response and rebuttal";
                case "closing_order": return "closing submissions";
                default: return round ?? string.Empty;
            }
        }

        private static string IssueStatus(string status) => status == "established" ? "ESTABLISHED" : status == "not_established" ? "NOT ESTABLISHED" : "open";
        private static string IssueColour(string status) => status == "established" ? Red : status == "not_established" ? Green : Muted;
        public static string Label(string id) => string.IsNullOrEmpty(id) ? string.Empty : char.ToUpperInvariant(id[0]) + id.Substring(1).Replace('_', ' ');
        private static string Date(string timestamp) => string.IsNullOrEmpty(timestamp) || timestamp.Length < 10 ? timestamp ?? string.Empty : timestamp.Substring(0, 10);
        private static string Plain(string value) => (value ?? string.Empty).Replace("<", "‹").Replace(">", "›");
    }
}
