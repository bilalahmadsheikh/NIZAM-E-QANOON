using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace NizamEQanoon.Unity
{
    // Case Diary panel (appellate mode): the case's memory on the backend, shown to counsel, with the hearing controls
    // that move a case across sessions: adjourn, resume, deliver the verdict, or start a new case.
    public sealed partial class CourtroomPresentation
    {
        private GameObject caseDiaryPanel;
        private TMP_Text caseDiaryText;
        private ScrollRect caseDiaryScroll;
        private Button diaryAdjournButton, diaryResumeButton, diaryVerdictButton, diaryNewCaseButton;
        private Button diaryButton;

        public void ConfigureCaseDiary()
        {
            if (simulation == null || !simulation.UsesCaseDiary || diaryButton != null) return;
            diaryButton = CreateUtilityButton("Case Diary", new Vector2(-112, -300));
            var rect = (RectTransform)diaryButton.transform;
            rect.anchorMin = rect.anchorMax = Vector2.zero; rect.pivot = Vector2.zero;
            rect.anchoredPosition = new Vector2(34, 24); rect.sizeDelta = new Vector2(200, 38);
            diaryButton.onClick.AddListener(ShowCaseDiary);
            simulation.DiaryChanged += RefreshCaseDiary;
            simulation.StateChanged += RefreshCaseDiaryControls;
            simulation.StateChanged += ApplyCaseIdentity;
            StartCoroutine(simulation.PreviewCase());  // the home screen names the chosen case before the hearing begins
        }

        public void ShowCaseDiary()
        {
            if (simulation == null || !simulation.UsesCaseDiary) return;
            if (caseDiaryPanel == null) caseDiaryPanel = CreateCaseDiaryPanel();
            caseDiaryPanel.SetActive(true);
            caseDiaryPanel.transform.SetAsLastSibling();
            FadeInPanel(caseDiaryPanel);
            RefreshCaseDiary();
            StartCoroutine(simulation.RefreshDiary());  // waits for background indexing so the register is complete
        }

        private GameObject CreateCaseDiaryPanel()
        {
            var root = new GameObject("Case Diary Panel", typeof(Image)); root.transform.SetParent(uiRoot, false);
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.sizeDelta = new Vector2(900, 540); rect.anchoredPosition = Vector2.zero;
            ApplyElevatedChrome(root.GetComponent<Image>(), ModalTone, 1f, true);
            var font = DefaultFont();
            var heading = CreateTextAt(root.transform, "Heading", new Vector2(0, 1), Vector2.one, new Vector2(32, -48), new Vector2(-32, -16), TextAnchor.MiddleLeft, font, 22);
            heading.text = "CASE DIARY"; heading.color = new Color(0.83f, 0.65f, 0.34f);
            caseDiaryText = CreateScrollableTextAt(root.transform, "Diary", Vector2.zero, Vector2.one, new Vector2(32, 78), new Vector2(-32, -60), TextAnchor.UpperLeft, font, 15, out caseDiaryScroll);
            diaryAdjournButton = CreateMenuButton(root.transform, "Adjourn Hearing", new Vector2(-318, -234), new Vector2(200, 40), new Color(0.17f, 0.34f, 0.29f));
            diaryAdjournButton.onClick.AddListener(() => StartCoroutine(simulation.Adjourn()));
            diaryResumeButton = CreateMenuButton(root.transform, "Resume Hearing", new Vector2(-108, -234), new Vector2(200, 40), new Color(0.17f, 0.34f, 0.29f));
            diaryResumeButton.onClick.AddListener(() => StartCoroutine(simulation.Resume()));
            diaryVerdictButton = CreateMenuButton(root.transform, "Deliver Verdict", new Vector2(102, -234), new Vector2(200, 40), new Color(0.54f, 0.38f, 0.09f));
            diaryVerdictButton.onClick.AddListener(() => StartCoroutine(simulation.DeliverVerdict()));
            diaryNewCaseButton = CreateMenuButton(root.transform, "New Case", new Vector2(102, -234), new Vector2(200, 40), new Color(.28f, .22f, .10f));
            diaryNewCaseButton.onClick.AddListener(() => { CourtroomSimulation.ForgetDiary(simulation.CaseId); SceneManager.LoadScene(SceneManager.GetActiveScene().name); });
            var close = CreateMenuButton(root.transform, "Close", new Vector2(348, -234), new Vector2(136, 40), new Color(0.17f, 0.34f, 0.29f));
            close.onClick.AddListener(() => root.SetActive(false));
            RefreshCaseDiaryControls();
            return root;
        }

        private void RefreshCaseDiary()
        {
            if (caseDiaryPanel == null || caseDiaryText == null) return;
            SetScrollableText(caseDiaryText, caseDiaryScroll, CaseDiaryFormatter.Format(simulation.Diary, CaseDiaryTitle), false);
            RefreshCaseDiaryControls();
        }

        private void RefreshCaseDiaryControls()
        {
            if (caseDiaryPanel == null) return;
            var decided = simulation.Diary != null && simulation.Diary.status == "decided";
            diaryAdjournButton.interactable = simulation.CanAdjourn;
            diaryResumeButton.interactable = simulation.CanResume;
            diaryVerdictButton.gameObject.SetActive(!decided);
            diaryVerdictButton.interactable = simulation.CanDeliverVerdict;
            diaryNewCaseButton.gameObject.SetActive(decided);
        }

        // Case File Home: choose the hearing type. Trial practice examines the witness; the appeal is argued before the
        // bench and kept in the case diary. The choice is saved and the scene reloads so the bootstrap wires that hearing.
        private void AddHearingTypeSwitch(Transform home)
        {
            var toAppeal = trialMode;
            var button = CreateMenuButton(home, toAppeal ? "Switch to Appeal Hearing" : "Switch to Trial Practice", new Vector2(0, -306), new Vector2(290, 44), new Color(.20f, .16f, .08f));
            button.onClick.AddListener(() =>
            {
                PlayerPrefs.SetString(BackendClient.HearingModePrefsKey, toAppeal ? "appellate" : "trial"); PlayerPrefs.Save();
                SceneManager.LoadScene(SceneManager.GetActiveScene().name);
            });
        }
    }
}
