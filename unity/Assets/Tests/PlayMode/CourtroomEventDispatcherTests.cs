using System.Collections;
using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.TestTools;
using TMPro;
using UnityEngine.SceneManagement;
using UnityEngine.EventSystems;

namespace NizamEQanoon.Unity.Tests
{
    public class CourtroomEventDispatcherTests
    {
        // Outside a trial the choices open from the Court Actions button; in a trial they are already on the rail (D-410).
        private static void OpenCourtActions()
        {
            var toggle = GameObject.Find("Courtroom UI/Court Actions");
            if (toggle != null && GameObject.Find("Courtroom UI/Court Actions Menu") == null) toggle.GetComponent<Button>().onClick.Invoke();
        }

        [UnityTest]
        public IEnumerator HudButtonsAndTutorialFollowTargetBoundsAtBothScales()
        {
            var root = new GameObject("Tutorial placement regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            ui.Initialize(new CourtroomSimulation(new NoopBackend()));
            var audio = root.AddComponent<CourtroomAudioManager>(); audio.Initialize(); ui.ConfigureAudio(audio);
            var canvas = GameObject.Find("Courtroom UI").GetComponent<CanvasScaler>();
            ui.ShowTrialActions(new[] { new TrialChoice("Inspect fixture", new TrialAction { type = "EXAMINE_EVIDENCE" }) });
            ui.ShowTutorialCallout("Click the highlighted control. The instruction must stay beside it.", () => { });
            foreach (var resolution in new[] { new Vector2(1280, 720), new Vector2(1024, 576) })
            {
                canvas.referenceResolution = resolution;
                yield return null; yield return null;
                foreach (var name in new[] { "Settings", "Camera", "Case File", "Exit Case", "Court Actions", "Hearing Transcript", "Voice", "Submit" })
                    AssertOnScreen((RectTransform)canvas.transform.Find(name));
                // In a trial the choices sit on an open rail and the Court Actions toggle is hidden (D-410).
                foreach (var path in new[] { "Settings", "Camera", "Court Actions Menu/Inspect fixture" })
                {
                    canvas.transform.Find("Court Actions Menu").gameObject.SetActive(path.Contains("Menu/"));
                    ui.HighlightUi(path);
                    yield return null; yield return null;
                    var target = (RectTransform)canvas.transform.Find(path);
                    var frame = (RectTransform)target.Find("Tutorial Highlight");
                    Assert.IsNotNull(frame);
                    Assert.AreEqual(new Vector2(-6, -6), frame.offsetMin);
                    Assert.AreEqual(new Vector2(6, 6), frame.offsetMax);
                    AssertOnScreen(frame);
                    var card = (RectTransform)canvas.transform.Find("Tutorial Callout");
                    AssertOnScreen(card);
                    var targetCorners = new Vector3[4]; target.GetWorldCorners(targetCorners);
                    var cardCorners = new Vector3[4]; card.GetWorldCorners(cardCorners);
                    Assert.IsFalse(Rect.MinMaxRect(targetCorners[0].x, targetCorners[0].y, targetCorners[2].x, targetCorners[2].y)
                        .Overlaps(Rect.MinMaxRect(cardCorners[0].x, cardCorners[0].y, cardCorners[2].x, cardCorners[2].y)), "Instructions must not cover " + path);
                }
                canvas.transform.Find("Court Actions Menu").gameObject.SetActive(false);
                yield return null; yield return null;
                if (canvas.transform.Find("Court Actions").gameObject.activeSelf) // a trial has no launcher: its choices sit on the open rail (D-410)
                    Assert.IsNotNull(canvas.transform.Find("Court Actions/Tutorial Highlight"), "A hidden submenu must highlight its launcher.");
            }
            ui.ClearHighlight(); ui.HideTutorialCallout();
            yield return null;
            Assert.IsNull(canvas.transform.Find("Court Actions/Tutorial Highlight"));
            Object.Destroy(root); yield return null;
        }

        [UnityTest]
        public IEnumerator ExhibitPickerFitsEveryFileAndClipsLongCaptions()
        {
            var root = new GameObject("Exhibit overflow regression");
            var paths = new System.Collections.Generic.List<string>();
            try
            {
                Directory.CreateDirectory(CourtroomPresentation.CaseUploadsDirectory);
                var prefix = "ui-test-" + System.Guid.NewGuid().ToString("N");
                for (var index = 0; index < 24; index++)
                {
                    var path = Path.Combine(CourtroomPresentation.CaseUploadsDirectory, prefix + index + ".txt");
                    paths.Add(path); File.WriteAllText(path, "UI regression fixture");
                }
                var ui = root.AddComponent<CourtroomPresentation>(); ui.Initialize(new CourtroomSimulation(new NoopBackend()));
                ui.ShowExhibitUploadPanel((file, caption) => { });
                yield return null; yield return null;
                var panel = GameObject.Find("Courtroom UI/Exhibit Upload Panel").transform;
                var scroll = panel.GetComponentInChildren<ScrollRect>();
                Assert.GreaterOrEqual(scroll.content.rect.height, scroll.content.childCount * 32 + 8);
                scroll.verticalNormalizedPosition = 0;
                yield return null;
                AssertOnScreen((RectTransform)scroll.content.GetChild(scroll.content.childCount - 1));
                var caption = panel.Find("Caption").GetComponent<TMP_InputField>();
                caption.text = new string('x', 1000);
                Assert.AreEqual(1000, caption.text.Length);
                Assert.IsNotNull(caption.textViewport.GetComponent<RectMask2D>());
                ui.ShowExhibitUploadPanel((file, text) => { });
                yield return null;
                Assert.AreEqual(0, scroll.content.anchoredPosition.y, .1f);
                Assert.AreEqual(string.Empty, caption.text);
            }
            finally
            {
                foreach (var path in paths) File.Delete(path);
                Object.Destroy(root);
            }
            yield return null;
        }

        [UnityTest]
        public IEnumerator LongDecisionsAndCitationsRemainScrollableWithoutCoveringClose()
        {
            var root = new GameObject("Long modal content regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            var longText = string.Join(" ", new string[400]).Replace(" ", "A complete explanation. ") + "FINAL LINE";
            ui.Initialize(new CourtroomSimulation(new NoopBackend { AuthorityText = longText }));
            ui.Present(new CourtroomEvent(CourtroomEventType.Verdict, CourtroomCharacterIds.Judge, longText, CourtroomCameraTarget.Judge));
            yield return null; yield return null;
            var outcome = GameObject.Find("Courtroom UI/Case Outcome").transform;
            var scroll = outcome.GetComponentInChildren<ScrollRect>();
            Assert.Greater(scroll.content.rect.height, scroll.viewport.rect.height);
            StringAssert.EndsWith("FINAL LINE", scroll.content.GetComponent<TMP_Text>().text);
            AssertOnScreen((RectTransform)outcome.Find("Close"));
            outcome.Find("Close").GetComponent<Button>().onClick.Invoke();
            GameObject.Find("Courtroom UI/Case File").GetComponent<Button>().onClick.Invoke();
            GameObject.Find("Courtroom UI/Case File Panel/Explain \"302(b) PPC\"").GetComponent<Button>().onClick.Invoke();
            yield return null; yield return null;
            var citation = GameObject.Find("Courtroom UI/Citation Popup").transform;
            scroll = citation.GetComponentInChildren<ScrollRect>();
            Assert.Greater(scroll.content.rect.height, scroll.viewport.rect.height);
            StringAssert.EndsWith("FINAL LINE", scroll.content.GetComponent<TMP_Text>().text);
            citation.Find("Close").GetComponent<Button>().onClick.Invoke();
            yield return null;
            Assert.IsTrue(EventSystem.current.currentSelectedGameObject.transform.IsChildOf(GameObject.Find("Courtroom UI/Case File Panel").transform));
            Object.Destroy(root); yield return null;
        }

        [UnityTest]
        public IEnumerator LongActionListsPageWithinTheScreenAndRebuildWithoutStaleChoices()
        {
            var root = new GameObject("Action pagination regression");
            var ui = root.AddComponent<CourtroomPresentation>(); ui.Initialize(new CourtroomSimulation(new NoopBackend()));
            var choices = new System.Collections.Generic.List<TrialChoice> { null };
            for (var index = 0; index < 60; index++) choices.Add(new TrialChoice("Exhibit " + index, new TrialAction { type = "EXAMINE_EVIDENCE", evidence_id = index.ToString() }));
            ui.ShowTrialActions(choices);
            OpenCourtActions();
            yield return null; yield return null;
            var panel = GameObject.Find("Courtroom UI/Court Actions Menu").transform;
            var seen = new System.Collections.Generic.HashSet<string>();
            var next = panel.Find("Next").GetComponent<Button>();
            var canvasScaler = GameObject.Find("Courtroom UI").GetComponent<CanvasScaler>();
            for (var page = 0; page < 60; page++)
            {
                AssertOnScreen((RectTransform)panel);
                foreach (var button in panel.GetComponentsInChildren<Button>())
                {
                    AssertOnScreen((RectTransform)button.transform);
                    if (button.name.StartsWith("Exhibit ")) seen.Add(button.name);
                }
                if (!next.interactable) break;
                next.onClick.Invoke(); yield return null;
                if (page == 0) { canvasScaler.referenceResolution = new Vector2(1024, 576); yield return null; yield return null; }
            }
            Assert.AreEqual(60, seen.Count, "Every action must remain reachable.");
            ui.ShowTrialActions(new[] { new TrialChoice("Replacement", new TrialAction { type = "ASK_QUESTION" }) });
            yield return null;
            Assert.IsNull(panel.Find("Exhibit 0"));
            Assert.IsNotNull(panel.Find("Replacement"));
            Assert.IsFalse(panel.Find("Next").gameObject.activeSelf);
            ui.ShowTrialActions(System.Array.Empty<TrialChoice>());
            Assert.IsFalse(panel.gameObject.activeSelf);
            Object.Destroy(root); yield return null;
        }

        [UnityTest]
        public IEnumerator CaseDiaryOwnsFocusAndClosesBeforeReturningHome()
        {
            var root = new GameObject("Diary navigation regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            // No case is loaded: opening the empty diary performs no network request.
            ui.Initialize(new CourtroomSimulation(new BackendClient(), useCaseDiary: true));
            ui.ConfigureCaseDiary(); ui.ConfigureCaseDiary();
            ui.ShowCaseDiary();
            yield return null; yield return null;
            var panel = GameObject.Find("Courtroom UI/Case Diary Panel").transform;
            Assert.IsTrue(EventSystem.current.currentSelectedGameObject.transform.IsChildOf(panel));
            var count = 0;
            foreach (Transform child in GameObject.Find("Courtroom UI").transform) if (child.name == "Case Diary") count++;
            Assert.AreEqual(1, count, "Configuring twice must not duplicate controls or subscriptions.");
            Assert.IsTrue(GameObject.Find("Courtroom UI/Panel Click Blocker").activeSelf);
            panel.Find("Close").GetComponent<Button>().onClick.Invoke();
            yield return null;
            Assert.IsFalse(panel.gameObject.activeSelf);
            ui.ShowCaseDiary();
            GameObject.Find("Courtroom UI/Exit Case").GetComponent<Button>().onClick.Invoke();
            yield return null;
            Assert.IsFalse(panel.gameObject.activeSelf);
            Assert.IsNotNull(GameObject.Find("Courtroom UI/Case File Home"));
            Object.Destroy(root); yield return null;
        }

        [UnityTest]
        public IEnumerator DialogueFitsShortTextAndCapsLongTextWithoutLosingItsStart()
        {
            var root = new GameObject("Adaptive dialogue test");
            var ui = root.AddComponent<CourtroomPresentation>();
            ui.Initialize(new CourtroomSimulation(new NoopBackend()));
            ui.Present(new CourtroomEvent(CourtroomEventType.JudgeSpeak, CourtroomCharacterIds.Judge, "Short statement.", CourtroomCameraTarget.Judge));
            yield return null; yield return null;
            var scroll = GameObject.Find("Courtroom UI/Dialogue Viewport").GetComponent<ScrollRect>();
            var shortHeight = scroll.viewport.rect.height;
            Assert.Less(shortHeight, 70);
            ui.Present(new CourtroomEvent(CourtroomEventType.JudgeSpeak, CourtroomCharacterIds.Judge, new string('x', 5000), CourtroomCameraTarget.Judge));
            yield return null; yield return null;
            Assert.Greater(scroll.viewport.rect.height, shortHeight);
            Assert.LessOrEqual(scroll.viewport.rect.height, 104.5f);
            Assert.That(scroll.verticalNormalizedPosition, Is.EqualTo(1).Within(.01f));
            Assert.Greater(scroll.content.rect.height, scroll.viewport.rect.height);
            var wideContentHeight = scroll.content.rect.height;
            scroll.verticalNormalizedPosition = .5f;
            scroll.viewport.offsetMax = new Vector2(-700, scroll.viewport.offsetMax.y);
            yield return null; yield return null;
            Assert.Greater(scroll.content.rect.height, wideContentHeight, "Narrowing a capped dialogue must expand its scrollable content.");
            Assert.That(scroll.verticalNormalizedPosition, Is.EqualTo(.5f).Within(.03f), "Reflow should retain the reader's relative place.");
            Assert.GreaterOrEqual(scroll.content.rect.height + .5f, scroll.content.GetComponent<TMP_Text>().preferredHeight);
            ui.ConfigureTrial(_ => { }); ui.SetTrialStage("examination"); ui.SetTrialPrompt("Ask a question.");
            var input = GameObject.Find("Courtroom UI/Student Input").GetComponent<TMP_InputField>();
            input.text = string.Join("\n", new string[100]).Replace("\n", "Long typed response.\n");
            yield return null;
            Assert.IsNotNull(input.textViewport.GetComponent<RectMask2D>(), "Long drafts must be clipped to their input area.");
            Assert.Greater(input.text.Length, 1000, "Clipping must not truncate the actual draft.");
            Object.Destroy(root); yield return null;
        }

        [UnityTest]
        public IEnumerator EnlargedInterfaceKeepsMenusAndReadingPanelsOnScreen()
        {
            var scaleKey = "NizamEQanoon.InterfaceScale";
            var previousScale = PlayerPrefs.GetFloat(scaleKey, 0); var hadScale = PlayerPrefs.HasKey(scaleKey);
            var root = new GameObject("Interface layout regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            try
            {
                ui.Initialize(new CourtroomSimulation(new NoopBackend()));
                var audio = root.AddComponent<CourtroomAudioManager>(); audio.Initialize(); ui.ConfigureAudio(audio);
                root.AddComponent<CourtroomUrduLabels>();
                GameObject.Find("Courtroom UI/Settings").GetComponent<Button>().onClick.Invoke();
                var settings = GameObject.Find("Courtroom UI/Settings Panel").transform;
                settings.Find("Interface scale").GetComponent<Slider>().value = 1;
                yield return null; yield return null;
                AssertOnScreen((RectTransform)settings);
                settings.Find("Close").GetComponent<Button>().onClick.Invoke();
                ui.ConfigureCaseNavigation(() => { });
                yield return new WaitForSecondsRealtime(.3f);
                var home = GameObject.Find("Courtroom UI/Case File Home");
                foreach (var button in home.GetComponentsInChildren<Button>()) AssertOnScreen((RectTransform)button.transform);
                GameObject.Find("Courtroom UI/Case File Home/Open Case File").GetComponent<Button>().onClick.Invoke();
                yield return new WaitForSecondsRealtime(.3f);
                var panel = GameObject.Find("Courtroom UI/Case File Panel").transform;
                AssertOnScreen((RectTransform)panel);
                foreach (var section in new[] { "Summary", "Evidence", "Witnesses", "Feedback", "Hearing Transcript" })
                {
                    var tab = panel.Find(section).GetComponent<Button>(); tab.onClick.Invoke();
                    yield return null;
                    AssertOnScreen((RectTransform)tab.transform);
                    var scroll = panel.GetComponentInChildren<ScrollRect>();
                    Assert.Greater(scroll.viewport.rect.height, 200);
                    Assert.Greater(scroll.viewport.rect.width, 500);
                }
            }
            finally
            {
                if (hadScale) PlayerPrefs.SetFloat(scaleKey, previousScale); else PlayerPrefs.DeleteKey(scaleKey);
                PlayerPrefs.Save(); Object.Destroy(root);
            }
        }

        private static void AssertOnScreen(RectTransform rect)
        {
            var corners = new Vector3[4]; rect.GetWorldCorners(corners);
            foreach (var corner in corners)
            {
                Assert.That(corner.x, Is.InRange(-1f, Screen.width + 1f), rect.name + " horizontal bounds");
                Assert.That(corner.y, Is.InRange(-1f, Screen.height + 1f), rect.name + " vertical bounds");
            }
        }

        [UnitySetUp]
        public IEnumerator ClearPreviousTestObjects()
        {
            foreach (var root in SceneManager.GetActiveScene().GetRootGameObjects())
                if (root.GetComponent("PlaymodeTestsController") == null) Object.Destroy(root);
            yield return null;
        }

        [Test]
        public void RuntimeMonitorWritesSessionAndCourtroomEvents()
        {
            var root = new GameObject("Runtime monitor test root");
            var monitor = root.AddComponent<CourtroomRuntimeMonitor>();
            monitor.RecordEvent(new CourtroomEvent(CourtroomEventType.WitnessCalled, CourtroomCharacterIds.Judge, "Call the witness.", CourtroomCameraTarget.Witness));

            var log = File.ReadAllText(monitor.LogPath);
            StringAssert.Contains("unity.session.started", log);
            StringAssert.Contains("courtroom.event", log);
            StringAssert.Contains("WitnessCalled", log);
            Object.DestroyImmediate(root);
        }

        [UnityTest]
        public IEnumerator CharacterMovementCanBeCancelledWithoutApplyingArrivalPose()
        {
            var root = new GameObject("Locomotion cancellation regression");
            var positions = root.AddComponent<CourtroomPositions>();
            positions.Create(CourtroomPositionId.DefenceSeat, Vector3.zero);
            positions.Create(CourtroomPositionId.DefenceStanding, new Vector3(0, 0, 12));
            var character = new GameObject("Defence").AddComponent<CourtroomCharacterController>();
            character.Initialize(CourtroomCharacterIds.Defence, CourtroomCharacterRole.DefenceLawyer, positions, CourtroomPositionId.DefenceSeat);
            character.MoveTo(CourtroomPositionId.DefenceStanding, CourtroomAnimationAction.Speak);
            yield return null;
            yield return null;
            LogAssert.Expect(LogType.Warning, new System.Text.RegularExpressions.Regex("Movement cancelled for defence_01: .*retaining current pose."));
            character.CancelMovement();
            Assert.AreNotEqual(CourtroomPositionId.DefenceStanding, character.CurrentPosition);
            Assert.AreNotEqual(CourtroomAnimationAction.Speak, character.CurrentAction);
            Object.Destroy(root); Object.Destroy(character.gameObject);
        }

        [UnityTest]
        public IEnumerator PlayerTurnDoesNotUnlockCounselDuringScriptedMovement()
        {
            var root = new GameObject("Player movement race regression");
            var positions = root.AddComponent<CourtroomPositions>();
            positions.Create(CourtroomPositionId.DefenceSeat, Vector3.zero);
            positions.Create(CourtroomPositionId.DefenceStanding, new Vector3(0, 0, 12));
            var counsel = new GameObject("Defence");
            var character = counsel.AddComponent<CourtroomCharacterController>();
            character.Initialize(CourtroomCharacterIds.Defence, CourtroomCharacterRole.DefenceLawyer, positions, CourtroomPositionId.DefenceSeat);
            var movement = counsel.AddComponent<CourtroomPlayerMovementController>(); movement.Initialize(null);
            var voice = root.AddComponent<CourtroomVoiceController>();
            typeof(CourtroomVoiceController).GetField("canCaptureText", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)
                .SetValue(voice, new System.Func<bool>(() => true));
            movement.SetVoice(voice);

            character.MoveTo(CourtroomPositionId.DefenceStanding, CourtroomAnimationAction.Speak);
            yield return null;
            Assert.IsTrue(character.IsMoving, "Fixture must still be on the scripted podium route.");
            yield return null;
            Assert.IsTrue(movement.IsLocked, "A player turn must not unlock WASD while scripted counsel movement owns the agent.");
            LogAssert.Expect(LogType.Warning, new System.Text.RegularExpressions.Regex("Movement cancelled for defence_01: .*retaining current pose."));
            character.CancelMovement();
            yield return null;
            Assert.IsFalse(movement.IsLocked, "Counsel may unlock only after the scripted route completes or cancels.");
            Object.Destroy(root); Object.Destroy(counsel);
        }

        [UnityTest]
        public IEnumerator MissingNamedDestinationReportsAndRetainsPose()
        {
            var root = new GameObject("Missing destination regression");
            var positions = root.AddComponent<CourtroomPositions>();
            positions.Create(CourtroomPositionId.DefenceSeat, Vector3.zero);
            var character = new GameObject("Defence").AddComponent<CourtroomCharacterController>();
            character.Initialize(CourtroomCharacterIds.Defence, CourtroomCharacterRole.DefenceLawyer, positions, CourtroomPositionId.DefenceSeat);
            LogAssert.Expect(LogType.Error, new System.Text.RegularExpressions.Regex("Missing courtroom destination for defence_01: DefenceStanding; retaining current pose."));
            character.MoveTo(CourtroomPositionId.DefenceStanding, CourtroomAnimationAction.Speak);
            yield return null;
            Assert.IsFalse(character.IsMoving);
            Assert.AreEqual(CourtroomPositionId.DefenceSeat, character.CurrentPosition);
            Assert.AreNotEqual(CourtroomAnimationAction.Speak, character.CurrentAction);
            Object.Destroy(root); Object.Destroy(character.gameObject);
        }

        [UnityTest]
        public IEnumerator ChoreographyStaggersAndCompletesRegisteredActors()
        {
            var root = new GameObject("Choreography regression");
            var first = new GameObject("First").AddComponent<CourtroomCharacterController>(); first.Initialize("supporting_first");
            var second = new GameObject("Second").AddComponent<CourtroomCharacterController>(); second.Initialize("supporting_second");
            var choreography = root.AddComponent<CourtroomChoreographyController>();
            choreography.Register(first, new Vector3(0, 0, 1)); choreography.Register(second, new Vector3(1, 0, 1));
            yield return choreography.StartCoroutine(choreography.StageCourt());
            Assert.IsFalse(choreography.IsRunning);
            Assert.AreEqual(CourtroomAnimationAction.Sit, first.CurrentAction);
            Assert.AreEqual(CourtroomAnimationAction.Sit, second.CurrentAction);
            Object.Destroy(root); Object.Destroy(first.gameObject); Object.Destroy(second.gameObject);
        }

        [UnityTest]
        public IEnumerator WorldClicksRespectTheUiPointerBlocker()
        {
            var root = new GameObject("World pointer regression");
            var ui = root.AddComponent<CourtroomPresentation>(); ui.Initialize(new CourtroomSimulation(new NoopBackend()));
            var pointer = root.AddComponent<CenteredPointerInput>();
            var module = EventSystem.current.GetComponent<StandaloneInputModule>(); module.inputOverride = pointer;
            var calls = 0;
            var item = root.AddComponent<CourtroomInteractable>(); item.Initialize("fixture", () => calls++);
            ui.ShowEvidence(new TrialEvidence { title = "Fixture", summary = "Pointer isolation" });
            yield return null;
            yield return null;
            module.Process();
            Assert.IsTrue(EventSystem.current.IsPointerOverGameObject());
            item.SendMessage("OnMouseDown", SendMessageOptions.RequireReceiver);
            Assert.AreEqual(0, calls, "UI clicks must not also invoke the underlying world interaction.");
            GameObject.Find("Courtroom UI/Evidence Viewer/Close").GetComponent<Button>().onClick.Invoke();
            yield return null;
            yield return null;
            module.Process();
            Assert.IsFalse(EventSystem.current.IsPointerOverGameObject());
            item.SendMessage("OnMouseDown", SendMessageOptions.RequireReceiver);
            Assert.AreEqual(1, calls, "Unobstructed world clicks must still work.");
            module.inputOverride = null;
            Object.Destroy(root);
            yield return null;
        }

        public sealed class CenteredPointerInput : BaseInput
        {
            public override Vector2 mousePosition => new Vector2(Screen.width * .5f, Screen.height * .5f);
            public override bool mousePresent => true;
            public override bool GetMouseButtonDown(int button) => false;
            public override bool GetMouseButtonUp(int button) => false;
            public override bool GetMouseButton(int button) => false;
            public override bool GetButtonDown(string button) => false;
            public override float GetAxisRaw(string axis) => 0;
        }

        [UnityTest]
        public IEnumerator TextPromptsDismissActionsAndExposeTheDraftToPointerInput()
        {
            var root = new GameObject("Prompt navigation regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            ui.Initialize(new CourtroomSimulation(new NoopBackend()));
            var hadTutorial = PlayerPrefs.HasKey("NizamEQanoon.TutorialSeen");
            var tutorial = PlayerPrefs.GetInt("NizamEQanoon.TutorialSeen");
            try
            {
                PlayerPrefs.SetInt("NizamEQanoon.TutorialSeen", 1);
                ui.ConfigureTrial(_ => { });
                foreach (var stage in new[] { "examination", "closing" })
                {
                    ui.SetTrialStage(stage);
                    ui.ShowTrialActions(new[] { new TrialChoice("Response", new TrialAction { type = stage == "closing" ? "SUBMIT_CLOSING" : "ASK_QUESTION" }) });
                    OpenCourtActions();
                    yield return null;
                    yield return null;
                    Assert.IsNotNull(GameObject.Find("Courtroom UI/Court Actions Menu"));
                    ui.SetTrialPrompt("Enter your response.");
                    yield return null;
                    yield return null;
                    Assert.IsNull(GameObject.Find("Courtroom UI/Court Actions Menu"));
                    var input = GameObject.Find("Courtroom UI/Student Input").GetComponent<TMP_InputField>();
                    Assert.IsTrue(input.interactable);
                    Assert.AreEqual(input.gameObject, EventSystem.current.currentSelectedGameObject);
                    var pointer = new PointerEventData(EventSystem.current) { position = RectTransformUtility.WorldToScreenPoint(null, input.transform.position) };
                    var hits = new System.Collections.Generic.List<RaycastResult>();
                    EventSystem.current.RaycastAll(pointer, hits);
                    Assert.IsNotEmpty(hits);
                    Assert.AreEqual(input, hits[0].gameObject.GetComponentInParent<TMP_InputField>());
                }
            }
            finally
            {
                if (hadTutorial) PlayerPrefs.SetInt("NizamEQanoon.TutorialSeen", tutorial); else PlayerPrefs.DeleteKey("NizamEQanoon.TutorialSeen");
                Object.Destroy(root);
            }
            yield return null;
        }

        [UnityTest]
        public IEnumerator KeyboardFocusStaysInPanelsAndRestoresMenuSelection()
        {
            var root = new GameObject("Keyboard navigation regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            ui.Initialize(new CourtroomSimulation(new NoopBackend()));
            var audio = root.AddComponent<CourtroomAudioManager>(); audio.Initialize(); ui.ConfigureAudio(audio);
            ui.ConfigureCaseNavigation(() => { });
            yield return null;
            yield return null;
            var events = EventSystem.current;
            Assert.AreEqual("Continue Case", events.currentSelectedGameObject.name);
            var home = GameObject.Find("Courtroom UI/Case File Home").transform;
            var file = home.Find("Open Case File").GetComponent<Button>();
            events.SetSelectedGameObject(file.gameObject);
            yield return null;
            ExecuteEvents.Execute(file.gameObject, new BaseEventData(events), ExecuteEvents.submitHandler);
            yield return null;
            yield return null;
            var panel = GameObject.Find("Courtroom UI/Case File Panel").transform;
            Assert.IsTrue(events.currentSelectedGameObject.transform.IsChildOf(panel));
            foreach (var button in panel.GetComponentsInChildren<Button>())
            {
                Assert.IsTrue(button.navigation.selectOnUp.transform.IsChildOf(panel));
                Assert.IsTrue(button.navigation.selectOnDown.transform.IsChildOf(panel));
            }
            var closePanel = typeof(CourtroomPresentation).GetMethod("CloseNavigationPanel", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance);
            closePanel.Invoke(ui, new object[] { panel });
            yield return null;
            yield return null;
            Assert.IsTrue(home.gameObject.activeSelf);
            Assert.AreEqual(file.gameObject, events.currentSelectedGameObject);
            var settings = home.Find("Home Settings").GetComponent<Button>();
            events.SetSelectedGameObject(settings.gameObject);
            yield return null;
            ExecuteEvents.Execute(settings.gameObject, new BaseEventData(events), ExecuteEvents.submitHandler);
            yield return null;
            yield return null;
            var settingsPanel = GameObject.Find("Courtroom UI/Settings Panel").transform;
            var pointer = new PointerEventData(events) { position = RectTransformUtility.WorldToScreenPoint(null, home.Find("Continue Case").position) };
            var hits = new System.Collections.Generic.List<RaycastResult>();
            events.RaycastAll(pointer, hits);
            Assert.IsNotEmpty(hits);
            Assert.AreEqual("Panel Click Blocker", hits[0].gameObject.name, "An open panel must intercept clicks intended for background buttons.");
            var slider = events.currentSelectedGameObject.GetComponent<Slider>();
            Assert.IsNotNull(slider);
            var original = slider.value;
            try
            {
                slider.value = .5f;
                ExecuteEvents.Execute(slider.gameObject, new AxisEventData(events) { moveDir = MoveDirection.Right }, ExecuteEvents.moveHandler);
                Assert.Greater(slider.value, .5f, "Arrow keys must adjust the selected slider.");
            }
            finally { slider.value = original; }
            ExecuteEvents.Execute(hits[0].gameObject, pointer, ExecuteEvents.pointerClickHandler);
            yield return null;
            yield return null;
            Assert.AreEqual(settings.gameObject, events.currentSelectedGameObject);
            hits.Clear(); events.RaycastAll(pointer, hits);
            Assert.AreEqual(home.Find("Continue Case").gameObject, hits[0].gameObject.GetComponentInParent<Button>().gameObject, "Closing the panel must restore background mouse interaction.");
            closePanel.Invoke(ui, new object[] { home });
            Assert.IsTrue(home.gameObject.activeSelf, "Escape must not exit the application from the home menu.");
            Object.Destroy(root);
            yield return null;
        }

        [UnityTest]
        public IEnumerator ImportedJudgePrefabMapsLogicalSpeakAndGavelActions()
        {
            var prefab = Resources.Load<GameObject>("Prefabs/Characters/JudgePrefab");
            Assert.IsNotNull(prefab);
            var judge = Object.Instantiate(prefab);
            yield return null;

            var character = judge.GetComponent<CourtroomCharacterController>();
            var binding = judge.GetComponent<JudgeAnimationBinding>();
            Assert.IsNotNull(character);
            Assert.IsNotNull(binding);
            var animator = judge.GetComponent<Animator>();
            Assert.IsNotNull(animator);
            Assert.GreaterOrEqual(animator.runtimeAnimatorController.animationClips.Length, 7);
            character.Play(CourtroomAnimationAction.Speak);
            Assert.AreEqual("Judge_Speak", binding.LastClipName);
            character.Play(CourtroomAnimationAction.Gavel);
            Assert.AreEqual("Judge_Gavel", binding.LastClipName);
            Object.Destroy(judge);
        }

        [UnityTest]
        public IEnumerator ImportedCounselPrefabUsesVelocityDrivenLocomotionBlend()
        {
            var prefab = Resources.Load<GameObject>("Prefabs/Characters/DefenceLawyerPrefab");
            Assert.IsNotNull(prefab);
            var counsel = Object.Instantiate(prefab);
            yield return null;

            var animator = counsel.GetComponent<Animator>();
            var binding = counsel.GetComponent<CourtroomAnimationBinding>();
            Assert.IsTrue(System.Array.Exists(animator.parameters, parameter => parameter.name == "Speed" && parameter.type == AnimatorControllerParameterType.Float));
            for (var frame = 0; frame < 30; frame++) { binding.SetLocomotion(.35f); yield return null; }
            Assert.Greater(animator.GetFloat("Speed"), 0f, "Velocity input must drive the locomotion blend parameter.");
            Assert.AreEqual("DefenceLawyer_Locomotion", binding.LastClipName);
            Object.Destroy(counsel);
        }

        [UnityTest]
        public IEnumerator PrototypeBuildsTheNamedCourtroomAndPlaceholderRoles()
        {
            var hadZoom = PlayerPrefs.HasKey("NizamEQanoon.CameraZoom"); var savedZoom = PlayerPrefs.GetFloat("NizamEQanoon.CameraZoom");
            PlayerPrefs.DeleteKey("NizamEQanoon.CameraZoom"); PlayerPrefs.Save();
            try
            {
                new GameObject("Courtroom Test Bootstrap").AddComponent<CourtroomBootstrap>();
                yield return null;

            Assert.IsNotNull(Object.FindFirstObjectByType<CourtroomBootstrap>());
            Assert.IsNotNull(Object.FindFirstObjectByType<CourtroomOpeningSequence>());
            Assert.IsFalse(GameObject.Find("Student Input").GetComponent<TMP_InputField>().interactable);
            Assert.IsNotNull(Object.FindFirstObjectByType<AudioListener>());
            Assert.IsNotNull(GameObject.Find("Courtroom Modern - Authored"));
            // The imported FBX groups these three static assets under "<name>_Levels" with
            // "_LOD0/_LOD1/_LOD2" children (Unity's native LOD naming convention); CourtroomBootstrap
            // wires an LODGroup onto each such group. See LodAssetsHaveOneCorrectlyScopedLodGroupEach
            // below for the full membership/enabled-state regression.
            Assert.IsNotNull(GameObject.Find("Approved_JudgeDais_Levels").GetComponent<LODGroup>());
            Assert.IsNotNull(GameObject.Find("Approved_CounselDesk_Left_Levels").GetComponent<LODGroup>());
            Assert.IsNotNull(GameObject.Find("Approved_CounselDesk_Right_Levels").GetComponent<LODGroup>());
            var leftDesk = GameObject.Find("Approved_CounselDesk_Left_Levels");
            var rightDesk = GameObject.Find("Approved_CounselDesk_Right_Levels");
            Assert.IsNotNull(leftDesk.GetComponent<CourtroomNavigationObstacle>());
            Assert.IsNotNull(rightDesk.GetComponent<CourtroomNavigationObstacle>());
            Assert.IsNotNull(leftDesk.GetComponent<UnityEngine.AI.NavMeshObstacle>());
            Assert.IsNotNull(rightDesk.GetComponent<UnityEngine.AI.NavMeshObstacle>());
            Assert.IsNotNull(GameObject.Find("WitnessStandBase"));
            Assert.IsTrue(System.Array.Exists(Object.FindObjectsByType<Transform>(FindObjectsSortMode.None), item => item.name.StartsWith("Approved_GalleryPew")));
            Assert.IsNotNull(GameObject.Find("Floor"));
            Assert.IsNotNull(GameObject.Find("ExteriorPhotoBackdrop_1_-4.7").GetComponent<Renderer>().sharedMaterial.mainTexture);
            Assert.AreEqual(38.89f, Camera.main.fieldOfView, .01f);
            Assert.IsNotNull(GameObject.Find("Judge").GetComponent<CourtroomCharacterController>());
            var judge = GameObject.Find("Judge");
            Assert.AreEqual(0f, judge.transform.localEulerAngles.y, .01f, "NavMeshAgent must own the character root rotation.");
            Assert.That(Mathf.Abs(Mathf.DeltaAngle(0f, judge.transform.GetChild(0).localEulerAngles.y)), Is.EqualTo(180f).Within(.01f), "The imported model child, not the navigation root, carries the judge facing correction.");
            var registeredActors = (System.Collections.IList)typeof(CourtroomChoreographyController).GetField("actors", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).GetValue(Object.FindFirstObjectByType<CourtroomChoreographyController>());
            Assert.IsFalse(registeredActors.Contains(judge.GetComponent<CourtroomCharacterController>()), "The judge remains at the bench and must not join entrance choreography.");
            Assert.IsNotNull(GameObject.Find("Witness").GetComponent<CourtroomCharacterController>());
            Assert.IsNotNull(Resources.Load<GameObject>("Prefabs/Characters/DefenceLawyerPrefab"));
            Assert.IsNotNull(Resources.Load<GameObject>("Prefabs/Characters/ProsecutorPrefab"));
            Assert.IsNotNull(Resources.Load<GameObject>("Prefabs/Characters/WitnessPrefab"));
            Assert.IsNotNull(Resources.Load<GameObject>("Prefabs/Characters/AccusedPrefab"));
                Assert.IsNotNull(Object.FindFirstObjectByType<EvidencePresentationController>());
            }
            finally
            {
                if (hadZoom) PlayerPrefs.SetFloat("NizamEQanoon.CameraZoom", savedZoom); else PlayerPrefs.DeleteKey("NizamEQanoon.CameraZoom");
                PlayerPrefs.Save();
            }
        }

        // Regression: the imported FBX's native LOD-naming import merged all nine authored assets'
        // "_LODn" renderers into a single LODGroup on the environment root, so every detail level
        // rendered simultaneously for every asset - Unity logs this exact double-ownership as a
        // "registered with more than one LODGroup" warning. This verifies CourtroomBootstrap's
        // replacement: no such warning, exactly one correctly-scoped LODGroup per asset, and correct
        // per-level renderer membership. (Renderer.enabled/isVisible were tried as a direct "only one
        // level drawn" check and dropped: ForceLOD does not toggle either property in this batch
        // PlayMode harness - confirmed with both properties across multiple frame counts - and
        // forcing a synchronous Camera.Render() to work around that crashed the test process. The
        // live-editor interactive session is the verified source for actual per-distance triangle
        // switching - see BlenderProject/QA/claude-lod-fix-20260911/.)
        [UnityTest]
        public IEnumerator LodAssetsHaveOneCorrectlyScopedLodGroupEach()
        {
            var warnings = new System.Collections.Generic.List<string>();
            void OnLog(string message, string stackTrace, LogType type) { if (type == LogType.Warning) warnings.Add(message); }
            Application.logMessageReceived += OnLog;
            new GameObject("Courtroom LOD Test Bootstrap").AddComponent<CourtroomBootstrap>();
            yield return null;
            Application.logMessageReceived -= OnLog;
            Assert.IsFalse(warnings.Exists(message => message.Contains("registered with more than one LODGroup")),
                "No renderer may be double-owned by a leftover merged LODGroup and its correctly-scoped replacement.");

            var expected = new[]
            {
                "Approved_JudgeDais_Levels", "Approved_CounselDesk_Left_Levels", "Approved_CounselDesk_Right_Levels",
                "Approved_WindowBay_+1_+0.0_Levels", "Approved_WindowBay_+1_+4.7_Levels", "Approved_WindowBay_+1_-4.7_Levels",
                "Approved_WindowBay_-1_+0.0_Levels", "Approved_WindowBay_-1_+4.7_Levels", "Approved_WindowBay_Source_Levels",
            };
            Assert.IsEmpty(GameObject.Find("Courtroom Modern - Authored").GetComponentsInChildren<Camera>(true),
                "The authored asset's preview camera must not override the gameplay camera.");
            Assert.AreEqual(expected.Length,
                System.Array.FindAll(Object.FindObjectsByType<LODGroup>(FindObjectsSortMode.None),
                    group => group.name.EndsWith("_Levels", System.StringComparison.Ordinal)).Length,
                "There must be exactly one LODGroup per authored asset - no leftover merged group, no duplicates.");

            foreach (var groupName in expected)
            {
                var group = GameObject.Find(groupName);
                Assert.IsNotNull(group, groupName + " must exist.");
                var lodGroup = group.GetComponent<LODGroup>();
                Assert.IsNotNull(lodGroup, groupName + " must own its LODGroup.");
                var prefix = groupName.Substring(0, groupName.Length - "_Levels".Length);
                var levels = lodGroup.GetLODs();
                Assert.AreEqual(3, levels.Length, groupName + " must define LOD0/LOD1/LOD2.");
                for (var level = 0; level < levels.Length; level++)
                {
                    Assert.AreEqual(1, levels[level].renderers.Length, groupName + " LOD" + level + " must own exactly its own renderer.");
                    Assert.AreEqual(prefix + "_LOD" + level, levels[level].renderers[0].name,
                        groupName + " LOD" + level + " must reference its own mesh, not another asset's.");
                    var size = levels[level].renderers[0].bounds.size;
                    Assert.That(Mathf.Max(size.x, size.y, size.z), Is.InRange(1f, 15f),
                        groupName + " LOD" + level + " must retain metre-scale world bounds, not a shrunken FBX child.");
                }
                Assert.Greater(levels[0].screenRelativeTransitionHeight, levels[1].screenRelativeTransitionHeight);
                Assert.Greater(levels[1].screenRelativeTransitionHeight, levels[2].screenRelativeTransitionHeight);
            }
        }

        [UnityTest]
        public IEnumerator EveryWindowHasAnInteriorDaylightBackdrop()
        {
            new GameObject("Window backdrop test bootstrap").AddComponent<CourtroomBootstrap>();
            yield return null;
            var environment = GameObject.Find("Courtroom Modern - Authored");
            var cards = System.Array.FindAll(environment.GetComponentsInChildren<Renderer>(true),
                renderer => renderer.name.StartsWith("ExteriorPhotoBackdrop_", System.StringComparison.Ordinal));
            Assert.AreEqual(6, cards.Length, "Each of the six window bays needs a daylight backdrop.");
            foreach (var side in new[] { -1, 1 })
            foreach (var bay in new[] { -9.92f, -3.34f, 3.24f })
                Assert.AreEqual(1, System.Array.FindAll(cards, card =>
                    Mathf.Abs(card.bounds.center.x - side * 10.885f) < .01f &&
                    Mathf.Abs(card.bounds.center.z - bay) < .01f).Length,
                    "Each bay must have exactly one photo plane inside the solid wall at abs(x)=10.9.");
            Assert.IsNull(GameObject.Find("SideAcousticPanel_1"), "The obsolete panel must not block the sixth window.");
        }

        [UnityTest]
        public IEnumerator CivicFinishKeepsWindowRevealsAtRoomScale()
        {
            new GameObject("Civic finish test bootstrap").AddComponent<CourtroomBootstrap>();
            yield return null;
            Assert.IsNotNull(Camera.main.GetComponent<CourtroomSceneFinish>());
            Assert.IsNotNull(Resources.Load<Object>("CourtroomPostProcessResources"));
            var surround = GameObject.Find("Courtroom stone window reveals");
            Assert.IsNotNull(surround);
            var renderers = surround.GetComponentsInChildren<Renderer>();
            Assert.AreEqual(6, renderers.Length);
            foreach (var renderer in renderers)
            {
                Assert.That(renderer.bounds.size.y, Is.InRange(8.7f, 9.1f));
                Assert.That(Mathf.Abs(renderer.bounds.center.x), Is.InRange(10.2f, 10.9f));
            }
            Assert.IsTrue(GameObject.Find("Courtroom architectural reflection").GetComponent<ReflectionProbe>().boxProjection);
        }

        private static TrialStory TwoBeatStory() => new TrialStory
        {
            court = "COURT OF THE ADDITIONAL SESSIONS JUDGE, LAHORE", title = "THE STATE v. AHMED KHAN", caption = "SESSIONS TRIAL",
            beats = new[] { new TrialStoryBeat { kicker = "THE WITNESS", text = "One witness saw a man leave." }, new TrialStoryBeat { kicker = "YOU ARE THE DEFENCE", text = "Find the broken link." } },
            clerk = "Order! The court is in session. All rise.", opening = "Please be seated. Defence counsel, the record is before you."
        };

        // The prologue (D-412): every beat is told on its own card before the court sits, and the judge's first line and
        // the title card come from the story, not the built-in appeal.
        [UnityTest]
        public IEnumerator ThePrologueTellsEveryBeatThenTheStorysJudgeOpensTheCourt()
        {
            new GameObject("Courtroom Test Bootstrap").AddComponent<CourtroomBootstrap>();
            yield return null;
            var opening = Object.FindFirstObjectByType<CourtroomOpeningSequence>();
            var story = TwoBeatStory(); opening.UseStory(story);
            Assert.IsTrue(opening.TellsStory);
            opening.Begin();
            var presentation = Object.FindFirstObjectByType<CourtroomPresentation>();
            var deadline = Time.realtimeSinceStartup + 120f; var sawCard = false; var sawOpening = false;
            while (opening.Diagnostics != "Opening completed." && Time.realtimeSinceStartup < deadline)
            {
                sawCard |= presentation.StoryCardVisible && presentation.StoryCardText == story.beats[0].text;
                sawOpening |= presentation.LastEvent != null && presentation.LastEvent.type == CourtroomEventType.JudgeSpeak && presentation.LastEvent.text == story.opening;
                yield return null;
            }
            Assert.AreEqual("Opening completed.", opening.Diagnostics);
            Assert.AreEqual(2, opening.StoryBeatsShown);
            Assert.IsTrue(sawCard, "The first beat must be shown on its card.");
            Assert.IsTrue(sawOpening, "The judge's first line must be the story's.");
            Assert.IsFalse(presentation.StoryCardVisible);
            var ui = GameObject.Find("Courtroom UI").transform;
            StringAssert.Contains(story.court, ui.Find("Courtroom Opening/Opening Title").GetComponent<TMP_Text>().text);
        }

        [UnityTest]
        public IEnumerator SkippingThePrologueGoesStraightToTheBench()
        {
            new GameObject("Courtroom Test Bootstrap").AddComponent<CourtroomBootstrap>();
            yield return null;
            var opening = Object.FindFirstObjectByType<CourtroomOpeningSequence>();
            opening.UseStory(TwoBeatStory()); opening.Begin();
            var deadline = Time.realtimeSinceStartup + 20f;
            while (opening.StoryBeatsShown < 1 && Time.realtimeSinceStartup < deadline) yield return null;
            Assert.AreEqual(1, opening.StoryBeatsShown);
            GameObject.Find("Courtroom UI").transform.Find("Courtroom Opening/SKIP INTRO").GetComponent<Button>().onClick.Invoke();
            deadline = Time.realtimeSinceStartup + 60f;
            while (opening.Diagnostics != "Opening completed." && Time.realtimeSinceStartup < deadline) yield return null;
            Assert.AreEqual("Opening completed.", opening.Diagnostics);
            Assert.AreEqual(1, opening.StoryBeatsShown, "A skipped prologue tells no further beat.");
        }

        // The judgment (D-412) opens the report on its own page; the record of procedure is one tab away.
        [UnityTest]
        public IEnumerator TheHearingReportOpensOnTheJudgmentAndKeepsTheRecordOneTabAway()
        {
            new GameObject("Courtroom Test Bootstrap").AddComponent<CourtroomBootstrap>();
            yield return null;
            var presentation = Object.FindFirstObjectByType<CourtroomPresentation>();
            presentation.ConfigureMode(true);
            presentation.SetTrialReport(new TrialState
            {
                session_id = "s1", stage = "complete", score = 7,
                judgment = new TrialJudgment
                {
                    outcome = "life", headline = "Guilty: imprisonment for life", order = "The accused is sentenced to imprisonment for life.",
                    findings = new[] { new TrialJudgmentFinding { text = "She could not see his face.", effect = "defence", points = 3, source = "testimony" } },
                    angles = new[] { "mitigation" }, angle_labels = new[] { "Mitigation of sentence" }, doubt = 5, acquit_at = 8, life_at = 4,
                    authorities = new[] { new TrialJudgmentAuthority { id = "PPC-302", title = "Pakistan Penal Code, 1860", detail = "section 302(b)" } }
                }
            });
            presentation.ShowHearingReport();
            yield return null;
            var report = GameObject.Find("Hearing Report").transform;
            Assert.IsTrue(report.Find("Judgment Page").gameObject.activeSelf);
            Assert.IsFalse(report.Find("Hearing Page").gameObject.activeSelf);
            Assert.AreEqual("GUILTY: IMPRISONMENT FOR LIFE", report.Find("Judgment Page/Judgment Verdict").GetComponent<TMP_Text>().text);
            StringAssert.Contains("Mitigation of sentence", report.Find("Judgment Page/Judgment Angles").GetComponent<TMP_Text>().text);
            report.Find("Hearing").GetComponent<Button>().onClick.Invoke();
            yield return null;
            Assert.IsFalse(report.Find("Judgment Page").gameObject.activeSelf);
            Assert.IsTrue(report.Find("Hearing Page").gameObject.activeSelf);
        }

        [UnityTest]
        public IEnumerator OpeningSequenceUsesTheAdvocateViewAndShowsTheCaseTitle()
        {
            if (Object.FindFirstObjectByType<CourtroomBootstrap>() == null)
            {
                new GameObject("Courtroom Test Bootstrap").AddComponent<CourtroomBootstrap>();
                yield return null;
            }
            Object.FindFirstObjectByType<CourtroomOpeningSequence>().Begin();
            // Opening includes bounded actor staging plus asynchronous local voice warm-up.
            // ponytail: 60s is a test-host ceiling, not a product delay; replace this with a
            // deterministic warm-up seam if the voice service is moved out of the Editor process.
            var deadline = Time.realtimeSinceStartup + 60f;
            var presentation = Object.FindFirstObjectByType<CourtroomPresentation>();
            var sawOpening = false;
            while (Object.FindFirstObjectByType<CourtroomOpeningSequence>().Diagnostics != "Opening completed." && Time.realtimeSinceStartup < deadline)
            {
                sawOpening |= presentation.LastEvent != null && presentation.LastEvent.type == CourtroomEventType.JudgeSpeak && presentation.LastEvent.text == CourtroomOpeningSequence.OpeningLine;
                yield return null;
            }
            Assert.IsTrue(sawOpening, "Opening narration must occur before restoring saved-session events.");
            Assert.AreEqual("Opening completed.", Object.FindFirstObjectByType<CourtroomOpeningSequence>().Diagnostics);
            Assert.AreEqual(CourtroomCameraTarget.Defence, Object.FindFirstObjectByType<CourtroomCameraController>().CurrentTarget);
            var ui = GameObject.Find("Courtroom UI").transform;
            StringAssert.Contains("AHMED KHAN v. THE STATE", ui.Find("Courtroom Opening/Opening Title").GetComponent<TMP_Text>().text);
            Assert.IsNotNull(GameObject.Find("Student Input"), "The hearing HUD must be restored after the cinematic opening.");
            Assert.IsFalse(GameObject.Find("Student Input").GetComponent<TMP_InputField>().interactable);
        }

        [UnityTest]
        public IEnumerator CaseFileHomeStartsTheHearingOnlyAfterContinueCase()
        {
            var root = new GameObject("Case home test root");
            var presentation = root.AddComponent<CourtroomPresentation>();
            presentation.Initialize(new CourtroomSimulation(new NoopBackend()));
            var began = false;
            presentation.ConfigureCaseNavigation(() => began = true);
            yield return null;
            var home = GameObject.Find("Case File Home");
            Assert.IsTrue(home.activeSelf);
            home.transform.Find("Continue Case").GetComponent<Button>().onClick.Invoke();
            Assert.IsTrue(began);
            Assert.IsFalse(home.activeSelf);
            Object.Destroy(root);
            yield return null;
        }

        [UnityTest]
        public IEnumerator DispatchesSimulatedEventsToCharacterCameraAndDialogue()
        {
            var root = new GameObject("Event test root");
            var judge = CreateCharacter("Judge", CourtroomCharacterIds.Judge);
            var witness = CreateCharacter("Witness", CourtroomCharacterIds.Witness);
            var prosecution = CreateCharacter("Prosecution", CourtroomCharacterIds.Prosecution);
            var animation = root.AddComponent<CourtroomAnimationController>(); animation.Initialize(new[] { judge, witness, prosecution });
            var camera = root.AddComponent<CourtroomCameraController>(); camera.Initialize(judge.transform, null, prosecution.transform, witness.transform);
            var simulation = new CourtroomSimulation(new NoopBackend());
            var presentation = root.AddComponent<CourtroomPresentation>(); presentation.Initialize(simulation);
            var dispatcher = root.AddComponent<CourtroomEventDispatcher>(); dispatcher.Initialize(simulation, animation, camera, presentation);

            foreach (var courtroomEvent in CourtroomEventFixtures.DemoSequence()) dispatcher.Dispatch(courtroomEvent);

            Assert.AreEqual(CourtroomEventType.CourtAdjourned, presentation.LastEvent.type);
            Assert.AreEqual(CourtroomCameraTarget.WideCourtroom, camera.CurrentTarget);
            Assert.AreEqual(CourtroomAnimationAction.Gavel, judge.CurrentAction);
            Object.Destroy(root); Object.Destroy(judge.gameObject); Object.Destroy(witness.gameObject); Object.Destroy(prosecution.gameObject);
            yield return null;
        }

        [UnityTest]
        public IEnumerator DialoguePanelLeavesTheCourtroomVisible()
        {
            var root = new GameObject("HUD layout test root");
            var presentation = root.AddComponent<CourtroomPresentation>();
            presentation.Initialize(new CourtroomSimulation(new NoopBackend()));
            yield return null;

            var panel = GameObject.Find("Court Dialogue Panel").GetComponent<RectTransform>();
            var dialogue = GameObject.Find("Dialogue Viewport").GetComponent<RectTransform>();
            Assert.AreEqual(Vector2.zero, panel.anchorMin);
            Assert.AreEqual(new Vector2(1f, 0f), panel.anchorMax);
            Assert.LessOrEqual(panel.offsetMax.y - panel.offsetMin.y, 222f);
            Assert.AreEqual(new Vector2(1f, 0f), dialogue.anchorMax);

            Object.Destroy(root);
            yield return null;
        }

        [UnityTest]
        public IEnumerator AudioSlidersRemainCompactAndDoNotCreateOverlayPanels()
        {
            var root = new GameObject("Audio layout test root");
            var presentation = root.AddComponent<CourtroomPresentation>();
            presentation.Initialize(new CourtroomSimulation(new NoopBackend()));
            var audio = root.AddComponent<CourtroomAudioManager>(); audio.Initialize(); presentation.ConfigureAudio(audio);
            yield return null;

            GameObject.Find("Settings").GetComponent<UnityEngine.UI.Button>().onClick.Invoke();
            var slider = GameObject.Find("Voice volume").GetComponent<RectTransform>();
            Canvas.ForceUpdateCanvases();
            Assert.LessOrEqual(slider.rect.width, 200f);
            Assert.LessOrEqual(slider.rect.height, 28f);
            var handle = slider.GetComponent<UnityEngine.UI.Slider>().handleRect;
            Assert.Greater(handle.rect.height, 0f);
            Assert.Less(handle.rect.height, 28f, "Handle must not overlap the next settings row.");
            Assert.IsNotEmpty(slider.Find("Value").GetComponent<TMP_Text>().text);

            Object.Destroy(root);
            yield return null;
        }

        [Test]
        public void VoiceChannelIsConfiguredForDirectAudiblePlayback()
        {
            var root = new GameObject("Audio playback test root");
            var audio = root.AddComponent<CourtroomAudioManager>(); audio.Initialize();
            var voice = root.transform.Find("Audio Voice").GetComponent<AudioSource>();

            Assert.IsFalse(voice.mute);
            Assert.AreEqual(0f, voice.spatialBlend);
            Assert.AreEqual(PlayerPrefs.GetFloat("NizamEQanoon.Audio Voice", 1f), voice.volume);
            Object.DestroyImmediate(root);
        }

        [UnityTest]
        public IEnumerator WitnessMovesBetweenNamedCourtroomPositions()
        {
            var root = new GameObject("Position test root");
            var positions = root.AddComponent<CourtroomPositions>();
            positions.Create(CourtroomPositionId.WitnessSeat, Vector3.zero);
            positions.Create(CourtroomPositionId.WitnessStand, new Vector3(1f, 0f, 0f));
            var witness = new GameObject("Witness").AddComponent<CourtroomCharacterController>();
            witness.Initialize(CourtroomCharacterIds.Witness, CourtroomCharacterRole.Witness, positions, CourtroomPositionId.WitnessSeat);

            witness.MoveTo(CourtroomPositionId.WitnessStand, CourtroomAnimationAction.Stand);
            yield return new WaitForSeconds(.6f);

            Assert.AreEqual(CourtroomPositionId.WitnessStand, witness.CurrentPosition);
            Assert.Less(Vector3.Distance(witness.transform.position, positions.Get(CourtroomPositionId.WitnessStand).position), .1f);
            Object.Destroy(root); Object.Destroy(witness.gameObject);
        }

        [UnityTest]
        public IEnumerator AdvocateTurnMovesDefenceToStandingAndUsesDefenceToJudgeCamera()
        {
            var root = new GameObject("Advocate turn test root");
            var positions = root.AddComponent<CourtroomPositions>();
            positions.Create(CourtroomPositionId.DefenceSeat, Vector3.zero);
            positions.Create(CourtroomPositionId.DefenceStanding, new Vector3(-2f, 0f, 2f));
            var judge = CreateCharacter("Judge", CourtroomCharacterIds.Judge);
            var defence = CreateCharacter("Defence", CourtroomCharacterIds.Defence);
            defence.Initialize(CourtroomCharacterIds.Defence, CourtroomCharacterRole.DefenceLawyer, positions, CourtroomPositionId.DefenceSeat);
            var animation = root.AddComponent<CourtroomAnimationController>(); animation.Initialize(new[] { judge, defence });
            var camera = root.AddComponent<CourtroomCameraController>(); camera.Initialize(judge.transform, defence.transform, null, null);
            var simulation = new CourtroomSimulation(new NoopBackend());
            var presentation = root.AddComponent<CourtroomPresentation>(); presentation.Initialize(simulation);
            var dispatcher = root.AddComponent<CourtroomEventDispatcher>(); dispatcher.Initialize(simulation, animation, camera, presentation);

            dispatcher.BeginAdvocateTurn();

            var deadline = Time.realtimeSinceStartup + 3f;
            while (defence.CurrentPosition != CourtroomPositionId.DefenceStanding && Time.realtimeSinceStartup < deadline) yield return null;

            Assert.AreEqual(CourtroomPositionId.DefenceStanding, defence.CurrentPosition);
            Assert.AreEqual(CourtroomAnimationAction.Speak, defence.CurrentAction);
            Assert.AreEqual(CourtroomCameraTarget.Defence, camera.CurrentTarget);
            Object.DestroyImmediate(root); Object.DestroyImmediate(judge.gameObject); Object.DestroyImmediate(defence.gameObject);
        }

        [Test]
        public void SystemNoticeKeepsTheActiveAdvocateCamera()
        {
            var root = new GameObject("System notice camera test root");
            var positions = root.AddComponent<CourtroomPositions>();
            positions.Create(CourtroomPositionId.DefenceSeat, Vector3.zero);
            positions.Create(CourtroomPositionId.DefenceStanding, Vector3.one);
            var judge = CreateCharacter("Judge", CourtroomCharacterIds.Judge);
            var defence = CreateCharacter("Defence", CourtroomCharacterIds.Defence);
            defence.Initialize(CourtroomCharacterIds.Defence, CourtroomCharacterRole.DefenceLawyer, positions, CourtroomPositionId.DefenceSeat);
            var animation = root.AddComponent<CourtroomAnimationController>(); animation.Initialize(new[] { judge, defence });
            var camera = root.AddComponent<CourtroomCameraController>(); camera.Initialize(judge.transform, defence.transform, null, null);
            var simulation = new CourtroomSimulation(new NoopBackend());
            var presentation = root.AddComponent<CourtroomPresentation>(); presentation.Initialize(simulation);
            var dispatcher = root.AddComponent<CourtroomEventDispatcher>(); dispatcher.Initialize(simulation, animation, camera, presentation);
            dispatcher.BeginAdvocateTurn();

            dispatcher.Dispatch(new CourtroomEvent(CourtroomEventType.SystemNotice, CourtroomCharacterIds.System, "Prosecution Table: courtroom interaction point.", CourtroomCameraTarget.WideCourtroom));

            Assert.AreEqual(CourtroomCameraTarget.Defence, camera.CurrentTarget);
            Object.DestroyImmediate(root); Object.DestroyImmediate(judge.gameObject); Object.DestroyImmediate(defence.gameObject);
        }

        [UnityTest]
        public IEnumerator EvidenceEventMakesOnlyThePresentationPropVisible()
        {
            var root = new GameObject("Evidence test root");
            var positions = root.AddComponent<CourtroomPositions>(); positions.Create(CourtroomPositionId.EvidencePresentation, Vector3.zero);
            var controller = root.AddComponent<EvidencePresentationController>(); controller.Initialize(new CourtroomSimulation(new NoopBackend()), positions);
            Assert.IsFalse(controller.IsVisible);
            controller.Present(new CourtroomEvent(CourtroomEventType.EvidencePresented, CourtroomCharacterIds.Defence, "Exhibit D-1", CourtroomCameraTarget.Evidence));
            Assert.IsTrue(controller.IsVisible);
            Object.Destroy(root);
            yield return null;
        }

        [UnityTest]
        public IEnumerator QueuedVoiceFailuresKeepInputLockedUntilEveryLineFinishes()
        {
            var root = new GameObject("Voice queue regression");
            var simulation = new CourtroomSimulation(new NoopBackend());
            var ui = root.AddComponent<CourtroomPresentation>(); ui.Initialize(simulation);
            var dispatcher = root.AddComponent<CourtroomEventDispatcher>();
            var animations = root.AddComponent<CourtroomAnimationController>();
            var audio = root.AddComponent<CourtroomAudioManager>(); audio.Initialize();
            var voice = root.AddComponent<CourtroomVoiceController>();
            voice.Initialize(simulation, dispatcher, ui, animations, audio, () => true);
            var provider = new FailingQueuedSpeech();
            var flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic;
            typeof(CourtroomVoiceController).GetField("tts", flags).SetValue(voice, provider);
            var receive = typeof(CourtroomVoiceController).GetMethod("OnCourtroomEvent", flags);
            var unlockedEarly = false;
            voice.VoiceStateChanged += () => { if (!voice.IsNpcSpeaking && provider.Completed < 2) unlockedEarly = true; };
            var line = new CourtroomEvent(CourtroomEventType.JudgeSpeak, CourtroomCharacterIds.Judge, "Queue test.", CourtroomCameraTarget.Judge);
            receive.Invoke(voice, new object[] { line });
            receive.Invoke(voice, new object[] { line });
            Assert.IsFalse(voice.IsPlayerTurn);
            var deadline = Time.realtimeSinceStartup + 3;
            while ((provider.Completed < 2 || voice.IsNpcSpeaking) && Time.realtimeSinceStartup < deadline) yield return null;
            Assert.AreEqual(2, provider.Completed);
            Assert.IsFalse(unlockedEarly, "A failed line must not unlock input while another line is queued.");
            Assert.IsFalse(voice.IsNpcSpeaking);
            Assert.IsTrue(voice.IsPlayerTurn, "Input must recover when all speech requests finish.");
            Object.Destroy(root);
            yield return null;
        }

        [UnityTest]
        public IEnumerator DelayedTranscriptionPreservesEditedDraftAndCompletedTurn()
        {
            var root = new GameObject("Transcription regression");
            var simulation = new CourtroomSimulation(new NoopBackend());
            var ui = root.AddComponent<CourtroomPresentation>(); ui.Initialize(simulation);
            ui.ConfigureTrial(_ => { });
            var voice = root.AddComponent<CourtroomVoiceController>();
            var allowed = true;
            voice.Initialize(simulation, root.AddComponent<CourtroomEventDispatcher>(), ui,
                root.AddComponent<CourtroomAnimationController>(), root.AddComponent<CourtroomAudioManager>(), () => allowed);
            var flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic;
            var transcribe = typeof(CourtroomVoiceController).GetMethod("Transcribe", flags);
            var input = GameObject.Find("Courtroom UI").transform.Find("Student Input").GetComponent<TMP_InputField>(); // hidden until there is something to write (D-410)
            for (var scenario = 0; scenario < 4; scenario++)
            {
                allowed = true;
                ui.SetTrialStage("examination"); ui.SetTrialPrompt("Ask a question."); input.text = "Original draft";
                var provider = new DelayedTranscription();
                typeof(CourtroomVoiceController).GetField("stt", flags).SetValue(voice, provider);
                var routine = voice.StartCoroutine((IEnumerator)transcribe.Invoke(voice, new object[] { new byte[0] }));
                yield return null;
                if (scenario == 0) input.text = "My typed correction";
                if (scenario == 1) { allowed = false; ui.SetTrialStage("complete"); }
                if (scenario == 3) { voice.enabled = false; voice.enabled = true; }
                provider.Release = true;
                yield return routine;
                Assert.AreEqual(scenario == 0 ? "My typed correction" : scenario == 2 ? "Recognized speech" : "Original draft", input.text);
                if (scenario == 1) Assert.IsFalse(input.interactable);
            }
            Object.Destroy(root);
            yield return null;
        }

        [UnityTest]
        public IEnumerator RecordingStopsWhenTurnEndsOrControllerIsDisabled()
        {
            var flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic;
            for (var disable = 0; disable < 2; disable++)
            {
                var root = new GameObject("Recording cancellation regression");
                var voice = root.AddComponent<CourtroomVoiceController>();
                var allowed = true;
                typeof(CourtroomVoiceController).GetField("canCaptureText", flags).SetValue(voice, new System.Func<bool>(() => allowed));
                var clip = AudioClip.Create("Cancelled recording", 16000, 1, 16000, false);
                typeof(CourtroomVoiceController).GetField("recording", flags).SetValue(voice, clip);
                typeof(CourtroomVoiceController).GetField("<IsRecording>k__BackingField", flags).SetValue(voice, true);
                yield return null;
                Assert.IsTrue(voice.IsRecording, "Eligible recording must stay active.");
                if (disable == 1) voice.enabled = false;
                else allowed = false;
                yield return null;
                yield return null;
                Assert.IsFalse(voice.IsRecording, "Leaving an eligible recording state must stop capture.");
                Assert.IsTrue(clip == null, "Cancelled capture must release its audio buffer.");
                Object.Destroy(root);
                yield return null;
            }
        }

        [UnityTest]
        public IEnumerator RecordingCompletionPreservesFullAndInterruptedAudio()
        {
            var flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic;
            for (var scenario = 0; scenario < 3; scenario++)
            {
                var root = new GameObject("Recording completion regression");
                var ui = root.AddComponent<CourtroomPresentation>(); ui.Initialize(new CourtroomSimulation(new NoopBackend()));
                var voice = root.AddComponent<CourtroomVoiceController>();
                var provider = new CapturedTranscription();
                typeof(CourtroomVoiceController).GetField("stt", flags).SetValue(voice, provider);
                typeof(CourtroomVoiceController).GetField("presentation", flags).SetValue(voice, ui);
                typeof(CourtroomVoiceController).GetField("canCaptureText", flags).SetValue(voice, new System.Func<bool>(() => true));
                var clip = AudioClip.Create("Two second capture", 32000, 1, 16000, false);
                typeof(CourtroomVoiceController).GetField("recording", flags).SetValue(voice, clip);
                typeof(CourtroomVoiceController).GetField("<IsRecording>k__BackingField", flags).SetValue(voice, true);
                var observe = typeof(CourtroomVoiceController).GetMethod("ObserveRecording", flags);
                var position = scenario == 0 ? 31200 : scenario == 1 ? 16000 : 0;
                observe.Invoke(voice, new object[] { position, true, 1f });
                Assert.IsTrue(voice.IsRecording, "An active device must not be stopped prematurely.");
                // Non-looping devices report zero after stopping; preserve the prior samples.
                observe.Invoke(voice, new object[] { 0, false, scenario == 1 ? 1.5f : 2.1f });
                yield return null;
                yield return null;
                Assert.IsFalse(voice.IsRecording);
                Assert.IsTrue(clip == null);
                if (scenario == 2) Assert.IsNull(provider.Audio, "A device that never supplied audio must not be transcribed.");
                else Assert.AreEqual(44 + (scenario == 0 ? 32000 : 16000) * 2, provider.Audio.Length, "WAV must retain the full buffer at the limit, or the captured prefix after interruption.");
                Object.Destroy(root);
                yield return null;
            }
        }

        private sealed class CapturedTranscription : ISpeechToTextService
        {
            public byte[] Audio;
            public IEnumerator Transcribe(byte[] wav, System.Action<string> success, System.Action<string> failure)
            {
                Audio = wav; success("Captured fixture"); yield break;
            }
        }

        [UnityTest]
        public IEnumerator RecordingClipIsReleasedOnCleanupAndSceneObjectDestruction()
        {
            var flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic;
            var field = typeof(CourtroomVoiceController).GetField("recording", flags);
            for (var destroyController = 0; destroyController < 2; destroyController++)
            {
                var root = new GameObject("Recording ownership regression");
                var voice = root.AddComponent<CourtroomVoiceController>();
                var clip = AudioClip.Create("Owned recording", 16000, 1, 16000, false);
                field.SetValue(voice, clip);
                if (destroyController == 1) Object.Destroy(root);
                else
                {
                    var cleanup = typeof(CourtroomVoiceController).GetMethod("ReleaseRecording", flags);
                    cleanup.Invoke(voice, null);
                    cleanup.Invoke(voice, null);
                    Assert.IsNull(field.GetValue(voice));
                    Assert.IsFalse(voice.IsRecording);
                }
                yield return null;
                yield return null;
                Assert.IsTrue(clip == null, "Owned recording clip must be destroyed, including on scene exit.");
                if (root != null) Object.Destroy(root);
            }
        }

        [UnityTest]
        public IEnumerator VoiceWaitsForPlaybackAtChangedPitchWithPausedGameTime()
        {
            var root = new GameObject("Voice playback timing regression");
            var clip = AudioClip.Create("Synthetic speech timing", 6400, 1, 16000, false);
            var previousTimeScale = Time.timeScale;
            try
            {
                if (Object.FindFirstObjectByType<AudioListener>() == null) root.AddComponent<AudioListener>();
                var simulation = new CourtroomSimulation(new NoopBackend());
                var ui = root.AddComponent<CourtroomPresentation>(); ui.Initialize(simulation);
                var audio = root.AddComponent<CourtroomAudioManager>(); audio.Initialize();
                var voice = root.AddComponent<CourtroomVoiceController>();
                voice.Initialize(simulation, root.AddComponent<CourtroomEventDispatcher>(), ui,
                    root.AddComponent<CourtroomAnimationController>(), audio, () => true);
                var flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic;
                typeof(CourtroomVoiceController).GetField("tts", flags).SetValue(voice, new SyntheticSpeech { Clip = clip });
                var config = (VoiceConfig)typeof(CourtroomVoiceController).GetField("config", flags).GetValue(voice);
                config.characterVoices = new[] { new VoiceProfile { characterId = CourtroomCharacterIds.Judge, pitch = .5f } };
                Time.timeScale = 0;
                typeof(CourtroomVoiceController).GetMethod("OnCourtroomEvent", flags).Invoke(voice, new object[] {
                    new CourtroomEvent(CourtroomEventType.JudgeSpeak, CourtroomCharacterIds.Judge, "Timing check.", CourtroomCameraTarget.Judge) });
                var source = root.transform.Find("Audio Voice").GetComponent<AudioSource>();
                var heardPlaybackState = false;
                var deadline = Time.realtimeSinceStartup + 4f;
                while (voice.IsNpcSpeaking && Time.realtimeSinceStartup < deadline)
                {
                    heardPlaybackState |= source.isPlaying;
                    Assert.IsFalse(voice.IsPlayerTurn);
                    yield return null;
                }
                Assert.IsTrue(heardPlaybackState, "The native AudioSource must actually enter playback.");
                Assert.IsFalse(source.isPlaying, "Input must not unlock before the pitched audio finishes.");
                Assert.IsFalse(voice.IsNpcSpeaking, "A paused game clock must not leave the speech queue stuck.");
                Assert.IsTrue(voice.IsPlayerTurn);
                yield return null;
                Assert.IsTrue(clip == null, "Finished synthesis clips must be released.");
            }
            finally { Time.timeScale = previousTimeScale; Object.Destroy(root); if (clip != null) Object.Destroy(clip); }
            yield return null;
        }

        [UnityTest]
        public IEnumerator DestroyedVoiceControllerReleasesItsSpeechClip()
        {
            var root = new GameObject("Speech clip ownership regression");
            var voice = root.AddComponent<CourtroomVoiceController>();
            var clip = AudioClip.Create("Owned synthesis", 16000, 1, 16000, false);
            typeof(CourtroomVoiceController).GetField("activeSpeechClip", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).SetValue(voice, clip);
            Object.Destroy(root);
            yield return null;
            yield return null;
            Assert.IsTrue(clip == null, "Scene exit must release a pending synthesis clip.");
        }

        private sealed class SyntheticSpeech : ITextToSpeechService
        {
            public AudioClip Clip;
            public IEnumerator Speak(SpeechRequest request, System.Action<AudioClip> success, System.Action<string> failure)
            {
                success(Clip);
                yield break;
            }
        }

        [Test]
        public void PlayerMovementIsLockedUntilTheHearingAllowsIt()
        {
            var root = new GameObject("Player movement lock regression");
            try
            {
                root.AddComponent<CourtroomCharacterController>().Initialize(CourtroomCharacterIds.Defence);
                var movement = root.AddComponent<CourtroomPlayerMovementController>();
                movement.Initialize(null);
                Assert.IsTrue(movement.IsLocked, "Free movement must begin locked during a hearing.");
                movement.SetLocked(false);
                Assert.IsFalse(movement.IsLocked);
                movement.SetLocked(true);
                Assert.IsTrue(movement.IsLocked, "A scripted or NPC turn must immediately restore the lock.");
            }
            finally { Object.Destroy(root); }
        }

        [Test]
        public void EndingPlayerFollowRestoresTheSelectedCameraAuthority()
        {
            var root = new GameObject("Player follow camera regression");
            var target = new GameObject("Defence target");
            try
            {
                var camera = root.AddComponent<CourtroomCameraController>();
                camera.BeginPlayerFollow(target.transform);
                var follow = typeof(CourtroomCameraController).GetField("playerFollow", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);
                Assert.AreEqual(target.transform, follow.GetValue(camera));
                camera.EndPlayerFollow();
                Assert.IsNull(follow.GetValue(camera), "Ending free movement must return LateUpdate to the selected courtroom camera.");
            }
            finally { Object.Destroy(root); Object.Destroy(target); }
        }

        private sealed class DelayedTranscription : ISpeechToTextService
        {
            public bool Release;
            public IEnumerator Transcribe(byte[] wav, System.Action<string> success, System.Action<string> failure)
            {
                while (!Release) yield return null;
                success("Recognized speech");
            }
        }

        private sealed class FailingQueuedSpeech : ITextToSpeechService
        {
            public int Completed;
            public IEnumerator Speak(SpeechRequest request, System.Action<AudioClip> success, System.Action<string> failure)
            {
                yield return null;
                Completed++;
                failure("Simulated unavailable speech service");
            }
        }

        private static CourtroomCharacterController CreateCharacter(string name, string id)
        {
            var character = new GameObject(name).AddComponent<CourtroomCharacterController>();
            character.Initialize(id);
            return character;
        }

        private sealed class NoopBackend : ICourtroomBackend
        {
            public string AuthorityText;
            public string CaseId => "test";
            public string UserSide => "appellant";
            public IEnumerator LoadCase(System.Action<CaseSummary> success, System.Action<string> failure) { yield break; }
            public IEnumerator Respond(RespondRequest body, System.Action<AgentReply> success, System.Action<string> failure) { yield break; }
            public IEnumerator GetPracticeHistory(System.Action<PracticeHistory> success, System.Action<string> failure) { success(new PracticeHistory { summary = "No practice yet." }); yield break; }
            public IEnumerator GetScorecard(RespondRequest body, System.Action<Scorecard> success, System.Action<string> failure) { success(new Scorecard { items = System.Array.Empty<ScoreItem>() }); yield break; }
            public IEnumerator GetAuthority(string authorityId, System.Action<AuthorityInfo> success, System.Action<string> failure) { if (AuthorityText != null) success(new AuthorityInfo { title = "Test authority", proposition = AuthorityText }); yield break; }
        }
    }
}
