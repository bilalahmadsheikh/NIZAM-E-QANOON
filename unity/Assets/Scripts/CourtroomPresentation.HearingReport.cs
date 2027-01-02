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
    // every objection taken or let pass and how the Court ruled, exhibits used). Since D-412 the Court also gives its
    // judgment, built on the service from what the examination drew out and the lines argued in closing; this page shows
    // it beside the record of procedure, the authorities as their records give them.
    public sealed partial class CourtroomPresentation
    {
        private TrialState reportState;
        private GameObject hearingReportPanel;
        private Coroutine reportMotion;

        private static readonly Color Brass = new Color(.83f, .65f, .34f), Gain = new Color(.42f, .72f, .60f), Loss = new Color(.88f, .54f, .48f),
            Steel = new Color(.64f, .72f, .67f), Quiet = new Color(.62f, .66f, .63f);

        public void SetTrialReport(TrialState value) => reportState = value;
        public void ShowHearingReport()
        {
            if (reportWaiting) return;
            if (stampMotion != null && isActiveAndEnabled) { StartCoroutine(ReportAfterStamp()); return; } // the verdict is read on its own first
            OpenHearingReport();
        }
        private bool reportWaiting;
        // The verdict line and its banner arrive in the same frame, in either order: one frame is let pass before looking for the banner.
        private System.Collections.IEnumerator ReportAfterStamp() { reportWaiting = true; yield return null; while (stampMotion != null) yield return null; reportWaiting = false; OpenHearingReport(); }
        private void OpenHearingReport() { if (!TryShowHearingReport()) return; if (trialActions != null) trialActions.gameObject.SetActive(false); }

        // Clears the finished hearing and starts a new one at once (the scene reloads and begins on load).
        private void PractiseAgain()
        {
            PlayerPrefs.DeleteKey(TrialCases.SessionKey);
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
            hearingReportPanel.GetComponent<Image>().color = new Color(.015f, .025f, .02f, .76f);
            BuildHearingReport(reportState, hearingReportPanel.transform);
            hearingReportPanel.transform.SetAsLastSibling();
            FadeInPanel(hearingReportPanel);
            return true;
        }

        private GameObject BuildHearingReport(TrialState report, Transform parent)
        {
            var font = DefaultFont();
            var judgment = report.judgment != null && report.judgment.IsGiven ? report.judgment : null;
            var height = judgment != null ? 676f : 520f;
            var panel = new GameObject("Hearing Report", typeof(Image)); panel.transform.SetParent(parent, false);
            var rect = panel.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.sizeDelta = new Vector2(judgment != null ? 920 : 860, height); rect.anchoredPosition = new Vector2(0, 10);
            ApplyElevatedChrome(panel.GetComponent<Image>(), ModalTone, 1f, true);

            var title = CreateTextAt(panel.transform, "Card Title", new Vector2(0, 1), Vector2.one, new Vector2(36, -64), new Vector2(-36, -22), TextAnchor.MiddleLeft, CourtroomStyle.SerifStrong ?? font, 26);
            title.richText = true; title.color = Brass; title.characterSpacing = 4;
            var subtitle = CreateTextAt(panel.transform, "Card Subtitle", new Vector2(0, 1), Vector2.one, new Vector2(36, -88), new Vector2(-36, -62), TextAnchor.MiddleLeft, font, 12);
            subtitle.color = Quiet;
            AddRule(panel.transform, -98);

            // The hearing's record of procedure and, once the Court has given it, the judgment (D-412), each on its own page.
            var hearingPage = Page(panel.transform, "Hearing Page");
            var hearingRows = new List<RectTransform>(); var hearingCounters = new List<(TMP_Text text, int value, bool signed)>();
            BuildProcedurePage(report, hearingPage, hearingRows, hearingCounters);
            RectTransform judgmentPage = null; var judgmentRows = new List<RectTransform>(); var judgmentCounters = new List<(TMP_Text text, int value, bool signed)>();
            if (judgment != null) { judgmentPage = Page(panel.transform, "Judgment Page"); BuildJudgmentPage(judgment, judgmentPage, judgmentRows, judgmentCounters); }

            // The Judge's own judgment is then read by a High Court (D-429), on a page of its own.
            var appeal = report.IsJudge && report.appeal != null && report.appeal.IsGiven ? report.appeal : null;
            RectTransform appealPage = null; Button appealTab = null;
            if (appeal != null) { appealPage = Page(panel.transform, "Appeal Page"); BuildAppealPage(appeal, appealPage); appealPage.gameObject.SetActive(false); }

            Button judgmentTab = null, hearingTab = null;
            void ShowAppeal()
            {
                hearingPage.gameObject.SetActive(false); judgmentPage?.gameObject.SetActive(false); appealPage.gameObject.SetActive(true);
                title.text = "ON APPEAL  <size=70%>" + CourtroomUrduLabels.Shaped("ON APPEAL") + "</size>"; subtitle.text = "What a High Court would do with your judgment, by the rules its reported cases state.";
                Tab(judgmentTab, false); Tab(hearingTab, false); Tab(appealTab, true);
            }
            void Show(bool judged)
            {
                if (appealPage != null) appealPage.gameObject.SetActive(false); if (appealTab != null) Tab(appealTab, false);
                if (judgmentPage != null) judgmentPage.gameObject.SetActive(judged);
                hearingPage.gameObject.SetActive(!judged);
                title.text = judged ? "JUDGMENT  <size=70%>" + CourtroomUrduLabels.Shaped("JUDGMENT") + "</size>" : "HEARING REPORT  <size=70%>" + CourtroomUrduLabels.Shaped("HEARING REPORT") + "</size>";
                subtitle.text = judged ? report.IsJudge ? "Your judgment, and the points you rested it on. A training case: the law and the authorities are real." : "The Court's judgment on what the examination drew out and the case argued in closing. A training case: the law and the authorities are real."
                    : "A record of procedure in this hearing, from the Court's own record.";
                if (judgmentTab != null) { Tab(judgmentTab, judged); Tab(hearingTab, !judged); }
                if (reportMotion != null) StopCoroutine(reportMotion);
                reportMotion = StartCoroutine(judged ? ReportEntrance(judgmentRows, judgmentCounters) : ReportEntrance(hearingRows, hearingCounters));
            }
            if (judgment != null)
            {
                judgmentTab = CreateMenuButton(panel.transform, "Judgment", new Vector2(240, height / 2 - 44), new Vector2(140, 36), TabIdle); judgmentTab.onClick.AddListener(() => Show(true));
                hearingTab = CreateMenuButton(panel.transform, "Hearing", new Vector2(380, height / 2 - 44), new Vector2(124, 36), TabIdle); hearingTab.onClick.AddListener(() => Show(false));
                if (appeal != null) { appealTab = CreateMenuButton(panel.transform, "On Appeal", new Vector2(104, height / 2 - 44), new Vector2(124, 36), TabIdle); appealTab.onClick.AddListener(ShowAppeal); }
            }

            AddRule(panel.transform, -(height - 68));
            var buttonsY = -(height / 2 - 40);
            var record = CreateMenuButton(panel.transform, "Open Case File", new Vector2(-196, buttonsY), new Vector2(190, 40), new Color(0.17f, 0.34f, 0.29f)); record.onClick.AddListener(() => ShowCaseFile(false));
            var again = CreateMenuButton(panel.transform, "Practise Again", new Vector2(20, buttonsY), new Vector2(210, 40), new Color(0.54f, 0.38f, 0.09f)); again.onClick.AddListener(PractiseAgain);
            var close = CreateMenuButton(panel.transform, "Close", new Vector2(216, buttonsY), new Vector2(150, 40), new Color(0.07f, 0.10f, 0.09f)); close.onClick.AddListener(() => parent.gameObject.SetActive(false));
            Show(judgment != null);
            return panel;
        }

        private void BuildAppealPage(TrialAppeal appeal, RectTransform page)
        {
            var tone = appeal.outcome == "upheld" ? Gain : appeal.outcome == "altered" ? Brass : Loss;
            var verdict = CreateTextAt(page, "Appeal Verdict", new Vector2(0, 1), Vector2.one, new Vector2(36, -156), new Vector2(-36, -108), TextAnchor.MiddleLeft, CourtroomStyle.SerifStrong ?? DefaultFont(), 30);
            verdict.text = appeal.headline ?? string.Empty; verdict.color = tone; verdict.enableAutoSizing = true; verdict.fontSizeMin = 18; verdict.fontSizeMax = 30;
            var body = CreateScrollableTextAt(page, "Appeal Text", Vector2.zero, Vector2.one, new Vector2(36, 78), new Vector2(-30, -168), TextAnchor.UpperLeft, CourtroomStyle.Serif ?? DefaultFont(), 16, out var scroll);
            body.color = CourtroomStyle.Ink; body.lineSpacing = 4;
            var text = string.Join("\n\n", (appeal.paragraphs ?? new string[0]).Select(PlainText));
            var cited = (appeal.authorities ?? new string[0]).Select(id => namedLaws.Find(card => card.id == id)).Where(card => card != null).Select(card => PlainText(card.title) + (string.IsNullOrEmpty(card.detail) ? string.Empty : ", " + PlainText(card.detail))).ToArray();
            if (cited.Length > 0) text += "\n\n<color=#D4A557>The law it rests on</color>\n" + string.Join("\n", cited);
            SetScrollableText(body, scroll, text, true);
        }

        private static readonly Color TabIdle = new Color(.07f, .10f, .09f), TabActive = new Color(.54f, .38f, .09f);
        private static void Tab(Button tab, bool active)
        {
            tab.GetComponent<Image>().color = active ? TabActive : TabIdle;
            var label = tab.GetComponentInChildren<TMP_Text>(); if (label != null) label.color = active ? new Color(.98f, .95f, .88f) : Quiet;
        }

        // The case names its own two sentences (D-466); a judgment kept from before it did is the murder trial's.
        private static string Screened(string sentence, string otherwise) => (string.IsNullOrEmpty(sentence) ? otherwise : sentence).ToUpperInvariant();

        private static RectTransform Page(Transform panel, string name)
        {
            var page = new GameObject(name, typeof(RectTransform)).GetComponent<RectTransform>(); page.SetParent(panel, false);
            page.anchorMin = Vector2.zero; page.anchorMax = Vector2.one; page.offsetMin = page.offsetMax = Vector2.zero;
            return page;
        }

        // The judgment (D-412): the verdict and the order, how much doubt the defence raised against where the Court's
        // lines fall, the lines argued in closing, what decided it, and the authorities the judgment rests on.
        private void BuildJudgmentPage(TrialJudgment judgment, RectTransform page, List<RectTransform> animated, List<(TMP_Text text, int value, bool signed)> counters)
        {
            var font = DefaultFont();
            var acquitted = judgment.outcome == "acquitted";
            var tone = acquitted ? Gain : judgment.outcome == "life" ? Brass : Loss;
            var verdict = CreateTextAt(page, "Judgment Verdict", new Vector2(0, 1), Vector2.one, new Vector2(36, -150), new Vector2(-36, -106), TextAnchor.MiddleLeft, CourtroomStyle.SerifStrong ?? font, 33);
            verdict.text = (judgment.headline ?? string.Empty).ToUpperInvariant(); verdict.color = tone; verdict.fontStyle = CourtroomStyle.SerifStrong != null ? FontStyles.Normal : FontStyles.Bold; verdict.characterSpacing = 2; animated.Add(verdict.rectTransform);
            var order = CreateTextAt(page, "Judgment Order", new Vector2(0, 1), Vector2.one, new Vector2(36, -227), new Vector2(-36, -153), TextAnchor.UpperLeft, CourtroomStyle.Serif ?? font, 13);
            order.text = judgment.order ?? string.Empty; order.color = new Color(.86f, .85f, .80f); order.textWrappingMode = TextWrappingModes.Normal; order.overflowMode = TextOverflowModes.Ellipsis;
            // Spectral sets wider than the old face: the order sizes down to fit its box rather than lose its last words.
            order.lineSpacing = -6; order.enableAutoSizing = true; order.fontSizeMin = 11; order.fontSizeMax = 13; animated.Add(order.rectTransform);

            // The doubt meter: where the defence's case landed against the Court's two lines.
            var meter = new GameObject("Judgment Doubt", typeof(RectTransform), typeof(CanvasGroup)).GetComponent<RectTransform>(); meter.SetParent(page, false);
            meter.anchorMin = meter.anchorMax = new Vector2(0, 1); meter.pivot = new Vector2(0, 1); meter.anchoredPosition = new Vector2(36, -230); meter.sizeDelta = new Vector2(848, 72);
            animated.Add(meter);
            var low = Mathf.Min(0, judgment.doubt) - 1; var high = Mathf.Max(judgment.acquit_at + 4, judgment.doubt + 1);
            float At(int value) => Mathf.Clamp01((value - low) / (float)(high - low));
            var label = CreateTextAt(meter, "Doubt Label", new Vector2(0, 1), new Vector2(.5f, 1), new Vector2(0, -20), Vector2.zero, TextAnchor.MiddleLeft, font, 12);
            label.richText = true; label.text = "DOUBT RAISED  " + CourtroomUrduLabels.Shaped("DOUBT RAISED"); label.color = Quiet; label.characterSpacing = 3;
            var value = CreateTextAt(meter, "Doubt Value", new Vector2(.5f, 1), Vector2.one, new Vector2(0, -20), Vector2.zero, TextAnchor.MiddleRight, font, 16);
            value.fontStyle = FontStyles.Bold; value.color = tone; counters.Add((value, judgment.doubt, true));
            Band(meter, "Band Death", 0f, At(judgment.life_at), new Color(.88f, .42f, .36f, .38f), Screened(judgment.graver, "death"), font);
            Band(meter, "Band Life", At(judgment.life_at), At(judgment.acquit_at), new Color(.83f, .65f, .34f, .40f), Screened(judgment.lighter, "life"), font);
            Band(meter, "Band Acquittal", At(judgment.acquit_at), 1f, new Color(.42f, .72f, .60f, .42f), "ACQUITTAL", font);
            var needle = new GameObject("Doubt Needle", typeof(Image)).GetComponent<Image>(); needle.transform.SetParent(meter, false); needle.raycastTarget = false; needle.color = new Color(.98f, .96f, .90f);
            var needleRect = needle.rectTransform; needleRect.anchorMin = needleRect.anchorMax = new Vector2(At(judgment.doubt), 0f); needleRect.pivot = new Vector2(.5f, 0f); needleRect.sizeDelta = new Vector2(4f, 34f); needleRect.anchoredPosition = new Vector2(0f, 4f);
            var note = CreateTextAt(page, "Doubt Note", new Vector2(0, 1), Vector2.one, new Vector2(36, -322), new Vector2(-36, -302), TextAnchor.MiddleLeft, font, 11);
            var role = reportState?.role ?? "defence";
            note.text = role == "judge" ? "The doubt the evidence left standing, whoever drew it out." : role == "prosecution" ? "Every doubt left standing is a doubt you did not answer. Hold it under the first line." : "Facts drawn out in cross-examination count in full; an acquittal also needs the doubt argued in closing."; note.color = Quiet;

            var angles = CreateTextAt(page, "Judgment Angles", new Vector2(0, 1), Vector2.one, new Vector2(36, -352), new Vector2(-36, -326), TextAnchor.MiddleLeft, font, 14);
            angles.richText = true;
            var argued = judgment.angle_labels != null && judgment.angle_labels.Length > 0 ? string.Join("  ·  ", judgment.angle_labels) : role == "judge" ? "What counsel put to you is in the transcript." : "No line was argued.";
            angles.text = "<color=#8E958E><size=80%>" + (role == "judge" ? "THE CASE ARGUED" : role == "prosecution" ? "THE CLOSINGS" : "YOUR CLOSING") + "   </size></color>" + argued; angles.textWrappingMode = TextWrappingModes.NoWrap; angles.overflowMode = TextOverflowModes.Ellipsis; animated.Add(angles.rectTransform);

            // Left: what decided it, the weightiest findings first. Right: the authorities, from their records.
            var head = CreateTextAt(page, "Findings Head", new Vector2(0, 1), new Vector2(0, 1), new Vector2(36, -382), new Vector2(560, -360), TextAnchor.MiddleLeft, font, 12);
            head.richText = true; head.text = "WHAT DECIDED IT  " + CourtroomUrduLabels.Shaped("WHAT DECIDED IT"); head.color = Quiet; head.characterSpacing = 3;
            var findings = (judgment.findings ?? new TrialJudgmentFinding[0]).OrderByDescending(item => Mathf.Abs(item.points)).ThenBy(item => item.effect == "excluded" ? 0 : 1).Take(4).ToArray();
            var y = -388f;
            foreach (var finding in findings)
            {
                var row = Row(page, "Judgment Finding", new Vector2(36, y - 48), new Vector2(560, y));
                var edgeTone = finding.points > 0 ? Gain : finding.points < 0 ? Loss : Steel;
                var edge = new GameObject("Edge", typeof(Image)).GetComponent<Image>(); edge.transform.SetParent(row, false); edge.color = edgeTone; edge.raycastTarget = false;
                var edgeRect = edge.rectTransform; edgeRect.anchorMin = Vector2.zero; edgeRect.anchorMax = new Vector2(0, 1); edgeRect.offsetMin = Vector2.zero; edgeRect.offsetMax = new Vector2(3, 0);
                var text = CreateTextAt(row, "Finding Text", Vector2.zero, Vector2.one, new Vector2(14, 4), new Vector2(-58, -4), TextAnchor.MiddleLeft, font, 11);
                text.text = finding.text; text.color = new Color(.88f, .87f, .82f); text.textWrappingMode = TextWrappingModes.Normal; text.overflowMode = TextOverflowModes.Ellipsis;
                var points = CreateTextAt(row, "Finding Points", new Vector2(1, 0), Vector2.one, new Vector2(-54, 0), new Vector2(-10, 0), TextAnchor.MiddleRight, font, 16);
                points.fontStyle = FontStyles.Bold; points.color = edgeTone; points.text = finding.effect == "excluded" ? "QSO" : finding.points > 0 ? "+" + finding.points : finding.points.ToString();
                animated.Add(row); y -= 54f;
            }
            var authorityHead = CreateTextAt(page, "Authorities Head", new Vector2(0, 1), new Vector2(0, 1), new Vector2(584, -382), new Vector2(884, -360), TextAnchor.MiddleLeft, font, 12);
            authorityHead.richText = true; authorityHead.text = "AUTHORITIES  " + CourtroomUrduLabels.Shaped("AUTHORITIES"); authorityHead.color = Quiet; authorityHead.characterSpacing = 3;
            y = -388f;
            foreach (var authority in (judgment.authorities ?? new TrialJudgmentAuthority[0]).Take(4))
            {
                var row = Row(page, "Judgment Authority", new Vector2(584, y - 48), new Vector2(884, y));
                var name = CreateTextAt(row, "Authority Title", new Vector2(0, .5f), Vector2.one, new Vector2(12, 0), new Vector2(-10, -4), TextAnchor.MiddleLeft, font, 12);
                name.text = authority.title; name.fontStyle = FontStyles.Bold; name.color = new Color(.93f, .91f, .86f); name.textWrappingMode = TextWrappingModes.NoWrap; name.overflowMode = TextOverflowModes.Ellipsis;
                var detail = CreateTextAt(row, "Authority Detail", Vector2.zero, new Vector2(1, .5f), new Vector2(12, 4), new Vector2(-10, 0), TextAnchor.MiddleLeft, font, 10);
                detail.text = authority.detail; detail.color = Brass; detail.textWrappingMode = TextWrappingModes.NoWrap; detail.overflowMode = TextOverflowModes.Ellipsis;
                animated.Add(row); y -= 54f;
            }
        }

        private static void Band(RectTransform meter, string name, float from, float to, Color color, string caption, TMP_FontAsset font)
        {
            if (to <= from) return;
            var band = new GameObject(name, typeof(Image)).GetComponent<Image>(); band.transform.SetParent(meter, false); band.color = color; band.raycastTarget = false;
            var rect = band.rectTransform; rect.anchorMin = new Vector2(from, 0f); rect.anchorMax = new Vector2(to, 0f); rect.pivot = new Vector2(0f, 0f);
            rect.offsetMin = new Vector2(1f, 12f); rect.offsetMax = new Vector2(-1f, 24f);
            var label = CreateTextAt(meter, name + " Label", new Vector2(from, 0f), new Vector2(to, 0f), new Vector2(6f, 26f), new Vector2(-4f, 44f), TextAnchor.MiddleLeft, font, 10);
            label.text = caption; label.color = new Color(color.r, color.g, color.b, .95f); label.characterSpacing = 3; label.fontStyle = FontStyles.Bold;
        }

        // The record of procedure: points by category, exhibits used, and the turning points in the order they happened.
        private void BuildProcedurePage(TrialState report, RectTransform page, List<RectTransform> animated, List<(TMP_Text text, int value, bool signed)> counters)
        {
            var font = DefaultFont();
            var points = CreateTextAt(page, "Card Points", new Vector2(0, 1), new Vector2(0, 1), new Vector2(36, -196), new Vector2(316, -108), TextAnchor.MiddleLeft, font, 64);
            points.color = Brass; points.fontStyle = FontStyles.Bold; counters.Add((points, report.score, false)); animated.Add(points.rectTransform);
            var pointsLabel = CreateTextAt(page, "Card Points Label", new Vector2(0, 1), new Vector2(0, 1), new Vector2(38, -222), new Vector2(316, -196), TextAnchor.MiddleLeft, font, 12);
            pointsLabel.richText = true; pointsLabel.text = "PROCEDURE POINTS  " + CourtroomUrduLabels.Shaped("PROCEDURE POINTS"); pointsLabel.color = Quiet; pointsLabel.characterSpacing = 3;
            var y = -240f;
            foreach (var metric in report.performance ?? new TrialPerformanceMetric[0])
            {
                var row = Row(page, "Card Metric " + metric.category, new Vector2(36, y - 34), new Vector2(316, y));
                var name = CreateTextAt(row, "Card Name", Vector2.zero, Vector2.one, new Vector2(14, 0), new Vector2(-70, 0), TextAnchor.MiddleLeft, font, 14);
                name.richText = true; name.text = metric.category + "  <size=86%>" + CourtroomUrduLabels.Shaped(metric.category) + "</size>";
                var value = CreateTextAt(row, "Card Value", Vector2.zero, Vector2.one, new Vector2(-70, 0), new Vector2(-14, 0), TextAnchor.MiddleRight, font, 18);
                value.fontStyle = FontStyles.Bold; value.color = metric.score > 0 ? Gain : metric.score < 0 ? Loss : Quiet;
                counters.Add((value, metric.score, true)); animated.Add(row); y -= 40f;
            }
            var exhibits = report.evidence ?? new TrialEvidence[0];
            var used = CreateTextAt(page, "Card Exhibits", new Vector2(0, 1), new Vector2(0, 1), new Vector2(38, y - 30), new Vector2(316, y - 4), TextAnchor.MiddleLeft, font, 13);
            used.text = $"Exhibits  ·  {exhibits.Count(item => item.inspected)}/{exhibits.Length} reviewed  ·  {exhibits.Count(item => item.presented)}/{exhibits.Length} presented"; used.color = Quiet; animated.Add(used.rectTransform);

            // Right: the turning points, in the order they happened.
            var momentsHead = CreateTextAt(page, "Card Moments Head", new Vector2(0, 1), Vector2.one, new Vector2(350, -134), new Vector2(-36, -108), TextAnchor.MiddleLeft, font, 13);
            momentsHead.richText = true; momentsHead.text = "KEY MOMENTS  " + CourtroomUrduLabels.Shaped("KEY MOMENTS"); momentsHead.color = Quiet; momentsHead.characterSpacing = 3;
            var moments = report.objection_record ?? new TrialObjectionEntry[0];
            var shown = moments.Take(6).ToArray();
            y = -142f;
            if (shown.Length == 0)
            {
                var none = CreateTextAt(page, "Card None", new Vector2(0, 1), Vector2.one, new Vector2(350, y - 40), new Vector2(-36, y), TextAnchor.MiddleLeft, font, 14);
                none.text = "No objection was taken, and none that lay was let pass."; none.color = Quiet;
            }
            foreach (var entry in shown)
            {
                var (stamp, tone) = Outcome(entry);
                var row = Row(page, "Card Moment", new Vector2(350, y - 46), new Vector2(824, y));
                var edge = new GameObject("Edge", typeof(Image)); edge.transform.SetParent(row, false);
                var edgeRect = edge.GetComponent<RectTransform>(); edgeRect.anchorMin = Vector2.zero; edgeRect.anchorMax = new Vector2(0, 1); edgeRect.offsetMin = Vector2.zero; edgeRect.offsetMax = new Vector2(3, 0);
                edge.GetComponent<Image>().color = tone; edge.GetComponent<Image>().raycastTarget = false;
                var phase = CreateTextAt(row, "Card Phase", new Vector2(0, .5f), new Vector2(0, 1), new Vector2(14, 0), new Vector2(70, -4), TextAnchor.MiddleLeft, font, 10);
                phase.text = PhaseName(entry.phase); phase.color = Quiet; phase.characterSpacing = 2;
                var who = CreateTextAt(row, "Card Who", new Vector2(0, .5f), new Vector2(1, 1), new Vector2(72, 0), new Vector2(-150, -4), TextAnchor.MiddleLeft, font, 14);
                var own = CourtroomCharacterIds.ForRole(entry.by) == CourtroomCharacterIds.Player;
                who.text = (entry.outcome == "missed" ? "Let pass" : own ? entry.by == "judge" ? "You ruled" : "You objected" : entry.by == "prosecution" ? "State counsel objected" : entry.by == "defence" ? "Defence counsel objected" : "The Court stepped in") + "  ·  " + CourtroomTrialController.GroundLabel(entry.ground);
                var question = CreateTextAt(row, "Card Question", Vector2.zero, new Vector2(1, .5f), new Vector2(72, 4), new Vector2(-150, 0), TextAnchor.MiddleLeft, font, 11);
                question.text = "“" + entry.question + "”"; question.color = Quiet; question.fontStyle = FontStyles.Italic; question.textWrappingMode = TextWrappingModes.NoWrap; question.overflowMode = TextOverflowModes.Ellipsis;
                var mark = CreateTextAt(row, "Card Stamp", new Vector2(1, 0), Vector2.one, new Vector2(-146, 0), new Vector2(-12, 0), TextAnchor.MiddleRight, font, 13);
                mark.richText = true; mark.text = stamp + "\n<size=80%>" + CourtroomUrduLabels.Shaped(stamp) + "</size>"; mark.color = tone; mark.fontStyle = FontStyles.Bold;
                animated.Add(row); y -= 52f;
            }
            if (moments.Length > shown.Length)
            {
                var more = CreateTextAt(page, "Card More", new Vector2(0, 1), Vector2.one, new Vector2(350, y - 22), new Vector2(-36, y), TextAnchor.MiddleLeft, font, 11);
                more.text = $"+{moments.Length - shown.Length} more in the Case File."; more.color = Quiet;
            }
        }

        private static (string stamp, Color tone) Outcome(TrialObjectionEntry entry)
        {
            var mine = CourtroomCharacterIds.ForRole(entry.by) == CourtroomCharacterIds.Player;
            if (entry.by == "judge" && mine) return (entry.outcome == "struck" ? "STRUCK OUT" : entry.outcome.Replace('_', ' ').ToUpperInvariant(), entry.correct ? Gain : Loss); // the Judge's own rulings, by whether the law bears them out
            switch (entry.outcome)
            {
                case "sustained": return ("SUSTAINED", mine ? Gain : Loss);
                case "overruled": return ("OVERRULED", mine ? Loss : Gain);
                case "wrong_ground": return ("WRONG GROUND", Loss);
                case "struck": return ("STRUCK OUT", mine ? Gain : Loss);
                case "too_late": return ("TOO LATE", Steel);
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
            var image = row.GetComponent<Image>(); image.color = new Color(CourtroomStyle.Raised.r, CourtroomStyle.Raised.g, CourtroomStyle.Raised.b, .92f); image.raycastTarget = false;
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
            // Unity's missing component is a fake null that ?? does not see: ask TryGetComponent.
            var groups = rows.Select(row => row.TryGetComponent<CanvasGroup>(out var group) ? group : row.gameObject.AddComponent<CanvasGroup>()).ToList();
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
