using System;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace NizamEQanoon.Unity
{
    // Case library (appeal hearing): choose which case to argue, the built-in appeal or one of the user's own practice
    // cases, and open the browser case builder (guided form or uploaded case file) served by the courtroom service.
    public sealed partial class CourtroomPresentation
    {
        private const int CaseChooserRows = 7, TrialChooserRows = 4;
        private GameObject caseChooserPanel;
        private TMP_Text caseChooserStatus;
        private readonly List<Button> caseChooserRows = new List<Button>();

        private void AddCaseChooser(Transform home)
        {
            if (simulation == null || simulation.Library == null && !trialMode) return;
            var button = CreateMenuButton(home, "Choose Case", new Vector2(0, -360), new Vector2(290, 44), new Color(.20f, .16f, .08f));
            button.onClick.AddListener(ShowCaseChooser);
        }

        public void ShowCaseChooser()
        {
            if (simulation == null || simulation.Library == null && !trialMode) return;
            if (caseChooserPanel == null) caseChooserPanel = CreateCaseChooserPanel();
            caseChooserPanel.SetActive(true);
            caseChooserPanel.transform.SetAsLastSibling();
            FadeInPanel(caseChooserPanel);
            StartCoroutine(trialMode ? LoadTrialChoices() : LoadCaseChoices());
        }

        private GameObject CreateCaseChooserPanel()
        {
            var root = new GameObject("Case Chooser Panel", typeof(Image)); root.transform.SetParent(uiRoot, false);
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.sizeDelta = new Vector2(760, 560); rect.anchoredPosition = Vector2.zero;
            ApplyElevatedChrome(root.GetComponent<Image>(), ModalTone, 1f, true);
            var font = DefaultFont();
            var heading = CreateTextAt(root.transform, "Heading", new Vector2(0, 1), Vector2.one, new Vector2(32, -48), new Vector2(-32, -16), TextAnchor.MiddleLeft, font, 22);
            heading.text = trialMode ? "TRIALS" : "PRACTICE CASES"; heading.color = new Color(0.83f, 0.65f, 0.34f);
            caseChooserStatus = CreateTextAt(root.transform, "Status", new Vector2(0, 1), Vector2.one, new Vector2(32, -128), new Vector2(-32, -98), TextAnchor.UpperLeft, font, 13);
            caseChooserStatus.color = new Color(0.82f, 0.86f, 0.83f);
            caseChooserRows.Clear();
            for (var index = 0; index < (trialMode ? TrialChooserRows : CaseChooserRows); index++)
            {
                var row = CreateMenuButton(root.transform, $"Case {index + 1}", new Vector2(0, trialMode ? 112 - index * 84 : 128 - index * 50), new Vector2(680, trialMode ? 74 : 42), new Color(0.17f, 0.34f, 0.29f));
                row.gameObject.SetActive(false); caseChooserRows.Add(row);
            }
            var build = CreateMenuButton(root.transform, "Build a New Case", new Vector2(-220, -240), new Vector2(240, 42), new Color(0.54f, 0.38f, 0.09f));
            build.onClick.AddListener(() =>
            {
                Application.OpenURL(simulation.Library.BuilderUrl);
                caseChooserStatus.text = "The case builder opened in your browser. Create the case there, then press Refresh.";
            });
            build.gameObject.SetActive(!trialMode); // a case built by the user is heard as an appeal
            var refresh = CreateMenuButton(root.transform, "Refresh", new Vector2(40, -240), new Vector2(160, 42), new Color(0.17f, 0.34f, 0.29f));
            refresh.onClick.AddListener(() => StartCoroutine(trialMode ? LoadTrialChoices() : LoadCaseChoices()));
            var close = CreateMenuButton(root.transform, "Close", new Vector2(250, -240), new Vector2(160, 42), new Color(0.17f, 0.34f, 0.29f));
            close.onClick.AddListener(() => root.SetActive(false));
            return root;
        }

        /// <summary>Where the trials are listed from (D-466); set by the bootstrap.</summary>
        public Func<Action<TrialCaseInfo[]>, Action<string>, System.Collections.IEnumerator> ListTrialCases;

        // The trials, each with what it is about. Choosing one reloads the court on it; the hearing left behind is kept.
        private System.Collections.IEnumerator LoadTrialChoices()
        {
            caseChooserStatus.text = "Loading the trials…";
            foreach (var row in caseChooserRows) row.gameObject.SetActive(false);
            TrialCaseInfo[] cases = null; string failure = "the hearing service is not connected";
            if (ListTrialCases != null) yield return ListTrialCases(value => cases = value, value => failure = value);
            if (cases == null) { caseChooserStatus.text = "The trials could not be listed: " + failure; yield break; }
            var current = TrialCases.Selected.id;
            for (var index = 0; index < caseChooserRows.Count && index < cases.Length; index++)
            {
                var row = caseChooserRows[index]; var chosen = cases[index];
                row.gameObject.SetActive(true);
                var label = row.GetComponentInChildren<TMP_Text>(); label.richText = true; label.textWrappingMode = TextWrappingModes.Normal; label.text = TrialChoiceLabel(chosen, current);
                row.GetComponent<Image>().color = chosen.id == current ? new Color(0.54f, 0.38f, 0.09f) : new Color(0.17f, 0.34f, 0.29f);
                row.onClick.RemoveAllListeners();
                row.onClick.AddListener(() => ChooseTrial(chosen));
            }
            caseChooserStatus.text = "Each case keeps its own saved hearing. All are fictional, for practice; not legal advice.";
        }

        public static string TrialChoiceLabel(TrialCaseInfo info, string currentId) =>
            $"<b>{PlainText(info.title).ToUpperInvariant()}</b>{(info.id == currentId ? "  ·  CURRENT" : string.Empty)}\n<size=12>{PlainText(info.about)}</size>";

        private void ChooseTrial(TrialCaseInfo info)
        {
            var same = info.id == TrialCases.Selected.id;
            TrialCases.Choose(info); // also when it is the same one: the service's description may be newer than the one kept
            if (same) { caseChooserPanel.SetActive(false); return; }
            SceneManager.LoadScene(SceneManager.GetActiveScene().name); // its people, its menu and its story are built anew
        }

        private System.Collections.IEnumerator LoadCaseChoices()
        {
            caseChooserStatus.text = "Loading cases…";
            foreach (var row in caseChooserRows) row.gameObject.SetActive(false);
            CaseListingData[] cases = null; string failure = null;
            yield return simulation.Library.ListCases(value => cases = value, value => failure = value);
            if (cases == null) { caseChooserStatus.text = "The case list could not be loaded: " + failure; yield break; }
            var current = simulation.CaseId;
            for (var index = 0; index < caseChooserRows.Count; index++)
            {
                var row = caseChooserRows[index];
                if (index >= cases.Length) continue;
                var listing = cases[index];
                row.gameObject.SetActive(true);
                row.GetComponentInChildren<TMP_Text>().text = CaseChoiceLabel(listing, current);
                row.GetComponent<Image>().color = listing.case_id == current ? new Color(0.54f, 0.38f, 0.09f) : new Color(0.17f, 0.34f, 0.29f);
                row.onClick.RemoveAllListeners();
                var chosen = listing.case_id;
                row.onClick.AddListener(() => ChooseCase(chosen));
            }
            caseChooserStatus.text = cases.Length > caseChooserRows.Count
                ? $"Showing the newest {caseChooserRows.Count - 1} practice cases of {cases.Length - 1}. Delete old ones in the case builder."
                : "Choose the case to argue. Your own cases are unreviewed practice cases: practice only, not legal advice.";
        }

        public static string CaseChoiceLabel(CaseListingData listing, string currentCaseId)
        {
            var title = string.IsNullOrEmpty(listing.title) ? listing.case_id : listing.title;
            if (title.Length > 52) title = title.Substring(0, 51).TrimEnd() + "…";
            var kind = listing.builtin ? "BUILT-IN APPEAL" : "YOUR PRACTICE CASE";
            return $"{title.ToUpperInvariant()}  ·  {kind}{(listing.case_id == currentCaseId ? "  ·  CURRENT" : string.Empty)}";
        }

        private void ChooseCase(string caseId)
        {
            if (caseId == simulation.CaseId) { caseChooserPanel.SetActive(false); return; }
            if (caseChooserStatus != null) caseChooserStatus.text = "Opening the case. This can take a minute...";
            PlayerPrefs.SetString(BackendClient.CasePrefsKey, caseId); PlayerPrefs.Save();
            SceneManager.LoadScene(SceneManager.GetActiveScene().name);  // the bootstrap rebuilds the hearing on the chosen case
        }

        // ---- the chosen case on the home screen, the Case File and the Case Diary ------------------------------------------------
        private CaseSummary UserCase => !trialMode && simulation != null && simulation.Case != null && simulation.Case.IsUserCase ? simulation.Case : null;

        private void ApplyCaseIdentity()
        {
            var userCase = UserCase;
            if (userCase == null) return;
            var title = userCase.title ?? userCase.case_id;
            if (caseLabel != null) caseLabel.text = "PRACTICE CASE (UNREVIEWED)  |  " + title.ToUpperInvariant();
            if (caseHome == null) return;
            caseHome.transform.Find("Case Identity").GetComponent<TMP_Text>().text = "PRACTICE CASE  ·  UNREVIEWED\n" + (title.Length > 60 ? title.Substring(0, 59) + "…" : title).ToUpperInvariant();
            caseHome.transform.Find("Footer").GetComponent<TMP_Text>().text = "Unreviewed practice case built by the user; not legal advice or a prediction of any real outcome.";
        }

        private void ApplyCaseBriefing()
        {
            var userCase = UserCase;
            // Whether a lawyer has read the packet is a fact about the file, so it is said there and not in court.
            const string pending = "\n\n<i>An educational case. No lawyer has yet reviewed its legal packet.</i>";
            if (!trialMode && userCase == null && simulation?.Case != null && !simulation.Case.reviewer_approved && !caseBriefing.EndsWith(pending, StringComparison.Ordinal)) caseBriefing += pending;
            if (caseFilePanel == null || userCase == null) return;
            caseBriefing = CaseFileFormatter.Format(userCase);
            var explain = caseFilePanel.transform.Find("Explain \"302(b) PPC\"");
            if (explain != null) explain.gameObject.SetActive(false);  // the built-in appeal's charge, not this case's
        }

        private string CaseDiaryTitle => UserCase?.title;
    }
}
