using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.TextCore.LowLevel;
using UnityEngine.UI;

namespace NizamEQanoon.Unity
{
    // The courtroom's visual vocabulary, from docs/12-design-system (D-413). The dark room of the stamp-paper palette:
    // a green-biased ground instead of navy, brass as the accent, oxide only for what goes against the player. Spectral
    // carries what the court says (dialogue, the story, the judgment, the record); Karla carries the controls. Both are
    // OFL fonts the Flutter app already ships (apps/mobile/assets/fonts), copied to Resources/Fonts with their licences;
    // Spectral SemiBold and the two Karla weights are the same families' own cuts.
    public static class CourtroomStyle
    {
        private static Color Hex(int r, int g, int b, float a = 1f) => new Color(r / 255f, g / 255f, b / 255f, a);

        public static readonly Color Ground = Hex(0x12, 0x19, 0x16), Surface = Hex(0x1A, 0x23, 0x20), Raised = Hex(0x23, 0x2E, 0x2A),
            Ink = Hex(0xED, 0xE8, 0xDC), Ink2 = Hex(0xB6, 0xB4, 0xAA), Ink3 = Hex(0x8E, 0x95, 0x8E),
            Brass = Hex(0xD4, 0xA5, 0x57), BrassDeep = Hex(0xB8, 0x87, 0x3C), Pine = Hex(0x17, 0x35, 0x2E), PineLift = Hex(0x24, 0x4C, 0x41),
            Oxide = Hex(0xE0, 0x89, 0x7B);

        // ---- type ---------------------------------------------------------------------------------------------------
        private static readonly Dictionary<string, TMP_FontAsset> fonts = new Dictionary<string, TMP_FontAsset>();
        private static bool weightsLinked;

        /// <summary>Karla, for labels, buttons and every control.</summary>
        public static TMP_FontAsset Sans { get { LinkWeights(); return Load("Karla-Regular"); } }
        public static TMP_FontAsset SansBold => Load("Karla-Bold");
        /// <summary>Spectral, for what the court says and the record it says it from.</summary>
        public static TMP_FontAsset Serif { get { LinkWeights(); return Load("Spectral-Regular"); } }
        public static TMP_FontAsset SerifStrong => Load("Spectral-SemiBold");

        // A run set in bold uses the family's own bold cut, not TextMeshPro's thickened outline.
        private static void LinkWeights()
        {
            if (weightsLinked) return;
            weightsLinked = true;
            Link(Load("Karla-Regular"), Load("Karla-Bold"));
            Link(Load("Spectral-Regular"), Load("Spectral-SemiBold"));
        }
        private static void Link(TMP_FontAsset regular, TMP_FontAsset bold)
        {
            if (regular == null || bold == null || regular.fontWeightTable == null || regular.fontWeightTable.Length < 8) return;
            regular.fontWeightTable[7].regularTypeface = bold;
        }

        // A dynamic SDF asset made at run time from the bundled font file; every glyph the font lacks falls back to
        // TextMeshPro's default and to the Naskh face the Urdu labels already use. A missing file gives null, and the
        // caller keeps TextMeshPro's default, so a stripped build still reads.
        private static TMP_FontAsset Load(string name)
        {
            if (fonts.TryGetValue(name, out var cached)) return cached;
            TMP_FontAsset asset = null;
            var font = Resources.Load<Font>("Fonts/" + name);
            if (font != null)
            {
                asset = TMP_FontAsset.CreateFontAsset(font, 90, 9, GlyphRenderMode.SDFAA, 1024, 1024, AtlasPopulationMode.Dynamic, true);
                if (asset != null)
                {
                    asset.name = name;
                    TMP_FontAsset fallback = null;
                    try { fallback = TMP_Settings.defaultFontAsset; } catch { fallback = null; }
                    var naskh = Resources.Load<TMP_FontAsset>("Fonts & Materials/NotoNaskhArabic SDF");
                    asset.fallbackFontAssetTable = new List<TMP_FontAsset>();
                    if (fallback != null) asset.fallbackFontAssetTable.Add(fallback);
                    if (naskh != null) asset.fallbackFontAssetTable.Add(naskh);
                }
            }
            fonts[name] = asset;
            return asset;
        }

        // ---- materials ----------------------------------------------------------------------------------------------
        // Rounded sprites drawn once from a signed distance. A surface sprite is the shape; its "sheen" overlay is the
        // light on it: a one-pixel inner highlight along the top edge fading over the top band, a soft shade along the
        // foot, and a hairline rim that separates the control from the room behind it. Sliced, the bands stay at the
        // edges at any size, so a 36 px button and a 600 px panel are lit alike.
        private static readonly Dictionary<string, Sprite> sprites = new Dictionary<string, Sprite>();

        public static Sprite Sheen(float radius, float highlight, float shade, float rim) => Draw($"sheen{radius}/{highlight}/{shade}/{rim}", radius, (inside, edge, fromTop, fromBottom) =>
        {
            if (inside <= 0f) return new Color(0, 0, 0, 0);
            var top = fromTop < 1.5f ? highlight * 1.8f : Mathf.Lerp(highlight, 0f, Mathf.Clamp01((fromTop - 1.5f) / radius));
            var foot = Mathf.Lerp(shade, 0f, Mathf.Clamp01(fromBottom / radius));
            var ring = edge < 1.25f ? rim : 0f;
            // Light on top of shade: white where the top band or rim is brighter, black where the foot is darker.
            var white = Mathf.Max(top, ring);
            return white >= foot ? new Color(1, 1, 1, white * inside) : new Color(0, 0, 0, foot * inside);
        });

        /// <summary>A rounded outline, for a control's hover and focus rim.</summary>
        public static Sprite Ring(float radius, float width) => Draw($"ring{radius}/{width}", radius, (inside, edge, fromTop, fromBottom) =>
            new Color(1, 1, 1, inside * Mathf.Clamp01(width + .5f - edge)));

        private delegate Color Shade(float inside, float edge, float fromTop, float fromBottom);
        private static Sprite Draw(string key, float radius, Shade shade)
        {
            if (sprites.TryGetValue(key, out var existing)) return existing;
            const int size = 128;
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, false) { filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
            var pixels = new Color[size * size]; var half = size / 2f;
            for (var y = 0; y < size; y++)
                for (var x = 0; x < size; x++)
                {
                    var px = x + .5f - half; var py = y + .5f - half;
                    var dx = Mathf.Abs(px) - (half - radius); var dy = Mathf.Abs(py) - (half - radius);
                    var distance = Mathf.Sqrt(Mathf.Max(dx, 0f) * Mathf.Max(dx, 0f) + Mathf.Max(dy, 0f) * Mathf.Max(dy, 0f)) + Mathf.Min(Mathf.Max(dx, dy), 0f) - radius;
                    var inside = Mathf.Clamp01(.5f - distance);
                    pixels[y * size + x] = shade(inside, -distance, size - (y + .5f), y + .5f);
                }
            texture.SetPixels(pixels); texture.Apply();
            var sprite = Sprite.Create(texture, new Rect(0, 0, size, size), new Vector2(.5f, .5f), 100f, 0, SpriteMeshType.FullRect, new Vector4(radius, radius, radius, radius));
            sprites[key] = sprite;
            return sprite;
        }

        /// <summary>Lay the light on a control or panel surface: a sheen child drawn under its text, once.</summary>
        public static void AddSheen(Image surface, bool control)
        {
            if (surface == null || surface.transform.Find("Sheen") != null) return;
            var sheen = new GameObject("Sheen", typeof(Image)).GetComponent<Image>(); sheen.transform.SetParent(surface.transform, false);
            sheen.sprite = control ? Sheen(14f, .13f, .16f, .07f) : Sheen(20f, .05f, .10f, .08f);
            sheen.type = Image.Type.Sliced; sheen.raycastTarget = false; sheen.color = Color.white;
            var rect = sheen.rectTransform; rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one; rect.offsetMin = rect.offsetMax = Vector2.zero;
            sheen.transform.SetAsFirstSibling();
        }

        /// <summary>A shadow tinted with the control's own hue rather than grey.</summary>
        public static void AddTintedShadow(Graphic graphic, float distance = 3f)
        {
            if (graphic == null || graphic.GetComponent<Shadow>() != null) return;
            var hue = graphic.color; Color.RGBToHSV(hue, out var h, out var s, out var v);
            var shadow = graphic.gameObject.AddComponent<Shadow>();
            var tint = Color.HSVToRGB(h, Mathf.Clamp01(s * 1.1f), Mathf.Clamp01(v * .28f));
            shadow.effectColor = new Color(tint.r, tint.g, tint.b, .6f); shadow.effectDistance = new Vector2(0f, -distance); shadow.useGraphicAlpha = true;
        }
    }

    // How a control answers the hand (D-413): it lifts a little under the pointer and a brass rim draws round it, it sinks
    // to 0.97 when pressed, and it springs back. Reduced motion keeps the rim and drops the movement. Every button the
    // presentation makes gets one, in place of the old hover pulse.
    public sealed class ButtonFeel : MonoBehaviour, IPointerEnterHandler, IPointerExitHandler, IPointerDownHandler, IPointerUpHandler, ISelectHandler, IDeselectHandler
    {
        private const float Stiffness = 520f, DampingRatio = .82f;
        private Button button; private Image rim;
        private bool hover, down, selected;
        private float scale = 1f, velocity, rimAlpha;

        public static ButtonFeel Attach(Button button, Color accent)
        {
            if (button == null) return null;
            if (!button.TryGetComponent<ButtonFeel>(out var feel)) feel = button.gameObject.AddComponent<ButtonFeel>();
            feel.button = button;
            if (feel.rim == null)
            {
                feel.rim = new GameObject("Rim", typeof(Image)).GetComponent<Image>(); feel.rim.transform.SetParent(button.transform, false);
                feel.rim.sprite = CourtroomStyle.Ring(14f, 1.5f); feel.rim.type = Image.Type.Sliced; feel.rim.raycastTarget = false;
                var rect = feel.rim.rectTransform; rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one; rect.offsetMin = new Vector2(-1, -1); rect.offsetMax = new Vector2(1, 1);
            }
            feel.rim.color = new Color(accent.r, accent.g, accent.b, 0f);
            if (button.transition == Selectable.Transition.ColorTint)
            {
                var colors = button.colors;
                colors.normalColor = Color.white; colors.highlightedColor = new Color(1.14f, 1.12f, 1.08f); colors.selectedColor = new Color(1.07f, 1.06f, 1.04f);
                colors.pressedColor = new Color(.86f, .86f, .86f); colors.disabledColor = new Color(.55f, .55f, .55f, .55f); colors.fadeDuration = .09f; colors.colorMultiplier = 1f;
                button.colors = colors;
            }
            return feel;
        }

        public void OnPointerEnter(PointerEventData eventData) => hover = true;
        public void OnPointerExit(PointerEventData eventData) { hover = false; down = false; }
        public void OnPointerDown(PointerEventData eventData) => down = true;
        public void OnPointerUp(PointerEventData eventData) => down = false;
        public void OnSelect(BaseEventData eventData) => selected = true;
        public void OnDeselect(BaseEventData eventData) => selected = false;
        private void OnDisable() { hover = down = selected = false; scale = 1f; velocity = 0f; rimAlpha = 0f; transform.localScale = Vector3.one; if (rim != null) rim.color = new Color(rim.color.r, rim.color.g, rim.color.b, 0f); }

        private void Update()
        {
            if (button == null) return;
            var live = button.interactable;
            var dt = Mathf.Min(Time.unscaledDeltaTime, 1f / 30f);
            var wantRim = live && (hover || selected) ? (down ? .9f : .7f) : 0f;
            rimAlpha = Mathf.MoveTowards(rimAlpha, wantRim, dt * 6f);
            if (rim != null && !Mathf.Approximately(rim.color.a, rimAlpha)) rim.color = new Color(rim.color.r, rim.color.g, rim.color.b, rimAlpha);
            var target = !live ? 1f : down ? .97f : hover ? 1.02f : 1f;
            if (UiMotion.ReduceMotion) { scale = 1f; velocity = 0f; }
            else
            {
                // A damped spring, as the design system's motion asks for (never ease-in-out).
                var force = -Stiffness * (scale - target) - 2f * DampingRatio * Mathf.Sqrt(Stiffness) * velocity;
                velocity += force * dt; scale += velocity * dt;
                if (Mathf.Abs(scale - target) < .0005f && Mathf.Abs(velocity) < .001f) { scale = target; velocity = 0f; }
            }
            if (!Mathf.Approximately(transform.localScale.x, scale)) transform.localScale = new Vector3(scale, scale, 1f);
        }
    }
}
