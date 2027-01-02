using System;
using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace NizamEQanoon.Unity
{
    // The live hearing's own screen (D-429). The court never stops for the player: the objections (or, for the Judge, the
    // rulings) stand at the foot of the right-hand side all through the hearing; a law named by anyone opens above them, in
    // its own words from the records; and counsel's notes on the left hold what the file suggests asking and what the law
    // allows. The utilities sit in the status bar, so both sides belong to the hearing.
    public sealed partial class CourtroomPresentation
    {
        private const float LiveSideWidth = 340f, BarBottom = 16f, ChipHeight = 34f, ChipGap = 4f, NotesWidth = 316f, TopEdge = 76f;
        public static readonly Color StampBrass = new Color(.83f, .65f, .34f);
        private static readonly Color LineTone = new Color(1f, 1f, 1f, .07f);

        private bool liveLayout;
        private Action<string> objectNow, ruleNow, readLaw;
        private Action<TrialQuestion> askNow;
        private Action adviseNow;

        public void ConfigureLive(Action<string> onObject, Action<string> onRule, Action<TrialQuestion> onAsk, Action<string> onReadLaw, Action onAdvise)
        {
            objectNow = onObject; ruleNow = onRule; askNow = onAsk; readLaw = onReadLaw; adviseNow = onAdvise;
        }

        public bool IsTyping => EventSystem.current != null && EventSystem.current.currentSelectedGameObject != null
            && EventSystem.current.currentSelectedGameObject.TryGetComponent<TMP_InputField>(out var field) && field.isFocused;
        public bool IsDrafting => input != null && input.isFocused && !string.IsNullOrWhiteSpace(input.text);
        public void FocusDraft() { if (input != null && input.interactable) { EventSystem.current?.SetSelectedGameObject(input.gameObject); input.ActivateInputField(); } }

        // Tab moves between the controls; the mouse, or Space to hurry a speaker, puts the keyboard's focus away again.
        private bool keyboardNavigating;
        private bool KeyboardNavigating()
        {
            if (Input.GetKeyDown(KeyCode.Tab)) keyboardNavigating = true;
            else if (Input.GetMouseButtonDown(0) || Input.GetKeyDown(KeyCode.Escape)) keyboardNavigating = false;
            if (keyboardNavigating || EventSystem.current == null) return keyboardNavigating;
            var selected = EventSystem.current.currentSelectedGameObject;
            if (selected != null && !selected.TryGetComponent<TMP_InputField>(out _)) EventSystem.current.SetSelectedGameObject(null);
            return false;
        }

        // F1 to F7 take an objection or make a ruling; V changes the view, C the shot, N the notes, B the law last named.
        private void LiveKeys()
        {
            if (!liveLayout || !Application.isFocused || openingActive || caseHome != null && caseHome.activeSelf) return;
            for (var index = 0; index < chips.Count; index++)
                if (Input.GetKeyDown(KeyCode.F1 + index) && chips[index].Button.interactable && chips[index].Button.gameObject.activeInHierarchy) { chips[index].Button.onClick.Invoke(); return; }
            if (voiceController != null) // pressed, it listens until the player stops; held, until the key is let go (D-431)
            {
                if (Input.GetKeyDown(KeyCode.F8)) { speakPressedAt = Time.unscaledTime; voiceController.ToggleRecording(); }
                else if (Input.GetKey(KeyCode.F8) && Time.unscaledTime - speakPressedAt > .45f) voiceController.Hold();
                else if (Input.GetKeyUp(KeyCode.F8)) voiceController.LetGo();
            }
            if (IsTyping || Input.GetKey(KeyCode.LeftControl) || Input.GetKey(KeyCode.RightControl)) return;
            if (Input.GetKeyDown(KeyCode.V)) cameraButton?.onClick.Invoke();
            else if (Input.GetKeyDown(KeyCode.C)) { cameraController?.CycleView(); RefreshCameraLabel(); }
            else if (Input.GetKeyDown(KeyCode.N)) ToggleNotes();
            else if (Input.GetKeyDown(KeyCode.B)) ToggleLaw();
        }

        // ---- the layout -------------------------------------------------------------------------------------------------
        private void LayoutLive()
        {
            if (liveLayout) return;
            liveLayout = true;
            uiRoot.Find("Case HUD").gameObject.SetActive(false); objectives.enabled = false; // what is left to do is in the notes
            ((RectTransform)uiRoot.Find("Court Status Bar")).offsetMax = new Vector2(-16, -16);
            const float each = 78f, gap = 5f;
            var row = new[] { "Camera", "Notes", "Law", "Case File", "Hearing Transcript", "Settings", "Exit Case" };
            var names = new[] { "View", "Notes", "Law", "Case File", "Transcript", "Settings", "Exit" };
            var left = -(row.Length * each + (row.Length - 1) * gap) - 24f;
            CreateUtilityButton("Notes", Vector2.zero).onClick.AddListener(ToggleNotes);
            CreateUtilityButton("Law", Vector2.zero).onClick.AddListener(ToggleLaw);
            for (var index = 0; index < row.Length; index++)
            {
                var item = uiRoot.Find(row[index]) as RectTransform;
                if (item == null) continue;
                item.anchorMin = item.anchorMax = Vector2.one; item.pivot = new Vector2(0, .5f);
                item.sizeDelta = new Vector2(each, 40); item.anchoredPosition = new Vector2(left + index * (each + gap), -41);
                var label = item.Find("Label").GetComponent<TMP_Text>(); label.rectTransform.offsetMin = new Vector2(4, 0); label.rectTransform.offsetMax = new Vector2(-4, 0);
                label.fontSize = 12; label.lineSpacing = -18; label.text = names[index]; label.richText = true;
                foreach (Transform child in item) if (child.name.StartsWith("Icon", StringComparison.Ordinal) || child.name.EndsWith("Icon", StringComparison.Ordinal)) child.gameObject.SetActive(false);
            }
            foreach (var text in new[] { caseLabel, turnBanner }) { text.rectTransform.offsetMin = new Vector2(34, text.rectTransform.offsetMin.y); text.rectTransform.offsetMax = new Vector2(left - 10f, text.rectTransform.offsetMax.y); text.overflowMode = text == turnBanner ? TextOverflowModes.Overflow : TextOverflowModes.Ellipsis; text.textWrappingMode = TextWrappingModes.NoWrap; }
            BuildObjectionBar(); BuildLawPanel(); BuildNotes();
            objectionBar.gameObject.SetActive(false); notesPanel.gameObject.SetActive(false); // until court sits there is nothing to object to or note
            RefreshCameraLabel();
        }

        // With nothing to write, the dialogue comes down to the foot of the screen and gives the room back.
        private void LowerDialogue(RectTransform viewport)
        {
            if (!liveLayout) return;
            // A long submission gets a taller page, up to six lines; after that it scrolls (D-430).
            var written = (RectTransform)input.transform; var page = input.gameObject.activeSelf ? Mathf.Clamp(DraftHeight + 14f, 58f, 132f) : 58f;
            if (Mathf.Abs(written.rect.height - page) > .5f) written.offsetMax = new Vector2(written.offsetMax.x, written.offsetMin.y + page);
            var foot = input.gameObject.activeSelf ? 74f + page : 16f;
            var panel = (RectTransform)uiRoot.Find("Court Dialogue Panel");
            if (Mathf.Abs(panel.offsetMin.y - foot) < .5f) return;
            panel.offsetMin = new Vector2(panel.offsetMin.x, foot);
            status.rectTransform.offsetMin = new Vector2(34, foot); status.rectTransform.offsetMax = new Vector2(status.rectTransform.offsetMax.x, foot + 24);
            var height = viewport.rect.height; viewport.offsetMin = new Vector2(viewport.offsetMin.x, foot + 26); viewport.offsetMax = new Vector2(viewport.offsetMax.x, foot + 27 + height); // the fit below sets the rest
        }

        // The notes end where the dialogue begins: on a phone, whose text is larger, the two met when there was something to write.
        private void FitNotes()
        {
            if (!NotesOpen) return;
            var spoken = (RectTransform)uiRoot.Find("Court Dialogue Panel"); var height = Mathf.Clamp(((RectTransform)uiRoot).rect.height - TopEdge - spoken.offsetMax.y - 8f, 150f, 336f);
            if (Mathf.Abs(notesPanel.sizeDelta.y - height) > .5f) notesPanel.sizeDelta = new Vector2(NotesWidth, height);
        }

        private RectTransform SidePanel(string name, Vector2 corner, Vector2 position, Vector2 size, float alpha)
        {
            var root = new GameObject(name, typeof(Image)); root.transform.SetParent(uiRoot, false);
            var rect = (RectTransform)root.transform; rect.anchorMin = rect.anchorMax = rect.pivot = corner; rect.anchoredPosition = position; rect.sizeDelta = size;
            ApplyElevatedChrome(root.GetComponent<Image>(), HudTone, alpha, false);
            return rect;
        }

        private Button PlainButton(Transform parent, string name, string text, Color tone, float fontSize = 12f)
        {
            var root = new GameObject(name, typeof(Image), typeof(Button)); root.transform.SetParent(parent, false);
            var image = root.GetComponent<Image>(); image.color = tone; ApplyButtonChrome(image);
            var label = CreateText(root.transform, "Label", new Vector2(6, 0), new Vector2(-6, 0), TextAnchor.MiddleCenter, DefaultFont(), 12); label.fontSize = fontSize; label.text = text; label.color = CourtroomStyle.Ink; label.raycastTarget = false; label.richText = true;
            var button = root.GetComponent<Button>(); button.targetGraphic = image; AddHoverPulse(button);
            var colors = button.colors; colors.disabledColor = new Color(.6f, .6f, .6f, .4f); button.colors = colors;
            return button;
        }

        // ---- objections and rulings, always in view -----------------------------------------------------------------------
        private sealed class Chip { public string Key; public Button Button; public TMP_Text Name; public TMP_Text Cap; public CanvasGroup Group; }
        private readonly List<Chip> chips = new List<Chip>();
        private RectTransform objectionBar;
        private TMP_Text objectionHeading, objectionNote;
        private static readonly string[] Grounds = { "LEADING", "HEARSAY", "SPECULATION", "IRRELEVANT", "ARGUMENTATIVE", "INADMISSIBLE", "BEYOND_SCOPE" };
        private static readonly string[] Rulings = { "SUSTAINED", "OVERRULED", "DISALLOWED", "STRIKE" };
        private float BarHeight => 24f + Mathf.CeilToInt((chips.Count + 1) / 2f) * (ChipHeight + ChipGap) + 6f;
        private bool? barForJudge;

        public static string RulingLabel(string ruling) => ruling == "SUSTAINED" ? "Sustain" : ruling == "OVERRULED" ? "Overrule" : ruling == "DISALLOWED" ? "Disallow it" : ruling == "STRIKE" ? "Strike it out" : ruling;

        private void BuildObjectionBar()
        {
            objectionBar = SidePanel("Objection Bar", new Vector2(1, 0), new Vector2(-16, BarBottom), new Vector2(LiveSideWidth, 10), .86f);
            objectionHeading = CreateTextAt(objectionBar, "Card Heading", new Vector2(0, 1), Vector2.one, new Vector2(12, -23), new Vector2(-12, -3), TextAnchor.MiddleLeft, CourtroomStyle.SansBold ?? DefaultFont(), 12);
            objectionHeading.color = CourtroomStyle.Brass; objectionHeading.characterSpacing = 3; objectionHeading.richText = true;
            objectionNote = CreateTextAt(objectionBar, "Card Note", new Vector2(0, 1), Vector2.one, new Vector2(120, -23), new Vector2(-12, -3), TextAnchor.MiddleRight, DefaultFont(), 10);
            objectionNote.color = CourtroomStyle.Ink3; objectionNote.overflowMode = TextOverflowModes.Ellipsis; objectionNote.textWrappingMode = TextWrappingModes.NoWrap;
            FillObjectionBar(false);
        }

        private void FillObjectionBar(bool judge)
        {
            if (barForJudge == judge) return;
            barForJudge = judge;
            foreach (var chip in chips) Destroy(chip.Button.gameObject);
            chips.Clear();
            foreach (var key in judge ? Rulings : Grounds)
            {
                var name = judge ? RulingLabel(key) : CourtroomTrialController.GroundLabel(key);
                var button = PlainButton(objectionBar, (judge ? "Rule " : "Object ") + key, string.Empty, CourtroomStyle.Raised);
                var rect = (RectTransform)button.transform; var index = chips.Count; var width = (LiveSideWidth - 16f - ChipGap) / 2f;
                rect.anchorMin = rect.anchorMax = rect.pivot = new Vector2(0, 1); rect.sizeDelta = new Vector2(width, ChipHeight);
                rect.anchoredPosition = new Vector2(8f + index % 2 * (width + ChipGap), -26f - index / 2 * (ChipHeight + ChipGap));
                var label = button.transform.Find("Label").GetComponent<TMP_Text>(); label.name = "Card Name"; label.alignment = Map(TextAnchor.MiddleLeft);
                label.rectTransform.offsetMin = new Vector2(34, 1); label.rectTransform.offsetMax = new Vector2(-4, -1); label.lineSpacing = -22; label.fontSize = 12.5f; label.textWrappingMode = TextWrappingModes.NoWrap; label.overflowMode = TextOverflowModes.Ellipsis;
                label.text = Two(name);
                var cap = CreateTextAt(button.transform, "Key", new Vector2(0, 0), new Vector2(0, 1), new Vector2(6, 6), new Vector2(29, -6), TextAnchor.MiddleCenter, DefaultFont(), 10); cap.text = CourtroomTouch.On ? string.Empty : "F" + (index + 1); cap.color = CourtroomStyle.Brass; cap.raycastTarget = false;
                if (CourtroomTouch.On) label.rectTransform.offsetMin = new Vector2(12, 1);
                button.onClick.AddListener(() => { if (judge) ruleNow?.Invoke(key); else objectNow?.Invoke(key); });
                chips.Add(new Chip { Key = key, Button = button, Name = label, Cap = cap, Group = button.gameObject.AddComponent<CanvasGroup>() });
            }
            BuildMicrophone();
            objectionBar.sizeDelta = new Vector2(LiveSideWidth, BarHeight);
        }
        private static string Two(string english) { var urdu = CourtroomUrduLabels.Shaped(english); return string.IsNullOrEmpty(urdu) ? english : $"{english}\n<size=76%><color=#A9ADA4>{urdu}</color></size>"; }

        /// <summary>What the player can object to, or rule on, at this instant. The controls never leave the screen; one that has
        /// nothing to bite on is quiet, and says why.</summary>
        public void RefreshLive(TrialState state, bool canObject, string[] rulings)
        {
            if (!liveLayout || state == null) return;
            FillObjectionBar(state.IsJudge);
            objectionBar.gameObject.SetActive(state.stage != "complete");
            var option = state.Option(state.IsJudge ? "RULE" : "OBJECTION"); var offered = option?.subtypes ?? Array.Empty<string>();
            foreach (var chip in chips)
            {
                var open = state.IsJudge ? Array.IndexOf(rulings, chip.Key) >= 0 : canObject && Array.IndexOf(offered, chip.Key) >= 0;
                chip.Button.interactable = open; chip.Group.alpha = open ? 1f : .78f; chip.Cap.alpha = open ? 1f : .6f;
            }
            var live = state.IsJudge ? rulings.Length > 0 : canObject;
            objectionHeading.text = Pair(state.IsJudge ? "YOUR RULING" : "OBJECT");
            objectionNote.text = live ? state.HasRulingRequest ? CourtroomTrialController.GroundLabel(state.ruling_request.ground) + "?" : state.IsJudge ? "Step in at any moment" : "At any moment"
                : state.stage == "examination" ? state.IsJudge ? "Counsel has not asked yet" : "Nothing asked against you yet" : "While a witness is examined";
        }
        private static string Pair(string english) { var urdu = CourtroomUrduLabels.Shaped(english); return string.IsNullOrEmpty(urdu) ? english : english + "  <color=#8E958E>" + urdu + "</color>"; }

        // ---- the law, as it is named ---------------------------------------------------------------------------------------
        private readonly List<LawCardData> namedLaws = new List<LawCardData>();
        private RectTransform lawPanel;
        private TMP_Text lawTitle, lawDetail, lawBody, lawPage; private ScrollRect lawScroll; private Button lawBefore, lawAfter;
        private int lawIndex;
        private const float LawHeight = 250f;

        private void BuildLawPanel()
        {
            lawPanel = SidePanel("Law Panel", Vector2.one, new Vector2(-16, -TopEdge), new Vector2(LiveSideWidth, LawHeight), .94f);
            var edge = new GameObject("Edge", typeof(Image)).GetComponent<Image>(); edge.transform.SetParent(lawPanel, false); edge.color = CourtroomStyle.Brass; edge.raycastTarget = false;
            edge.rectTransform.anchorMin = Vector2.zero; edge.rectTransform.anchorMax = new Vector2(0, 1); edge.rectTransform.offsetMin = new Vector2(0, 10); edge.rectTransform.offsetMax = new Vector2(3, -10);
            lawTitle = CreateTextAt(lawPanel, "Law Title", new Vector2(0, 1), Vector2.one, new Vector2(16, -46), new Vector2(-40, -8), TextAnchor.UpperLeft, CourtroomStyle.SerifStrong ?? DefaultFont(), 15);
            lawTitle.color = CourtroomStyle.Brass; lawTitle.enableAutoSizing = true; lawTitle.fontSizeMin = 11; lawTitle.fontSizeMax = 15; lawTitle.overflowMode = TextOverflowModes.Ellipsis; lawTitle.lineSpacing = -14;
            lawDetail = CreateTextAt(lawPanel, "Law Detail", new Vector2(0, 1), Vector2.one, new Vector2(16, -64), new Vector2(-12, -47), TextAnchor.MiddleLeft, DefaultFont(), 11);
            lawDetail.color = CourtroomStyle.Ink3; lawDetail.overflowMode = TextOverflowModes.Ellipsis; lawDetail.textWrappingMode = TextWrappingModes.NoWrap;
            lawBody = CreateScrollableTextAt(lawPanel, "Law Text", Vector2.zero, Vector2.one, new Vector2(16, 34), new Vector2(-8, -68), TextAnchor.UpperLeft, CourtroomStyle.Serif ?? DefaultFont(), 14, out lawScroll);
            lawBody.color = CourtroomStyle.Ink; lawBody.lineSpacing = 2;
            var close = PlainButton(lawPanel, "Close Law", "×", CourtroomStyle.Raised, 16); Put(close, new Vector2(1, 1), new Vector2(-8, -8), new Vector2(26, 24)); close.onClick.AddListener(() => lawPanel.gameObject.SetActive(false));
            lawBefore = PlainButton(lawPanel, "Earlier Law", "‹", CourtroomStyle.Raised, 16); Put(lawBefore, Vector2.zero, new Vector2(12, 6), new Vector2(30, 24)); lawBefore.onClick.AddListener(() => TurnLaw(-1));
            lawAfter = PlainButton(lawPanel, "Later Law", "›", CourtroomStyle.Raised, 16); Put(lawAfter, Vector2.zero, new Vector2(46, 6), new Vector2(30, 24)); lawAfter.onClick.AddListener(() => TurnLaw(1));
            lawPage = CreateTextAt(lawPanel, "Law Page", Vector2.zero, new Vector2(1, 0), new Vector2(84, 6), new Vector2(-12, 30), TextAnchor.MiddleRight, DefaultFont(), 11); lawPage.color = CourtroomStyle.Ink3;
            lawPanel.gameObject.SetActive(false);
        }
        private static void Put(Component item, Vector2 corner, Vector2 position, Vector2 size) { var rect = (RectTransform)item.transform; rect.anchorMin = rect.anchorMax = rect.pivot = corner; rect.anchoredPosition = position; rect.sizeDelta = size; }

        /// <summary>The laws a resumed hearing already named, kept for the Law button without opening the panel.</summary>
        public void ListLaws(LawCardData[] cards) { foreach (var card in cards) if (!namedLaws.Exists(item => item.id == card.id)) namedLaws.Add(card); lawIndex = Mathf.Max(0, namedLaws.Count - 1); }

        /// <summary>A law was just named in court: its own words, from the records, beside the room. Nothing waits for it.</summary>
        public void ShowLaw(LawCardData card)
        {
            if (!liveLayout || string.IsNullOrEmpty(card?.id)) return;
            lawIndex = namedLaws.FindIndex(item => item.id == card.id);
            if (lawIndex < 0) { namedLaws.Add(card); lawIndex = namedLaws.Count - 1; }
            DrawLaw(true);
        }
        private void TurnLaw(int step) { lawIndex = Mathf.Clamp(lawIndex + step, 0, namedLaws.Count - 1); DrawLaw(false); }
        private void ToggleLaw()
        {
            if (lawPanel == null) return;
            if (lawPanel.gameObject.activeSelf) { lawPanel.gameObject.SetActive(false); return; }
            if (namedLaws.Count == 0) { SetTrialStatus("No law has been named yet. When one is, its text opens here."); return; }
            DrawLaw(true);
        }
        private void DrawLaw(bool arriving)
        {
            var card = namedLaws[lawIndex]; var wasOpen = lawPanel.gameObject.activeSelf;
            lawPanel.gameObject.SetActive(true);
            lawTitle.text = PlainText(card.title); lawDetail.text = PlainText(card.detail);
            SetScrollableText(lawBody, lawScroll, PlainText(card.text), true);
            // As tall as the text needs, up to where the moves begin.
            var height = Mathf.Clamp(68f + 38f + lawBody.preferredHeight, 130f, LawHeight);
            lawPanel.sizeDelta = new Vector2(LiveSideWidth, height);
            SetScrollableText(lawBody, lawScroll, PlainText(card.text), true);
            var by = string.IsNullOrEmpty(card.named_by) ? string.Empty : card.named_by == CourtroomCharacterIds.Player ? "Named by you" : "Named by " + Sentence(CourtroomCharacterIds.DisplayName(card.named_by));
            lawPage.text = (by.Length > 0 ? by + "   " : string.Empty) + $"{lawIndex + 1}/{namedLaws.Count}";
            lawBefore.interactable = lawIndex > 0; lawAfter.interactable = lawIndex < namedLaws.Count - 1;
            if (arriving && !wasOpen) FadeInPanel(lawPanel.gameObject);
        }
        private static string Sentence(string capitals) => string.IsNullOrEmpty(capitals) ? string.Empty : capitals.StartsWith("THE ", StringComparison.Ordinal) ? "the " + Title(capitals.Substring(4)) : Title(capitals);
        private static string Title(string capitals) => System.Globalization.CultureInfo.InvariantCulture.TextInfo.ToTitleCase(capitals.ToLowerInvariant());

        // ---- counsel's notes: what to ask, what the law allows -------------------------------------------------------------
        private const string NotesKey = "NizamEQanoon.NotesOpen";
        private RectTransform notesPanel, notesContent; private ScrollRect notesScroll; private Button adviser;
        private TrialState notesState; private HintSheetData notesHints; private string notesMessage;
        public bool NotesOpen => notesPanel != null && notesPanel.gameObject.activeSelf;

        private void BuildNotes()
        {
            notesPanel = SidePanel("Counsel Notes", new Vector2(0, 1), new Vector2(16, -TopEdge), new Vector2(NotesWidth, 336f), .9f);
            var heading = CreateTextAt(notesPanel, "Card Heading", new Vector2(0, 1), Vector2.one, new Vector2(14, -32), new Vector2(-44, -8), TextAnchor.MiddleLeft, CourtroomStyle.SansBold ?? DefaultFont(), 13);
            heading.color = CourtroomStyle.Brass; heading.characterSpacing = 3; heading.richText = true; heading.text = Pair("YOUR NOTES");
            var close = PlainButton(notesPanel, "Close Notes", "×", CourtroomStyle.Raised, 16); Put(close, Vector2.one, new Vector2(-8, -8), new Vector2(26, 24)); close.onClick.AddListener(ToggleNotes);
            var viewport = new GameObject("Notes Viewport", typeof(Image), typeof(RectMask2D), typeof(ScrollRect)); viewport.transform.SetParent(notesPanel, false);
            var view = (RectTransform)viewport.transform; view.anchorMin = Vector2.zero; view.anchorMax = Vector2.one; view.offsetMin = new Vector2(10, 48); view.offsetMax = new Vector2(-6, -36); viewport.GetComponent<Image>().color = Color.clear;
            notesContent = new GameObject("Notes Content", typeof(RectTransform)).GetComponent<RectTransform>(); notesContent.SetParent(view, false);
            notesContent.anchorMin = new Vector2(0, 1); notesContent.anchorMax = Vector2.one; notesContent.pivot = new Vector2(.5f, 1); notesContent.sizeDelta = Vector2.zero;
            notesScroll = viewport.GetComponent<ScrollRect>(); notesScroll.viewport = view; notesScroll.content = notesContent; notesScroll.horizontal = false; notesScroll.movementType = ScrollRect.MovementType.Clamped; notesScroll.scrollSensitivity = 24;
            adviser = PlainButton(notesPanel, "Ask the adviser", "Ask the adviser for a plan", CourtroomStyle.PineLift); Put(adviser, Vector2.zero, new Vector2(10, 9), new Vector2(NotesWidth - 20, 32)); adviser.onClick.AddListener(() => adviseNow?.Invoke());
            notesPanel.gameObject.SetActive(false);
        }

        private void ToggleNotes()
        {
            if (notesPanel == null) return;
            var open = !notesPanel.gameObject.activeSelf; notesPanel.gameObject.SetActive(open);
            PlayerPrefs.SetInt(NotesKey, open ? 1 : 0); PlayerPrefs.Save();
            if (!open) return;
            FadeInPanel(notesPanel.gameObject); DrawNotes(); FindFirstObjectByType<CourtroomTrialController>()?.ReadHintsNow();
        }

        public void ShowNotes(TrialState state)
        {
            if (!liveLayout) return;
            if (notesState == null && state != null && PlayerPrefs.GetInt(NotesKey, 1) == 1) { notesPanel.gameObject.SetActive(true); FadeInPanel(notesPanel.gameObject); }
            var moved = notesState == null || state == null || notesState.stage != state.stage || notesState.examination_phase != state.examination_phase || notesState.witness_id != state.witness_id;
            notesState = state; if (moved) { notesHints = null; notesMessage = null; }
            if (state != null && state.stage == "complete") { notesPanel.gameObject.SetActive(false); return; }
            DrawNotes();
        }
        public void ShowHints(HintSheetData sheet, string message)
        {
            if (sheet != null) { if (notesHints != null && notesHints.by_model && !sheet.by_model) return; notesHints = sheet; } // the adviser's plan stays until the hearing moves on
            notesMessage = message; if (adviser != null) adviser.interactable = message == null || !message.EndsWith("…", StringComparison.Ordinal);
            DrawNotes();
        }

        private float notesY; private string notesShown;
        private void DrawNotes()
        {
            if (notesPanel == null || !notesPanel.gameObject.activeSelf || notesState == null) return;
            var shows = string.Join("|", Array.ConvertAll(notesState.suggestions ?? Array.Empty<TrialQuestion>(), item => item.id)) + "/" + string.Join("|", Array.ConvertAll(notesHints?.hints ?? Array.Empty<TrialHint>(), item => item.id));
            var kept = shows == notesShown ? notesContent.anchoredPosition.y : 0f; notesShown = shows; // new notes are read from the top
            while (notesContent.childCount > 0) DestroyImmediate(notesContent.GetChild(0).gameObject);
            notesY = 0f;
            var state = notesState;
            if (!string.IsNullOrEmpty(notesMessage)) NoteText(PlainText(notesMessage), CourtroomStyle.Brass, 13);
            var suggested = state.suggestions ?? Array.Empty<TrialQuestion>();
            if (suggested.Length > 0)
            {
                NoteHeading(state.IsJudge ? "THE COURT MAY ASK" : "QUESTIONS IN YOUR FILE");
                foreach (var question in suggested) NoteQuestion(question);
            }
            var hints = notesHints?.hints ?? Array.Empty<TrialHint>();
            if (hints.Length > 0)
            {
                NoteHeading(notesHints.by_model ? "THE ADVISER'S PLAN" : "WHAT THE LAW ALLOWS");
                if (notesHints.by_model) NoteText("Written by the AI adviser from this hearing's record. Check each law beneath it.", CourtroomStyle.Ink3, 11);
                foreach (var hint in hints) NoteHint(hint);
            }
            var goals = Array.FindAll(state.objectives ?? Array.Empty<TrialObjective>(), item => !item.complete);
            if (goals.Length > 0) { NoteHeading("STILL TO DO"); foreach (var goal in goals) NoteText("•  " + PlainText(goal.text), CourtroomStyle.Ink2, 12); }
            if (state.warnings > 0) NoteText($"The Bench has warned you {state.warnings} time(s).", CourtroomStyle.Oxide, 12);
            notesContent.sizeDelta = new Vector2(0, notesY + 6f);
            notesContent.anchoredPosition = new Vector2(notesContent.anchoredPosition.x, Mathf.Clamp(kept, 0f, Mathf.Max(0f, notesY + 6f - notesScroll.viewport.rect.height))); notesScroll.velocity = Vector2.zero;
        }
        private float NoteWidth => NotesWidth - 24f;
        private TMP_Text NoteText(string text, Color color, float size, float indent = 0f, Transform parent = null, bool serif = false)
        {
            var label = CreateText(parent ?? notesContent, "Card Note", Vector2.zero, Vector2.zero, TextAnchor.UpperLeft, serif ? CourtroomStyle.Serif ?? DefaultFont() : DefaultFont(), 12);
            label.fontSize = size; label.color = color; label.raycastTarget = false; label.richText = true; label.text = UrduTextTmp.ForTarget(label, text);
            var width = NoteWidth - indent - 4f; var height = label.GetPreferredValues(label.text, width, 0).y;
            var rect = label.rectTransform; rect.anchorMin = rect.anchorMax = rect.pivot = new Vector2(0, 1); rect.anchoredPosition = new Vector2(indent + 4f, -notesY); rect.sizeDelta = new Vector2(width, height);
            notesY += height + 4f; return label;
        }
        private void NoteHeading(string english) { notesY += notesY > 0 ? 8f : 0f; var label = NoteText(Pair(english), CourtroomStyle.Brass, 11); label.fontStyle = FontStyles.Bold; label.characterSpacing = 2; notesY += 2f; }

        private void NoteQuestion(TrialQuestion question)
        {
            var button = PlainButton(notesContent, "Ask " + question.id, string.Empty, CourtroomStyle.Raised);
            var label = button.transform.Find("Label").GetComponent<TMP_Text>(); label.name = "Card Question"; label.font = CourtroomStyle.Serif ?? DefaultFont(); label.fontSize = 13; label.alignment = Map(TextAnchor.MiddleLeft); label.text = PlainText(question.text);
            label.rectTransform.offsetMin = new Vector2(10, 4); label.rectTransform.offsetMax = new Vector2(-8, -4);
            var height = Mathf.Max(30f, label.GetPreferredValues(label.text, NoteWidth - 18f, 0).y + 10f);
            Put(button, new Vector2(0, 1), new Vector2(0, -notesY), new Vector2(NoteWidth, height)); notesY += height + 4f;
            button.interactable = notesState.Option("ASK_QUESTION") is TrialActionOption ask && ask.enabled;
            button.onClick.AddListener(() => askNow?.Invoke(question));
        }

        /// <summary>A provision by its name; a judgment by its court and its citation, both from the record.</summary>
        public static string LawName(LawCardData card)
        {
            if (card.kind != "judgment" || string.IsNullOrEmpty(card.detail)) return card.title;
            var parts = card.detail.Split('·'); var cited = Array.Find(parts, part => System.Text.RegularExpressions.Regex.IsMatch(part, @"\b(19|20)\d\d [A-Z]{2,}|\b(PLD|SCMR|YLR|PCrLJ|MLD|PLJ) ")) ?? parts[0];
            return card.title + ", " + cited.Trim();
        }

        private void NoteHint(TrialHint hint)
        {
            var title = NoteText(PlainText(hint.title), CourtroomStyle.Ink, 13); title.fontStyle = FontStyles.Bold; notesY -= 2f;
            NoteText(PlainText(hint.text), CourtroomStyle.Ink2, 12.5f, 0f, null, true);
            var x = 4f;
            foreach (var card in hint.law ?? Array.Empty<LawCardData>())
            {
                var chip = PlainButton(notesContent, "Law " + card.id, string.Empty, CourtroomStyle.Pine, 11); var label = chip.transform.Find("Label").GetComponent<TMP_Text>(); label.name = "Card Law"; label.text = PlainText(LawName(card)); label.color = CourtroomStyle.Brass; label.textWrappingMode = TextWrappingModes.NoWrap; label.overflowMode = TextOverflowModes.Ellipsis;
                var width = Mathf.Min(NoteWidth - 8f, label.GetPreferredValues(label.text).x + 18f);
                if (x + width > NoteWidth && x > 4f) { x = 4f; notesY += 26f; }
                Put(chip, new Vector2(0, 1), new Vector2(x, -notesY), new Vector2(width, 23)); x += width + 4f;
                var shown = card; chip.onClick.AddListener(() => ShowLaw(shown));
            }
            if (x > 4f) notesY += 28f;
            if (hint.HasQuestion) NoteQuestion(hint.question);
            notesY += 6f;
        }

        // ---- the Judge's decisions: what to put to the accused, and the judgment --------------------------------------------
        private GameObject decisionPanel;
        private readonly HashSet<string> decided = new HashSet<string>();
        public void ShowDecision(TrialActionOption option, Action<string, string[]> onDecide)
        {
            if (option == null) return;
            if (decisionPanel != null) Destroy(decisionPanel);
            var judging = option.type == "PRONOUNCE"; decided.Clear();
            var choices = option.choices ?? Array.Empty<TrialQuestion>();
            if (!judging) foreach (var choice in choices) decided.Add(choice.id); // every circumstance must be put; the Judge may leave one out, and answer for it
            decisionPanel = new GameObject("Decision Panel", typeof(Image)); decisionPanel.transform.SetParent(uiRoot, false);
            var rect = (RectTransform)decisionPanel.transform; rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); // between the notes and the law, so the Judge decides with both in view; where there is no room for that, over them
            var screen = ((RectTransform)uiRoot).rect.width; var between = screen - (NotesWidth + 32f) - (LiveSideWidth + 32f); var fits = between >= 540f; var wide = fits ? Mathf.Min(between, 760f) : Mathf.Min(760f, screen - 40f); var rowWide = wide - 54f;
            rect.sizeDelta = new Vector2(wide, 520); rect.anchoredPosition = new Vector2(fits ? (NotesWidth - LiveSideWidth) / 2f : 0f, -6);
            ApplyElevatedChrome(decisionPanel.GetComponent<Image>(), ModalTone, 1f, true);
            var title = CreateTextAt(rect, "Card Title", new Vector2(0, 1), Vector2.one, new Vector2(28, -52), new Vector2(-28, -16), TextAnchor.MiddleLeft, CourtroomStyle.SerifStrong ?? DefaultFont(), 24); title.richText = true; title.color = CourtroomStyle.Brass; title.text = Pair(judging ? "YOUR JUDGMENT" : "THE ACCUSED IS EXAMINED");
            var lead = CreateTextAt(rect, "Card Lead", new Vector2(0, 1), Vector2.one, new Vector2(28, -104), new Vector2(-24, -52), TextAnchor.UpperLeft, DefaultFont(), 13); lead.color = CourtroomStyle.Ink2;
            lead.text = judging ? "Mark the points your judgment rests on, then pronounce it. A High Court will read it: a ground resting on evidence the law shuts out, or a conviction that leaves a reasonable doubt standing, will not hold."
                : "Mark each circumstance you will put to the accused. One that is not put cannot be used against them.";
            var viewport = new GameObject("Choices Viewport", typeof(Image), typeof(RectMask2D), typeof(ScrollRect)); viewport.transform.SetParent(rect, false); viewport.GetComponent<Image>().color = Color.clear;
            var view = (RectTransform)viewport.transform; view.anchorMin = Vector2.zero; view.anchorMax = Vector2.one; view.offsetMin = new Vector2(24, 74); view.offsetMax = new Vector2(-24, -108);
            var content = new GameObject("Choices", typeof(RectTransform)).GetComponent<RectTransform>(); content.SetParent(view, false); content.anchorMin = new Vector2(0, 1); content.anchorMax = Vector2.one; content.pivot = new Vector2(.5f, 1);
            var scroll = viewport.GetComponent<ScrollRect>(); scroll.viewport = view; scroll.content = content; scroll.horizontal = false; scroll.movementType = ScrollRect.MovementType.Clamped; scroll.scrollSensitivity = 24;
            var y = 0f;
            foreach (var choice in choices)
            {
                var row = PlainButton(content, "Choice " + choice.id, string.Empty, CourtroomStyle.Raised); var label = row.transform.Find("Label").GetComponent<TMP_Text>(); label.name = "Card Choice"; label.font = CourtroomStyle.Serif ?? DefaultFont(); label.fontSize = 14; label.alignment = Map(TextAnchor.MiddleLeft); label.rectTransform.offsetMin = new Vector2(40, 5); label.rectTransform.offsetMax = new Vector2(-10, -5); label.text = PlainText(choice.text);
                var box = CreateTextAt(row.transform, "Card Mark", Vector2.zero, new Vector2(0, 1), new Vector2(10, 0), new Vector2(34, 0), TextAnchor.MiddleCenter, CourtroomStyle.SansBold ?? DefaultFont(), 18); box.color = CourtroomStyle.Brass;
                var height = Mathf.Max(36f, label.GetPreferredValues(label.text, rowWide - 52f, 0).y + 14f);
                Put(row, new Vector2(0, 1), new Vector2(0, -y), new Vector2(rowWide, height)); y += height + 5f;
                void Mark() { var on = decided.Contains(choice.id); box.text = on ? "■" : "□"; row.GetComponent<Image>().color = on ? CourtroomStyle.PineLift : CourtroomStyle.Raised; }
                Mark(); row.onClick.AddListener(() => { if (!decided.Remove(choice.id)) decided.Add(choice.id); Mark(); });
            }
            content.sizeDelta = new Vector2(0, y);
            var ends = judging ? option.subtypes ?? Array.Empty<string>() : new[] { "PUT" }; var x = -20f;
            foreach (var end in new List<string>(ends))
            {
                var at = Array.IndexOf(ends, end); var called = option.subtype_labels != null && at >= 0 && at < option.subtype_labels.Length ? option.subtype_labels[at] : null; // the case names its own sentences (D-466)
                var name = judging && !string.IsNullOrEmpty(called) ? called : end == "ACQUIT" ? "Acquit" : end == "LIFE" ? "Convict: life" : end == "DEATH" ? "Convict: death" : "Put them to the accused";
                var button = PlainButton(rect, "Decide " + end, Two(name), end == "ACQUIT" ? CourtroomStyle.PineLift : end == "PUT" ? CourtroomStyle.BrassDeep : new Color(.42f, .17f, .13f), 14); var width = end == "PUT" ? 220f : Mathf.Min(176f, (wide - 40f - 118f - 18f) / 3f); button.transform.Find("Label").GetComponent<TMP_Text>().lineSpacing = -22;
                Put(button, new Vector2(1, 0), new Vector2(x, 18), new Vector2(width, 46)); x -= width + 6f;
                button.onClick.AddListener(() => { decisionPanel.SetActive(false); var chosen = new string[decided.Count]; decided.CopyTo(chosen); onDecide(end == "PUT" ? null : end, chosen); });
            }
            var close = PlainButton(rect, "Close", "Not yet", new Color(.07f, .10f, .09f), 13); Put(close, Vector2.zero, new Vector2(20, 18), new Vector2(118, 46)); close.onClick.AddListener(() => decisionPanel.SetActive(false));
            decisionPanel.transform.SetAsLastSibling(); FadeInPanel(decisionPanel);
        }

        // ---- the case menu: whose part, and how long ------------------------------------------------------------------------
        private readonly List<(string key, string value, Image surface)> setupCards = new List<(string, string, Image)>();
        private TMP_Text setupNote;
        private void AddTrialSetup(Transform home)
        {
            if (!trialMode) return;
            var saved = SavedSetup(); // a saved hearing keeps the part and length it was begun with, until the player picks another
            if (saved != null) { PlayerPrefs.SetString(TrialSetup.RoleKey, saved[0]); PlayerPrefs.SetString(TrialSetup.LengthKey, saved[1]); }
            setupCards.Clear();
            SetupColumn(home, "YOUR PART", TrialSetup.RoleKey, 0f, new[] {
                ("defence", "Defence counsel", "Test the State's witnesses. Raise the doubt."), ("prosecution", "State counsel", "Prove the charge, and hold it in cross."), ("judge", "The Judge", "Hear two AI counsel. Rule, then decide.") });
            SetupColumn(home, "THE HEARING", TrialSetup.LengthKey, 1f, new[] {
                ("short", "Short", TrialCases.Selected.LineFor("short")), ("medium", "Medium", TrialCases.Selected.LineFor("medium")), ("long", "Long", TrialCases.Selected.LineFor("long")) });
            // D-435: what the court speaks, chosen before it sits and changed at any time in Settings.
            var spoken = CreateTextAt(home, "Card Court Language", new Vector2(0, .5f), new Vector2(0, .5f), new Vector2(40, -222), new Vector2(300, -200), TextAnchor.MiddleLeft, CourtroomStyle.SansBold ?? DefaultFont(), 12); spoken.color = CourtroomStyle.Brass; spoken.characterSpacing = 3; spoken.richText = true; spoken.raycastTarget = false; spoken.text = Pair("THE COURT SPEAKS");
            var speaks = PlainButton(home, "Setup Court Language", string.Empty, CourtroomStyle.Raised); Put(speaks, new Vector2(0, .5f), new Vector2(40f, -242), new Vector2(260, 34));
            var choice = speaks.transform.Find("Label").GetComponent<TMP_Text>(); choice.name = "Card Setup"; choice.alignment = Map(TextAnchor.MiddleCenter); choice.richText = true; choice.fontSize = 12;
            void ShowSpoken() { if (choice != null) choice.text = Segments(CourtLanguage.Names, CourtLanguage.Index); }
            ShowSpoken(); settingsRefresh += ShowSpoken; speaks.onClick.AddListener(() => { CourtLanguage.Index = (CourtLanguage.Index + 1) % CourtLanguage.Codes.Length; settingsRefresh?.Invoke(); });
            setupNote = CreateTextAt(home, "Setup Note", new Vector2(1, .5f), new Vector2(1, .5f), new Vector2(-300, -238), new Vector2(-40, -200), TextAnchor.UpperLeft, DefaultFont(), 12); setupNote.color = CourtroomStyle.Ink3; setupNote.raycastTarget = false;
            RefreshSetup();
        }
        private void SetupColumn(Transform home, string heading, string key, float side, (string value, string name, string line)[] options)
        {
            var edge = new Vector2(side, .5f); var x = side < .5f ? 170f : -170f; // held to the screen's edges, so an enlarged interface keeps both columns whole
            var title = CreateTextAt(home, "Card " + heading, edge, edge, new Vector2(x - 130, 42), new Vector2(x + 130, 64), TextAnchor.MiddleLeft, CourtroomStyle.SansBold ?? DefaultFont(), 12); title.color = CourtroomStyle.Brass; title.characterSpacing = 3; title.richText = true; title.text = Pair(heading);
            var y = 0f;
            foreach (var option in options)
            {
                var card = PlainButton(home, "Setup " + option.value, string.Empty, CourtroomStyle.Raised); Put(card, edge, new Vector2(side < .5f ? 40f : -40f, y), new Vector2(260, 70)); y -= 78f;
                var label = card.transform.Find("Label").GetComponent<TMP_Text>(); label.name = "Card Setup"; label.alignment = Map(TextAnchor.MiddleLeft); label.rectTransform.offsetMin = new Vector2(16, 6); label.rectTransform.offsetMax = new Vector2(-10, -6); label.lineSpacing = -6;
                label.text = $"<size=15><b>{Pair(option.name)}</b></size>\n<size=12><color=#B6B4AA>{option.line}</color></size>";
                setupCards.Add((key, option.value, card.GetComponent<Image>())); var value = option.value;
                card.onClick.AddListener(() => { PlayerPrefs.SetString(key, value); PlayerPrefs.Save(); RefreshSetup(); });
            }
        }
        private static string[] SavedSetup()
        {
            if (!PlayerPrefs.HasKey(TrialCases.SessionKey)) return null;
            var parts = PlayerPrefs.GetString(CourtroomTrialController.SetupKey, "defence|short").Split('|');
            return parts.Length == 2 && Array.IndexOf(TrialSetup.Roles, parts[0]) >= 0 && Array.IndexOf(TrialSetup.Lengths, parts[1]) >= 0 ? parts : new[] { "defence", "short" };
        }
        /// <summary>Whether the part or length now chosen differs from the saved hearing's, so the main button begins a new one.</summary>
        private static bool SetupChanged() { var saved = SavedSetup(); return saved != null && (saved[0] != TrialSetup.SelectedRole || saved[1] != TrialSetup.SelectedLength); }
        public void RefreshSetup()
        {
            foreach (var (key, value, surface) in setupCards) surface.color = (key == TrialSetup.RoleKey ? TrialSetup.SelectedRole : TrialSetup.SelectedLength) == value ? CourtroomStyle.PineLift : CourtroomStyle.Raised;
            var changed = SetupChanged();
            if (setupNote != null) setupNote.text = changed ? "This begins a new hearing in place of the saved one." : SavedSetup() != null && trialStage != "complete" ? "Your saved hearing goes on from where it stopped." : string.Empty;
            if (caseHome != null && trialStage != "complete") caseHome.transform.Find("Continue Case/Label").GetComponent<TMP_Text>().text = changed || SavedSetup() == null && LastEvent == null ? "BEGIN HEARING" : "CONTINUE CASE";
        }

        // ---- how much the room is drawn with ---------------------------------------------------------------------------------
        private void CreateGraphicsCycler(Transform parent, float y)
        {
            var root = new GameObject("Graphics", typeof(Image), typeof(Button)); root.transform.SetParent(parent, false);
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(1, 1); rect.sizeDelta = new Vector2(156, 22); rect.anchoredPosition = new Vector2(-132, y);
            var image = root.GetComponent<Image>(); image.color = new Color(.07f, .12f, .10f, .8f); ApplyButtonChrome(image);
            var label = CreateTextAt(root.transform, "Label", Vector2.zero, new Vector2(0, 1), new Vector2(-170, 0), new Vector2(-8, 0), TextAnchor.MiddleRight, DefaultFont(), 12); label.text = "Scene detail"; label.raycastTarget = false;
            var value = CreateTextAt(root.transform, "Value", Vector2.zero, Vector2.one, new Vector2(8, 0), new Vector2(-8, 0), TextAnchor.MiddleCenter, DefaultFont(), 11); value.raycastTarget = false; value.richText = true;
            void Show() => value.text = Segments(new[] { "LOW", "MEDIUM", "HIGH" }, CourtroomQuality.Level);
            Show();
            var button = root.GetComponent<Button>(); button.targetGraphic = image; button.onClick.AddListener(() => { CourtroomQuality.Level = (CourtroomQuality.Level + 1) % 3; Show(); }); AddHoverPulse(button);
        }
    }
}
