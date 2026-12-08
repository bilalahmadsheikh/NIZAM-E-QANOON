using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace NizamEQanoon.Unity
{
    // The Case File for a user-built practice case: the user's own overview, record, grounds and issues, from the case
    // packet the service built (GET /cases/{id}). Pure, so EditMode-testable.
    public static class CaseFileFormatter
    {
        private const string Muted = "#9AA7B0";
        private static readonly Regex RecordTag = new Regex(@"^\s*-\s*\[record\.([a-z0-9_]+)\]\s*(.+)$");

        public static string Format(CaseSummary summary)
        {
            if (summary == null) return "The case file is loading.";
            var text = new StringBuilder();
            text.Append($"<b>CASE FILE  |  PRACTICE CASE</b>\n{Plain(summary.title).ToUpperInvariant()}\n<color={Muted}>{Plain(summary.review_status)}</color>\n");
            var overview = (summary.overview ?? string.Empty).Split('\n').Select(line => line.Trim())
                .Where(line => line.Length > 0 && !line.StartsWith("#") && !line.StartsWith("**")).ToList();
            var details = overview.Where(line => line.StartsWith("- ")).Select(line => line.Substring(2));
            var prose = overview.Where(line => !line.StartsWith("- "));
            text.Append($"\n<b>CASE SUMMARY</b>\n{Plain(string.Join(" ", prose))}\n<size=90%><color={Muted}>{Plain(string.Join("  ·  ", details))}</color></size>\n");
            var material = new HashSet<string>(summary.material_issues ?? Array.Empty<string>());
            var issues = (summary.issues ?? Array.Empty<CaseIssueData>()).Where(issue => issue.id != "relief").ToList();
            if (issues.Count > 0)
            {
                text.Append("\n<b>ISSUES FOR DECISION</b>\n");
                for (var index = 0; index < issues.Count; index++)
                    text.Append($"{index + 1:00}  {Plain(issues[index].question)}{(material.Contains(issues[index].id) ? string.Empty : $" <color={Muted}>(not material)</color>")}\n");
            }
            // The Case File tabs split the briefing on these headings: Summary = up to TRIAL RECORD plus YOUR TASK onwards,
            // Evidence = TRIAL RECORD up to CURRENT WITNESS, Witnesses = CURRENT WITNESS up to YOUR TASK.
            text.Append("\n<b>TRIAL RECORD</b>\n");
            string section = null;
            foreach (var raw in (summary.record ?? string.Empty).Split('\n'))
            {
                var line = raw.TrimEnd('\r');
                if (line.StartsWith("## ")) { section = line.Substring(3).Trim().ToUpperInvariant(); text.Append($"\n<color={Muted}>{Plain(section)}</color>\n"); continue; }
                var match = RecordTag.Match(line);
                if (!match.Success || section == null) continue;
                text.Append(section == "FACTS" ? $"<b>{Plain(match.Groups[1].Value.Replace('_', ' '))}</b>: {Plain(match.Groups[2].Value)}\n" : $"{Plain(match.Groups[2].Value)}\n");
            }
            text.Append("\n<b>CURRENT WITNESS</b>\nNone: an appeal is argued on the record above. Witness examination is practised in Trial Practice.\n");
            text.Append("\n<b>YOUR TASK</b>\nArgue each material issue from the record and the case's authorities. The verdict follows the decision rules over the issues you win or lose.\n");
            text.Append("\n<size=11>Unreviewed practice case built by the user; not legal advice or a prediction of any real outcome.</size>");
            return text.ToString();
        }

        // Angle brackets typed into the case builder must not become rich-text tags (TextMeshPro has no HTML entities).
        private static string Plain(string value) => (value ?? string.Empty).Replace("<", "‹").Replace(">", "›");
    }
}
