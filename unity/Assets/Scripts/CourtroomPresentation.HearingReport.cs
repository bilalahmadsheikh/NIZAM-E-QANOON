using System.Collections;
using System.Collections.Generic;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace NizamEQanoon.Unity
{
    // The trial exercise's payoff (D-410): a hearing report read from the backend's own record (points by category,
    // every objection taken or let pass and how the Court ruled, exhibits used). It records procedure; like the
    // record it is built from, it never says who was guilty or grades the wording of an argument.
    public sealed partial class CourtroomPresentation
    {
        private TrialState reportState;
        private GameObject hearingReportPanel;
        private Coroutine reportMotion;

        private static readonly Color Brass = new Color(.83f, .65f, .34f), Gain = new Color(.42f, .72f, .60f), Loss = new Color(.88f, .54f, .48f),
            Steel = new Color(.55f, .66f, .74f), Quiet = new Color(.62f, .66f, .63f);

        public void SetTrialReport(TrialState value) => reportState = value;
        public void ShowHearingReport() { if (!TryShowHearingReport()) return; if (trialActions != null) trialActions.gameObject.SetActive(false); }

        // Clears the finished hearing and starts a new one at once (the scene reloads and begins on load).
        private void PractiseAgain()
        {
            PlayerPrefs.DeleteKey("NizamEQanoon.TrialSession");
            CourtroomSimulation.ForgetDiary(simulation?.CaseId);
            beginOnLoad = true;
            SceneManager.LoadScene(SceneManager.GetActiveScene().name);
        }

        private bool TryShowHearingReport()
        {
            if (!trialMode || reportState == null || reportState.stage != "complete") return false;
            if (hearingReportPanel != null) Destroy(hearingReportPanel);
            // A dimmed backdrop holds the report: the hearing behind it steps back, and stray clicks stay off it.
            hearingReportPanel = new GameObject("Hearing Report Backdrop", typeof(Image)); hearingReportPanel.transform.SetParent(uiRoot, false);
            var dim = hearingReportPanel.GetComponent<RectTransform>(); dim.anchorMin = Vector2.zero; dim.anchorMax = Vector2.one; dim.offsetMin = dim.offsetMax = Vector2.zero;
            hearingReportPanel.GetComponent<Image>().color = new Color(.01f, .02f, .03f, .72f);
            BuildHearingReport(reportState, hearingReportPanel.transform);
            hearingReportPanel.transform.SetAsLastSibling();
            FadeInPanel(hearingReportPanel);
            return true;
        }

        private GameObject BuildHearingReport(TrialState report, Transform parent)
        {
            var font = DefaultFont();
            var panel = new GameObject("Hearing Report", typeof(Image)); panel.transform.SetParent(parent, false);
            var rect = panel.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.sizeDelta = new Vector2(860, 520); rect.anchoredPosition = new Vector2(0, 20);
            ApplyElevatedChrome(panel.GetComponent<Image>(), ModalTone, 1f, true);

            var title = CreateTextAt(panel.transform, "Card Title", new Vector2(0, 1), Vector2.one, new Vector2(36, -64), new Vector2(-36, -22), TextAnchor.MiddleLeft, font, 26);
            title.richText = true; title.text = "HEARING REPORT  <size=70%>" + CourtroomUrduLabels.Shaped("HEARING REPORT") + "</size>"; title.color = Brass; title.characterSpacing = 4;
            var subtitle = CreateTextAt(panel.transform, "Card Subtitle", new Vector2(0, 1), Vector2.one, new Vector2(36, -88), new Vector2(-36, -62), TextAnchor.MiddleLeft, font, 12);
            subtitle.text = "A record of procedure in this practice hearing, from the Court's own record. It is not a decision on guilt."; subtitle.color = Quiet;
            AddRule(panel.transform, -98);

            var animated = new List<RectTransform>();
            var counters = new List<(TMP_Text text, int value, bool signed)>();

            // Left: the points, as a headline and by category.
            var points = CreateTextAt(panel.transform, "Card Points", new Vector2(0, 1), new Vector2(0, 1), new Vector2(36, -196), new Vector2(316, -108), TextAnchor.MiddleLeft, font, 64);
            points.color = Brass; points.fontStyle = FontStyles.Bold; counters.Add((points, report.score, false)); animated.Add(points.rectTransform);
            var pointsLabel = CreateTextAt(panel.transform, "Card Points Label", new Vector2(0, 1), new Vector2(0, 1), new Vector2(38, -222), new Vector2(316, -196), TextAnchor.MiddleLeft, font, 12);
            pointsLabel.richText = true; pointsLabel.text = "PROCEDURE POINTS  " + CourtroomUrduLabels.Shaped("PROCEDURE POINTS"); pointsLabel.color = Quiet; pointsLabel.characterSpacing = 3;

            var y = -240f;
            foreach (var metric in report.performance ?? new TrialPerformanceMetric[0])
            {
                var row = Row(panel.transform, "Card Metric " + metric.category, new Vector2(36, y - 34), new Vector2(316, y));
                var name = CreateTextAt(row, "Card Name", Vector2.zero, Vector2.one, new Vector2(14, 0), new Vector2(-70, 0), TextAnchor.MiddleLeft, font, 14);
                name.richText = true; name.text = metric.category + "  <size=86%>" + CourtroomUrduLabels.Shaped(metric.category) + "</size>";
                var value = CreateTextAt(row, "Card Value", Vector2.zero, Vector2.one, new Vector2(-70, 0), new Vector2(-14, 0), TextAnchor.MiddleRight, font, 18);
                value.fontStyle = FontStyles.Bold; value.color = metric.score > 0 ? Gain : metric.score < 0 ? Loss : Quiet;
                counters.Add((value, metric.score, true)); animated.Add(row); y -= 40f;
            }
            var exhibits = report.evidence ?? new TrialEvidence[0];
            var used = CreateTextAt(panel.transform, "Card Exhibits", new Vector2(0, 1), new Vector2(0, 1), new Vector2(38, y - 30), new Vector2(316, y - 4), TextAnchor.MiddleLeft, font, 13);
            used.text = $"Exhibits  ·  {exhibits.Count(item => item.inspected)}/{exhibits.Length} reviewed  ·  {exhibits.Count(item => item.presented)}/{exhibits.Length} presented"; used.color = Quiet; animated.Add(used.rectTransform);

            // Right: the turning points, in the order they happened.
            var momentsHead = CreateTextAt(panel.transform, "Card Moments Head", new Vector2(0, 1), Vector2.one, new Vector2(350, -134), new Vector2(-36, -108), TextAnchor.MiddleLeft, font, 13);
            momentsHead.richText = true; momentsHead.text = "KEY MOMENTS  " + CourtroomUrduLabels.Shaped("KEY MOMENTS"); momentsHead.color = Quiet; momentsHead.characterSpacing = 3;
            var moments = report.objection_record ?? new TrialObjectionEntry[0];
            var shown = moments.Take(6).ToArray();
            y = -142f;
            if (shown.Length == 0)
            {
                var none = CreateTextAt(panel.transform, "Card None", new Vector2(0, 1), Vector2.one, new Vector2(350, y - 40), new Vector2(-36, y), TextAnchor.MiddleLeft, font, 14);
                none.text = "No objection was taken, and none that lay was let pass."; none.color = Quiet;
            }
            foreach (var entry in shown)
            {
                var (stamp, tone) = Outcome(entry);
                var row = Row(panel.transform, "Card Moment", new Vector2(350, y - 46), new Vector2(824, y));
                var edge = new GameObject("Edge", typeof(Image)); edge.transform.SetParent(row, false);
                var edgeRect = edge.GetComponent<RectTransform>(); edgeRect.anchorMin = Vector2.zero; edgeRect.anchorMax = new Vector2(0, 1); edgeRect.offsetMin = Vector2.zero; edgeRect.offsetMax = new Vector2(3, 0);
                edge.GetComponent<Image>().color = tone; edge.GetComponent<Image>().raycastTarget = false;
                var phase = CreateTextAt(row, "Card Phase", new Vector2(0, .5f), new Vector2(0, 1), new Vector2(14, 0), new Vector2(70, -4), TextAnchor.MiddleLeft, font, 10);
                phase.text = PhaseName(entry.phase); phase.color = Quiet; phase.characterSpacing = 2;
                var who = CreateTextAt(row, "Card Who", new Vector2(0, .5f), new Vector2(1, 1), new Vector2(72, 0), new Vector2(-150, -4), TextAnchor.MiddleLeft, font, 14);
                who.text = (entry.by == "defence" ? (entry.outcome == "missed" ? "Let pass" : "You objected") : "State counsel objected") + "  ·  " + CourtroomTrialController.GroundLabel(entry.ground);
                var question = CreateTextAt(row, "Card Question", Vector2.zero, new Vector2(1, .5f), new Vector2(72, 4), new Vector2(-150, 0), TextAnchor.MiddleLeft, font, 11);
                question.text = "“" + entry.question + "”"; question.color = Quiet; question.fontStyle = FontStyles.Italic; question.textWrappingMode = TextWrappingModes.NoWrap; question.overflowMode = TextOverflowModes.Ellipsis;
                var mark = CreateTextAt(row, "Card Stamp", new Vector2(1, 0), Vector2.one, new Vector2(-146, 0), new Vector2(-12, 0), TextAnchor.MiddleRight, font, 13);
                mark.richText = true; mark.text = stamp + "\n<size=80%>" + CourtroomUrduLabels.Shaped(stamp) + "</size>"; mark.color = tone; mark.fontStyle = FontStyles.Bold;
                animated.Add(row); y -= 52f;
            }
            if (moments.Length > shown.Length)
            {
                var more = CreateTextAt(panel.transform, "Card More", new Vector2(0, 1), Vector2.one, new Vector2(350, y - 22), new Vector2(-36, y), TextAnchor.MiddleLeft, font, 11);
                more.text = $"+{moments.Length - shown.Length} more in the Case File."; more.color = Quiet;
            }

            AddRule(panel.transform, -452);
            var record = CreateMenuButton(panel.transform, "Open Case File", new Vector2(-200, -228), new Vector2(190, 40), new Color(0.17f, 0.34f, 0.29f)); record.onClick.AddListener(() => ShowCaseFile(false));
            var again = CreateMenuButton(panel.transform, "Practise Again", new Vector2(10, -228), new Vector2(210, 40), new Color(0.54f, 0.38f, 0.09f)); again.onClick.AddListener(PractiseAgain);
            var close = CreateMenuButton(panel.transform, "Close", new Vector2(205, -228), new Vector2(130, 40), new Color(0.07f, 0.10f, 0.09f)); close.onClick.AddListener(() => parent.gameObject.SetActive(false));

            if (reportMotion != null) StopCoroutine(reportMotion);
            reportMotion = StartCoroutine(ReportEntrance(animated, counters));
            return panel;
        }

        private static (string stamp, Color tone) Outcome(TrialObjectionEntry entry)
        {
            var mine = entry.by == "defence";
            switch (entry.outcome)
            {
                case "sustained": return ("SUSTAINED", mine ? Gain : Loss);
                case "overruled": return ("OVERRULED", mine ? Loss : Gain);
                case "wrong_ground": return ("WRONG GROUND", Loss);
                case "missed": return ("MISSED", Loss);
                default: return ("RESERVED", Steel);
            }
        }
        private static string PhaseName(string phase) => phase == "chief" ? "CHIEF" : phase == "cross" ? "CROSS" : phase == "re" ? "RE-EXAM" : (phase ?? string.Empty).ToUpperInvariant();

        private static RectTransform Row(Transform parent, string name, Vector2 bottomLeft, Vector2 topRight)
        {
            var row = new GameObject(name, typeof(Image), typeof(CanvasGroup)); row.transform.SetParent(parent, false);
            var rect = row.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(0, 1); rect.pivot = new Vector2(0, 1);
            rect.anchoredPosition = new Vector2(bottomLeft.x, topRight.y); rect.sizeDelta = new Vector2(topRight.x - bottomLeft.x, topRight.y - bottomLeft.y);
            var image = row.GetComponent<Image>(); image.color = new Color(.045f, .07f, .09f, .92f); image.raycastTarget = false;
            return rect;
        }
        private static void AddRule(Transform parent, float y)
        {
            var rule = new GameObject("Rule", typeof(Image)); rule.transform.SetParent(parent, false);
            var rect = rule.GetComponent<RectTransform>(); rect.anchorMin = new Vector2(0, 1); rect.anchorMax = Vector2.one; rect.offsetMin = new Vector2(36, y); rect.offsetMax = new Vector2(-36, y + 1);
            rule.GetComponent<Image>().color = new Color(1f, 1f, 1f, .08f); rule.GetComponent<Image>().raycastTarget = false;
        }

        // Rows rise in one after another while the numbers count up from zero; reduced motion shows them at once.
        private IEnumerator ReportEntrance(List<RectTransform> rows, List<(TMP_Text text, int value, bool signed)> counters)
        {
            string Format(int value, bool signed) => signed && value > 0 ? "+" + value : value.ToString();
            var groups = rows.Select(row => row.GetComponent<CanvasGroup>() ?? row.gameObject.AddComponent<CanvasGroup>()).ToList();
            var homes = rows.Select(row => row.anchoredPosition).ToList();
            var duration = UiMotion.ReduceMotion ? 0f : .55f + rows.Count * .06f; var start = Time.unscaledTime;
            for (var t = 0f; t < duration; t = Time.unscaledTime - start)
            {
                for (var index = 0; index < rows.Count; index++)
                {
                    if (rows[index] == null) continue;
                    var eased = 1f - Mathf.Pow(1f - Mathf.Clamp01((t - index * .06f) / .28f), 3f);
                    rows[index].anchoredPosition = homes[index] + new Vector2(0, -10f * (1f - eased)); groups[index].alpha = eased;
                }
                var progress = 1f - Mathf.Pow(1f - Mathf.Clamp01(t / duration), 2f);
                foreach (var counter in counters) if (counter.text != null) counter.text.text = Format(Mathf.RoundToInt(counter.value * progress), counter.signed);
                yield return null;
            }
            for (var index = 0; index < rows.Count; index++) if (rows[index] != null) { rows[index].anchoredPosition = homes[index]; groups[index].alpha = 1f; }
            foreach (var counter in counters) if (counter.text != null) counter.text.text = Format(counter.value, counter.signed);
            reportMotion = null;
        }
    }
}
