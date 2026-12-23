using System.Collections;
using System.Collections.Generic;
using System.IO;
using System;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using TMPro;

namespace NizamEQanoon.Unity
{
    public sealed partial class CourtroomPresentation : MonoBehaviour
    {
        private readonly List<string> history = new List<string>();
        private TMP_Text dialogue;
        private TMP_Text status;
        private TMP_Text speakerIdentity;
        private TMP_InputField input;
        public int DraftRevision { get; private set; }
        private Button submit;
        private Button voice;
        private TMP_Text voiceLabel;
        private TMP_Text submitLabel;
        private TMP_Text inputPlaceholder;
        private TMP_Text turnBanner;
        private TMP_Text objectives;
        private TMP_Text evidenceText;
        private ScrollRect dialogueScroll;
        private ScrollRect evidenceScroll;
        private GameObject canvasRoot;
        private Transform uiRoot;
        private Transform trialActions;
        private readonly List<Button> trialActionButtons = new List<Button>();
        private Button previousActions, nextActions;
        private TMP_Text actionPageLabel;
        private int actionPage, actionRows;
        private GameObject evidenceViewer;
        private GameObject tutorialPanel;
        private GameObject citationPopup;
        private TMP_Text citationPopupText;
        private ScrollRect citationScroll, outcomeScroll;
        private TMP_Text outcomeText;
        private GameObject exhibitUploadPanel;
        private Transform exhibitFileListContainer;
        private TMP_Text exhibitSelectedLabel;
        private TMP_InputField exhibitCaptionInput;
        private string selectedExhibitFile;
        private GameObject tutorialCallout;
        private TMP_Text tutorialCalloutText;
        private ScrollRect tutorialCalloutScroll;
        private GameObject tutorialHighlight;
        private Coroutine highlightRoutine;
        public event Action CourtActionsOpened;
        public event Action TutorialRequested;
        private GameObject openingOverlay;
        private Image openingFade;
        private TMP_Text openingTitle;
        private bool openingActive;
        private Image inputBackground;
        private Image submitBackground;
        private Image voiceBackground;
        private GameObject settingsPanel;
        private GameObject caseHome;
        private GameObject caseFilePanel;
        private GameObject caseOutcomePanel;
        private TMP_Text performanceText;
        private ScrollRect performanceScroll;
        private string performanceSummary = "Begin the hearing to receive performance feedback.";
        private string trialStage;
        private bool caseFileFromHome;
        private TMP_Text caseRecordText;
        private ScrollRect caseRecordScroll;
        private string caseBriefing;
        private readonly Dictionary<string, Button> caseTabs = new Dictionary<string, Button>();
        private Button courtActionsButton;
        private Button cameraButton;
        private TMP_Text cameraLabel;
        private CourtroomCameraController cameraController;
        private Action beginHearing;
        private CourtroomSimulation simulation;
        private CourtroomVoiceController voiceController;
        private Action<string> trialSubmission;
        private string trialPrompt;
        private bool trialWaiting;
        private bool trialActionsAvailable;
        private Action retryTrial;
        private string trialConnectionError;
        private bool trialLoading;
        private bool trialMode = true;
        private Scorecard shownScorecard;
        private TMP_Text caseLabel;
        private RawImage exhibitPreview;
        private Texture2D previewTexture;
        private readonly List<Selectable> navigationControls = new List<Selectable>();
        private readonly Dictionary<Transform, GameObject> navigationSelection = new Dictionary<Transform, GameObject>();
        private Transform navigationRoot;
        private GameObject panelClickBlocker;
        public CourtroomEvent LastEvent { get; private set; }

        private static TMP_FontAsset cachedFont;
        private static TMP_FontAsset DefaultFont()
        {
            if (cachedFont == null)
            {
                try { cachedFont = TMP_Settings.defaultFontAsset; } catch { cachedFont = null; }
                if (cachedFont == null) Debug.LogWarning("TMP Essential Resources not imported — run Window > TextMeshPro > Import TMP Essential Resources, then reopen the scene.");
            }
            return cachedFont;
        }

        private static TextAlignmentOptions Map(TextAnchor anchor)
        {
            switch (anchor)
            {
                case TextAnchor.UpperLeft: return TextAlignmentOptions.TopLeft;
                case TextAnchor.UpperCenter: return TextAlignmentOptions.Top;
                case TextAnchor.UpperRight: return TextAlignmentOptions.TopRight;
                case TextAnchor.MiddleLeft: return TextAlignmentOptions.MidlineLeft;
                case TextAnchor.MiddleCenter: return TextAlignmentOptions.Center;
                case TextAnchor.MiddleRight: return TextAlignmentOptions.MidlineRight;
                case TextAnchor.LowerLeft: return TextAlignmentOptions.BottomLeft;
                case TextAnchor.LowerCenter: return TextAlignmentOptions.Bottom;
                default: return TextAlignmentOptions.BottomRight;
            }
        }

        // A single procedurally-generated rounded-rect sprite shared by every panel and button,
        // so the whole UI reads as one material instead of flat-rectangle primitives. Distance-based
        // alpha (not a hard boolean per pixel) gives an antialiased edge instead of jagged corners.
        // Restrained corners follow the courtroom's straight architectural lines.
        private static Sprite cachedPanelSprite;
        private static Sprite PanelSprite()
        {
            if (cachedPanelSprite != null) return cachedPanelSprite;
            const int size = 128; const float radius = 6f;
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, false) { filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
            var pixels = new Color32[size * size];
            var half = size / 2f;
            for (var y = 0; y < size; y++)
                for (var x = 0; x < size; x++)
                {
                    var px = x + .5f - half; var py = y + .5f - half;
                    var dx = Mathf.Abs(px) - (half - radius); var dy = Mathf.Abs(py) - (half - radius);
                    var ax = Mathf.Max(dx, 0f); var ay = Mathf.Max(dy, 0f);
                    var distance = Mathf.Sqrt(ax * ax + ay * ay) + Mathf.Min(Mathf.Max(dx, dy), 0f) - radius;
                    pixels[y * size + x] = new Color32(255, 255, 255, (byte)(Mathf.Clamp01(.5f - distance) * 255));
                }
            texture.SetPixels32(pixels); texture.Apply();
            cachedPanelSprite = Sprite.Create(texture, new Rect(0, 0, size, size), new Vector2(.5f, .5f), 100f, 0, SpriteMeshType.FullRect, new Vector4(radius, radius, radius, radius));
            return cachedPanelSprite;
        }
        private static void ApplyPanelChrome(Image image) { image.sprite = PanelSprite(); image.type = Image.Type.Sliced; image.fillCenter = true; }

        // A smaller-radius sibling of PanelSprite for buttons/controls specifically: a moderate
        // rounded-rect rather than the panel radius, which on short button heights renders as a
        // full stadium/pill - keeps buttons feeling like buttons, not capsules.
        private static Sprite cachedButtonSprite;
        private static Sprite ButtonSprite()
        {
            if (cachedButtonSprite != null) return cachedButtonSprite;
            const int size = 128; const float radius = 14f;
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, false) { filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
            var pixels = new Color32[size * size];
            var half = size / 2f;
            for (var y = 0; y < size; y++)
                for (var x = 0; x < size; x++)
                {
                    var px = x + .5f - half; var py = y + .5f - half;
                    var dx = Mathf.Abs(px) - (half - radius); var dy = Mathf.Abs(py) - (half - radius);
                    var ax = Mathf.Max(dx, 0f); var ay = Mathf.Max(dy, 0f);
                    var distance = Mathf.Sqrt(ax * ax + ay * ay) + Mathf.Min(Mathf.Max(dx, dy), 0f) - radius;
                    pixels[y * size + x] = new Color32(255, 255, 255, (byte)(Mathf.Clamp01(.5f - distance) * 255));
                }
            texture.SetPixels32(pixels); texture.Apply();
            cachedButtonSprite = Sprite.Create(texture, new Rect(0, 0, size, size), new Vector2(.5f, .5f), 100f, 0, SpriteMeshType.FullRect, new Vector4(radius, radius, radius, radius));
            return cachedButtonSprite;
        }
        private static void ApplyButtonChrome(Image image) { image.sprite = ButtonSprite(); image.type = Image.Type.Sliced; image.fillCenter = true; }

        // A full-bleed background texture for screens that would otherwise be a single flat color:
        // a radial vignette (lighter center, darker edge) plus a fine deterministic grain, so the
        // surface reads as a designed material instead of a flat fill. Type.Simple, not sliced -
        // it's a one-off full-screen backdrop, not a resizable-bordered panel.
        private static Sprite cachedBackgroundSprite;
        private static Sprite BackgroundVignetteSprite()
        {
            if (cachedBackgroundSprite != null) return cachedBackgroundSprite;
            const int size = 256;
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, false) { filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
            var pixels = new Color32[size * size];
            var half = size / 2f;
            var baseColor = new Color(.09f, .21f, .18f);
            var edgeColor = new Color(.035f, .08f, .07f);
            var rng = new System.Random(1234);
            for (var y = 0; y < size; y++)
                for (var x = 0; x < size; x++)
                {
                    var dx = (x + .5f - half) / half; var dy = (y + .5f - half) / half;
                    var t = Mathf.Clamp01(dx * dx + dy * dy);
                    var color = Color.Lerp(baseColor, edgeColor, t);
                    var noise = (float)(rng.NextDouble() - .5) * .03f;
                    color.r = Mathf.Clamp01(color.r + noise); color.g = Mathf.Clamp01(color.g + noise); color.b = Mathf.Clamp01(color.b + noise);
                    pixels[y * size + x] = new Color32((byte)(color.r * 255), (byte)(color.g * 255), (byte)(color.b * 255), 255);
                }
            texture.SetPixels32(pixels); texture.Apply();
            cachedBackgroundSprite = Sprite.Create(texture, new Rect(0, 0, size, size), new Vector2(.5f, .5f), 100f);
            return cachedBackgroundSprite;
        }

        // Small procedurally-drawn geometric icons (no icon font/asset available offline), built from
        // the same distance-field technique as the panel sprite. Each icon is a signed-distance
        // function over a -1..1 square; primitives combine via Union (min) and Subtract (max of a,-b).
        private static readonly Dictionary<string, Sprite> cachedIcons = new Dictionary<string, Sprite>();
        private static float SdfCircle(float x, float y, float cx, float cy, float r) => Mathf.Sqrt((x - cx) * (x - cx) + (y - cy) * (y - cy)) - r;
        private static float SdfBox(float x, float y, float cx, float cy, float hw, float hh)
        {
            var dx = Mathf.Abs(x - cx) - hw; var dy = Mathf.Abs(y - cy) - hh;
            var ax = Mathf.Max(dx, 0f); var ay = Mathf.Max(dy, 0f);
            return Mathf.Sqrt(ax * ax + ay * ay) + Mathf.Min(Mathf.Max(dx, dy), 0f);
        }
        private static float SdfSegment(float x, float y, float ax, float ay, float bx, float by, float thickness)
        {
            var pax = x - ax; var pay = y - ay; var bax = bx - ax; var bay = by - ay;
            var denom = bax * bax + bay * bay;
            var h = denom <= 0f ? 0f : Mathf.Clamp01((pax * bax + pay * bay) / denom);
            var dx = pax - bax * h; var dy = pay - bay * h;
            return Mathf.Sqrt(dx * dx + dy * dy) - thickness;
        }
        private static float SdfUnion(float a, float b) => Mathf.Min(a, b);
        private static float SdfSubtract(float a, float b) => Mathf.Max(a, -b);

        private static Sprite IconSprite(string key, Func<float, float, float> sdf)
        {
            if (cachedIcons.TryGetValue(key, out var existing)) return existing;
            const int size = 64;
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, false) { filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
            var pixels = new Color32[size * size];
            for (var y = 0; y < size; y++)
                for (var x = 0; x < size; x++)
                {
                    var nx = (x + .5f) / size * 2f - 1f;
                    var ny = (y + .5f) / size * 2f - 1f;
                    var distance = sdf(nx, ny) * (size / 2f);
                    pixels[y * size + x] = new Color32(255, 255, 255, (byte)(Mathf.Clamp01(.5f - distance) * 255));
                }
            texture.SetPixels32(pixels); texture.Apply();
            var sprite = Sprite.Create(texture, new Rect(0, 0, size, size), new Vector2(.5f, .5f), 100f);
            cachedIcons[key] = sprite;
            return sprite;
        }

        private static float SettingsIcon(float x, float y) => SdfUnion(
            SdfUnion(SdfUnion(SdfSegment(x, y, -.65f, .45f, .65f, .45f, .05f), SdfCircle(x, y, -.2f, .45f, .12f)),
                     SdfUnion(SdfSegment(x, y, -.65f, 0f, .65f, 0f, .05f), SdfCircle(x, y, .3f, 0f, .12f))),
            SdfUnion(SdfSegment(x, y, -.65f, -.45f, .65f, -.45f, .05f), SdfCircle(x, y, -.05f, -.45f, .12f)));

        private static float ListIcon(float x, float y) => SdfUnion(SdfUnion(
            SdfSegment(x, y, -.55f, .35f, .55f, .35f, .07f),
            SdfSegment(x, y, -.55f, 0f, .55f, 0f, .07f)),
            SdfSegment(x, y, -.55f, -.35f, .55f, -.35f, .07f));

        private static float CameraIcon(float x, float y)
        {
            var body = SdfUnion(SdfBox(x, y, 0f, -.05f, .62f, .38f), SdfBox(x, y, -.25f, .38f, .18f, .12f));
            var withHole = SdfSubtract(body, SdfCircle(x, y, 0f, -.05f, .22f));
            return SdfUnion(withHole, SdfCircle(x, y, 0f, -.05f, .1f));
        }

        private static float FolderIcon(float x, float y) => SdfUnion(
            SdfBox(x, y, -.25f, .3f, .3f, .12f),
            SdfBox(x, y, 0f, -.05f, .65f, .42f));

        private static float ExitIcon(float x, float y)
        {
            var frame = SdfSubtract(SdfBox(x, y, -.15f, 0f, .45f, .5f), SdfBox(x, y, -.1f, 0f, .32f, .36f));
            var shaft = SdfSegment(x, y, -.1f, 0f, .55f, 0f, .06f);
            var head1 = SdfSegment(x, y, .3f, .25f, .6f, 0f, .06f);
            var head2 = SdfSegment(x, y, .3f, -.25f, .6f, 0f, .06f);
            return SdfUnion(SdfUnion(frame, shaft), SdfUnion(head1, head2));
        }

        private static float MicIcon(float x, float y) => SdfUnion(
            SdfUnion(SdfSegment(x, y, 0f, .35f, 0f, -.05f, .22f), SdfSegment(x, y, 0f, -.35f, 0f, -.55f, .05f)),
            SdfSegment(x, y, -.2f, -.55f, .2f, -.55f, .05f));

        private static float CheckIcon(float x, float y) => SdfUnion(
            SdfSegment(x, y, -.5f, 0f, -.1f, -.4f, .09f),
            SdfSegment(x, y, -.1f, -.4f, .55f, .45f, .09f));

        private static void AddButtonIcon(Transform button, string key, Func<float, float, float> sdf, Color color)
        {
            var icon = new GameObject("Icon", typeof(Image)); icon.transform.SetParent(button, false);
            var rect = icon.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(0f, .5f); rect.sizeDelta = new Vector2(16, 16); rect.anchoredPosition = new Vector2(20, 0);
            var image = icon.GetComponent<Image>(); image.sprite = IconSprite(key, sdf); image.color = color; image.raycastTarget = false;
        }

        // A large, low-opacity "scales of justice" watermark for the home screen's otherwise-empty
        // upper region - rendered big enough that primitive-built proportions read fine at that scale.
        private static float ScalesIcon(float x, float y)
        {
            var post = SdfSegment(x, y, 0f, .7f, 0f, -.6f, .02f);
            var beam = SdfSegment(x, y, -.6f, .55f, .6f, .55f, .02f);
            var leftChain = SdfSegment(x, y, -.6f, .55f, -.6f, .18f, .015f);
            var rightChain = SdfSegment(x, y, .6f, .55f, .6f, .18f, .015f);
            var leftPan = SdfSubtract(SdfCircle(x, y, -.6f, .02f, .22f), SdfBox(x, y, -.6f, .26f, .3f, .22f));
            var rightPan = SdfSubtract(SdfCircle(x, y, .6f, .02f, .22f), SdfBox(x, y, .6f, .26f, .3f, .22f));
            var baseBar = SdfSegment(x, y, -.35f, -.6f, .35f, -.6f, .03f);
            return SdfUnion(SdfUnion(SdfUnion(post, beam), SdfUnion(leftChain, rightChain)), SdfUnion(SdfUnion(leftPan, rightPan), baseBar));
        }

        // Named surface tones so panels read as distinct elevation layers instead of one flat plane:
        // darkest backdrop -> HUD strips docked to the screen edge -> modal panels floating above them.
        private static readonly Color BackdropTone = new Color(.012f, .024f, .04f);
        private static readonly Color HudTone = new Color(.03f, .05f, .075f);
        private static readonly Color ModalTone = new Color(.05f, .08f, .115f);

        // A faint strip along a panel's top inside edge, suggesting light catching a raised surface.
        private static void AddTopHighlight(Transform panel)
        {
            var strip = new GameObject("Top Highlight", typeof(Image)); strip.transform.SetParent(panel, false);
            var rect = strip.GetComponent<RectTransform>(); rect.anchorMin = new Vector2(0, 1); rect.anchorMax = new Vector2(1, 1); rect.pivot = new Vector2(.5f, 1); rect.sizeDelta = new Vector2(-24, 2); rect.anchoredPosition = new Vector2(0, -3);
            var image = strip.GetComponent<Image>(); image.color = new Color(1f, 1f, 1f, .07f); image.raycastTarget = false;
        }

        // A drop shadow baked into the panel's own Graphic via Unity's built-in Shadow effect,
        // rather than a separate sibling GameObject - several panels call SetAsLastSibling() when
        // reopened, which would desync a hierarchy-based shadow from the panel it sits behind.
        private static void AddPanelShadow(GameObject panel)
        {
            var shadow = panel.AddComponent<Shadow>();
            shadow.effectColor = new Color(0f, 0f, 0f, .45f);
            shadow.effectDistance = new Vector2(4f, -6f);
            shadow.useGraphicAlpha = true;
        }

        // One entry point for "this Image is a panel surface at elevation level X": sets the tone,
        // the shared rounded chrome, a top highlight, and (for floating modals) a drop shadow.
        private static void ApplyElevatedChrome(Image image, Color tone, float alpha, bool floatingModal)
        {
            image.color = new Color(tone.r, tone.g, tone.b, alpha);
            ApplyPanelChrome(image);
            AddTopHighlight(image.transform);
            if (floatingModal) AddPanelShadow(image.gameObject);
        }

        private void LateUpdate()
        {
            FitDialoguePanel();
            FitActionMenu();
            if (uiRoot == null || EventSystem.current == null) return;
            if (openingActive) { EventSystem.current.SetSelectedGameObject(null); return; }
            var scope = uiRoot;
            foreach (Transform child in uiRoot)
                if (child.gameObject.activeInHierarchy && (child.gameObject == caseHome || child.gameObject == caseFilePanel || child.gameObject == caseDiaryPanel || child.gameObject == caseOutcomePanel || child.gameObject == settingsPanel || child.gameObject == evidenceViewer || child.gameObject == tutorialPanel || child.gameObject == exhibitUploadPanel || child.gameObject == citationPopup || child == trialActions)) scope = child;
            var panelOpen = scope != uiRoot && scope.gameObject != caseHome;
            if (panelOpen && panelClickBlocker == null)
            {
                panelClickBlocker = new GameObject("Panel Click Blocker", typeof(Image), typeof(Button));
                panelClickBlocker.transform.SetParent(uiRoot, false);
                var rect = panelClickBlocker.GetComponent<RectTransform>(); rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one; rect.offsetMin = rect.offsetMax = Vector2.zero;
                var image = panelClickBlocker.GetComponent<Image>(); image.color = Color.clear;
                var dismiss = panelClickBlocker.GetComponent<Button>(); dismiss.targetGraphic = image; dismiss.transition = Selectable.Transition.None;
                dismiss.onClick.AddListener(() => CloseNavigationPanel(navigationRoot));
            }
            if (panelClickBlocker != null)
            {
                panelClickBlocker.SetActive(panelOpen);
                if (panelOpen && scope != navigationRoot) { panelClickBlocker.transform.SetAsLastSibling(); scope.SetAsLastSibling(); }
            }
            if (Input.GetKeyDown(KeyCode.Escape)) { CloseNavigationPanel(scope); return; }
            scope.GetComponentsInChildren(false, navigationControls);
            navigationControls.RemoveAll(control => !control.IsActive() || !control.IsInteractable());
            if (navigationControls.Count == 0) { EventSystem.current.SetSelectedGameObject(null); return; }
            for (var index = 0; index < navigationControls.Count; index++)
            {
                var control = navigationControls[index];
                var navigation = control.navigation; navigation.mode = Navigation.Mode.Explicit;
                navigation.selectOnUp = navigationControls[(index + navigationControls.Count - 1) % navigationControls.Count];
                navigation.selectOnDown = navigationControls[(index + 1) % navigationControls.Count];
                navigation.selectOnLeft = navigation.selectOnUp; navigation.selectOnRight = navigation.selectOnDown;
                if (control is Slider) navigation.selectOnLeft = navigation.selectOnRight = null;
                if (control is Scrollbar) navigation.selectOnUp = navigation.selectOnDown = null;
                control.navigation = navigation;
                var colors = control.colors;
                var focusColor = new Color(0.83f, 0.65f, 0.34f);
                if (colors.selectedColor != focusColor) { colors.selectedColor = focusColor; control.colors = colors; }
            }
            var selected = EventSystem.current.currentSelectedGameObject;
            if (navigationRoot != scope)
            {
                navigationRoot = scope;
                navigationSelection.TryGetValue(scope, out selected);
            }
            var selectedIndex = -1;
            for (var index = 0; index < navigationControls.Count; index++) if (navigationControls[index].gameObject == selected) { selectedIndex = index; break; }
            if (selectedIndex < 0) selectedIndex = 0;
            else if (Input.GetKeyDown(KeyCode.Tab)) selectedIndex = (selectedIndex + (Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift) ? navigationControls.Count - 1 : 1)) % navigationControls.Count;
            selected = navigationControls[selectedIndex].gameObject;
            if (EventSystem.current.currentSelectedGameObject != selected) EventSystem.current.SetSelectedGameObject(selected);
            navigationSelection[scope] = selected;
        }

        private void FitDialoguePanel()
        {
            if (dialogueScroll == null || !dialogueScroll.gameObject.activeInHierarchy) return;
            var height = Mathf.Clamp(dialogue.preferredHeight + 4f, 36f, 104f);
            var viewport = dialogueScroll.viewport;
            var contentHeight = Mathf.Max(dialogue.preferredHeight, height);
            if (Mathf.Abs(viewport.rect.height - height) < .5f && Mathf.Abs(dialogue.rectTransform.rect.height - contentHeight) < .5f) return;
            var position = dialogueScroll.verticalNormalizedPosition;
            viewport.offsetMax = new Vector2(viewport.offsetMax.x, viewport.offsetMin.y + height);
            speakerIdentity.rectTransform.offsetMin = new Vector2(34, viewport.offsetMax.y + 6);
            speakerIdentity.rectTransform.offsetMax = new Vector2(-34, viewport.offsetMax.y + 30);
            var panel = (RectTransform)uiRoot.Find("Court Dialogue Panel");
            panel.offsetMax = new Vector2(-16, viewport.offsetMax.y + 34);
            dialogue.rectTransform.sizeDelta = new Vector2(dialogue.rectTransform.sizeDelta.x, contentHeight);
            dialogueScroll.verticalNormalizedPosition = position;
        }

        private void CloseNavigationPanel(Transform scope)
        {
            if (scope == uiRoot || scope.gameObject == caseHome) return;
            var close = scope.Find(scope.gameObject == tutorialPanel ? "Continue" : "Close")?.GetComponent<Button>();
            if (close != null) close.onClick.Invoke();
            else scope.gameObject.SetActive(false);
        }

        // Fades a panel in after SetActive(true); intentionally not used on close, since several
        // tests assert activeSelf==false synchronously right after invoking a close action.
        private void FadeInPanel(GameObject panel)
        {
            if (panel == null) return;
            var group = panel.GetComponent<CanvasGroup>();
            if (group == null) group = panel.AddComponent<CanvasGroup>();
            StartCoroutine(UiMotion.FadeCanvasGroup(group, 0f, 1f));
        }

        private void AddHoverPulse(Button button)
        {
            var rect = button.GetComponent<RectTransform>();
            var trigger = button.gameObject.AddComponent<EventTrigger>();
            var entry = new EventTrigger.Entry { eventID = EventTriggerType.PointerEnter };
            entry.callback.AddListener(_ => { if (button.interactable) StartCoroutine(UiMotion.ScalePulse(rect, 1.06f)); });
            trigger.triggers.Add(entry);
        }

        public void Initialize(CourtroomSimulation value)
        {
            simulation = value;
            BuildUi(); simulation.StateChanged += UpdateActionButton; UpdateActionButton();
        }

        private void OnDestroy()
        {
            if (previewTexture != null) Destroy(previewTexture);
            if (simulation != null) { simulation.StateChanged -= UpdateActionButton; simulation.DiaryChanged -= RefreshCaseDiary; simulation.StateChanged -= RefreshCaseDiaryControls; }
            if (voiceController != null) voiceController.VoiceStateChanged -= UpdateActionButton;
            if (canvasRoot != null) Destroy(canvasRoot);
        }

        private void BuildUi()
        {
            if (FindFirstObjectByType<EventSystem>() == null) new GameObject("EventSystem", typeof(EventSystem), typeof(StandaloneInputModule));
            canvasRoot = new GameObject("Courtroom UI", typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            var canvas = canvasRoot.GetComponent<Canvas>();
            uiRoot = canvas.transform;
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.GetComponent<CanvasScaler>().uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            canvas.GetComponent<CanvasScaler>().referenceResolution = new Vector2(1280, 720);
            canvas.GetComponent<CanvasScaler>().matchWidthOrHeight = .5f;
            canvas.GetComponent<CanvasScaler>().screenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
            var font = DefaultFont();
            var sidePanel = new GameObject("Case HUD", typeof(Image)); sidePanel.transform.SetParent(canvas.transform, false); var sideRect = sidePanel.GetComponent<RectTransform>(); sideRect.anchorMin = new Vector2(1, 1); sideRect.anchorMax = Vector2.one; sideRect.offsetMin = new Vector2(-222, -430); sideRect.offsetMax = Vector2.zero; var sidePanelImage = sidePanel.GetComponent<Image>(); ApplyElevatedChrome(sidePanelImage, HudTone, .92f, false);
            var readingPanel = new GameObject("Court Dialogue Panel", typeof(Image)); readingPanel.transform.SetParent(canvas.transform, false); var readingRect = readingPanel.GetComponent<RectTransform>(); readingRect.anchorMin = Vector2.zero; readingRect.anchorMax = new Vector2(1, 0); readingRect.offsetMin = new Vector2(16, 96); readingRect.offsetMax = new Vector2(-238, 204); var readingPanelImage = readingPanel.GetComponent<Image>(); ApplyElevatedChrome(readingPanelImage, HudTone, .78f, false);
            var statePanel = new GameObject("Court Status Bar", typeof(Image)); statePanel.transform.SetParent(canvas.transform, false); var stateRect = statePanel.GetComponent<RectTransform>(); stateRect.anchorMin = new Vector2(0, 1); stateRect.anchorMax = new Vector2(1, 1); stateRect.offsetMin = new Vector2(16, -66); stateRect.offsetMax = new Vector2(-238, -16); var statePanelImage = statePanel.GetComponent<Image>(); ApplyElevatedChrome(statePanelImage, HudTone, .82f, false);
            caseLabel = CreateTextAt(canvas.transform, "Case Label", new Vector2(0, 1), new Vector2(1, 1), new Vector2(52, -62), new Vector2(-240, -38), TextAnchor.MiddleLeft, font, 12); caseLabel.text = "CRIMINAL APPEAL 247/2026  |  AHMED KHAN v. THE STATE"; caseLabel.color = new Color(0.82f, 0.86f, 0.83f);
            turnBanner = CreateTextAt(canvas.transform, "Turn Banner", new Vector2(0, 1), new Vector2(1, 1), new Vector2(52, -39), new Vector2(-240, -16), TextAnchor.MiddleLeft, font, 15); turnBanner.color = new Color(0.83f, 0.65f, 0.34f);
            speakerIdentity = CreateTextAt(canvas.transform, "Speaker Identity", Vector2.zero, new Vector2(1, 0), new Vector2(34, 178), new Vector2(-240, 200), TextAnchor.MiddleLeft, font, 13); speakerIdentity.color = new Color(0.83f, 0.65f, 0.34f);
            dialogue = CreateScrollableTextAt(canvas.transform, "Dialogue", Vector2.zero, new Vector2(1, 0), new Vector2(34, 122), new Vector2(-240, 176), TextAnchor.UpperLeft, font, 16, out dialogueScroll);
            status = CreateTextAt(canvas.transform, "Status", new Vector2(0, 0), new Vector2(1, 0), new Vector2(34, 100), new Vector2(-240, 122), TextAnchor.MiddleLeft, font, 12); status.color = new Color(0.82f, 0.86f, 0.83f); status.overflowMode = TextOverflowModes.Ellipsis; status.textWrappingMode = TextWrappingModes.NoWrap;
            objectives = CreateTextAt(canvas.transform, "Case Record", new Vector2(1, 1), new Vector2(1, 1), new Vector2(-206, -225), new Vector2(-16, -68), TextAnchor.UpperLeft, font, 12);
            input = CreateInput(canvas.transform, font);
            submit = CreateButton(canvas.transform, font);
            voice = CreateVoiceButton(canvas.transform, font);
            courtActionsButton = CreateUtilityButton("Court Actions", new Vector2(-112, -298));
            courtActionsButton.onClick.AddListener(ToggleCourtActions);
            cameraButton = CreateUtilityButton("Camera", new Vector2(-112, -256));
            cameraLabel = cameraButton.GetComponentInChildren<TMP_Text>(); cameraLabel.text = "CAMERA";
            cameraButton.onClick.AddListener(() => { if (cameraController == null) return; cameraController.ClearHardLock(); cameraController.CycleView(); RefreshCameraLabel(); });
            var caseFileButton = CreateUtilityButton("Case File", new Vector2(-112, -340));
            caseFileButton.onClick.AddListener(() => ShowCaseFile(false));
            var exitCaseButton = CreateUtilityButton("Exit Case", new Vector2(-112, -382));
            exitCaseButton.onClick.AddListener(ReturnToCaseHome);
            // Keep reading, choosing an action and drafting a response in one bottom panel.
            sideRect.offsetMin = new Vector2(-222, -280);
            readingRect.offsetMin = new Vector2(16, 132); readingRect.offsetMax = new Vector2(-16, 296);
            speakerIdentity.rectTransform.offsetMin = new Vector2(34, 268); speakerIdentity.rectTransform.offsetMax = new Vector2(-34, 292);
            dialogueScroll.viewport.offsetMin = new Vector2(34, 158); dialogueScroll.viewport.offsetMax = new Vector2(-34, 262);
            status.rectTransform.offsetMin = new Vector2(34, 132); status.rectTransform.offsetMax = new Vector2(-34, 156);
            objectives.rectTransform.offsetMin = new Vector2(-206, -174); objectives.rectTransform.offsetMax = new Vector2(-16, -58);
            ((RectTransform)cameraButton.transform).anchoredPosition = new Vector2(-112, -192);
            ((RectTransform)caseFileButton.transform).anchoredPosition = new Vector2(-112, -228);
            ((RectTransform)exitCaseButton.transform).anchoredPosition = new Vector2(-112, -264);
            var actionRect = (RectTransform)courtActionsButton.transform;
            actionRect.anchorMin = actionRect.anchorMax = Vector2.zero; actionRect.pivot = Vector2.zero;
            actionRect.anchoredPosition = new Vector2(34, 24); actionRect.sizeDelta = new Vector2(200, 38);
            var inputRect = (RectTransform)input.transform; inputRect.offsetMin = new Vector2(34, 68); inputRect.offsetMax = new Vector2(-34, 126);
            input.gameObject.AddComponent<RectMask2D>(); input.textViewport = inputRect;
            var submitRect = (RectTransform)submit.transform; submitRect.offsetMin = new Vector2(-220, 24); submitRect.offsetMax = new Vector2(-34, 62);
            var voiceRect = (RectTransform)voice.transform; voiceRect.offsetMin = new Vector2(-360, 24); voiceRect.offsetMax = new Vector2(-234, 62);
            submitLabel.fontSize = 14;
            var transcriptButton = CreateMenuButton(uiRoot, "Hearing Transcript", Vector2.zero, new Vector2(176, 38), new Color(0.17f, 0.34f, 0.29f));
            var transcriptRect = (RectTransform)transcriptButton.transform; transcriptRect.anchorMin = transcriptRect.anchorMax = Vector2.zero; transcriptRect.pivot = Vector2.zero; transcriptRect.anchoredPosition = new Vector2(246, 24);
            transcriptButton.onClick.AddListener(() => { ShowCaseFile(false); SelectCaseSection("Hearing Transcript"); });
            ApplyInterfaceScale(PlayerPrefs.GetFloat("NizamEQanoon.InterfaceScale", 0));
            ApplyReadingBackground(PlayerPrefs.GetFloat("NizamEQanoon.ReadingBackground", .6f));
            submit.onClick.AddListener(() =>
            {
                if (trialConnectionError != null) { retryTrial?.Invoke(); return; }
                if (simulation.CanRetry) { StartCoroutine(simulation.Retry()); return; }
                if (trialSubmission != null) { trialSubmission(input.text); return; }
                if (simulation.CanSubmit) { var text = input.text; input.text = ""; StartCoroutine(simulation.Submit(text)); }
            });
        }

        public void ConfigureVoice(CourtroomVoiceController controller) { voiceController = controller; voice.onClick.AddListener(controller.ToggleRecording); controller.VoiceStateChanged += UpdateActionButton; UpdateActionButton(); }
        public void ConfigureCamera(CourtroomCameraController controller) { cameraController = controller; RefreshCameraLabel(); }
        public void RefreshCameraLabel() { if (cameraLabel != null && cameraController != null) cameraLabel.text = "CAMERA · NEXT VIEW\n<size=10>" + cameraController.CurrentViewLabel + "</size>"; }
        public void ConfigureMode(bool isTrial)
        {
            trialMode = isTrial;
            caseLabel.text = isTrial ? "TRIAL PRACTICE  |  ADAPTED FROM AHMED KHAN'S APPEAL RECORD" : "CRIMINAL APPEAL 247/2026  |  AHMED KHAN v. THE STATE";
            courtActionsButton.gameObject.SetActive(isTrial);
        }
        public void OpenCourtroomPoint(string point)
        {
            if (point == "Court Entrance") ReturnToCaseHome();
            else if (point == "Judge Bench") ToggleCourtActions();
            else ShowCaseFile(false);
        }
        public void RestoreTrialHistory(TrialEvent[] events, bool truncated)
        {
            if (events != null && events.Length > 0)
            {
                var speaker = events[events.Length - 1].speaker_id;
                speakerIdentity.text = $"{CourtroomCharacterIds.DisplayName(speaker)}  ·  {RoleName(speaker)}";
            }
            history.Clear();
            if (truncated) history.Add("Earlier entries are unavailable in this saved session; the retained transcript follows.");
            foreach (var item in events ?? Array.Empty<TrialEvent>())
                history.Add($"<b>{CourtroomCharacterIds.DisplayName(item.speaker_id)}</b>\n{PlainText(item.text)}");
            SetScrollableText(dialogue, dialogueScroll, history.Count == 0 ? "Review the case record, then open Court Actions to begin." : TranscriptText(new List<string> { history[history.Count - 1] }), true);
        }
        public void ReviewTrial(TrialEvent[] events, string sessionId) => StartCoroutine(simulation.ReviewTrial(events, sessionId));
        // The gold speaker header already names the latest speaker, so the latest turn drops its bold name line; in the
        // short scrolled-to-bottom viewport that repeated name was clipped half-visible under the header.
        private static string TranscriptText(List<string> turns)
        {
            if (turns.Count == 0) return string.Empty;
            var lines = new List<string>(turns); var latest = lines[lines.Count - 1];
            if (latest.StartsWith("<b>", StringComparison.Ordinal)) { var nameEnd = latest.IndexOf("</b>\n", StringComparison.Ordinal); if (nameEnd >= 0) lines[lines.Count - 1] = latest.Substring(nameEnd + 5); }
            return string.Join("\n\n", lines);
        }
        private static string PlainText(string value) => (value ?? string.Empty).Replace("<", "‹").Replace(">", "›");
        public void ConfigureCaseNavigation(Action onBeginHearing)
        {
            beginHearing = onBeginHearing;
            ShowCaseHome();
        }

        private void ShowCaseHome()
        {
            if (caseHome == null) caseHome = CreateCaseHome();
            caseHome.transform.Find("Case Summary").GetComponent<TMP_Text>().text = trialStage == "complete" ? "HEARING COMPLETE\nReview your performance, then practise the case again." : "Review the record. Test the evidence. Make the argument.";
            caseHome.transform.Find("Continue Case/Label").GetComponent<TMP_Text>().text = trialStage == "complete" ? "PRACTISE AGAIN" : LastEvent == null ? "BEGIN HEARING" : "CONTINUE CASE";
            ApplyCaseIdentity();
            caseHome.transform.SetAsLastSibling();
            caseHome.SetActive(true);
            FadeInPanel(caseHome);
        }

        private void ReturnToCaseHome()
        {
            if (trialActions != null) trialActions.gameObject.SetActive(false);
            if (caseFilePanel != null) caseFilePanel.SetActive(false);
            if (caseOutcomePanel != null) caseOutcomePanel.SetActive(false);
            if (settingsPanel != null) settingsPanel.SetActive(false);
            if (evidenceViewer != null) evidenceViewer.SetActive(false);
            if (caseDiaryPanel != null) caseDiaryPanel.SetActive(false);
            if (citationPopup != null) citationPopup.SetActive(false);
            if (exhibitUploadPanel != null) exhibitUploadPanel.SetActive(false);
            if (tutorialPanel != null) tutorialPanel.SetActive(false);
            ShowCaseHome();
        }

        private GameObject CreateCaseHome()
        {
            var root = new GameObject("Case File Home", typeof(Image)); root.transform.SetParent(uiRoot, false);
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one; rect.offsetMin = rect.offsetMax = Vector2.zero;
            var rootImage = root.GetComponent<Image>(); rootImage.color = Color.white; rootImage.sprite = BackgroundVignetteSprite(); rootImage.type = Image.Type.Simple;
            var font = DefaultFont();
            var watermark = new GameObject("Watermark", typeof(Image)); watermark.transform.SetParent(root.transform, false);
            var watermarkRect = watermark.GetComponent<RectTransform>(); watermarkRect.anchorMin = watermarkRect.anchorMax = new Vector2(.5f, .5f); watermarkRect.sizeDelta = new Vector2(300, 300); watermarkRect.anchoredPosition = new Vector2(0, 130);
            var watermarkImage = watermark.GetComponent<Image>(); watermarkImage.sprite = IconSprite("scales", ScalesIcon); watermarkImage.color = new Color(0.83f, 0.65f, 0.34f, .12f); watermarkImage.raycastTarget = false;
            var title = CreateText(root.transform, "Title", new Vector2(160, 530), new Vector2(-160, -130), TextAnchor.MiddleCenter, font, 36); title.text = trialMode ? "COURTROOM PRACTICE" : "THE APPEAL"; title.color = new Color(0.83f, 0.65f, 0.34f);
            var caseTitle = CreateText(root.transform, "Case Identity", new Vector2(160, 462), new Vector2(-160, -214), TextAnchor.MiddleCenter, font, 19); caseTitle.text = trialMode ? "TRIAL EXERCISE · ADAPTED APPEAL RECORD\nAHMED KHAN v. THE STATE" : "CRIMINAL APPEAL 247/2026\nAHMED KHAN v. THE STATE";
            var summary = CreateText(root.transform, "Case Summary", new Vector2(220, 390), new Vector2(-220, -282), TextAnchor.MiddleCenter, font, 14); summary.text = "APPEAL HEARING IN PROGRESS\nReview the record. Test the evidence. Make the argument."; summary.color = new Color(0.82f, 0.86f, 0.83f);
            title.text = "NOMOSPHERE"; title.fontSize = 40;
            foreach (var label in new[] { title, caseTitle, summary }) { label.rectTransform.anchorMin = label.rectTransform.anchorMax = new Vector2(.5f, .5f); label.rectTransform.sizeDelta = new Vector2(800, 56); }
            title.rectTransform.anchoredPosition = new Vector2(0, 224);
            // Nomosphere is part of Nizam-e-Qanoon: the brand sits above, the courtroom name below it.
            var brand = CreateTextAt(root.transform, "Brand", new Vector2(.5f, .5f), new Vector2(.5f, .5f), new Vector2(-260, 262), new Vector2(260, 284), TextAnchor.MiddleCenter, font, 14);
            brand.text = "NIZAM-E-QANOON"; brand.color = new Color(.83f, .65f, .34f); brand.characterSpacing = 8;
            caseTitle.rectTransform.anchoredPosition = new Vector2(0, 152);
            summary.rectTransform.anchoredPosition = new Vector2(0, 92);
            var mode = CreateTextAt(root.transform, "Practice Mode", new Vector2(.5f, .5f), new Vector2(.5f, .5f), new Vector2(-260, 182), new Vector2(260, 202), TextAnchor.MiddleCenter, font, 12);
            mode.text = trialMode ? "COURTROOM PRACTICE" : "THE APPEAL"; mode.color = new Color(0.82f, 0.86f, 0.83f);
            var divider = new GameObject("Divider", typeof(Image)); divider.transform.SetParent(root.transform, false);
            var dividerRect = divider.GetComponent<RectTransform>(); dividerRect.anchorMin = dividerRect.anchorMax = new Vector2(.5f, .5f); dividerRect.sizeDelta = new Vector2(240, 1); dividerRect.anchoredPosition = new Vector2(0, 56);
            var dividerImage = divider.GetComponent<Image>(); dividerImage.color = new Color(1f, 1f, 1f, .1f); dividerImage.raycastTarget = false;
            var continueButton = CreateMenuButton(root.transform, "Continue Case", new Vector2(0, -36), new Vector2(290, 44), new Color(0.54f, 0.38f, 0.09f));
            continueButton.onClick.AddListener(() => { root.SetActive(false); if (trialStage == "complete") { PlayerPrefs.DeleteKey("NizamEQanoon.TrialSession"); CourtroomSimulation.ForgetDiary(simulation?.CaseId); SceneManager.LoadScene(SceneManager.GetActiveScene().name); } else beginHearing?.Invoke(); });
            var caseFileButton = CreateMenuButton(root.transform, "Open Case File", new Vector2(0, -90), new Vector2(290, 44), new Color(0.17f, 0.34f, 0.29f));
            caseFileButton.onClick.AddListener(() => ShowCaseFile(true));
            var settingsButton = CreateMenuButton(root.transform, "Settings", new Vector2(0, -144), new Vector2(290, 44), new Color(0.07f, 0.10f, 0.09f));
            settingsButton.onClick.AddListener(() => { if (settingsPanel != null) { var opening = !settingsPanel.activeSelf; settingsPanel.SetActive(opening); settingsPanel.transform.SetAsLastSibling(); if (opening) FadeInPanel(settingsPanel); } });
            var tutorialButton = CreateMenuButton(root.transform, "Tutorial", new Vector2(0, -198), new Vector2(290, 44), new Color(0.07f, 0.10f, 0.09f));
            tutorialButton.onClick.AddListener(() =>
            {
                root.SetActive(false);
                if (trialStage == "complete")
                {
                    // A fresh scene load re-runs bootstrap from scratch, destroying this listener -
                    // the reloaded scene checks this flag once at startup and re-requests the tutorial.
                    PlayerPrefs.SetInt("NizamEQanoon.AutoStartTutorial", 1); PlayerPrefs.Save();
                    SceneManager.LoadScene(SceneManager.GetActiveScene().name);
                }
                else { beginHearing?.Invoke(); TutorialRequested?.Invoke(); }
            });
            var exitButton = CreateMenuButton(root.transform, "Exit", new Vector2(0, -252), new Vector2(290, 44), new Color(0.07f, 0.10f, 0.09f));
            exitButton.onClick.AddListener(() => Application.Quit());
            AddHearingTypeSwitch(root.transform);
            AddCaseChooser(root.transform);
            var footer = CreateTextAt(root.transform, "Footer", new Vector2(0, 0), new Vector2(1, 0), new Vector2(40, 18), new Vector2(-40, 44), TextAnchor.MiddleCenter, font, 11);
            footer.text = "Fictional educational case for advocacy practice; not legal advice."; footer.color = new Color(0.82f, 0.86f, 0.83f); footer.raycastTarget = false;
            var menuIndex = 0;
            foreach (var button in root.GetComponentsInChildren<Button>())
                ((RectTransform)button.transform).anchoredPosition = new Vector2(0, 24 - 48 * menuIndex++);
            return root;
        }

        private void ShowCaseFile(bool fromHome)
        {
            caseFileFromHome = fromHome;
            if (caseFilePanel == null) caseFilePanel = CreateCaseFilePanel();
            ApplyCaseBriefing();
            caseFilePanel.SetActive(true);
            FadeInPanel(caseFilePanel);
            caseFilePanel.transform.SetAsLastSibling();
            if (trialActions != null) trialActions.gameObject.SetActive(false);
            SelectCaseSection(trialStage == "complete" ? "Feedback" : "Summary");
            if (fromHome && caseHome != null) caseHome.SetActive(false);
        }

        private GameObject CreateCaseFilePanel()
        {
            var root = new GameObject("Case File Panel", typeof(Image)); root.transform.SetParent(uiRoot, false);
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.sizeDelta = new Vector2(900, 500); rect.anchoredPosition = Vector2.zero;
            var caseFilePanelImage = root.GetComponent<Image>(); ApplyElevatedChrome(caseFilePanelImage, ModalTone, 1f, true);
            var font = DefaultFont();
            var heading = CreateTextAt(root.transform, "Heading", new Vector2(0, 1), Vector2.one, new Vector2(32, -48), new Vector2(-32, -16), TextAnchor.MiddleLeft, font, 22);
            heading.text = "CASE FILE"; heading.color = new Color(0.83f, 0.65f, 0.34f);
            var content = CreateScrollableTextAt(root.transform, "Record", Vector2.zero, Vector2.one, new Vector2(32, 78), new Vector2(-32, -116), TextAnchor.UpperLeft, font, 17, out var recordScroll);
            content.text = "<b>CASE FILE  |  CRIMINAL APPEAL 247/2026</b>\nAHMED KHAN v. THE STATE  |  Lahore High Court\n\n<b>CASE SUMMARY</b>\nBilal Hussain died from a single stab wound at his Lahore office on 14 January 2026. Ahmed Khan was convicted under section 302(b) PPC and sentenced to life imprisonment. This appeal challenges that conviction.\n\n<b>TRIAL RECORD</b>\nThe trial court relied on a PKR 900,000 dispute, a broad-area mobile CDR, CCTV of an unidentified dark sedan, Sana Tariq's later identification, and a knife recovered from a shared storeroom.\n\n<b>KEY DISPUTES</b>\n01  The circumstantial chain may not exclude innocence.\n02  Sana initially said poor lighting prevented facial identification; there was no test-identification parade.\n03  The knife had no usable fingerprints and the blood was not identified as Bilal's.\n04  The CDR places Ahmed in a broad coverage area, not inside Bilal's office.\n\n<b>CURRENT WITNESS</b>\nSana Tariq saw a man of Ahmed's general build leaving the building, but could not identify his face in poor lighting.\n\n<b>YOUR TASK</b>\nTest the record, present relevant material, and argue whether the evidence proves guilt beyond reasonable doubt.\n\n<size=11>Fictional educational case for advocacy practice; not legal advice.</size>";
            SetScrollableText(content, recordScroll, content.text, true);
            caseRecordText = content; caseRecordScroll = recordScroll; caseBriefing = content.text;
            var sections = new[] { "Summary", "Evidence", "Witnesses", "Feedback", "Hearing Transcript" };
            for (var index = 0; index < sections.Length; index++)
            {
                var section = sections[index];
                var tab = CreateMenuButton(root.transform, section, new Vector2(-336 + index * 168, 164), new Vector2(160, 44), new Color(0.17f, 0.34f, 0.29f));
                tab.onClick.AddListener(() => SelectCaseSection(section)); caseTabs.Add(section, tab);
            }
            performanceText = CreateScrollableTextAt(root.transform, "Performance", Vector2.zero, Vector2.one, new Vector2(32, 78), new Vector2(-32, -116), TextAnchor.UpperLeft, font, 17, out performanceScroll);
            var practice = CreateMenuButton(root.transform, "Practice History", new Vector2(-304, -214), new Vector2(225, 40), new Color(0.17f, 0.34f, 0.29f));
            practice.onClick.AddListener(() => StartCoroutine(simulation.GetPracticeHistory(value => ShowEvidence(new TrialEvidence { title = "RECENT PRACTICE", summary = value.summary }), message => ShowEvidence(new TrialEvidence { title = "Practice history unavailable", summary = "Close and try Practice History again. " + message }))));
            var explainLaw = CreateMenuButton(root.transform, "Explain \"302(b) PPC\"", new Vector2(-60, -214), new Vector2(220, 40), new Color(.28f, .22f, .10f));
            explainLaw.onClick.AddListener(() => ShowCitationPopup("PPC-302"));
            var close = CreateMenuButton(root.transform, "Close", new Vector2(348, -214), new Vector2(136, 40), new Color(0.17f, 0.34f, 0.29f));
            close.onClick.AddListener(() => { root.SetActive(false); if (caseFileFromHome) ShowCaseHome(); });
            return root;
        }

        private void SelectCaseSection(string section)
        {
            var feedback = section == "Feedback";
            caseRecordScroll.gameObject.SetActive(!feedback);
            performanceScroll.gameObject.SetActive(feedback);
            foreach (var tab in caseTabs)
                tab.Value.GetComponent<Image>().color = tab.Key == section ? new Color(0.54f, 0.38f, 0.09f) : new Color(0.17f, 0.34f, 0.29f);
            if (feedback) { SetScrollableText(performanceText, performanceScroll, performanceSummary, true); return; }
            var value = caseBriefing;
            if (section == "Hearing Transcript") value = "<b>CURRENT SESSION TRANSCRIPT</b>\n\n" + (history.Count == 0 ? "The hearing has not started." : string.Join("\n\n", history));
            else
            {
                var record = caseBriefing.IndexOf("<b>TRIAL RECORD</b>", StringComparison.Ordinal);
                var witness = caseBriefing.IndexOf("<b>CURRENT WITNESS</b>", StringComparison.Ordinal);
                var task = caseBriefing.IndexOf("<b>YOUR TASK</b>", StringComparison.Ordinal);
                value = record < 0 || witness < record || task < witness ? caseBriefing  // a briefing without the section headings is shown whole
                    : section == "Evidence" ? caseBriefing.Substring(record, witness - record)
                    : section == "Witnesses" ? caseBriefing.Substring(witness, task - witness)
                    : caseBriefing.Substring(0, record) + caseBriefing.Substring(task);
            }
            SetScrollableText(caseRecordText, caseRecordScroll, value, true);
        }

        private void ShowCitationPopup(string authorityId)
        {
            if (citationPopup == null) CreateCitationPopup();
            citationPopup.SetActive(true);
            SetScrollableText(citationPopupText, citationScroll, "Loading...", true);
            citationPopup.transform.SetAsLastSibling();
            FadeInPanel(citationPopup);
            StartCoroutine(simulation.GetAuthority(authorityId,
                info => { if (citationPopup != null && citationPopup.activeSelf) SetScrollableText(citationPopupText, citationScroll, $"<b>{PlainText(info.title)}</b>\n{PlainText(info.citation)}\n\n{PlainText(info.proposition)}", true); },
                error => { if (citationPopup != null && citationPopup.activeSelf) SetScrollableText(citationPopupText, citationScroll, $"Could not load this citation right now: {PlainText(error)}", true); }));
        }

        private void CreateCitationPopup()
        {
            citationPopup = new GameObject("Citation Popup", typeof(Image)); citationPopup.transform.SetParent(uiRoot, false);
            var rect = citationPopup.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.sizeDelta = new Vector2(460, 260); rect.anchoredPosition = Vector2.zero;
            ApplyElevatedChrome(citationPopup.GetComponent<Image>(), ModalTone, .98f, true);
            var font = DefaultFont();
            citationPopupText = CreateScrollableTextAt(citationPopup.transform, "Text", Vector2.zero, Vector2.one, new Vector2(20, 56), new Vector2(-20, -18), TextAnchor.UpperLeft, font, 14, out citationScroll);
            var close = CreateMenuButton(citationPopup.transform, "Close", new Vector2(0, -.5f * 260 + 30), new Vector2(120, 32), new Color(0.17f, 0.34f, 0.29f));
            close.onClick.AddListener(() => citationPopup.SetActive(false));
        }

        // Where a player drops a file to make it pickable in-game. Only the filename ever leaves this
        // machine; Preview reads supported files locally, never into the case record.
        public static string CaseUploadsDirectory => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), "NizamEQanoon", "CaseUploads");

        public void ShowExhibitUploadPanel(Action<string, string> onSubmit)
        {
            if (exhibitUploadPanel == null) CreateExhibitUploadPanel();
            selectedExhibitFile = null;
            exhibitSelectedLabel.text = "No file selected.";
            exhibitCaptionInput.text = string.Empty;
            RefreshExhibitFileList();
            exhibitUploadPanel.SetActive(true);
            exhibitUploadPanel.transform.SetAsLastSibling();
            FadeInPanel(exhibitUploadPanel);
            var presentButton = exhibitUploadPanel.transform.Find("Present").GetComponent<Button>();
            presentButton.onClick.RemoveAllListeners();
            presentButton.onClick.AddListener(() =>
            {
                if (string.IsNullOrEmpty(selectedExhibitFile) || string.IsNullOrWhiteSpace(exhibitCaptionInput.text)) { SetTrialStatus("Pick a file and add a one-line caption first."); return; }
                exhibitUploadPanel.SetActive(false);
                onSubmit(selectedExhibitFile, exhibitCaptionInput.text.Trim());
            });
        }

        private void RefreshExhibitFileList()
        {
            foreach (Transform child in exhibitFileListContainer) Destroy(child.gameObject);
            Directory.CreateDirectory(CaseUploadsDirectory);
            var files = Directory.GetFiles(CaseUploadsDirectory);
            var content = (RectTransform)exhibitFileListContainer;
            content.sizeDelta = new Vector2(0, Mathf.Max(182, files.Length * 32 + 8));
            content.anchoredPosition = Vector2.zero;
            if (files.Length == 0)
            {
                var empty = CreateTextAt(exhibitFileListContainer, "Empty", Vector2.zero, Vector2.one, new Vector2(8, -60), new Vector2(-8, -8), TextAnchor.UpperLeft, DefaultFont(), 12);
                empty.text = $"No files found yet. Drop a file into:\n{CaseUploadsDirectory}";
                empty.color = new Color(0.82f, 0.86f, 0.83f);
                return;
            }
            var y = -4f;
            foreach (var path in files)
            {
                var filename = Path.GetFileName(path);
                var row = new GameObject(filename, typeof(Image), typeof(Button)); row.transform.SetParent(exhibitFileListContainer, false);
                var rect = row.GetComponent<RectTransform>(); rect.anchorMin = new Vector2(0, 1); rect.anchorMax = new Vector2(1, 1); rect.pivot = new Vector2(.5f, 1); rect.sizeDelta = new Vector2(0, 28); rect.anchoredPosition = new Vector2(0, y);
                var image = row.GetComponent<Image>(); image.color = new Color(.10f, .14f, .18f, .92f); ApplyButtonChrome(image);
                var label = CreateText(row.transform, "Label", new Vector2(10, 0), new Vector2(-10, 0), TextAnchor.MiddleLeft, DefaultFont(), 13); label.text = filename;
                var button = row.GetComponent<Button>(); button.targetGraphic = image;
                button.onClick.AddListener(() => { selectedExhibitFile = filename; exhibitSelectedLabel.text = $"Selected: {filename}"; });
                AddHoverPulse(button);
                y -= 32f;
            }
        }

        private void CreateExhibitUploadPanel()
        {
            exhibitUploadPanel = new GameObject("Exhibit Upload Panel", typeof(Image)); exhibitUploadPanel.transform.SetParent(uiRoot, false);
            var rect = exhibitUploadPanel.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.sizeDelta = new Vector2(520, 440); rect.anchoredPosition = Vector2.zero;
            ApplyElevatedChrome(exhibitUploadPanel.GetComponent<Image>(), ModalTone, .98f, true);
            var font = DefaultFont();
            var title = CreateTextAt(exhibitUploadPanel.transform, "Title", new Vector2(0, 1), Vector2.one, new Vector2(20, -34), new Vector2(-20, -10), TextAnchor.MiddleLeft, font, 15);
            title.text = "PRESENT YOUR OWN EXHIBIT"; title.color = new Color(0.83f, 0.65f, 0.34f);
            var hint = CreateTextAt(exhibitUploadPanel.transform, "Hint", new Vector2(0, 1), Vector2.one, new Vector2(20, -68), new Vector2(-20, -36), TextAnchor.UpperLeft, font, 11);
            hint.text = "Drop a file into the CaseUploads folder, pick it below, and caption it. Preview PNG, JPG or TXT locally. Only its filename and your caption are sent; file contents are not analysed.";
            hint.color = new Color(0.82f, 0.86f, 0.83f);

            var listViewport = new GameObject("File List Viewport", typeof(Image), typeof(RectMask2D), typeof(ScrollRect)); listViewport.transform.SetParent(exhibitUploadPanel.transform, false);
            var listViewportRect = listViewport.GetComponent<RectTransform>(); listViewportRect.anchorMin = new Vector2(0, 0); listViewportRect.anchorMax = new Vector2(1, 1); listViewportRect.offsetMin = new Vector2(20, 150); listViewportRect.offsetMax = new Vector2(-20, -108);
            listViewport.GetComponent<Image>().color = new Color(0f, 0f, 0f, .15f);
            var listContent = new GameObject("Content", typeof(RectTransform)); listContent.transform.SetParent(listViewport.transform, false);
            var listContentRect = (RectTransform)listContent.transform; listContentRect.anchorMin = new Vector2(0, 1); listContentRect.anchorMax = new Vector2(1, 1); listContentRect.pivot = new Vector2(.5f, 1); listContentRect.sizeDelta = new Vector2(0, 400); listContentRect.anchoredPosition = Vector2.zero;
            var listScroll = listViewport.GetComponent<ScrollRect>(); listScroll.viewport = listViewportRect; listScroll.content = listContentRect; listScroll.horizontal = false; listScroll.vertical = true; listScroll.movementType = ScrollRect.MovementType.Clamped;
            exhibitFileListContainer = listContent.transform;

            exhibitSelectedLabel = CreateTextAt(exhibitUploadPanel.transform, "Selected", new Vector2(0, 0), new Vector2(1, 0), new Vector2(20, 120), new Vector2(-20, 148), TextAnchor.MiddleLeft, font, 12);
            exhibitSelectedLabel.text = "No file selected.";

            var captionRoot = new GameObject("Caption", typeof(Image), typeof(RectMask2D), typeof(TMP_InputField)); captionRoot.transform.SetParent(exhibitUploadPanel.transform, false);
            var captionRect = captionRoot.GetComponent<RectTransform>(); captionRect.anchorMin = new Vector2(0, 0); captionRect.anchorMax = new Vector2(1, 0); captionRect.offsetMin = new Vector2(20, 80); captionRect.offsetMax = new Vector2(-20, 116);
            var captionImage = captionRoot.GetComponent<Image>(); captionImage.color = new Color(.91f, .89f, .82f, .95f); ApplyButtonChrome(captionImage);
            var captionText = CreateText(captionRoot.transform, "Text", new Vector2(10, 4), new Vector2(-10, -4), TextAnchor.MiddleLeft, font, 13); captionText.color = Color.black;
            var captionPlaceholder = CreateText(captionRoot.transform, "Placeholder", new Vector2(10, 4), new Vector2(-10, -4), TextAnchor.MiddleLeft, font, 13);
            captionPlaceholder.text = "One-line caption, e.g. \"Exhibit A - photograph of the storeroom lock\""; captionPlaceholder.color = new Color(.20f, .30f, .26f, .8f);
            exhibitCaptionInput = captionRoot.GetComponent<TMP_InputField>(); exhibitCaptionInput.targetGraphic = captionImage; exhibitCaptionInput.textComponent = captionText; exhibitCaptionInput.placeholder = captionPlaceholder;
            exhibitCaptionInput.textViewport = captionRect;

            var present = CreateMenuButton(exhibitUploadPanel.transform, "Present", new Vector2(-90, -.5f * 440 + 30), new Vector2(160, 34), new Color(0.54f, 0.38f, 0.09f));
            var preview = CreateMenuButton(exhibitUploadPanel.transform, "Preview", new Vector2(130, -155), new Vector2(100, 28), new Color(0.17f, 0.34f, 0.29f));
            preview.onClick.AddListener(PreviewLocalExhibit);
            var close = CreateMenuButton(exhibitUploadPanel.transform, "Close", new Vector2(100, -.5f * 440 + 30), new Vector2(120, 34), new Color(0.17f, 0.34f, 0.29f));
            close.onClick.AddListener(() => exhibitUploadPanel.SetActive(false));
        }

        private void ShowCaseOutcome(string decision)
        {
            if (trialActions != null) trialActions.gameObject.SetActive(false);
            if (courtActionsButton != null) courtActionsButton.gameObject.SetActive(false);
            if (caseOutcomePanel == null)
            {
                caseOutcomePanel = new GameObject("Case Outcome", typeof(Image)); caseOutcomePanel.transform.SetParent(uiRoot, false);
                var rect = caseOutcomePanel.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.sizeDelta = new Vector2(620, 320); rect.anchoredPosition = Vector2.zero;
                var caseOutcomeImage = caseOutcomePanel.GetComponent<Image>(); ApplyElevatedChrome(caseOutcomeImage, ModalTone, 1f, true);
                var font = DefaultFont();
                var title = CreateTextAt(caseOutcomePanel.transform, "Title", new Vector2(0, 1), Vector2.one, new Vector2(36, -70), new Vector2(-36, -24), TextAnchor.MiddleCenter, font, 24); title.text = "CASE OUTCOME"; title.color = new Color(0.83f, 0.65f, 0.34f);
                outcomeText = CreateScrollableTextAt(caseOutcomePanel.transform, "Decision", Vector2.zero, Vector2.one, new Vector2(36, 76), new Vector2(-36, -86), TextAnchor.UpperLeft, font, 16, out outcomeScroll);
                var record = CreateMenuButton(caseOutcomePanel.transform, "Open Case File", new Vector2(-96, -118), new Vector2(180, 34), new Color(0.17f, 0.34f, 0.29f)); record.onClick.AddListener(() => ShowCaseFile(false));
                var close = CreateMenuButton(caseOutcomePanel.transform, "Close", new Vector2(126, -118), new Vector2(110, 34), new Color(0.07f, 0.10f, 0.09f)); close.onClick.AddListener(() => caseOutcomePanel.SetActive(false));
            }
            caseOutcomePanel.SetActive(true);
            SetScrollableText(outcomeText, outcomeScroll, PlainText(decision), true);
            caseOutcomePanel.transform.SetAsLastSibling();
            FadeInPanel(caseOutcomePanel);
        }
        public void SetOpeningActive(bool active) { openingActive = active; UpdateActionButton(); }

        // Cinematic part of the opening: the hearing HUD steps aside for letterbox bars and a bilingual caption.
        private readonly List<GameObject> hiddenForCinematic = new List<GameObject>();
        private RectTransform letterboxTop, letterboxBottom; private GameObject openingCaption; private TMP_Text captionHeading, captionDetail;
        private bool cinematicActive; private Button skipOpeningButton;
        public event Action OpeningSkipRequested;
        public void SetCinematic(bool active)
        {
            if (openingOverlay == null) CreateOpeningOverlay();
            cinematicActive = active;
            if (active)
            {
                foreach (Transform child in uiRoot)
                    if (child.gameObject != openingOverlay && child.gameObject.activeSelf) { hiddenForCinematic.Add(child.gameObject); child.gameObject.SetActive(false); }
                openingOverlay.SetActive(true); openingOverlay.transform.SetAsLastSibling();
                skipOpeningButton.gameObject.SetActive(true);
                return;
            }
            foreach (var hidden in hiddenForCinematic) if (hidden != null) hidden.SetActive(true);
            hiddenForCinematic.Clear(); SetOpeningLetterbox(0f); SetOpeningCaption(null, null); skipOpeningButton.gameObject.SetActive(false);
        }
        public void SetOpeningLetterbox(float amount)
        {
            if (openingOverlay == null) CreateOpeningOverlay();
            var height = .11f * Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(amount));
            letterboxTop.anchorMin = new Vector2(0f, 1f - height); letterboxBottom.anchorMax = new Vector2(1f, height);
        }
        public void SetOpeningCaption(string heading, string detail)
        {
            if (openingOverlay == null) CreateOpeningOverlay();
            openingCaption.SetActive(!string.IsNullOrEmpty(heading));
            captionHeading.text = heading ?? string.Empty; captionDetail.text = detail ?? string.Empty;
            if (openingCaption.activeSelf) FadeInPanel(openingCaption);
        }
        public void SetOpeningOverlay(float fade, string title)
        {
            if (openingOverlay == null) CreateOpeningOverlay();
            openingOverlay.SetActive(fade > 0f || cinematicActive);
            openingFade.color = new Color(0f, 0f, 0f, Mathf.Clamp01(fade));
            openingTitle.text = title;
            openingTitle.color = new Color(.9f, .8f, .55f, string.IsNullOrEmpty(title) ? 0f : Mathf.Clamp01(fade * 2f));
        }
        public void ConfigureAudio(CourtroomAudioManager audio)
        {
            var settingsButton = CreateUtilityButton("Settings", new Vector2(-112, -28));
            settingsPanel = new GameObject("Settings Panel", typeof(Image)); settingsPanel.transform.SetParent(uiRoot, false);
            var panelRect = settingsPanel.GetComponent<RectTransform>(); panelRect.anchorMin = panelRect.anchorMax = Vector2.one; panelRect.sizeDelta = new Vector2(420, 440); panelRect.anchoredPosition = new Vector2(-226, -236); var settingsPanelImage = settingsPanel.GetComponent<Image>(); ApplyElevatedChrome(settingsPanelImage, ModalTone, 1f, true); settingsPanel.SetActive(false);
            var panelTitle = CreateTextAt(settingsPanel.transform, "Settings Title", new Vector2(0, 1), Vector2.one, new Vector2(14, -36), new Vector2(-14, -8), TextAnchor.MiddleLeft, DefaultFont(), 13); panelTitle.text = "CAMERA, AUDIO & ACCESSIBILITY"; panelTitle.color = new Color(0.83f, 0.65f, 0.34f);
            var camera = FindFirstObjectByType<CourtroomCameraController>(); var zoom = PlayerPrefs.GetFloat("NizamEQanoon.CameraZoom", camera == null ? .54625f : camera.Zoom); ApplyCameraZoom(zoom, false);
            CreateVolumeSlider(settingsPanel.transform, "Camera zoom", -58, zoom, value => ApplyCameraZoom(value, true));
            CreateVolumeSlider(settingsPanel.transform, "Voice volume", -86, audio.VoiceVolume, value => audio.VoiceVolume = value);
            CreateVolumeSlider(settingsPanel.transform, "Music volume", -114, audio.MusicVolume, value => audio.MusicVolume = value);
            CreateVolumeSlider(settingsPanel.transform, "SFX volume", -142, audio.SfxVolume, value => audio.SfxVolume = value);
            CreateVolumeSlider(settingsPanel.transform, "Ambient volume", -170, audio.AmbientVolume, value => audio.AmbientVolume = value);
            var subtitleSize = PlayerPrefs.GetFloat("NizamEQanoon.SubtitleSize", .5f);
            CreateVolumeSlider(settingsPanel.transform, "Subtitle size", -198, subtitleSize, value => { ApplySubtitleSize(value); PlayerPrefs.SetFloat("NizamEQanoon.SubtitleSize", value); PlayerPrefs.Save(); });
            ApplySubtitleSize(subtitleSize);
            CreateReduceMotionToggle(settingsPanel.transform, -226);
            CreateDifficultyCycler(settingsPanel.transform, -254);
            CreateVolumeSlider(settingsPanel.transform, "Interface scale", -292, PlayerPrefs.GetFloat("NizamEQanoon.InterfaceScale", 0), value => { ApplyInterfaceScale(value); PlayerPrefs.SetFloat("NizamEQanoon.InterfaceScale", value); PlayerPrefs.Save(); });
            CreateVolumeSlider(settingsPanel.transform, "Reading background", -326, PlayerPrefs.GetFloat("NizamEQanoon.ReadingBackground", .6f), value => { ApplyReadingBackground(value); PlayerPrefs.SetFloat("NizamEQanoon.ReadingBackground", value); PlayerPrefs.Save(); });
            var close = CreateMenuButton(settingsPanel.transform, "Close", new Vector2(0, -186), new Vector2(180, 42), new Color(0.17f, 0.34f, 0.29f));
            close.onClick.AddListener(() => settingsPanel.SetActive(false));
            settingsButton.onClick.AddListener(() => { var opening = !settingsPanel.activeSelf; settingsPanel.SetActive(opening); settingsPanel.transform.SetAsLastSibling(); if (opening) FadeInPanel(settingsPanel); });
        }
        private void ApplyInterfaceScale(float value)
        {
            // ponytail: 100-125% fits the current desktop panels; larger magnification needs a compact layout.
            var scaler = canvasRoot.GetComponent<CanvasScaler>();
            var resolution = new Vector2(1280, 720) / Mathf.Lerp(1, 1.25f, Mathf.Clamp01(value));
            if (scaler.referenceResolution == resolution) return; // Canvas rebuilds can re-emit a slider's current value.
            scaler.referenceResolution = resolution;
            Canvas.ForceUpdateCanvases();
            foreach (var scroll in canvasRoot.GetComponentsInChildren<ScrollRect>(true))
            {
                var text = scroll.content.GetComponent<TMP_Text>();
                if (text != null) SetScrollableText(text, scroll, text.text, true);
            }
        }
        private void ApplyReadingBackground(float value)
        {
            foreach (var name in new[] { "Court Dialogue Panel", "Court Status Bar", "Case HUD" })
            {
                var panel = uiRoot.Find(name).GetComponent<Image>();
                var color = panel.color; color.a = Mathf.Lerp(.82f, 1f, Mathf.Clamp01(value)); panel.color = color;
            }
        }
        private static void ApplyCameraZoom(float value, bool save)
        {
            value = Mathf.Clamp01(value);
            var controller = FindFirstObjectByType<CourtroomCameraController>();
            if (controller != null) controller.SetZoom(value);
            else if (Camera.main != null) Camera.main.fieldOfView = Mathf.Lerp(52f, 28f, value);
            if (!save) return;
            PlayerPrefs.SetFloat("NizamEQanoon.CameraZoom", value); PlayerPrefs.Save();
        }
        private void ApplySubtitleSize(float value)
        {
            dialogue.fontSize = Mathf.RoundToInt(Mathf.Lerp(14, 24, value));
            dialogue.rectTransform.sizeDelta = new Vector2(dialogue.rectTransform.sizeDelta.x, Mathf.Max(dialogue.preferredHeight, dialogueScroll.viewport.rect.height));
            dialogueScroll.verticalNormalizedPosition = 1;
        }
        public void SetPlayerTranscript(string text) { input.text = text; status.text = "Transcript ready. Review it, then submit."; }
        public void SetVoiceStatus(string text) { status.text = text; }
        public void ConfigureTrial(Action<string> submitTrial, Action retry = null)
        {
            trialSubmission = submitTrial; trialPrompt = null; retryTrial = retry;
            UpdateActionButton();
        }
        public void SetTrialLoading()
        {
            trialConnectionError = null; trialLoading = true;
            UpdateActionButton();
        }
        public void SetConnectionRetry(Action retry) => retryTrial = retry;
        public void SetTrialStatus(string text)
        {
            if (text == "Reconnected. The backend case state was restored.") text = "Connection restored";
            else if (text.StartsWith("Sending action to the court", StringComparison.Ordinal)) text = "Submitting your action…";
            status.text = text.StartsWith("Procedure points ", StringComparison.Ordinal)
                ? text.Split(':')[0] + " · Feedback saved in Case File." : text;
        }
        public void SetTrialWaiting(string text)
        {
            DraftRevision++;
            trialWaiting = true;
            input.interactable = false; submit.interactable = false; voice.interactable = false;
            turnBanner.text = text; status.text = "The court is preparing a record-grounded response.";
        }
        public void SetTrialStage(string stage) { DraftRevision++; trialStage = stage; trialWaiting = false; trialLoading = false; trialConnectionError = null; trialPrompt = null; UpdateActionButton(); }
        public void ClearTrialDraft() { DraftRevision++; input.text = string.Empty; trialPrompt = null; }
        public void SetTrialUnavailable(string message)
        {
            trialConnectionError = message; trialLoading = false; trialPrompt = null;
            HideTutorialCallout(); ClearHighlight();
            if (tutorialPanel != null) tutorialPanel.SetActive(false);
            if (trialActions != null) trialActions.gameObject.SetActive(false);
            courtActionsButton.interactable = false;
            speakerIdentity.text = "CONNECTION REQUIRED";
            SetScrollableText(dialogue, dialogueScroll, "The hearing is unavailable. Your saved progress, case file and camera remain available.", true);
            UpdateActionButton();
        }
        public void ShowObjectives(TrialObjective[] values, TrialPerformanceMetric[] performance, int score, string witnessState, string feedback = null, string difficulty = null, bool witnessFlagged = false, string witnessFlagReason = null)
        {
            var objectiveLines = values == null ? string.Empty : string.Join("\n", Array.ConvertAll(values, item => item.complete
                ? $"<color=#7c8790><s>{Humanize(item.text)}</s></color>"
                : $"<color=#e4c98a>{Humanize(item.text)}</color>"));
            var stage = trialStage == "complete" ? "HEARING COMPLETE" : trialStage == "closing" ? "CLOSING SUBMISSIONS" : witnessState == "under_examination" ? "EXAMINING WITNESS" : "COURT PREPARATION";
            // Heuristic single-model judgment, not a proof - wording must never claim certainty.
            var flagLine = witnessFlagged ? "\n\n<color=#d98c3a>⚠ INCONSISTENCY NOTED - see Case File</color>" : string.Empty;
            var remaining = values == null ? Array.Empty<TrialObjective>() : Array.FindAll(values, item => !item.complete);
            var nextObjective = remaining.Length == 0 ? "Review your feedback in Case File." : Humanize(remaining[0].text);
            var completed = (values?.Length ?? 0) - remaining.Length;
            objectives.text = $"<b>{stage}</b>\n\n<color=#e4c98a>{nextObjective}</color>\n\n{completed}/{values?.Length ?? 0} objectives complete · {score} points{flagLine}";
            var metricLines = performance == null ? string.Empty : string.Join("\n", Array.ConvertAll(performance, item => $"{(item.category == "Argumentation" ? "Closing procedure" : item.category)}: {item.score}"));
            var flagNote = witnessFlagged ? $"\n\n<b>COURT NOTE (not a finding of fact)</b>\n{witnessFlagReason}" : string.Empty;
            performanceSummary = $"<b>YOUR PERFORMANCE</b>\n\nProcedure points: {score}\n{metricLines}\n\n<b>COURT FEEDBACK</b>\n{feedback ?? "Complete a court action to receive feedback."}{flagNote}\n\n<b>PROGRESS</b>\n{objectiveLines}\n\nScores reflect recorded actions, not a legal qualification. Review the record and practise supporting each submission with evidence.";
            if (performanceText != null && caseFilePanel.activeSelf) SetScrollableText(performanceText, performanceScroll, performanceSummary, true);
        }
        public void ShowEvidence(TrialEvidence evidence)
        {
            if (evidence == null) return;
            if (evidenceViewer == null) evidenceViewer = CreateEvidenceViewer();
            evidenceViewer.SetActive(true);
            evidenceViewer.transform.SetAsLastSibling();
            if (exhibitPreview != null) exhibitPreview.gameObject.SetActive(false);
            if (previewTexture != null) { Destroy(previewTexture); previewTexture = null; }
            FadeInPanel(evidenceViewer);
            SetScrollableText(evidenceText, evidenceScroll, $"<b>{evidence.title}</b>\n{evidence.kind}\n\n{evidence.summary}\n\n{evidence.metadata_text}", true);
        }

        private void PreviewLocalExhibit()
        {
            if (string.IsNullOrEmpty(selectedExhibitFile)) { SetTrialStatus("Select a file to preview."); return; }
            var path = Path.Combine(CaseUploadsDirectory, Path.GetFileName(selectedExhibitFile));
            try
            {
                var info = new FileInfo(path);
                if (info.Length > 4 * 1024 * 1024) throw new IOException("Preview is limited to files up to 4 MB.");
                var extension = Path.GetExtension(path).ToLowerInvariant();
                ShowEvidence(new TrialEvidence { title = selectedExhibitFile, summary = "Local preview only. File contents are not added to the agreed case record." });
                if (extension == ".txt")
                {
                    using var reader = new StreamReader(path);
                    var buffer = new char[12000]; var count = reader.ReadBlock(buffer, 0, buffer.Length);
                    SetScrollableText(evidenceText, evidenceScroll, PlainText(new string(buffer, 0, count)) + (reader.Peek() >= 0 ? "\n[Preview limited to 12,000 characters]" : ""), true);
                    return;
                }
                if (extension != ".png" && extension != ".jpg" && extension != ".jpeg") throw new IOException("Preview supports PNG, JPG and TXT. Other files can be referenced by filename and caption only.");
                previewTexture = new Texture2D(2, 2);
                if (!previewTexture.LoadImage(File.ReadAllBytes(path)) || previewTexture.width > 4096 || previewTexture.height > 4096) throw new IOException("Image preview must be a valid image no larger than 4096 × 4096.");
                if (exhibitPreview == null)
                {
                    var root = new GameObject("Local Exhibit Preview", typeof(RawImage)); root.transform.SetParent(evidenceViewer.transform, false);
                    exhibitPreview = root.GetComponent<RawImage>(); exhibitPreview.raycastTarget = false;
                    var rect = exhibitPreview.rectTransform; rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.anchoredPosition = new Vector2(0, -8);
                }
                var scale = Mathf.Min(530f / previewTexture.width, 180f / previewTexture.height);
                exhibitPreview.rectTransform.sizeDelta = new Vector2(previewTexture.width, previewTexture.height) * scale;
                exhibitPreview.texture = previewTexture; exhibitPreview.gameObject.SetActive(true);
                SetScrollableText(evidenceText, evidenceScroll, PlainText(selectedExhibitFile) + " — local preview", true);
            }
            catch (Exception exception)
            {
                ShowEvidence(new TrialEvidence { title = "Preview unavailable", summary = exception.Message });
            }
        }
        private void ShowTutorial()
        {
            if (tutorialPanel != null) { tutorialPanel.SetActive(true); FadeInPanel(tutorialPanel); return; }
            tutorialPanel = new GameObject("Courtroom Tutorial", typeof(Image)); tutorialPanel.transform.SetParent(uiRoot, false);
            var rect = tutorialPanel.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.sizeDelta = new Vector2(640, 360); rect.anchoredPosition = Vector2.zero; var tutorialPanelImage = tutorialPanel.GetComponent<Image>(); ApplyElevatedChrome(tutorialPanelImage, ModalTone, .98f, true);
            var content = CreateText(tutorialPanel.transform, "Instructions", new Vector2(30, 70), new Vector2(-30, -28), TextAnchor.UpperLeft, DefaultFont(), 17);
            content.text = "<b>COURTROOM CONTROLS</b>\n\n1. Open Court Actions when it is your turn.\n2. Inspect or present exhibits from the evidence table.\n3. Call the witness, then choose Ask Question.\n4. Type your response or press Speak; press Stop & transcribe when finished.\n5. Raise Objection to choose the type returned by the court.\n6. Conclude Examination before submitting your closing.\n\nThese are interaction instructions, not legal advice.";
            var close = new GameObject("Continue", typeof(Image), typeof(Button)); close.transform.SetParent(tutorialPanel.transform, false); var closeRect = close.GetComponent<RectTransform>(); closeRect.anchorMin = closeRect.anchorMax = new Vector2(1, 0); closeRect.sizeDelta = new Vector2(150, 38); closeRect.anchoredPosition = new Vector2(-92, 30); var tutorialCloseImage = close.GetComponent<Image>(); tutorialCloseImage.color = new Color(0.18f, 0.35f, 0.31f); ApplyButtonChrome(tutorialCloseImage);
            var label = CreateText(close.transform, "Label", Vector2.zero, Vector2.zero, TextAnchor.MiddleCenter, DefaultFont(), 15); label.text = "Continue"; var button = close.GetComponent<Button>(); button.targetGraphic = close.GetComponent<Image>(); button.onClick.AddListener(() => { PlayerPrefs.SetInt("NizamEQanoon.TutorialSeen", 1); PlayerPrefs.Save(); tutorialPanel.SetActive(false); UpdateActionButton(); });
            AddHoverPulse(button);
            FadeInPanel(tutorialPanel);
        }

        // The guided interactive tutorial (menu-triggered): a small always-visible callout with the
        // current instruction plus a highlight ring around the real UI element to act on next.
        // Deliberately does not block clicks anywhere else - the player can act on the highlighted
        // element for real, or click around it; the step simply waits for the matching game event.
        public void ShowTutorialCallout(string text, Action onSkip, string skipLabel = "SKIP TUTORIAL")
        {
            if (tutorialCallout == null) CreateTutorialCallout();
            tutorialCallout.SetActive(true);
            tutorialCallout.transform.SetAsLastSibling();
            // The closing tutorial step naturally lands at the same moment the hearing completes, so
            // the game's own verdict dialog must win the z-order fight, not the tutorial's farewell text.
            if (caseOutcomePanel != null && caseOutcomePanel.activeSelf) caseOutcomePanel.transform.SetAsLastSibling();
            SetScrollableText(tutorialCalloutText, tutorialCalloutScroll, text, true);
            var skip = tutorialCallout.transform.Find("Skip");
            skip.GetComponentInChildren<TMP_Text>().text = skipLabel;
            var skipButton = skip.GetComponent<Button>();
            skipButton.onClick.RemoveAllListeners();
            skipButton.onClick.AddListener(() => onSkip?.Invoke());
        }
        public void HideTutorialCallout() { if (tutorialCallout != null) tutorialCallout.SetActive(false); }

        private void CreateTutorialCallout()
        {
            tutorialCallout = new GameObject("Tutorial Callout", typeof(Image)); tutorialCallout.transform.SetParent(uiRoot, false);
            var rect = tutorialCallout.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = Vector2.zero; rect.pivot = Vector2.zero; rect.sizeDelta = new Vector2(520, 210); rect.anchoredPosition = new Vector2(28, 90);
            var image = tutorialCallout.GetComponent<Image>(); ApplyElevatedChrome(image, ModalTone, .96f, true);
            var font = DefaultFont();
            tutorialCalloutText = CreateScrollableTextAt(tutorialCallout.transform, "Text", Vector2.zero, Vector2.one, new Vector2(18, 58), new Vector2(-18, -16), TextAnchor.UpperLeft, font, 14, out tutorialCalloutScroll);
            var skip = new GameObject("Skip", typeof(Image), typeof(Button)); skip.transform.SetParent(tutorialCallout.transform, false);
            var skipRect = skip.GetComponent<RectTransform>(); skipRect.anchorMin = skipRect.anchorMax = new Vector2(1, 0); skipRect.sizeDelta = new Vector2(132, 34); skipRect.anchoredPosition = new Vector2(-84, 28);
            var skipImage = skip.GetComponent<Image>(); skipImage.color = new Color(.22f, .16f, .12f, .92f); ApplyButtonChrome(skipImage);
            var skipLabel = CreateText(skip.transform, "Label", Vector2.zero, Vector2.zero, TextAnchor.MiddleCenter, font, 12); skipLabel.text = "SKIP TUTORIAL";
            var skipButton = skip.GetComponent<Button>(); skipButton.targetGraphic = skipImage; AddHoverPulse(skipButton);
        }

        // Draws an amber frame (four thin strips, not a filled sprite, so the target stays
        // fully visible and clickable underneath) around whatever the given hierarchy path resolves
        // to. Polls every frame because the target may live inside a menu that only exists once the
        // player has already opened it (e.g. an objection subtype) - it simply stays hidden until then.
        public void HighlightUi(string path, string fallbackPath = "Court Actions")
        {
            if (highlightRoutine != null) StopCoroutine(highlightRoutine);
            highlightRoutine = StartCoroutine(HighlightRoutine(path, fallbackPath));
        }
        public void ClearHighlight()
        {
            if (highlightRoutine != null) { StopCoroutine(highlightRoutine); highlightRoutine = null; }
            if (tutorialHighlight != null) { Destroy(tutorialHighlight); tutorialHighlight = null; }
        }
        // Falls back to highlighting the Court Actions button itself whenever the specific submenu
        // target isn't currently on screen (e.g. the player closed the menu after an earlier action) -
        // without this, the callout instruction is left pointing at nothing once the menu closes.
        private IEnumerator HighlightRoutine(string path, string fallbackPath)
        {
            if (tutorialHighlight != null) { Destroy(tutorialHighlight); tutorialHighlight = null; }
            while (true)
            {
                var target = (uiRoot.Find(path) as RectTransform);
                if ((target == null || !target.gameObject.activeInHierarchy) && !string.IsNullOrEmpty(fallbackPath) && fallbackPath != path) target = uiRoot.Find(fallbackPath) as RectTransform;
                if (target != null && target.gameObject.activeInHierarchy)
                {
                    if (tutorialHighlight == null) tutorialHighlight = CreateHighlightFrame();
                    var frame = (RectTransform)tutorialHighlight.transform;
                    frame.SetParent(target, false);
                    frame.anchorMin = Vector2.zero; frame.anchorMax = Vector2.one;
                    frame.offsetMin = new Vector2(-6, -6); frame.offsetMax = new Vector2(6, 6);
                    tutorialHighlight.transform.SetAsLastSibling();
                    PositionTutorialCallout(target);
                    yield return null;
                }
                else
                {
                    if (tutorialHighlight != null) { Destroy(tutorialHighlight); tutorialHighlight = null; }
                    yield return null;
                }
            }
        }
        private readonly Vector3[] tutorialTargetCorners = new Vector3[4];
        private void PositionTutorialCallout(RectTransform target)
        {
            if (tutorialCallout == null || !tutorialCallout.activeSelf) return;
            var canvasRect = ((RectTransform)uiRoot).rect;
            target.GetWorldCorners(tutorialTargetCorners);
            var min = (Vector2)uiRoot.InverseTransformPoint(tutorialTargetCorners[0]) - canvasRect.min;
            var max = (Vector2)uiRoot.InverseTransformPoint(tutorialTargetCorners[2]) - canvasRect.min;
            var card = (RectTransform)tutorialCallout.transform;
            var size = card.rect.size;
            var screen = canvasRect.size;
            const float inset = 18, gap = 14;
            var position = new Vector2(min.x, max.y + gap);
            // Submenu guidance sits beside the menu, leaving its other actions clickable.
            if (target.parent != uiRoot && max.x + gap + size.x <= screen.x - inset)
                position = new Vector2(max.x + gap, min.y);
            else if (position.y + size.y > screen.y - inset)
                position.y = min.y - gap - size.y;
            position.x = Mathf.Clamp(position.x, inset, screen.x - size.x - inset);
            position.y = Mathf.Clamp(position.y, inset, screen.y - size.y - inset);
            card.anchoredPosition = position;
        }
        private GameObject CreateHighlightFrame()
        {
            var root = new GameObject("Tutorial Highlight", typeof(RectTransform));
            var rootRect = (RectTransform)root.transform; rootRect.SetParent(uiRoot, false); rootRect.anchorMin = rootRect.anchorMax = new Vector2(.5f, .5f);
            var color = new Color(0.83f, 0.65f, 0.34f, .95f);
            CreateHighlightStrip(rootRect, "Top", new Vector2(0, 1), new Vector2(1, 1), new Vector2(0, -4), Vector2.zero, color);
            CreateHighlightStrip(rootRect, "Bottom", new Vector2(0, 0), new Vector2(1, 0), Vector2.zero, new Vector2(0, 4), color);
            CreateHighlightStrip(rootRect, "Left", new Vector2(0, 0), new Vector2(0, 1), Vector2.zero, new Vector2(4, 0), color);
            CreateHighlightStrip(rootRect, "Right", new Vector2(1, 0), new Vector2(1, 1), new Vector2(-4, 0), Vector2.zero, color);
            return root;
        }
        private static void CreateHighlightStrip(RectTransform parent, string name, Vector2 anchorMin, Vector2 anchorMax, Vector2 offsetMin, Vector2 offsetMax, Color color)
        {
            var strip = new GameObject(name, typeof(Image)); strip.transform.SetParent(parent, false);
            var rect = strip.GetComponent<RectTransform>(); rect.anchorMin = anchorMin; rect.anchorMax = anchorMax; rect.offsetMin = offsetMin; rect.offsetMax = offsetMax;
            var image = strip.GetComponent<Image>(); image.color = color; image.raycastTarget = false;
        }

        public void SetTrialPrompt(string text)
        {
            if (trialStage == "complete") return;
            DraftRevision++; trialWaiting = false; trialPrompt = text;
            if (trialActions != null) trialActions.gameObject.SetActive(false);
            UpdateActionButton();
            navigationSelection[uiRoot] = input.gameObject;
            if (input.interactable) input.Select();
        }
        public void ShowTrialActions(IEnumerable<TrialChoice> choices)
        {
            var actionChoices = new List<TrialChoice>(choices ?? Array.Empty<TrialChoice>());
            actionChoices.RemoveAll(choice => choice == null || choice.Action == null);
            trialActionsAvailable = actionChoices.Count > 0;
            if (trialActions == null)
            {
                var root = new GameObject("Court Actions Menu", typeof(Image)); root.transform.SetParent(uiRoot, false);
                var panel = root.GetComponent<RectTransform>(); panel.anchorMin = panel.anchorMax = new Vector2(1, 1); panel.sizeDelta = new Vector2(230, 292); panel.anchoredPosition = new Vector2(-122, -328);
                var trialActionsImage = root.GetComponent<Image>(); ApplyElevatedChrome(trialActionsImage, ModalTone, .98f, true);
                trialActions = root.transform; root.SetActive(false);
            }
            trialPrompt = null;
            var panelRect = trialActions.GetComponent<RectTransform>(); panelRect.anchorMin = panelRect.anchorMax = Vector2.zero; panelRect.pivot = Vector2.zero; panelRect.anchoredPosition = new Vector2(34, 68); panelRect.sizeDelta = new Vector2(270, 64 + actionChoices.Count * 38);
            // The menu may be rebuilt by consecutive bridge/UI clicks before Unity processes deferred destruction.
            // Remove ephemeral controls synchronously so stale actions cannot remain clickable.
            while (trialActions.childCount > 0) DestroyImmediate(trialActions.GetChild(0).gameObject);
            trialActionButtons.Clear(); actionPage = 0; actionRows = 0;
            var titleObject = new GameObject("Title", typeof(TextMeshProUGUI)); titleObject.transform.SetParent(trialActions, false); var title = titleObject.GetComponent<TextMeshProUGUI>(); title.font = DefaultFont(); title.fontSize = 13; title.color = new Color(0.83f, 0.65f, 0.34f); title.alignment = Map(TextAnchor.MiddleLeft); title.text = "COURT ACTIONS"; var titleRect = title.rectTransform; titleRect.anchorMin = new Vector2(0, 1); titleRect.anchorMax = new Vector2(1, 1); titleRect.offsetMin = new Vector2(12, -34); titleRect.offsetMax = new Vector2(-12, -8);
            var y = -54f;
            foreach (var choice in actionChoices) { trialActionButtons.Add(CreateTrialButton(trialActions, choice, y)); y -= 38f; }
            previousActions = CreateMenuButton(trialActions, "Previous", Vector2.zero, new Vector2(116, 36), new Color(0.17f, 0.34f, 0.29f));
            nextActions = CreateMenuButton(trialActions, "Next", Vector2.zero, new Vector2(116, 36), new Color(0.17f, 0.34f, 0.29f));
            foreach (var button in new[] { previousActions, nextActions })
            {
                var rect = (RectTransform)button.transform; rect.anchorMin = rect.anchorMax = new Vector2(.5f, 0);
                rect.anchoredPosition = new Vector2(button == previousActions ? -62 : 62, 24);
            }
            previousActions.onClick.AddListener(() => { actionPage--; FitActionMenu(); });
            nextActions.onClick.AddListener(() => { actionPage++; FitActionMenu(); });
            actionPageLabel = CreateTextAt(trialActions, "Page", new Vector2(1, 1), Vector2.one, new Vector2(-64, -34), new Vector2(-12, -8), TextAnchor.MiddleRight, DefaultFont(), 12);
            FitActionMenu();
            if (courtActionsButton != null) { courtActionsButton.gameObject.SetActive(actionChoices.Count > 0); courtActionsButton.interactable = actionChoices.Count > 0; }
            if (actionChoices.Count == 0) trialActions.gameObject.SetActive(false);
            UpdateActionButton();
        }

        private void ToggleCourtActions()
        {
            if (trialActions != null) { var opening = !trialActions.gameObject.activeSelf; trialActions.gameObject.SetActive(opening); if (opening) { FadeInPanel(trialActions.gameObject); CourtActionsOpened?.Invoke(); } }
        }

        private void FitActionMenu()
        {
            if (trialActions == null || previousActions == null) return;
            var rows = Mathf.Max(1, Mathf.FloorToInt((((RectTransform)uiRoot).rect.height - 184) / 44));
            if (actionRows > 0 && actionRows != rows) actionPage = actionPage * actionRows / rows;
            actionRows = rows;
            var pages = Mathf.Max(1, Mathf.CeilToInt(trialActionButtons.Count / (float)rows));
            actionPage = Mathf.Clamp(actionPage, 0, pages - 1);
            var start = actionPage * rows;
            var visible = Mathf.Min(rows, trialActionButtons.Count - start);
            ((RectTransform)trialActions).sizeDelta = new Vector2(300, 60 + visible * 44 + (pages > 1 ? 44 : 0));
            for (var index = 0; index < trialActionButtons.Count; index++)
            {
                var button = trialActionButtons[index];
                button.gameObject.SetActive(index >= start && index < start + visible);
                var rect = (RectTransform)button.transform; rect.sizeDelta = new Vector2(276, 42);
                rect.anchoredPosition = new Vector2(0, -64 - (index - start) * 44);
            }
            previousActions.gameObject.SetActive(pages > 1); nextActions.gameObject.SetActive(pages > 1);
            previousActions.interactable = actionPage > 0; nextActions.interactable = actionPage < pages - 1;
            actionPageLabel.text = pages > 1 ? $"{actionPage + 1}/{pages}" : string.Empty;
        }

        public void Present(CourtroomEvent courtroomEvent)
        {
            LastEvent = courtroomEvent;
            RefreshCameraLabel();
            speakerIdentity.text = $"{CourtroomCharacterIds.DisplayName(courtroomEvent.speakerId)}  ·  {RoleName(courtroomEvent.speakerId)}";
            history.Add($"<b>{CourtroomCharacterIds.DisplayName(courtroomEvent.speakerId)}</b>\n{courtroomEvent.text}");
            // ponytail: keep the latest 500 session entries; use paged backend history for longer hearings.
            if (history.Count > 500) history.RemoveAt(0);
            // Start at the first complete line. The full conversation remains in Case File / Hearing Transcript.
            SetScrollableText(dialogue, dialogueScroll, PlainText(courtroomEvent.text), true);
            status.text = courtroomEvent.type == CourtroomEventType.SystemNotice ? courtroomEvent.text : "Listen to the court. Your turn will be highlighted when you can respond.";
            if (courtroomEvent.type == CourtroomEventType.Verdict || courtroomEvent.type == CourtroomEventType.CourtAdjourned)
            {
                trialStage = courtroomEvent.type == CourtroomEventType.CourtAdjourned && simulation.UsesCaseDiary ? null : "complete";
                trialPrompt = null; ShowCaseOutcome(courtroomEvent.text);
            }
            UpdateActionButton();
        }

        private void UpdateActionButton()
        {
            if (trialConnectionError != null || trialLoading)
            {
                input.interactable = voice.interactable = false;
                submit.interactable = !trialLoading && retryTrial != null;
                submitLabel.text = trialLoading ? "Connecting" : "Retry";
                inputPlaceholder.text = "Connect to the hearing service to begin.";
                turnBanner.text = trialLoading ? "CONNECTING" : "HEARING UNAVAILABLE";
                status.text = trialLoading ? "Loading the saved hearing…" : trialConnectionError;
                return;
            }
            if (simulation.Scorecard != null && shownScorecard != simulation.Scorecard)
            {
                shownScorecard = simulation.Scorecard;
                var lines = new List<string> { "<b>ARGUMENT FEEDBACK</b>\nAI practice feedback; legal review pending." };
                foreach (var item in shownScorecard.items ?? Array.Empty<ScoreItem>()) lines.Add($"<b>{PlainText(item.issue)}</b>\nYour words: {PlainText(item.transcript_quote)}\n{PlainText(item.explanation)}\nSource: {PlainText(item.reference_id)}\nNext attempt: {PlainText(item.improvement)}");
                performanceSummary = string.Join("\n\n", lines);
                if (performanceText != null) SetScrollableText(performanceText, performanceScroll, performanceSummary, true);
            }
            if (openingActive)
            {
                input.interactable = false;
                submit.interactable = false;
                voice.interactable = false;
                turnBanner.text = "THE COURT IS CONVENING";
                status.text = "Please stand by for the opening of court.";
                return;
            }
            ApplyPlayerFacingState();

        }

        private void ApplyPlayerFacingState()
        {
            submitLabel.text = simulation.CanRetry ? "Retry" : trialPrompt == null ? "Submit" : trialStage == "closing" ? "Submit closing" : "Submit question";
            var complete = trialStage == "complete" || simulation.IsComplete;
            var adjourned = simulation.UsesCaseDiary && simulation.Diary?.status == "adjourned";
            if (simulation.UsesCaseDiary && !complete && simulation.CanSubmit && caseOutcomePanel != null) caseOutcomePanel.SetActive(false);
            var playerTurn = !complete && (trialSubmission != null ? !trialWaiting && !string.IsNullOrWhiteSpace(trialPrompt) : (voiceController == null ? simulation.CanSubmit : voiceController.IsPlayerTurn));
            input.interactable = playerTurn;
            submit.interactable = !complete && (playerTurn || simulation.CanRetry);
            inputBackground.color = playerTurn ? new Color(.94f, .91f, .82f, .98f) : new Color(.19f, .22f, .25f, .88f);
            inputPlaceholder.color = playerTurn ? new Color(.3f, .3f, .3f, 1f) : new Color(0.82f, 0.86f, 0.83f, 1f);
            inputPlaceholder.text = complete ? "Hearing complete. Open Case File to review your performance." : playerTurn ? "Type your response here, or use Speak." : "Open Court Actions to choose your next step.";
            submitBackground.color = submit.interactable ? new Color(0.72f, 0.53f, 0.24f, .98f) : new Color(.16f, .19f, .22f, .8f);
            if (voiceController != null) { voice.interactable = !complete && (voiceController.IsRecording || (playerTurn && voiceController.IsPlayerTurn && voiceController.IsSpeechRecognitionConfigured)); voiceLabel.text = voiceController.IsRecording ? "Stop & transcribe" : "Speak"; }
            voiceBackground.color = voice.interactable ? new Color(.08f, .32f, .38f, .98f) : new Color(.12f, .16f, .19f, .8f);
            if (complete) { input.interactable = voice.interactable = false; submit.interactable = simulation.CanRetry; turnBanner.text = "HEARING COMPLETE"; status.text = simulation.CanRetry ? "Feedback unavailable. Press Retry; your closing will not be repeated." : "Review your performance in Case File, or return to the case menu."; return; }
            if (adjourned) { input.interactable = voice.interactable = submit.interactable = false; turnBanner.text = "HEARING ADJOURNED"; status.text = "Open Case Diary to resume the hearing."; inputPlaceholder.text = status.text; return; }
            if (simulation.CanRetry) { turnBanner.text = "REQUEST FAILED"; status.text = "The court could not respond. Retry when ready."; return; }
            if (playerTurn) { turnBanner.text = "YOUR TURN"; status.text = PlayerPrompt(); return; }
            if (trialSubmission != null && trialActionsAvailable && !trialWaiting) { turnBanner.text = "YOUR TURN"; status.text = "Choose Court Actions to continue."; return; }
            turnBanner.text = "COURT SPEAKING"; status.text = "Listen carefully. Your response will unlock when the court finishes.";
        }

        private void CreateOpeningOverlay()
        {
            openingOverlay = new GameObject("Courtroom Opening", typeof(Image));
            openingOverlay.transform.SetParent(uiRoot, false);
            var rect = openingOverlay.GetComponent<RectTransform>();
            rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one; rect.offsetMin = rect.offsetMax = Vector2.zero;
            openingFade = openingOverlay.GetComponent<Image>(); openingFade.raycastTarget = false;
            openingTitle = CreateText(openingOverlay.transform, "Opening Title", new Vector2(90, 230), new Vector2(-90, -230), TextAnchor.MiddleCenter, DefaultFont(), 30);
            openingTitle.raycastTarget = false;
            letterboxTop = LetterboxBar("Letterbox Top", new Vector2(0f, 1f), Vector2.one);
            letterboxBottom = LetterboxBar("Letterbox Bottom", Vector2.zero, new Vector2(1f, 0f));
            // Lower-left caption card: gold heading, ivory detail; CourtroomUrduLabels appends the Urdu under each line.
            openingCaption = new GameObject("Opening Caption", typeof(Image));
            openingCaption.transform.SetParent(openingOverlay.transform, false);
            var card = openingCaption.GetComponent<RectTransform>(); card.anchorMin = card.anchorMax = new Vector2(0f, 0f); card.pivot = new Vector2(0f, 0f);
            card.anchoredPosition = new Vector2(40f, 0f); card.sizeDelta = new Vector2(500f, 112f);
            card.anchorMin = card.anchorMax = new Vector2(0f, .125f); // sits just above the bottom letterbox bar
            var cardImage = openingCaption.GetComponent<Image>(); cardImage.color = new Color(.03f, .035f, .045f, .72f); cardImage.raycastTarget = false;
            var rule = new GameObject("Gold Rule", typeof(Image)).GetComponent<Image>(); rule.transform.SetParent(openingCaption.transform, false); rule.color = new Color(0.83f, 0.65f, 0.34f); rule.raycastTarget = false;
            var ruleRect = rule.rectTransform; ruleRect.anchorMin = Vector2.zero; ruleRect.anchorMax = new Vector2(0f, 1f); ruleRect.sizeDelta = new Vector2(4f, 0f); ruleRect.anchoredPosition = new Vector2(2f, 0f);
            captionHeading = CreateTextAt(openingCaption.transform, "Caption Heading", new Vector2(0f, .5f), Vector2.one, new Vector2(20f, -2f), new Vector2(-14f, -6f), TextAnchor.LowerLeft, DefaultFont(), 20);
            captionHeading.color = new Color(0.83f, 0.65f, 0.34f); captionHeading.fontStyle = FontStyles.Bold; captionHeading.raycastTarget = false;
            captionDetail = CreateTextAt(openingCaption.transform, "Caption Detail", Vector2.zero, new Vector2(1f, .5f), new Vector2(20f, 6f), new Vector2(-14f, -4f), TextAnchor.UpperLeft, DefaultFont(), 13);
            captionDetail.color = new Color(.90f, .88f, .82f); captionDetail.raycastTarget = false;
            openingCaption.SetActive(false);
            // Skip: bottom-right, just above the letterbox bar (Space / Enter / Esc do the same).
            skipOpeningButton = CreateMenuButton(openingOverlay.transform, "SKIP INTRO", Vector2.zero, new Vector2(160f, 50f), new Color(.10f, .12f, .15f, .9f));
            var skipRect = skipOpeningButton.GetComponent<RectTransform>(); skipRect.anchorMin = skipRect.anchorMax = new Vector2(1f, .125f); skipRect.pivot = new Vector2(1f, 0f); skipRect.anchoredPosition = new Vector2(-40f, 8f);
            skipOpeningButton.onClick.AddListener(() => OpeningSkipRequested?.Invoke());
            skipOpeningButton.gameObject.SetActive(false);
        }

        private RectTransform LetterboxBar(string name, Vector2 anchorMin, Vector2 anchorMax)
        {
            var bar = new GameObject(name, typeof(Image)).GetComponent<Image>(); bar.transform.SetParent(openingOverlay.transform, false);
            bar.color = Color.black; bar.raycastTarget = false;
            var rect = bar.rectTransform; rect.anchorMin = anchorMin; rect.anchorMax = anchorMax; rect.offsetMin = rect.offsetMax = Vector2.zero;
            return rect;
        }

        private static TMP_Text CreateText(Transform parent, string name, Vector2 min, Vector2 max, TextAnchor alignment, TMP_FontAsset font, int size)
        {
            var result = new GameObject(name, typeof(TextMeshProUGUI)).GetComponent<TextMeshProUGUI>(); result.transform.SetParent(parent, false); result.font = font; result.fontSize = size; result.color = Color.white; result.alignment = Map(alignment); result.textWrappingMode = TextWrappingModes.Normal; result.overflowMode = TextOverflowModes.Overflow;
            var rect = result.rectTransform; rect.anchorMin = new Vector2(0, 0); rect.anchorMax = new Vector2(1, 1); rect.offsetMin = min; rect.offsetMax = max; return result;
        }
        private static TMP_Text CreateTextAt(Transform parent, string name, Vector2 anchorMin, Vector2 anchorMax, Vector2 offsetMin, Vector2 offsetMax, TextAnchor alignment, TMP_FontAsset font, int size)
        {
            var result = new GameObject(name, typeof(TextMeshProUGUI)).GetComponent<TextMeshProUGUI>(); result.transform.SetParent(parent, false); result.font = font; result.fontSize = size; result.color = Color.white; result.alignment = Map(alignment); result.textWrappingMode = TextWrappingModes.Normal; result.overflowMode = TextOverflowModes.Overflow;
            var rect = result.rectTransform; rect.anchorMin = anchorMin; rect.anchorMax = anchorMax; rect.offsetMin = offsetMin; rect.offsetMax = offsetMax; return result;
        }
        private static TMP_Text CreateScrollableTextAt(Transform parent, string name, Vector2 anchorMin, Vector2 anchorMax, Vector2 offsetMin, Vector2 offsetMax, TextAnchor alignment, TMP_FontAsset font, int size, out ScrollRect scroll)
        {
            var viewport = new GameObject(name + " Viewport", typeof(Image), typeof(RectMask2D), typeof(ScrollRect)); viewport.transform.SetParent(parent, false);
            var viewportRect = viewport.GetComponent<RectTransform>(); viewportRect.anchorMin = anchorMin; viewportRect.anchorMax = anchorMax; viewportRect.offsetMin = offsetMin; viewportRect.offsetMax = offsetMax;
            viewport.GetComponent<Image>().color = Color.clear;
            var content = CreateText(viewport.transform, name, Vector2.zero, Vector2.zero, alignment, font, size); var contentRect = content.rectTransform; contentRect.anchorMin = new Vector2(0, 1); contentRect.anchorMax = new Vector2(1, 1); contentRect.pivot = new Vector2(.5f, 1); contentRect.sizeDelta = new Vector2(-18, 1); contentRect.anchoredPosition = new Vector2(-9, 0);
            scroll = viewport.GetComponent<ScrollRect>(); scroll.viewport = viewportRect; scroll.content = contentRect; scroll.horizontal = false; scroll.vertical = true; scroll.movementType = ScrollRect.MovementType.Clamped;
            var bar = new GameObject("Scrollbar", typeof(Image), typeof(Scrollbar)); bar.transform.SetParent(viewport.transform, false);
            var barRect = bar.GetComponent<RectTransform>(); barRect.anchorMin = new Vector2(1, 0); barRect.anchorMax = Vector2.one; barRect.offsetMin = new Vector2(-12, 0); barRect.offsetMax = Vector2.zero;
            bar.GetComponent<Image>().color = new Color(0.07f, 0.10f, 0.09f);
            var handle = new GameObject("Handle", typeof(Image)).GetComponent<Image>(); handle.transform.SetParent(bar.transform, false); handle.color = new Color(0.55f, 0.62f, 0.57f); handle.rectTransform.offsetMin = handle.rectTransform.offsetMax = Vector2.zero;
            var scrollbar = bar.GetComponent<Scrollbar>(); scrollbar.handleRect = handle.rectTransform; scrollbar.targetGraphic = handle; scrollbar.direction = Scrollbar.Direction.BottomToTop;
            scroll.verticalScrollbar = scrollbar; scroll.verticalScrollbarVisibility = ScrollRect.ScrollbarVisibility.AutoHide;
            return content;
        }
        private static void SetScrollableText(TMP_Text text, ScrollRect scroll, string value, bool showStart)
        {
            text.text = UrduTextTmp.ForTarget(text, value); Canvas.ForceUpdateCanvases(); text.rectTransform.sizeDelta = new Vector2(text.rectTransform.sizeDelta.x, Mathf.Max(text.preferredHeight, scroll.viewport.rect.height)); Canvas.ForceUpdateCanvases(); scroll.verticalNormalizedPosition = showStart ? 1 : 0;
        }
        private TMP_InputField CreateInput(Transform parent, TMP_FontAsset font)
        {
            var root = new GameObject("Student Input", typeof(Image), typeof(TMP_InputField)); root.transform.SetParent(parent, false); var rect = root.GetComponent<RectTransform>(); rect.anchorMin = new Vector2(0, 0); rect.anchorMax = new Vector2(1, 0); rect.offsetMin = new Vector2(34, 22); rect.offsetMax = new Vector2(-238, 76); inputBackground = root.GetComponent<Image>(); inputBackground.color = new Color(.91f, .89f, .82f, .95f); ApplyButtonChrome(inputBackground);
            var text = CreateText(root.transform, "Text", new Vector2(12, 4), new Vector2(-12, -4), TextAnchor.MiddleLeft, font, 17); text.color = Color.black;
            var placeholder = CreateText(root.transform, "Placeholder", new Vector2(12, 4), new Vector2(-12, -4), TextAnchor.MiddleLeft, font, 17); placeholder.text = "Type your response, or use Speak when YOUR TURN appears."; placeholder.color = new Color(.20f, .30f, .26f, .8f); inputPlaceholder = placeholder;
            var input = root.GetComponent<TMP_InputField>(); input.targetGraphic = root.GetComponent<Image>(); input.textComponent = text; input.placeholder = placeholder; input.lineType = TMP_InputField.LineType.MultiLineNewline; input.onValueChanged.AddListener(_ => DraftRevision++); return input;
        }
        private Button CreateButton(Transform parent, TMP_FontAsset font)
        {
            var root = new GameObject("Submit", typeof(Image), typeof(Button)); root.transform.SetParent(parent, false); var rect = root.GetComponent<RectTransform>(); rect.anchorMin = new Vector2(1, 0); rect.anchorMax = new Vector2(1, 0); rect.offsetMin = new Vector2(-222, 20); rect.offsetMax = new Vector2(-118, 66); submitBackground = root.GetComponent<Image>(); submitBackground.color = new Color(0.72f, 0.53f, 0.24f); ApplyButtonChrome(submitBackground); AddTopHighlight(submitBackground.transform);
            submitLabel = CreateText(root.transform, "Label", new Vector2(24, 0), Vector2.zero, TextAnchor.MiddleCenter, font, 17); submitLabel.text = "Submit"; AddButtonIcon(root.transform, "check", CheckIcon, new Color(1f, 1f, 1f, .85f)); var button = root.GetComponent<Button>(); button.targetGraphic = root.GetComponent<Image>(); AddHoverPulse(button); return button;
        }
        private Button CreateVoiceButton(Transform parent, TMP_FontAsset font)
        {
            var root = new GameObject("Voice", typeof(Image), typeof(Button)); root.transform.SetParent(parent, false); var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(1, 0); rect.offsetMin = new Vector2(-108, 20); rect.offsetMax = new Vector2(-10, 66); voiceBackground = root.GetComponent<Image>(); voiceBackground.color = new Color(.12f, .30f, .36f); ApplyButtonChrome(voiceBackground); AddTopHighlight(voiceBackground.transform); voiceLabel = CreateText(root.transform, "Label", new Vector2(24, 0), Vector2.zero, TextAnchor.MiddleCenter, font, 15); voiceLabel.text = "Speak"; AddButtonIcon(root.transform, "mic", MicIcon, new Color(1f, 1f, 1f, .85f)); var button = root.GetComponent<Button>(); button.targetGraphic = root.GetComponent<Image>(); AddHoverPulse(button); return button;
        }
        private Button CreateTrialButton(Transform parent, TrialChoice choice, float y)
        {
            var root = new GameObject(choice.Label, typeof(Image), typeof(Button)); root.transform.SetParent(parent, false);
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(.5f, 1); rect.sizeDelta = new Vector2(214, 36); rect.anchoredPosition = new Vector2(0, y);
            var action = choice.Action == null ? string.Empty : choice.Action.type;
            var background = root.GetComponent<Image>(); background.color = action == "ASK_QUESTION" ? new Color(0.54f, 0.38f, 0.09f, .98f) : action == "END_EXAMINATION" ? new Color(.08f, .13f, .17f, .98f) : new Color(.08f, .28f, .35f, .98f); ApplyButtonChrome(background); AddTopHighlight(background.transform);
            var label = CreateText(root.transform, "Label", new Vector2(10, 3), new Vector2(-10, -3), TextAnchor.MiddleCenter, DefaultFont(), 12); label.text = action == "ASK_QUESTION" ? "ASK QUESTION" : action == "OBJECTION_MENU" ? "RAISE OBJECTION" : action == "END_EXAMINATION" ? "CONCLUDE EXAMINATION" : choice.Label;
            var button = root.GetComponent<Button>(); button.targetGraphic = background; var colors = button.colors; colors.highlightedColor = new Color(0.83f, 0.65f, 0.34f); colors.pressedColor = new Color(.48f, .32f, .10f); colors.disabledColor = new Color(.12f, .15f, .17f, .65f); button.colors = colors; button.onClick.AddListener(() => SendTrialChoice(choice)); AddHoverPulse(button); return button;
        }
        private GameObject CreateEvidenceViewer()
        {
            var root = new GameObject("Evidence Viewer", typeof(Image)); root.transform.SetParent(uiRoot, false);
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.sizeDelta = new Vector2(620, 300); rect.anchoredPosition = Vector2.zero;
            var evidenceViewerImage = root.GetComponent<Image>(); ApplyElevatedChrome(evidenceViewerImage, ModalTone, .96f, true);
            evidenceText = CreateScrollableTextAt(root.transform, "Content", Vector2.zero, Vector2.one, new Vector2(28, 52), new Vector2(-28, -28), TextAnchor.UpperLeft, DefaultFont(), 18, out evidenceScroll);
            var close = new GameObject("Close", typeof(Image), typeof(Button)); close.transform.SetParent(root.transform, false); var closeRect = close.GetComponent<RectTransform>(); closeRect.anchorMin = closeRect.anchorMax = new Vector2(1, 1); closeRect.sizeDelta = new Vector2(100, 34); closeRect.anchoredPosition = new Vector2(-64, -24); var evidenceCloseImage = close.GetComponent<Image>(); evidenceCloseImage.color = new Color(0.72f, 0.53f, 0.24f); ApplyButtonChrome(evidenceCloseImage);
            var label = CreateText(close.transform, "Label", Vector2.zero, Vector2.zero, TextAnchor.MiddleCenter, DefaultFont(), 14); label.text = "Close"; var button = close.GetComponent<Button>(); button.targetGraphic = close.GetComponent<Image>(); button.onClick.AddListener(() => root.SetActive(false)); AddHoverPulse(button);
            root.SetActive(false); return root;
        }
        private void SendTrialChoice(TrialChoice choice)
        {
            var controller = FindFirstObjectByType<CourtroomTrialController>();
            if (controller == null) { SetTrialStatus("Trial controls are not ready."); return; }
            controller.Choose(choice.Action);
        }
        private Button CreateUtilityButton(string label, Vector2 position)
        {
            var root = new GameObject(label, typeof(Image), typeof(Button)); root.transform.SetParent(uiRoot, false);
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(1, 1); rect.sizeDelta = new Vector2(188, 34); rect.anchoredPosition = position;
            var utilityImage = root.GetComponent<Image>(); utilityImage.color = new Color(.08f, .16f, .21f, .95f); ApplyButtonChrome(utilityImage); AddTopHighlight(utilityImage.transform);
            var text = CreateText(root.transform, "Label", new Vector2(22, 0), Vector2.zero, TextAnchor.MiddleCenter, DefaultFont(), 12); text.text = label; text.color = new Color(0.93f, 0.91f, 0.86f);
            var iconColor = new Color(0.93f, 0.91f, 0.86f, .85f);
            switch (label)
            {
                case "Court Actions": AddButtonIcon(root.transform, "list", ListIcon, iconColor); break;
                case "Camera": AddButtonIcon(root.transform, "camera", CameraIcon, iconColor); break;
                case "Case File": AddButtonIcon(root.transform, "folder", FolderIcon, iconColor); break;
                case "Exit Case": AddButtonIcon(root.transform, "exit", ExitIcon, iconColor); break;
                case "Settings": AddButtonIcon(root.transform, "settings", SettingsIcon, iconColor); break;
            }
            var button = root.GetComponent<Button>(); button.targetGraphic = root.GetComponent<Image>(); AddHoverPulse(button); return button;
        }

        private Button CreateMenuButton(Transform parent, string label, Vector2 position, Vector2 size, Color color)
        {
            var root = new GameObject(label, typeof(Image), typeof(Button)); root.transform.SetParent(parent, false);
            if (label == "Settings") root.name = "Home Settings";
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.sizeDelta = size; rect.anchoredPosition = position;
            var image = root.GetComponent<Image>(); image.color = color; ApplyButtonChrome(image); AddTopHighlight(image.transform);
            var text = CreateText(root.transform, "Label", Vector2.zero, Vector2.zero, TextAnchor.MiddleCenter, DefaultFont(), 14); text.text = label.ToUpperInvariant();
            var button = root.GetComponent<Button>(); button.targetGraphic = image; AddHoverPulse(button); return button;
        }

        private void CreateVolumeSlider(Transform parent, string name, float y, float value, UnityEngine.Events.UnityAction<float> changed)
        {
            var root = new GameObject(name, typeof(Image), typeof(Slider)); root.transform.SetParent(parent, false); var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(1, 1); rect.sizeDelta = new Vector2(156, 18); rect.anchoredPosition = new Vector2(-132, y); root.GetComponent<Image>().color = new Color(.07f, .12f, .10f, .8f);
            var slider = root.GetComponent<Slider>(); slider.minValue = 0; slider.maxValue = 1; slider.value = value; slider.onValueChanged.AddListener(changed); slider.targetGraphic = root.GetComponent<Image>();
            var label = CreateTextAt(root.transform, "Label", Vector2.zero, new Vector2(0, 1), new Vector2(-116, 0), new Vector2(-8, 0), TextAnchor.MiddleRight, DefaultFont(), 12); label.text = name.Replace(" volume", ""); label.raycastTarget = false;
            var fill = new GameObject("Fill", typeof(Image)).GetComponent<Image>(); fill.transform.SetParent(root.transform, false); fill.rectTransform.anchorMin = Vector2.zero; fill.rectTransform.anchorMax = new Vector2(value, 1); fill.rectTransform.offsetMin = fill.rectTransform.offsetMax = Vector2.zero; fill.color = new Color(0.18f, 0.35f, 0.31f); slider.fillRect = fill.rectTransform;
            var handle = new GameObject("Handle", typeof(Image)).GetComponent<Image>(); handle.transform.SetParent(root.transform, false); handle.color = new Color(0.83f, 0.65f, 0.34f); handle.rectTransform.sizeDelta = new Vector2(10, 4); slider.handleRect = handle.rectTransform; slider.targetGraphic = handle;
            var valueLabel = CreateTextAt(root.transform, "Value", new Vector2(1, 0), Vector2.one, new Vector2(10, 0), new Vector2(46, 0), TextAnchor.MiddleRight, DefaultFont(), 12); valueLabel.raycastTarget = false;
            Action<float> showValue = current => valueLabel.text = name == "Subtitle size" ? Mathf.RoundToInt(Mathf.Lerp(14, 24, current)).ToString() : name == "Interface scale" ? Mathf.RoundToInt(Mathf.Lerp(100, 125, current)) + "%" : Mathf.RoundToInt(current * 100) + "%";
            showValue(value); slider.onValueChanged.AddListener(current => showValue(current));

        }
        private void CreateReduceMotionToggle(Transform parent, float y)
        {
            var root = new GameObject("Reduce Motion", typeof(Image), typeof(Button)); root.transform.SetParent(parent, false);
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(1, 1); rect.sizeDelta = new Vector2(156, 22); rect.anchoredPosition = new Vector2(-132, y);
            var image = root.GetComponent<Image>(); image.color = new Color(.07f, .12f, .10f, .8f); ApplyButtonChrome(image);
            var label = CreateTextAt(root.transform, "Label", Vector2.zero, new Vector2(0, 1), new Vector2(-116, 0), new Vector2(-8, 0), TextAnchor.MiddleRight, DefaultFont(), 12); label.text = "Reduce motion"; label.raycastTarget = false;
            var valueLabel = CreateTextAt(root.transform, "Value", new Vector2(1, 0), Vector2.one, new Vector2(10, 0), new Vector2(46, 0), TextAnchor.MiddleRight, DefaultFont(), 12); valueLabel.raycastTarget = false;
            Action<bool> showValue = enabled => valueLabel.text = enabled ? "ON" : "OFF";
            showValue(UiMotion.ReduceMotion);
            var button = root.GetComponent<Button>(); button.targetGraphic = image;
            button.onClick.AddListener(() => { UiMotion.ReduceMotion = !UiMotion.ReduceMotion; showValue(UiMotion.ReduceMotion); });
            AddHoverPulse(button);
        }
        private const string DifficultyPrefsKey = "NizamEQanoon.Difficulty";
        public static string SelectedDifficulty => PlayerPrefs.GetString(DifficultyPrefsKey, "medium");
        private void CreateDifficultyCycler(Transform parent, float y)
        {
            // Read on the next new hearing (CourtroomTrialController.Create), not retroactively - a
            // resumed session already has its difficulty fixed server-side in TrialState.
            var root = new GameObject("Difficulty", typeof(Image), typeof(Button)); root.transform.SetParent(parent, false);
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(1, 1); rect.sizeDelta = new Vector2(156, 22); rect.anchoredPosition = new Vector2(-132, y);
            var image = root.GetComponent<Image>(); image.color = new Color(.07f, .12f, .10f, .8f); ApplyButtonChrome(image);
            var label = CreateTextAt(root.transform, "Label", Vector2.zero, new Vector2(0, 1), new Vector2(-116, 0), new Vector2(-8, 0), TextAnchor.MiddleRight, DefaultFont(), 12); label.text = "Difficulty (next hearing)"; label.raycastTarget = false;
            var valueLabel = CreateTextAt(root.transform, "Value", new Vector2(1, 0), Vector2.one, new Vector2(10, 0), new Vector2(46, 0), TextAnchor.MiddleRight, DefaultFont(), 12); valueLabel.raycastTarget = false;
            Action<string> showValue = current => valueLabel.text = current.ToUpperInvariant();
            showValue(SelectedDifficulty);
            var button = root.GetComponent<Button>(); button.targetGraphic = image;
            button.onClick.AddListener(() =>
            {
                var next = SelectedDifficulty switch { "low" => "medium", "medium" => "hard", _ => "low" };
                PlayerPrefs.SetString(DifficultyPrefsKey, next); PlayerPrefs.Save();
                showValue(next);
            });
            AddHoverPulse(button);
        }
        private static string RoleName(string speakerId)
        {
            return speakerId == CourtroomCharacterIds.Judge ? "Presiding Judge" : speakerId == CourtroomCharacterIds.Witness ? "Witness" : speakerId == CourtroomCharacterIds.Prosecution ? "State Counsel" : speakerId == CourtroomCharacterIds.Defence ? "Defence Counsel" : "Court";
        }

        private static string Humanize(string value)
        {
            if (string.IsNullOrWhiteSpace(value)) return string.Empty;
            if (value == "Review an item of evidence") return "Review evidence";
            if (value == "Present an exhibit") return "Present an exhibit";
            if (value == "Examine Sana Tariq") return "Examine Sana Tariq";
            if (value == "Deliver a closing submission") return "Deliver closing submission";
            return value.Replace("_", " ");
        }

        private string PlayerPrompt()
        {
            if (trialSubmission != null) return trialPrompt ?? "Select a court action. Questions and a closing can be typed or spoken after you select them.";
            var counsel = simulation.UsesCaseDiary ? simulation.Diary?.NextCounselName : null;
            var instruction = simulation.CurrentStage == "opening" ? "Make your opening submission: name the appeal ground and supporting record fact." : "Respond to the court's latest question using the dialogue above.";
            return string.IsNullOrWhiteSpace(counsel) ? instruction : counsel + ", " + instruction;
        }
    }
}
