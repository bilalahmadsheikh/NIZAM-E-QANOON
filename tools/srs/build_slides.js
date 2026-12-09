// Nizam-e-Qanoon, Presentation II (Specification & Design), in the theme of Presentation I
// (docs/Nizam_e_Qanoon_fyp0_final.pptx: pine, parchment and brass; Georgia headings, Aptos body; 13.33 x 7.5 in).
// Figures are those of SRS v2.0 and the decision log. Speaker notes on every slide carry the script and timing.
//   npm install pptxgenjs react-icons react react-dom sharp     (in any folder; run with NODE_PATH pointing at it)
//   APPLY_THEME=<pptx skill>/scripts/apply_theme.js node tools/srs/build_slides.js docs/srs/Nizam-e-Qanoon-Presentation-II.pptx
//   python tools/srs/animate_slides.py docs/srs/Nizam-e-Qanoon-Presentation-II.pptx     (adds the entrance animations)
// The talk is one story in seven chapters (CHAPTERS below); diagrams are drawn natively in the deck's shapes.
const pptxgen = require("pptxgenjs");
const path = require("path");
const React = require("react");
const RDS = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const { applyTheme } = require(process.env.APPLY_THEME); // writes THEME's colours into the deck's theme part

const DOCS = path.resolve(__dirname, "../../docs/srs");
const OUT = process.argv[2] || "Nizam-e-Qanoon-Presentation-II.pptx";

const THEME = {
  name: "Nizam-e-Qanoon",
  headFontFace: "Georgia",
  bodyFontFace: "Aptos",
  colors: {
    dk1: "17352E", lt1: "FCF9F2", dk2: "12342C", lt2: "E2DFCC",
    accent1: "123F36", accent2: "B7893A", accent3: "1F5B4D", accent4: "A04837",
    accent5: "896021", accent6: "5C574C", hlink: "1F5B4D", folHlink: "896021",
  },
};
const HEX = { line: "D9CDB5", shadow: "6B5B3E", grid: "D9CDB5" };

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5, as Presentation I
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Nizam-e-Qanoon: Presentation II";
pres.author = "Nizam-e-Qanoon team";
const C = pres.SchemeColor;
const PINE = C.accent1, BRASS = C.accent2, TEAL = C.accent3, OXIDE = C.accent4, DEEP = C.accent5, INK = C.accent6;
const CARD = C.background1, PAGE = C.background2, DARK = C.text2, TEXT = C.text1;
const HEAD = "+mj-lt";

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "DARK",
  background: { color: DARK },
  objects: [],
  slideNumber: { x: 12.3, y: 6.95, w: 0.6, h: 0.25, fontSize: 8, color: BRASS, align: "right" },
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: PAGE },
  objects: [
    { rect: { x: 0, y: 0, w: 0.22, h: 7.5, fill: { color: PINE }, line: { color: PINE, width: 0 } } },
    { rect: { x: 0.55, y: 0.34, w: 12.25, h: 0.02, fill: { color: BRASS }, line: { color: BRASS, width: 0 } } },
    { rect: { x: 0.55, y: 7.09, w: 12.25, h: 0.02, fill: { color: BRASS }, line: { color: BRASS, width: 0 } } },
    { text: { text: "NIZAM-E-QANOON  |  FINAL YEAR PROJECT  ·  PRESENTATION II", options: { x: 0.65, y: 7.13, w: 6, h: 0.2, fontSize: 7.5, bold: true, color: DEEP, margin: 0 } } },
    { placeholder: { options: { name: "title", type: "title", x: 0.65, y: 0.84, w: 12.0, h: 0.62, fontSize: 26, bold: true, color: PINE, valign: "middle", align: "left", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 11.95, y: 7.12, w: 0.7, h: 0.2, fontSize: 7.5, bold: true, color: DEEP, align: "right" },
});

// ---------- helpers ----------
const shadow = () => ({ type: "outer", color: HEX.shadow, blur: 4, offset: 1.5, angle: 90, opacity: 0.18 });
let iconCache = {};
async function icon(name, hex) {
  const key = name + hex;
  if (!iconCache[key]) {
    const svg = RDS.renderToStaticMarkup(React.createElement(fa[name], { color: "#" + hex, size: 256 }));
    const buf = await sharp(Buffer.from(svg)).resize(256, 256).png().toBuffer();
    iconCache[key] = "image/png;base64," + buf.toString("base64");
  }
  return iconCache[key];
}
// The talk is one story in seven chapters; each slide belongs to one, and the tracker at the top shows where we are.
const CHAPTERS = [
  ["NEED", "What users need"], ["SPECIFY", "What we specified"], ["DESIGN", "How we designed it"], ["AI", "The AI models"],
  ["SCREENS", "What it looks like"], ["PROVE", "Proof it fits together"], ["TEAM", "How we worked"],
];
const SECTION = { OPEN: "Introduction", CLOSE: "Closing" };
CHAPTERS.forEach(([k, t], i) => (SECTION[k] = `${i + 1}. ${t}`));
let CHAP = null, lastSection = null;
function newSlide(master, chap) {
  CHAP = chap;
  if (SECTION[chap] !== lastSection) { pres.addSection({ title: SECTION[chap] }); lastSection = SECTION[chap]; }
  return pres.addSlide({ masterName: master, sectionTitle: SECTION[chap] });
}
function tracker(s) {
  const w = 0.84, gap = 0.05, x0 = 12.65 - CHAPTERS.length * w - (CHAPTERS.length - 1) * gap;
  CHAPTERS.forEach(([k], i) => {
    const on = k === CHAP, x = x0 + i * (w + gap);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 0.47, w, h: 0.26, rectRadius: 0.05, fill: { color: on ? PINE : PAGE }, line: { color: on ? PINE : HEX.line, width: 0.75 } });
    s.addText(`${i + 1}  ${k}`, { x, y: 0.47, w, h: 0.26, fontSize: 7, bold: true, color: on ? CARD : DEEP, align: "center", valign: "middle", margin: 0, isTextBox: true, charSpacing: 0.3 });
  });
}
function frame(s, eyebrow, tag, title, sub) {
  s.addText(eyebrow, { x: 0.65, y: 0.5, w: 5.6, h: 0.26, fontSize: 9, bold: true, color: DEEP, margin: 0, isTextBox: true, charSpacing: 0.5 });
  if (CHAP !== "OPEN") tracker(s);
  if (tag) s.addText(tag, { x: 6.2, y: 7.13, w: 5.65, h: 0.2, fontSize: 7.5, color: DEEP, margin: 0, align: "right", isTextBox: true }); // where it is in the SRS
  s.addText(title, { placeholder: "title" });
  if (sub) s.addText(sub, { x: 0.67, y: 1.46, w: 12.0, h: 0.36, fontSize: 12.5, color: INK, margin: 0, isTextBox: true });
}
// An arrow from (x1,y1) to (x2,y2); pptx lines are boxes, so direction is set by flipping.
function arrow(s, x1, y1, x2, y2, o = {}) {
  s.addShape(pres.shapes.LINE, {
    x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1), flipH: x2 < x1, flipV: y2 < y1,
    line: { color: o.color || INK, width: o.width || 1.5, endArrowType: "triangle", dashType: o.dash }, objectName: o.name,
  });
}
// Animation: shapes named "anim-<group>-<click|auto>-<label>" are given fade entrances by tools/srs/animate_slides.py
// after the deck is written (pptxgenjs cannot write animations). Groups play in order; "click" waits for a click,
// "auto" follows the previous group.
const A = (g, mode, label) => `anim-${String(g).padStart(2, "0")}-${mode}-${label}`;
function card(s, x, y, w, h, fill = CARD, name, line = HEX.line) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: { color: line, width: 0.75 }, shadow: shadow(), objectName: name });
}
function pill(s, x, y, w, h, fill, text, opts = {}) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: Math.min(0.12, h / 2), fill: { color: fill }, line: { color: fill, width: 0 }, objectName: opts.name });
  s.addText(text, { x, y, w, h, fontSize: opts.fontSize || 10, bold: opts.bold !== false, color: opts.color || CARD, align: opts.align || "center", valign: "middle", margin: opts.margin ?? 0.05, fontFace: opts.fontFace, isTextBox: true, objectName: opts.name });
}
function banner(s, text, y = 6.45, name) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.75, y, w: 11.85, h: 0.44, rectRadius: 0.08, fill: { color: TEAL }, line: { color: BRASS, width: 0.75 }, objectName: name });
  s.addText(text, { x: 0.95, y, w: 11.45, h: 0.44, fontSize: 11.5, bold: true, color: CARD, align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: name });
}
function txt(s, text, x, y, w, h, o = {}) {
  s.addText(text, Object.assign({ x, y, w, h, fontSize: 10.5, color: INK, margin: 0, valign: "top", isTextBox: true }, o));
}

(async () => {
  // 1. Title
  let s = newSlide("DARK", "OPEN");
  txt(s, "FINAL YEAR PROJECT  ·  PRESENTATION 02", 0, 0.62, 13.333, 0.3, { fontSize: 10, bold: true, color: BRASS, align: "center" });
  s.addShape(pres.shapes.RECTANGLE, { x: 6.27, y: 1.02, w: 0.8, h: 0.04, fill: { color: OXIDE }, line: { color: OXIDE, width: 0 } });
  txt(s, "Nizam-e-Qanoon", 0, 1.55, 13.333, 1.0, { fontSize: 54, bold: true, color: CARD, align: "center", fontFace: HEAD, valign: "middle" });
  txt(s, "نظامِ قانون", 0, 2.5, 13.333, 0.5, { fontSize: 22, bold: true, color: BRASS, align: "center", valign: "middle", rtlMode: true });
  s.addShape(pres.shapes.LINE, { x: 3.1, y: 3.27, w: 2.0, h: 0, line: { color: BRASS, width: 1.5 } });
  s.addShape(pres.shapes.LINE, { x: 8.23, y: 3.27, w: 2.0, h: 0, line: { color: BRASS, width: 1.5 } });
  for (const dx of [-0.38, 0, 0.38]) s.addShape(pres.shapes.DIAMOND, { x: 6.59 + dx, y: 3.19, w: 0.16, h: 0.16, fill: { color: BRASS }, line: { color: BRASS, width: 0 } });
  txt(s, "Specification and Design", 0, 3.6, 13.333, 0.55, { fontSize: 26, italic: true, color: CARD, align: "center", fontFace: HEAD, valign: "middle" });
  txt(s, "Pakistan's intelligent legal infrastructure, as specified in SRS v2.0 and built", 0, 4.32, 13.333, 0.35, { fontSize: 14, color: "D9CDB5", align: "center" });
  txt(s, "Bilal Ahmad Sheikh  ·  Muhammad Ammar  ·  Muhammad Muzzammil Idrees  ·  Wali Mohammad Khan", 0, 5.0, 13.333, 0.26, { fontSize: 11, color: "D9CDB5", align: "center" });
  txt(s, "2023162  ·  2023375  ·  2023481  ·  2023756", 0, 5.26, 13.333, 0.24, { fontSize: 10, color: "D9CDB5", align: "center" });
  txt(s, "Advisor: Dr. Muhammad Hanif   ·   Co-Advisor: Mr Ahsan Shah", 0, 5.66, 13.333, 0.26, { fontSize: 11, color: "D9CDB5", align: "center" });
  txt(s, "GIKI  ·  Faculty of Computer Science and Engineering  ·  9 December 2026", 0, 6.25, 13.333, 0.26, { fontSize: 10, bold: true, color: BRASS, align: "center" });
  s.addNotes("Opening (about 30 s). In Presentation I we proposed Nizam-e-Qanoon. Today we tell how it became a system, in the order we did it: what users need, what we specified, how we designed it, the AI, what it looks like, the proof that it fits together, and how we worked. Every figure is measured from the built system.");

  // 2. The story: the problem from Presentation I, what stands today, and the seven chapters of this talk
  s = newSlide("CONTENT", "OPEN");
  frame(s, "FROM PROPOSAL TO SYSTEM", "PRESENTATION I  →  PRESENTATION II", "From the problem we proposed to a system that works",
    "Every figure in this presentation is measured from the built database, code and decision log, not estimated.");
  card(s, 0.75, 1.98, 4.35, 3.2);
  txt(s, "PRESENTATION I: THE PROBLEM", 0.95, 2.08, 4.0, 0.22, { fontSize: 8.5, bold: true, color: OXIDE, charSpacing: 0.5 });
  const probs = [
    ["FaRoad", "Citizens cannot find the law they must follow", "a challan for window tint showed us how blind we were"],
    ["FaRobot", "Public AI invents legal references", "58%+ legal hallucination risk (Dahl et al., 2024)"],
    ["FaBalanceScale", "Lawyers join laws, judgments and amendments by hand", "2.26M cases pending (Law and Justice Commission, 2024)"],
  ];
  for (let i = 0; i < probs.length; i++) {
    const y = 2.45 + i * 0.9;
    s.addShape(pres.shapes.OVAL, { x: 0.95, y, w: 0.46, h: 0.46, fill: { color: i === 1 ? OXIDE : PINE }, line: { color: BRASS, width: 0.75 } });
    s.addImage({ data: await icon(probs[i][0], "E8C77E"), x: 1.06, y: y + 0.11, w: 0.24, h: 0.24 });
    txt(s, [{ text: probs[i][1], options: { bold: true, color: PINE, breakLine: true } }, { text: probs[i][2], options: { fontSize: 9.5 } }], 1.55, y - 0.06, 3.4, 0.8, { fontSize: 11.5 });
  }
  arrow(s, 5.15, 3.58, 5.5, 3.58, { color: BRASS, width: 2.25 });
  txt(s, "PRESENTATION II: A WORKING SYSTEM", 5.6, 1.98, 7.0, 0.22, { fontSize: 8.5, bold: true, color: PINE, charSpacing: 0.5 });
  const stats = [
    ["10,809", "laws released", "federal, 4 provinces, ICT, AJK, GB"],
    ["64,273", "judgments", "12 courts, linked to the laws cited"],
    ["1.2M", "dated provisions", "every law readable as at a date"],
    ["59 / 59", "audit criteria pass", "before any law is released"],
    ["5", "app sections", "all working on Android today"],
    ["343", "logged decisions", "each traced with its reason"],
  ];
  stats.forEach((st, i) => {
    const x = 5.6 + (i % 3) * 2.35, y = 2.28 + Math.floor(i / 3) * 1.47;
    card(s, x, y, 2.2, 1.35);
    pill(s, x + 0.15, y + 0.14, 1.9, 0.52, i === 0 ? BRASS : PINE, st[0], { fontSize: 19, fontFace: HEAD });
    txt(s, st[1], x + 0.15, y + 0.74, 1.9, 0.22, { fontSize: 10.5, bold: true, color: PINE });
    txt(s, st[2], x + 0.15, y + 0.97, 1.9, 0.3, { fontSize: 8.5 });
  });
  // the talk's seven chapters, the same as the tracker on every slide
  txt(s, "TODAY'S STORY", 0.75, 5.42, 4, 0.22, { fontSize: 8.5, bold: true, color: DEEP, charSpacing: 0.5 });
  const hints = ["interviews, six sources", "67 requirements, 9 features", "rules, layers, data, hosting", "four models working together", "the app and the courtroom", "mapping, measures, answers", "board, owners, timeline"];
  CHAPTERS.forEach(([k, t], i) => {
    const x = 0.75 + i * 1.71, y = 5.72;
    card(s, x, y, 1.52, 0.92, i % 2 ? CARD : "F3E7CB");
    txt(s, String(i + 1), x + 0.1, y + 0.08, 0.3, 0.3, { fontSize: 14, bold: true, color: BRASS, fontFace: HEAD });
    txt(s, t, x + 0.38, y + 0.08, 1.1, 0.42, { fontSize: 9, bold: true, color: PINE, valign: "middle" });
    txt(s, hints[i], x + 0.1, y + 0.53, 1.36, 0.34, { fontSize: 7.5, color: INK });
    if (i < CHAPTERS.length - 1) arrow(s, x + 1.53, y + 0.46, x + 1.7, y + 0.46, { color: BRASS, width: 1.25 });
  });
  s.addNotes("About 50 s. In Presentation I we showed a problem: citizens cannot find the law they must follow, public AI invents legal references, and lawyers join laws, judgments and amendments by hand. Today that plan is a working system: 10,809 laws from every territory, 64,273 judgments from 12 courts, every law readable as at a date, a 59-criterion audit, and an app with five working sections. We tell it as one story in seven chapters, shown along the bottom and tracked at the top of every slide: what users need, what we specified, how we designed it, the AI, what it looks like, the proof that it fits together, and how we worked. Transition: it starts with listening.");

  // 3. Requirement gathering methodology
  s = newSlide("CONTENT", "NEED");
  frame(s, "REQUIREMENT GATHERING METHODOLOGY", "SRS 1.6  |  APPENDIX D", "How we gathered the requirements: six sources",
    "Each source produced specific requirements, listed with their IDs in SRS section 1.6.");
  const methods = [
    ["FaUserTie", "Advocate interviews", "Four practising advocates, semi-structured interviews on research, drafting and trust", "Citations only from records, meaning search, reading modes, reviewed templates"],
    ["FaBalanceScale", "Existing systems", "Five legal tools and general AI chat compared on the same seven checks", "Urdu and Roman Urdu questions, the evidence gate, law as at a date"],
    ["FaUsers", "Problem and user study", "2.26M pending cases; 58%+ legal hallucination in public AI; four user groups", "Four user classes; no answer without evidence"],
    ["FaDatabase", "Corpus and source analysis", "3,856 laws with an undated amendment; 147 duplicates; 1,025 laws only as scans", "Date rules, the scan hold, duplicate links, AJK never falls back to federal law"],
    ["FaGavel", "Legal and policy", "Legal Practitioners and Bar Councils Act 1973; reporter copyright; Supreme Court AI opt-out", "Information, never advice; official text only; no Supreme Court text in training"],
    ["FaChartBar", "Measurement and owner rulings", "Every model tested on our own 500-question golden sets; every ruling logged", "Model choices, the performance and quality targets, the scope"],
  ];
  for (let i = 0; i < methods.length; i++) {
    const m = methods[i], x = 0.75 + (i % 3) * 4.0, y = 2.0 + Math.floor(i / 3) * 2.18;
    card(s, x, y, 3.75, 2.0);
    s.addShape(pres.shapes.OVAL, { x: x + 0.22, y: y + 0.2, w: 0.5, h: 0.5, fill: { color: PINE }, line: { color: PINE, width: 0 } });
    s.addImage({ data: await icon(m[0], "E8C77E"), x: x + 0.34, y: y + 0.32, w: 0.26, h: 0.26 });
    txt(s, m[1], x + 0.85, y + 0.24, 2.75, 0.42, { fontSize: 13.5, bold: true, color: PINE, valign: "middle" });
    txt(s, m[2], x + 0.22, y + 0.82, 3.33, 0.55, { fontSize: 9.5 });
    txt(s, [{ text: "Produced: ", options: { bold: true, color: DEEP } }, { text: m[3], options: { color: TEXT } }], x + 0.22, y + 1.38, 3.33, 0.55, { fontSize: 9.5 });
  }
  banner(s, "Every requirement in the SRS traces back to at least one of these six sources", 6.42);
  s.addNotes("About 60 s. Six sources, each producing concrete requirements. Interviews with four advocates; a comparison of five existing tools; the problem study from Presentation I; what building the corpus itself taught us (undated amendments, duplicates, scans); the legal limits (only advocates may give advice, reporter copyright, the Supreme Court's AI opt-out); and measurement: every model choice was tested on our own golden sets. Transition: the source that shaped the design most was the advocates.");

  // 4. Advocate interviews -> decisions
  s = newSlide("CONTENT", "NEED");
  frame(s, "ADVOCATE INTERVIEWS", "WHAT THEY SAID  →  WHAT WE BUILT", "What four advocates told us, and what we built",
    "Each finding was checked against the built system and adopted, partly adopted, planned or deliberately not adopted.");
  const quotes = [
    ["ID-1", "Keyword search fails on a sentence and on spelling mistakes."],
    ["ID-2", "ChatGPT makes mistakes, so every reference is checked by hand."],
    ["ID-3", "AI citations are always wrong. AI should not control the lawyer."],
    ["ID-4", "Reported judgments it gives do not exist."],
  ];
  const qi = await icon("FaQuoteLeft", "B7893A");
  quotes.forEach((q, i) => {
    const y = 2.0 + i * 1.08;
    card(s, 0.75, y, 3.9, 0.92);
    s.addImage({ data: qi, x: 0.92, y: y + 0.18, w: 0.22, h: 0.22 });
    txt(s, "“" + q[1] + "”", 1.25, y + 0.12, 3.25, 0.55, { fontSize: 10.5, italic: true, color: OXIDE });
    txt(s, "Advocate " + q[0], 1.25, y + 0.66, 3.25, 0.2, { fontSize: 8.5, bold: true, color: DEEP });
  });
  const dec = { Adopted: PINE, "Partly adopted": TEAL, Planned: BRASS, "Not adopted": OXIDE };
  const findings = [
    ["Invented or misquoted citations", "Adopted", "Citations rendered from records; every claim checked"],
    ["Keyword search fails on a sentence", "Adopted", "Combined word and meaning search; Ask Nizam"],
    ["Search fails on misspellings", "Partly adopted", "Roman Urdu variants folded; no general spell-fix yet"],
    ["Answers too long or too short", "Adopted", "Reading modes set the depth (Everyday to Judge)"],
    ["Wants the laws and judgments behind a point", "Adopted", "Judgments linked to provisions at the decision date"],
    ["Lawyers want control of drafting", "Adopted", "Reviewed templates; no AI writing in documents"],
    ["Save a matter and update its facts", "Planned", "With accounts (FR-ACC-4)"],
    ["Predict the next proceeding", "Not adopted", "Information-only rule; Nomosphere offers practice"],
  ];
  const rows = [[
    { text: "Finding", options: { bold: true, color: CARD, fill: { color: PINE } } },
    { text: "Decision", options: { bold: true, color: CARD, fill: { color: PINE } } },
    { text: "How it is met", options: { bold: true, color: CARD, fill: { color: PINE } } },
  ]];
  findings.forEach((f) => rows.push([
    { text: f[0], options: { color: TEXT } },
    { text: f[1], options: { bold: true, color: dec[f[1]] } },
    { text: f[2], options: { color: INK } },
  ]));
  s.addTable(rows, { x: 4.95, y: 2.0, w: 7.65, colW: [2.75, 1.3, 3.6], fontSize: 9.5, rowH: 0.47, fill: { color: CARD }, border: { type: "solid", pt: 0.5, color: HEX.line }, valign: "middle", margin: 0.06 });
  s.addNotes("About 50 s. The interviews gave us our most important rule: lawyers do not trust AI citations, so citations are never written by the model. Read two rows: sentence search became combined word and meaning search; drafting control became reviewed templates with no AI writing. One finding we deliberately did not adopt: predicting the next proceeding, because only advocates may give advice. The practice courtroom covers that need safely. Transition: from what we heard and measured, we wrote the specification.");

  // 5. Requirement specification
  s = newSlide("CONTENT", "SPECIFY");
  frame(s, "REQUIREMENT SPECIFICATION", "IEEE SRS v2.0  |  SECTIONS 4 AND 5", "What we specified: 9 features, 67 testable requirements",
    "Each requirement has an ID, a priority and a status: Built (implemented and tested) or Planned (in scope, not yet built).");
  const feats = [["Law Library", 8, 0, "High"], ["Combined Search", 5, 0, "High"], ["Ask Nizam", 13, 0, "High"], ["Judgments", 9, 0, "High"], ["Corpus pipeline", 7, 0, "High"], ["Document factory", 7, 1, "Medium"], ["Accounts", 1, 5, "Medium"], ["Offline pack", 0, 4, "Medium"], ["Nomosphere", 7, 0, "Low"]];
  card(s, 0.75, 2.0, 7.3, 4.25);
  const fl = feats.map((f) => f[0] + "  (" + f[3] + ")").reverse();
  s.addChart(pres.charts.BAR, [
    { name: "Built", labels: fl, values: feats.map((f) => f[1]).reverse() },
    { name: "Planned", labels: fl, values: feats.map((f) => f[2]).reverse() },
  ], {
    x: 0.9, y: 2.08, w: 7.0, h: 4.1, barDir: "bar", barGrouping: "stacked", chartColors: [THEME.colors.accent1, THEME.colors.accent2],
    showTitle: true, title: "Functional requirements per feature (priority)", titleFontSize: 12, titleColor: THEME.colors.accent1, titleFontFace: "+mn-lt",
    showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "0;;;", dataLabelColor: "FFFFFF", dataLabelFontSize: 9, dataLabelFontFace: "+mn-lt",
    catAxisLabelColor: THEME.colors.accent6, catAxisLabelFontSize: 9.5, catAxisLabelFontFace: "+mn-lt",
    valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "b", legendFontSize: 9, legendFontFace: "+mn-lt", legendColor: THEME.colors.accent6, barGapWidthPct: 40,
  });
  const tot = [["57", "functional requirements built", PINE], ["10", "planned: accounts, offline pack, Urdu typesetting", BRASS], ["20", "non-functional: performance, safety, security", TEAL], ["6", "business rules, e.g. information, never advice", OXIDE]];
  tot.forEach((t, i) => {
    const y = 2.0 + i * 0.78;
    card(s, 8.3, y, 4.3, 0.66);
    pill(s, 8.42, y + 0.1, 0.9, 0.46, t[2], t[0], { fontSize: 17, fontFace: HEAD });
    txt(s, t[1], 9.45, y + 0.08, 3.05, 0.5, { fontSize: 10, color: TEXT, valign: "middle" });
  });
  card(s, 8.3, 5.17, 4.3, 0.9, "F3E7CB");
  txt(s, [{ text: "Example  FR-ASK-3 (Built)", options: { bold: true, color: DEEP, breakLine: true } }, { text: "The writer shall emit identifiers only; every section number, citation and date shown shall be rendered from database records." }], 8.48, 5.25, 3.95, 0.95, { fontSize: 9.5, color: TEXT });
  s.addNotes("About 50 s. The SRS follows the IEEE template. Nine features, 67 functional requirements; 57 are built and tested, 10 are planned, mainly accounts and the offline pack. Plus 20 non-functional requirements and 6 business rules. Every requirement is testable and has an ID, priority and status. Example: FR-ASK-3, the writer emits identifiers only. Transition: a few requirements are too important to rest on care alone; they became five rules the design may never break, and that is where the design begins.");

  // 6. Five invariants
  s = newSlide("CONTENT", "DESIGN");
  frame(s, "DESIGN CONSTRAINTS", "SRS 2.5  |  REJECTION CRITERIA", "Design starts with five rules it may never break",
    "These are why the system cannot invent a law, a section number or a judgment, however the model behaves.");
  const inv = [
    ["INV-1", "No generated citation", "The model emits identifiers only; every section, case, date and link is rendered from database records", "FaQuoteRight", "a reply containing a citation is rejected whole"],
    ["INV-2", "No answer without a passing gate", "retrieve() returns evidence or an abstention. No retry at a lower threshold, no fallback to model memory", "FaShieldAlt", "the return type: GroundingContext | Abstention"],
    ["INV-3", "Every answer is replayable", "Question, filters, retrieved items with scores, gate decision, prompt hash, model and checks are stored", "FaHistory", "the generation record (migrations 0151 to 0152)"],
    ["INV-4", "Provisions are the citable unit", "Users cite sections and Articles, never text chunks; re-chunking cannot break a stored citation", "FaBook", "chunks stored as offsets into provisions"],
    ["INV-5", "Law is answered as at a date", "Every read goes through operative_provision: in force on that date, in that area", "FaCalendarAlt", "the view refuses a query without a date"],
  ];
  for (let i = 0; i < inv.length; i++) {
    const v = inv[i], x = 0.75 + i * 2.39, y = 2.0;
    card(s, x, y, 2.22, 4.1);
    s.addShape(pres.shapes.OVAL, { x: x + 0.81, y: y + 0.25, w: 0.6, h: 0.6, fill: { color: i % 2 ? TEAL : PINE }, line: { color: BRASS, width: 1 } });
    s.addImage({ data: await icon(v[3], "E8C77E"), x: x + 0.96, y: y + 0.4, w: 0.3, h: 0.3 });
    txt(s, v[0], x + 0.15, y + 1.0, 1.92, 0.3, { fontSize: 12, bold: true, color: BRASS, align: "center", fontFace: HEAD });
    txt(s, v[1], x + 0.15, y + 1.32, 1.92, 0.62, { fontSize: 12.5, bold: true, color: PINE, align: "center", valign: "middle" });
    txt(s, v[2], x + 0.18, y + 2.05, 1.86, 1.2, { fontSize: 10 });
    s.addShape(pres.shapes.LINE, { x: x + 0.18, y: y + 3.22, w: 1.86, h: 0, line: { color: HEX.line, width: 0.75 } });
    txt(s, "ENFORCED BY", x + 0.18, y + 3.3, 1.86, 0.2, { fontSize: 8, bold: true, color: BRASS });
    txt(s, v[4], x + 0.18, y + 3.52, 1.86, 0.5, { fontSize: 9.5, bold: true, color: TEXT });
  }
  banner(s, "The safeguards are in the structure of the code and the database, not in a request written into a prompt");
  s.addNotes("About 50 s. Five rules any design is rejected for breaking. The two that matter most to the panel's validation concern: INV-1, the model never writes a citation, the database does; and INV-2, no answer without a passing evidence gate. INV-3 means any disputed answer can be replayed exactly. INV-5 means law is always read as it stood on the date asked. They come straight from the interviews: advocates said AI citations are wrong, so the model never writes one. Transition: with the rules fixed, the architecture.");

  // 7. Architecture
  s = newSlide("CONTENT", "DESIGN");
  frame(s, "PROPOSED SOFTWARE ARCHITECTURE", "LAYERED CLIENT-SERVER  |  SRS 2.1", "System design: seven layers, each calling only the one below",
    "Built in dependency order: the corpus first, because every answer is only as good as the law behind it.");
  const layers = [
    ["L7", "Clients", "Flutter mobile app  ·  Unity 3D courtroom", TEAL],
    ["L6", "API", "FastAPI over HTTPS/JSON: /v1/law, /search, /answers, /precedent, /documents", PINE],
    ["L5", "Domain services", "precedent context  ·  judgment summaries  ·  document factory  ·  courtroom", TEAL],
    ["L4", "Generation", "sealed evidence packet  ·  writer port  ·  claim checks  ·  citation renderer", PINE],
    ["L3", "Retrieval", "query reading  ·  keyword + vector search  ·  rerank  ·  gate  ·  assembly", TEAL],
    ["L2", "Storage", "PostgreSQL 17: laws, judgments, BM25, vectors, operative_provision, answer record", PINE],
    ["L1", "Corpus pipeline", "scrapers  ·  extraction and OCR  ·  segmentation  ·  audit  ·  release", TEAL],
  ];
  layers.forEach((l, i) => {     // drawn top-down, built bottom-up on screen (L1 first), as the system was built
    const y = 1.98 + i * 0.6, n = A(7 - i, "auto", l[0]);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.75, y, w: 7.55, h: 0.5, rectRadius: 0.07, fill: { color: l[3] }, line: { color: l[3], width: 0 }, objectName: n });
    txt(s, l[0], 0.88, y, 0.5, 0.5, { fontSize: 13, bold: true, color: "E8C77E", valign: "middle", fontFace: HEAD, objectName: n });
    txt(s, l[1], 1.4, y, 1.75, 0.5, { fontSize: 12, bold: true, color: CARD, valign: "middle", objectName: n });
    txt(s, l[2], 3.15, y, 5.05, 0.5, { fontSize: 9.5, color: "E9E4D6", valign: "middle", objectName: n });
  });
  // GPU host linked to L3 and L4
  const ng = A(8, "auto", "gpu");
  card(s, 8.75, 3.78, 2.0, 1.0, "D7E5DE", ng);
  txt(s, "GPU host", 8.85, 3.85, 1.8, 0.3, { fontSize: 12, bold: true, color: PINE, align: "center", objectName: ng });
  txt(s, "encoder · reranker · writer", 8.85, 4.17, 1.8, 0.5, { fontSize: 9, align: "center", objectName: ng });
  arrow(s, 8.3, 4.03, 8.75, 4.03, { color: BRASS, name: ng });
  arrow(s, 8.3, 4.63, 8.75, 4.63, { color: BRASS, name: ng });
  // why
  card(s, 8.75, 1.98, 3.85, 1.6);
  txt(s, "Design rules", 8.95, 2.08, 3.5, 0.28, { fontSize: 12.5, bold: true, color: PINE });
  txt(s, [
    { text: "A layer calls only the layer below, checked in CI (import-linter)", options: { bullet: true, breakLine: true } },
    { text: "The corpus pipeline is the only write path into released law", options: { bullet: true, breakLine: true } },
    { text: "The writer has no tools, network or database access", options: { bullet: true } },
  ], 8.95, 2.4, 3.5, 1.15, { fontSize: 9.5, paraSpaceAfter: 3 });
  card(s, 10.95, 3.78, 1.65, 1.0);
  txt(s, "Diagrams", 11.0, 3.85, 1.55, 0.28, { fontSize: 11, bold: true, color: PINE, align: "center" });
  txt(s, "SRS App. B: 10 kinds, 16 figures", 11.0, 4.15, 1.55, 0.55, { fontSize: 9, align: "center" });
  const stack = ["Flutter", "FastAPI", "PostgreSQL 17", "pgvector", "pg_search", "llama.cpp", "Unity"];
  txt(s, "STACK", 8.75, 5.05, 3.85, 0.22, { fontSize: 8.5, bold: true, color: DEEP });
  stack.forEach((t, i) => pill(s, 8.75 + (i % 3) * 1.3, 5.32 + Math.floor(i / 3) * 0.42, 1.2, 0.32, i % 2 ? BRASS : PINE, t, { fontSize: 9 }));
  s.addNotes("About 60 s. Seven layers. L1 builds the corpus, L2 stores it, L3 finds the law for a question, L4 writes the answer, L5 holds the services, L6 is the API, L7 the app. Each layer calls only the one below, and a CI check enforces it. The GPU host runs the three models. The full set of UML views (class, ERDs, sequence, activity, state, component, deployment) is in SRS Appendix B. The layers build on screen from the bottom up, the order we built them. Transition: the bottom layers hold the law, so next is how a law is stored.");

  // 8. Data design
  s = newSlide("CONTENT", "DESIGN");
  frame(s, "DATA AND STORAGE DESIGN", "SRS 4.9  |  APPENDIX B: ERDs", "Data design: every law served as it stood on a date",
    "Official sources become dated, audited provisions; nothing reaches users until every audit criterion passes.");
  const steps = [["FaGlobe", "Official source", "address, date, SHA-256"], ["FaFilePdf", "Extract or OCR", "PyMuPDF; scans checked"], ["FaSitemap", "Segment", "Parts, sections, clauses"], ["FaClipboardCheck", "Audit", "59 criteria, all pass"], ["FaCloudUploadAlt", "Release + embed", "one transaction; 8B vectors"]];
  for (let i = 0; i < steps.length; i++) {
    const x = 0.75 + i * 1.6, y = 2.0;
    card(s, x, y, 1.42, 1.55);
    s.addImage({ data: await icon(steps[i][0], "123F36"), x: x + 0.53, y: y + 0.16, w: 0.36, h: 0.36 });
    txt(s, steps[i][1], x + 0.06, y + 0.62, 1.3, 0.4, { fontSize: 10.5, bold: true, color: PINE, align: "center", valign: "middle" });
    txt(s, steps[i][2], x + 0.06, y + 1.02, 1.3, 0.45, { fontSize: 8.5, align: "center" });
    if (i < 4) s.addShape(pres.shapes.LINE, { x: x + 1.43, y: y + 0.78, w: 0.16, h: 0, line: { color: BRASS, width: 1.5, endArrowType: "triangle" } });
  }
  // timeline of versions
  card(s, 0.75, 3.8, 7.85, 2.35);
  txt(s, "How one provision is stored (illustration)", 0.95, 3.9, 6, 0.28, { fontSize: 11.5, bold: true, color: PINE });
  s.addShape(pres.shapes.LINE, { x: 1.05, y: 5.25, w: 7.2, h: 0, line: { color: INK, width: 1 } });
  pill(s, 1.05, 4.45, 2.6, 0.5, TEAL, "version 1  ·  valid 1990 to 2016", { fontSize: 9.5 });
  pill(s, 3.7, 4.45, 2.4, 0.5, PINE, "      version 2  ·  2016 to 2024", { fontSize: 9.5 });
  pill(s, 6.15, 4.45, 2.1, 0.5, BRASS, "version 3  ·  2024 onward", { fontSize: 9.5 });
  s.addShape(pres.shapes.LINE, { x: 4.25, y: 4.3, w: 0, h: 1.15, line: { color: OXIDE, width: 2, dashType: "dash" } });
  txt(s, "as_of = 2019  →  version 2", 4.35, 5.32, 3.3, 0.25, { fontSize: 10, bold: true, color: OXIDE });
  txt(s, "An amendment closes the old version and opens a new one; the database refuses two versions of one provision that overlap in time.", 0.95, 5.62, 7.45, 0.45, { fontSize: 9.5 });
  // db facts
  card(s, 8.85, 2.0, 3.75, 4.15, PINE);
  txt(s, "PostgreSQL 17, self-hosted", 9.05, 2.12, 3.4, 0.3, { fontSize: 12.5, bold: true, color: "E8C77E" });
  const dbf = [["1,734,978", "provision versions"], ["1.16M", "law passages with 8B vectors"], ["770,840", "judgment passages with 8B vectors"], ["437,377", "statute citations in judgments"], ["14.6 GB", "on disk; migrations 0000 to 0157"]];
  dbf.forEach((d, i) => {
    txt(s, d[0], 9.05, 2.55 + i * 0.68, 1.55, 0.36, { fontSize: 15, bold: true, color: CARD, fontFace: HEAD, valign: "middle" });
    txt(s, d[1], 10.6, 2.55 + i * 0.68, 1.9, 0.36, { fontSize: 9.5, color: "E9E4D6", valign: "middle" });
  });
  txt(s, "Extensions: pgvector, pg_search (BM25), ltree, btree_gist, pg_trgm", 9.05, 5.72, 3.4, 0.4, { fontSize: 8.5, color: "D9CDB5" });
  s.addNotes("About 50 s. The pipeline: fetch from the official source and record its address, date and hash; extract the text or OCR a scan; split it into provisions; audit against 59 criteria; release and embed. Each provision is stored as dated versions. Asking about 2019 returns the version in force in 2019. The database refuses two overlapping versions, so a bad amendment fails loudly at commit. Transition: and where all of this runs.");

  // 9. Deployment, drawn natively from the SRS deployment diagram
  s = newSlide("CONTENT", "DESIGN");
  frame(s, "DEPLOYMENT", "SRS APPENDIX B  |  DEPLOYMENT DIAGRAM", "Deployment: where each part runs",
    "The phone talks only to our servers; the API reaches the GPU hosts through a tunnel; the database never leaves the server.");
  const MINT = "D7E5DE";
  const node = (x, y, w, h, title, sub, fill = PAGE) => {          // a machine: header and a tinted body
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: { color: PINE, width: 1 } });
    txt(s, [{ text: title, options: { bold: true, color: PINE, breakLine: !!sub } }].concat(sub ? [{ text: sub, options: { color: DEEP, fontSize: 8.5 } }] : []), x + 0.15, y + 0.08, w - 0.3, 0.5, { fontSize: 11 });
  };
  const box = (x, y, w, h, title, sub, fill = CARD, shape = pres.shapes.ROUNDED_RECTANGLE) => {   // software on a machine
    s.addShape(shape, { x, y, w, h, rectRadius: 0.06, fill: { color: fill }, line: { color: PINE, width: 0.75 }, shadow: shadow() });
    txt(s, [{ text: title, options: { bold: true, color: PINE, breakLine: true } }, { text: sub, options: { color: INK, fontSize: 8.5 } }], x + 0.08, y, w - 0.16, h, { fontSize: 10, align: "center", valign: "middle" });
  };
  const lab = (t, x, y, w = 1.0) => txt(s, t, x, y, w, 0.2, { fontSize: 8, color: DEEP, align: "center", italic: true });
  // the phone
  node(0.75, 2.0, 2.55, 3.6, "Android phone", "the user's device");
  box(0.95, 2.8, 2.15, 0.85, "Nizam-e-Qanoon app", "Flutter");
  box(0.95, 4.35, 2.15, 0.85, "Unity courtroom", "optional 3D view");
  // the application server
  node(3.85, 2.0, 5.0, 3.6, "Application server", "testing: laptop, Windows + WSL2  ·  production: a cloud server");
  box(4.1, 2.8, 1.95, 0.85, "Nizam API", "FastAPI, port 8080");
  box(4.1, 4.35, 1.95, 0.85, "Nomosphere service", "port 8100");
  box(6.7, 2.72, 1.95, 1.0, "PostgreSQL 17", "Docker; pgvector, pg_search", "F3EFE6", pres.shapes.CAN);
  box(6.7, 4.35, 1.95, 0.85, "Tunnel relay", "to the GPU hosts");
  // the GPU hosts
  node(9.4, 2.0, 3.2, 1.7, "GPU host 1", "testing: Kaggle 2×T4  ·  later: cloud GPU or own", MINT);
  box(9.6, 2.68, 2.8, 0.82, "Qwen4-35B-A3B (writer)", "4-bit, llama.cpp server");
  node(9.4, 3.9, 3.2, 1.7, "GPU host 2", "testing: Kaggle 2×T4  ·  later: cloud GPU or own", MINT);
  box(9.6, 4.58, 2.8, 0.82, "Embedding-8B  ·  Reranker-8B", "one model per card");
  // the links
  arrow(s, 3.1, 3.22, 4.1, 3.22); lab("HTTPS / JSON", 3.1, 3.0);
  arrow(s, 3.1, 3.5, 4.1, 4.55); lab("HTTPS", 3.1, 4.05, 0.5);
  arrow(s, 3.1, 4.78, 4.1, 4.78);
  arrow(s, 6.05, 3.22, 6.7, 3.22); lab("SQL", 6.0, 3.0, 0.75);
  arrow(s, 5.075, 4.35, 5.075, 3.65); txt(s, "law text", 5.12, 3.9, 0.8, 0.2, { fontSize: 8, color: DEEP, italic: true });
  arrow(s, 6.05, 3.5, 6.7, 4.5);
  arrow(s, 6.05, 4.78, 6.7, 4.78);
  arrow(s, 8.65, 4.5, 9.6, 3.1);
  arrow(s, 8.65, 4.9, 9.6, 4.98);
  txt(s, "to GPU 1: OpenAI-compatible\nto GPU 2: /embeddings, /rerank", 6.7, 5.23, 1.95, 0.34, { fontSize: 7.5, color: DEEP, italic: true, align: "center" });
  const dep = [
    ["Testing today", "A laptop runs the API, Nomosphere and PostgreSQL; two Kaggle 2×T4 sessions run the models, joined by the relay."],
    ["Production", "A cloud server for the API and database; a cloud GPU or our own hardware for the models. The host is not yet chosen."],
    ["One port per model", "The writer is reached through an OpenAI-compatible port, so the GPU host can change without changing the code."],
  ];
  dep.forEach((d, i) => {
    const x = 0.75 + i * 4.0;
    card(s, x, 5.82, 3.85, 1.0);
    txt(s, [{ text: d[0], options: { bold: true, color: PINE, breakLine: true } }, { text: d[1] }], x + 0.18, 5.9, 3.5, 0.88, { fontSize: 9.5 });
  });
  s.addNotes("About 40 s. Where it runs. The phone holds the Flutter app and the optional Unity courtroom, and talks only to our API and the courtroom service. The application server runs the API, the courtroom service and PostgreSQL; the database never leaves it. A tunnel relay connects it to two GPU hosts: one runs the writer, Qwen4, the other the 8B encoder and reranker. Today that is a laptop and two Kaggle sessions; in production a cloud server and a cloud GPU or our own hardware; that choice is still open. Transition: those GPU hosts run the AI, which is the next chapter.");

  // 10. How the models work together (native diagram from SRS Figure 11, built step by step on click)
  s = newSlide("CONTENT", "AI");
  frame(s, "PROPOSED AI / ML MODELS", "SRS 2.8  |  APPENDIX B: AI MODELS  |  TEST SPLIT, SCORED ONCE", "How the models work together to give one answer",
    "Search and ranking choose the law; the gate decides if it is enough; the writer only explains it; checks decide if it is shown.");
  {
    const MINT = "D7E5DE", GATE = "F3E7CB", OFF = "F3EFE6", RED = "F6E6E1";
    const BW = 1.15, BH = 1.05, STEP = 1.53, Y = 2.02, CY = Y + BH / 2;
    const bx = (i) => 0.75 + i * STEP;
    const node = (i, title, sub, fill, g, shape = pres.shapes.ROUNDED_RECTANGLE, tcol = PINE, scol = INK) => {
      const n = A(g, "click", "n" + i);
      s.addShape(shape, { x: bx(i), y: Y, w: BW, h: BH, rectRadius: 0.08, fill: { color: fill }, line: { color: PINE, width: 1 }, shadow: shadow(), objectName: n });
      txt(s, [{ text: title, options: { bold: true, color: tcol, breakLine: true } }, { text: sub, options: { color: scol, fontSize: 8 } }], bx(i) + 0.05, Y + (shape === pres.shapes.CAN ? 0.12 : 0), BW - 0.1, BH, { fontSize: 10, align: "center", valign: "middle", objectName: n });
    };
    const link = (i, label, g) => {            // arrow from node i to node i+1, label under it
      const n = A(g, "click", "l" + i);
      arrow(s, bx(i) + BW, CY, bx(i + 1), CY, { color: BRASS, width: 1.75, name: n });
      if (label) txt(s, label, bx(i) + BW - 0.06, CY + 0.06, STEP - BW + 0.12, 0.2, { fontSize: 7, color: DEEP, align: "center", objectName: n });
    };
    const side = (x, w, title, sub, fill, g, tag) => {
      const n = A(g, "click", tag);
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 3.5, w, h: 0.78, rectRadius: 0.08, fill: { color: fill }, line: { color: fill === RED ? OXIDE : PINE, width: 0.75 }, objectName: n });
      txt(s, [{ text: title, options: { bold: true, color: fill === RED ? OXIDE : PINE, breakLine: true } }, { text: sub, options: { color: INK, fontSize: 8 } }], x + 0.1, 3.5, w - 0.2, 0.78, { fontSize: 9.5, valign: "middle", objectName: n });
      return n;
    };
    // click 1: find the law
    node(0, "Question", "English, Urdu or Roman Urdu", CARD, 1);
    link(0, "", 1);
    node(1, "Encoder", "Qwen3-Embedding-8B", MINT, 1);
    link(1, "vector", 1);
    node(2, "PostgreSQL", "BM25 + 8B vectors; law in force on the date", OFF, 1, pres.shapes.CAN);
    const nb = side(3.25, 2.3, "Corpus building (offline)", "once per law: PyMuPDF; OCR by Tesseract, Surya, Qwen3-VL; 8B vectors", OFF, 1, "build");
    arrow(s, bx(2) + BW / 2, 3.5, bx(2) + BW / 2, Y + BH, { color: INK, width: 1.25, name: nb });
    // click 2: rank and decide
    link(2, "top 50", 2);
    node(3, "Reranker", "Qwen3-Reranker-8B", MINT, 2);
    link(3, "scores", 2);
    node(4, "Gate", "calibrated classifier: is the evidence enough?", GATE, 2);
    // click 3: the refusal branch
    const na = side(6.4, 2.1, "Not enough: abstain", "says what was searched; nearest provisions shown apart", RED, 3, "abstain");
    arrow(s, bx(4) + BW / 2, Y + BH, bx(4) + BW / 2, 3.5, { color: OXIDE, width: 1.5, name: na });
    // click 4: write, check, render
    link(4, "packet", 4);
    node(5, "Writer", "Qwen4-35B-A3B; no tools, no web", MINT, 4);
    link(5, "IDs only", 4);
    node(6, "Checks", "each claim against its source; no advice", CARD, 4);
    link(6, "", 4);
    node(7, "Answer", "citations rendered from records", PINE, 4, pres.shapes.ROUNDED_RECTANGLE, CARD, "E9E4D6");
    const nf = side(9.6, 2.0, "A claim fails", "nothing the writer wrote is shown; the sources are listed", RED, 4, "fail");
    arrow(s, bx(6) + BW / 2, Y + BH, bx(6) + BW / 2, 3.5, { color: OXIDE, width: 1.5, name: nf });
    // legend (always shown)
    [[MINT, "model on a GPU host"], [GATE, "the evidence gate"], [CARD, "rules on the API server"], [OFF, "data, built before serving"]].forEach((l, i) => {
      const x = 0.75 + i * 2.35;
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 4.42, w: 0.22, h: 0.16, rectRadius: 0.03, fill: { color: l[0] }, line: { color: PINE, width: 0.5 } });
      txt(s, l[1], x + 0.3, 4.38, 2.0, 0.24, { fontSize: 8.5, color: INK, valign: "middle" });
    });
    // click 5: what each part measured
    const res = [
      ["ENCODER", ".951", "search recall@50 (bge-m3: .743); Urdu .956"],
      ["RERANKER", ".775", "ranking NDCG@10 on test, up from .531"],
      ["GATE", ".941", "precision of answers let through; .952 of unanswerable refused"],
      ["WRITER", "2.9×", "faster than the previous writer, as accurate (36 vs 34 of 40)"],
      ["CHECKS + RENDERER", "192/192", "citations rendered from records, none by the model"],
    ];
    res.forEach((r, i) => {
      const x = 0.75 + i * 2.4, y = 4.78, n = A(5, "click", "r" + i);
      card(s, x, y, 2.25, 1.42, CARD, n);
      txt(s, r[0], x + 0.15, y + 0.1, 1.95, 0.2, { fontSize: 8, bold: true, color: BRASS, objectName: n, charSpacing: 0.3 });
      txt(s, r[1], x + 0.15, y + 0.3, 1.95, 0.45, { fontSize: 20, bold: true, color: PINE, fontFace: HEAD, valign: "middle", objectName: n });
      txt(s, r[2], x + 0.15, y + 0.8, 1.95, 0.55, { fontSize: 8.5, color: INK, objectName: n });
    });
    banner(s, "Fine-tuning: writer LoRA on 3,153 checked corpus examples (paused at step 110 of 198); courtroom set from public hearings", 6.42, A(5, "click", "banner"));
  }
  s.addNotes("About 75 s; five clicks, the heart of the design. [click] A question arrives in English, Urdu or Roman Urdu. The 8B encoder turns it into a vector, and PostgreSQL searches words and meaning together, only among provisions in force on the date asked. The corpus was built and embedded beforehand. [click] The 8B reranker orders the top 50, and a calibrated gate decides whether the evidence is enough. [click] If not, the system abstains: it says what it searched and shows the nearest provisions apart from any answer. There is no fallback to model memory. [click] If it is enough, the writer, Qwen4, receives one sealed packet and returns claims citing source IDs only. Every claim is checked against its source; if one fails, nothing the writer wrote is shown. Citations are filled in from the database. [click] The measured results, on 195 held-out test questions scored once: recall .951, ranking .775, .941 precision on answers let through, the writer 2.9 times faster than the previous one at equal accuracy, and 192 of 192 citations from records. Transition: how did we choose these four models?");

  // 11. Model selection evidence (charts)
  s = newSlide("CONTENT", "AI");
  frame(s, "MODEL SELECTION", "SAME QUESTIONS, SAME SCORER", "How we chose: every candidate tested on the same questions",
    "Ranking quality (NDCG@10) on our development questions; the model we serve is shown in pine.");
  const emb = [["Qwen3-Embedding-8B", 0.770], ["Linq-Embed-Mistral*", 0.754], ["e5-mistral-7b", 0.686], ["gte-Qwen2-7B", 0.667], ["arctic-embed-l-v2", 0.658], ["bge-m3", 0.647], ["multilingual-e5-large", 0.604], ["Qwen3-Embedding-0.6B", 0.560]];
  const rr = [["Qwen3-Reranker-8B", 0.832], ["bge-reranker-v2-gemma", 0.822], ["Qwen3-Reranker-4B", 0.782], ["mxbai-rerank-large-v2", 0.685]];
  function twoSeries(arr) {
    const labels = arr.map((a) => a[0]).reverse();
    const vals = arr.map((a) => a[1]).reverse();
    const n = vals.length;
    return [
      { name: "Served", labels, values: vals.map((v, i) => (i === n - 1 ? v : 0)) },
      { name: "Tested", labels, values: vals.map((v, i) => (i === n - 1 ? 0 : v)) },
    ];
  }
  const chartOpts = (title) => ({
    barDir: "bar", barGrouping: "stacked", chartColors: [THEME.colors.accent1, "B9B09C"],
    showTitle: true, title, titleFontSize: 12, titleColor: THEME.colors.accent1, titleFontFace: "+mn-lt",
    showValue: true, dataLabelPosition: "inEnd", dataLabelFormatCode: "#.000;;;", dataLabelColor: "FFFFFF", dataLabelFontSize: 9, dataLabelFontFace: "+mn-lt",
    catAxisLabelColor: THEME.colors.accent6, catAxisLabelFontSize: 9, catAxisLabelFontFace: "+mn-lt",
    valAxisHidden: true, valAxisMinVal: 0, valAxisMaxVal: 0.9, valGridLine: { style: "none" }, catGridLine: { style: "none" },
    showLegend: false, barGapWidthPct: 45,
  });
  card(s, 0.75, 2.0, 6.0, 4.2);
  s.addChart(pres.charts.BAR, twoSeries(emb), Object.assign({ x: 0.9, y: 2.1, w: 5.7, h: 3.75 }, chartOpts("Embedders (8 tested)")));
  txt(s, "* Linq-Embed-Mistral is licensed for non-commercial use only, so it was excluded.", 0.95, 5.85, 5.6, 0.25, { fontSize: 8.5, italic: true, color: DEEP });
  card(s, 6.95, 2.0, 5.65, 2.45);
  s.addChart(pres.charts.BAR, twoSeries(rr), Object.assign({ x: 7.1, y: 2.08, w: 5.35, h: 2.3 }, chartOpts("Rerankers (4 GPU candidates)")));
  card(s, 6.95, 4.6, 5.65, 1.6);
  txt(s, "Rejected after testing", 7.15, 4.68, 5.3, 0.26, { fontSize: 11.5, bold: true, color: OXIDE });
  txt(s, [
    { text: "Legal-domain LLMs (Saul-7B, SaulLM-54B, Indian-legal gpt-oss-20B): 0, 0 and 1 of 39 answers verified; they wrote their own section numbers", options: { bullet: true, breakLine: true } },
    { text: "Claim-checking models: best AUROC .856, yet each rejected correct legal claims; deterministic checks used instead", options: { bullet: true, breakLine: true } },
    { text: "Urdu translators: none improved search; Urdu questions are searched as written", options: { bullet: true } },
  ], 7.15, 4.98, 5.3, 1.18, { fontSize: 9, paraSpaceAfter: 2 });
  s.addNotes("About 50 s. Every candidate was scored on the same development questions by the same evaluator. Left: eight embedders; ours is best among those we may use (Linq is non-commercial). Right: rerankers; ours is best. Below: what failed. Legal-domain models answered from memory and invented section numbers, which our checks reject. That is why we do not trust a model's legal knowledge: we ground it. Transition: that is the engine; now what the user sees.");

  // 12. UI 1
  const shot = (s, file, x, y, w, cap) => {
    const h = w * 2400 / 1080;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x - 0.04, y: y - 0.04, w: w + 0.08, h: h + 0.08, rectRadius: 0.08, fill: { color: CARD }, line: { color: HEX.line, width: 0.75 }, shadow: shadow() });
    s.addImage({ path: path.join(DOCS, "wireframes", file), x, y, w, h, altText: cap });
    txt(s, cap, x - 0.1, y + h + 0.1, w + 0.2, 0.4, { fontSize: 9.5, bold: true, color: PINE, align: "center" });
  };
  s = newSlide("CONTENT", "SCREENS");
  frame(s, "UI WIREFRAMES  ·  1 OF 3", "SCREENSHOTS OF THE BUILT APP  |  SRS 3.1", "UI: sign in, ask, and read the law as at a date",
    "Stamp-paper design: parchment, pine and brass; Georgia-style serif for law, a clean sans for the interface.");
  [["12-sign-in.png", "Sign in (proposed)"], ["01-discover.png", "Discover: Ask Nizam"], ["02-library.png", "Library: most cited first"], ["03-law.png", "A law and its status"], ["05-reader.png", "A section as at a date"], ["15-search-lexical.png", "Combined search"]]
    .forEach((f, i) => shot(s, f[0], 0.85 + i * 2.0, 1.98, 1.8, f[1]));
  s.addNotes("About 40 s. These are screenshots of the built app, used as the wireframes, in the order a user meets them. Sign-in is proposed, drawn but not connected. Discover holds Ask Nizam. The library lists every law, most cited first. A law shows its status, for example 'Treated as in force' where force is presumed. The reader shows a section as it stood on the chosen date. Search combines words, meaning and citations.");

  // 13. UI 2
  s = newSlide("CONTENT", "SCREENS");
  frame(s, "UI WIREFRAMES  ·  2 OF 3", "SCREENSHOTS OF THE BUILT APP  |  SRS 3.1", "UI: judgments and the document factory",
    "Judgments open onto the laws they cite; documents end in a checklist of how and where to submit.");
  [["06-judgments.png", "Courts held"], ["07-court.png", "A court, newest first"], ["08-judgment.png", "A judgment and its laws"], ["09-documents.png", "Choose a template"], ["10-document-form.png", "Fill it in"], ["11-document-checklist.png", "How and where to submit"]]
    .forEach((f, i) => shot(s, f[0], 0.85 + i * 2.0, 1.98, 1.8, f[1]));
  s.addNotes("About 40 s. Judgments: the twelve courts held, a court's judgments newest first, and a judgment with the laws it cites, linked as they stood on the decision date. Documents: 44 reviewed templates, a form with each field validated, and a checklist of stamp paper, signing, witnesses and where to submit, with sources. The model writes nothing in a document. Transition: the last section of the app is the courtroom.");

  // 14. Nomosphere
  s = newSlide("CONTENT", "SCREENS");
  frame(s, "UI WIREFRAMES  ·  3 OF 3", "NOMOSPHERE  |  SRS 4.6", "Nomosphere: practise a hearing before an AI bench",
    "A 3D courtroom on the phone: the user argues as counsel; an AI judge and opposing counsel answer from the case record.");
  const ns = (file, x, y, w) => {
    const h = w * 720 / 1600;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x - 0.04, y: y - 0.04, w: w + 0.08, h: h + 0.08, rectRadius: 0.06, fill: { color: DARK }, line: { color: BRASS, width: 0.75 }, shadow: shadow() });
    s.addImage({ path: path.join(DOCS, "screens", file), x, y, w, h });
    return h;
  };
  const hBig = ns("21-nomosphere-submission.png", 0.8, 2.0, 7.4);
  txt(s, "Counsel's opening submission, typed or spoken", 0.8, 2.0 + hBig + 0.1, 7.4, 0.25, { fontSize: 9.5, bold: true, color: PINE, align: "center" });
  const hs = ns("20-nomosphere-menu.png", 8.5, 2.0, 4.1);
  txt(s, "The case and the hearing menu", 8.5, 2.0 + hs + 0.08, 4.1, 0.22, { fontSize: 9.5, bold: true, color: PINE, align: "center" });
  const y2 = 2.0 + hs + 0.42;
  const hs2 = ns("22-nomosphere-bench.png", 8.5, y2, 4.1);
  txt(s, "The bench weighs it and questions counsel", 8.5, y2 + hs2 + 0.08, 4.1, 0.22, { fontSize: 9.5, bold: true, color: PINE, align: "center" });
  const nsp = [["Law quoted from the corpus", "never from model memory (FR-SIM-2)"], ["Verdict labelled practice", "never a prediction (FR-SIM-3)"], ["Real courtroom speech", "fine-tuning set from transcribed Supreme Court hearings"]];
  nsp.forEach((p, i) => {
    const x = 0.8 + i * 2.5, y = 5.75;
    txt(s, [{ text: p[0], options: { bold: true, color: PINE, breakLine: true } }, { text: p[1], options: { color: INK } }], x, y, 2.35, 0.6, { fontSize: 9.5 });
  });
  s.addNotes("About 40 s. Nomosphere, the practice courtroom. The user chooses a fictional case and argues as counsel, typing or speaking. The judge and opposing counsel respond from the case packet; any law cited is quoted from our corpus. The verdict is labelled practice feedback, never a prediction. The courtroom's language comes from a fine-tuning set transcribed from public Supreme Court hearings. Transition: so the screens exist; the next chapter shows that requirements, design and screens fit together, and how well.");

  // 15. Requirement-to-design mapping
  s = newSlide("CONTENT", "PROVE");
  frame(s, "REQUIREMENT-TO-DESIGN MAPPING", "SRS APPENDIX F", "Requirement-to-design mapping: features to layers",
    "A filled dot means the layer delivers the feature today; an open dot means planned. Full mapping with code paths in SRS Appendix F.");
  const cols = ["L1\nCorpus", "L2\nStorage", "L3\nRetrieval", "L4\nGeneration", "L5\nServices", "L6\nAPI", "L7\nApp"];
  const map = [
    ["Law Library", "FR-LIB-1 to 8", [1, 1, 0, 0, 0, 1, 1], "ERD: laws; sequence: search and read"],
    ["Combined Search", "FR-SRCH-1 to 5", [0, 1, 1, 0, 0, 1, 1], "Sequence: search and read; AI models"],
    ["Ask Nizam", "FR-ASK-1 to 13", [0, 1, 1, 1, 0, 1, 1], "Activity: how an answer is given; state"],
    ["Judgments", "FR-JDG-1 to 9", [1, 1, 1, 0, 1, 1, 1], "ERD: judgments; class"],
    ["Document factory", "FR-DOC-1 to 8", [0, 0, 0, 0, 1, 1, 1], "Sequence: prepare a document"],
    ["Nomosphere", "FR-SIM-1 to 7", [0, 1, 0, 0, 1, 0, 1], "Sequence: a hearing; deployment"],
    ["Corpus pipeline", "FR-ADM-1 to 7", [1, 1, 0, 0, 0, 0, 0], "Activity: corpus pipeline; state: a law"],
    ["Accounts", "FR-ACC-1 to 6", [0, 2, 0, 0, 0, 2, 1], "Use case; sign-in screen"],
    ["Offline pack", "FR-OFF-1 to 4", [0, 2, 0, 0, 0, 0, 2], "Deployment"],
  ];
  const X0 = 0.75, Y0 = 2.0, wF = 1.75, wR = 1.35, wC = 0.82, wD = 3.0, hH = 0.5, hR = 0.43;
  const xc = X0 + wF + wR;
  card(s, X0, Y0, wF + wR + 7 * wC + wD + 0.1, hH + map.length * hR + 0.12);
  txt(s, "Feature", X0 + 0.12, Y0 + 0.05, wF, hH - 0.1, { fontSize: 9.5, bold: true, color: DEEP, valign: "bottom" });
  txt(s, "Requirements", X0 + wF, Y0 + 0.05, wR, hH - 0.1, { fontSize: 9.5, bold: true, color: DEEP, valign: "bottom" });
  cols.forEach((c, j) => txt(s, c, xc + j * wC, Y0 + 0.04, wC, hH - 0.06, { fontSize: 8.5, bold: true, color: DEEP, align: "center", valign: "bottom" }));
  txt(s, "Diagrams (SRS Appendix B)", xc + 7 * wC + 0.1, Y0 + 0.05, wD, hH - 0.1, { fontSize: 9.5, bold: true, color: DEEP, valign: "bottom" });
  map.forEach((r, i) => {
    const y = Y0 + hH + i * hR;
    if (i % 2 === 0) s.addShape(pres.shapes.RECTANGLE, { x: X0 + 0.06, y, w: wF + wR + 7 * wC + wD - 0.02, h: hR, fill: { color: "F1ECDF" }, line: { color: "F1ECDF", width: 0 } });
    txt(s, r[0], X0 + 0.12, y, wF - 0.1, hR, { fontSize: 10.5, bold: true, color: PINE, valign: "middle" });
    txt(s, r[1], X0 + wF, y, wR, hR, { fontSize: 9, valign: "middle" });
    r[2].forEach((v, j) => {
      if (!v) return;
      const d = 0.2, cx = xc + j * wC + (wC - d) / 2, cy = y + (hR - d) / 2;
      s.addShape(pres.shapes.OVAL, { x: cx, y: cy, w: d, h: d, fill: v === 1 ? { color: PINE } : { color: CARD }, line: { color: v === 1 ? PINE : BRASS, width: 1.5 } });
    });
    txt(s, r[3], xc + 7 * wC + 0.1, y, wD - 0.1, hR, { fontSize: 9, valign: "middle" });
  });
  s.addNotes("About 45 s. Each feature traced to the layers that deliver it and the diagram that shows it. Ask Nizam runs through storage, retrieval, generation, API and the app, shown in the activity diagram. The document factory lives in services. Open dots are planned: accounts and the offline pack. Appendix F also names the code path and API route for each row. Transition: the mapping shows where each requirement lives; next, how well the quality requirements are met.");

  // 16. NFR measured
  s = newSlide("CONTENT", "PROVE");
  frame(s, "NON-FUNCTIONAL REQUIREMENTS", "SRS 5.1 TO 5.5  |  TEST SPLIT, SCORED ONCE", "Quality requirements: measured, not claimed",
    "Measured on 195 held-out test questions that were never used for tuning, on the testing setup (laptop server, Kaggle GPUs).");
  const met = [[".951", "search recall@50", "target .90"], [".775", "ranking NDCG@10", "target .75"], [".941", "answer precision", "170 of 195 passed the gate"], [".952", "unanswerable refused", "no fallback to memory"], ["192/192", "citations from records", "none written by the model"], ["≥ .999", "text extraction accuracy", "against a second extractor"]];
  met.forEach((m, i) => {
    const x = 0.75 + (i % 3) * 2.62, y = 2.0 + Math.floor(i / 3) * 1.62;
    card(s, x, y, 2.45, 1.45);
    pill(s, x + 0.18, y + 0.16, 2.09, 0.58, PINE, m[0], { fontSize: 20, fontFace: HEAD });
    txt(s, m[1], x + 0.18, y + 0.8, 2.09, 0.28, { fontSize: 10.5, bold: true, color: PINE });
    txt(s, m[2], x + 0.18, y + 1.08, 2.09, 0.28, { fontSize: 9 });
  });
  card(s, 8.75, 2.0, 3.85, 1.6);
  txt(s, [{ text: "Safety and security (built)", options: { bold: true, color: PINE, fontSize: 11.5, breakLine: true } }], 8.95, 2.1, 3.5, 0.3, {});
  txt(s, [
    { text: "Repealed or out-of-area law never served as operative", options: { bullet: true, breakLine: true } },
    { text: "Secrets in files only; every GPU upload private", options: { bullet: true, breakLine: true } },
    { text: "Names withheld in sexual-offence, minor, family and medical judgments", options: { bullet: true } },
  ], 8.95, 2.45, 3.5, 1.1, { fontSize: 9.5, paraSpaceAfter: 3 });
  card(s, 8.75, 3.75, 3.85, 1.32, "F6E6E1");
  txt(s, "Not yet met, stated openly", 8.95, 3.83, 3.5, 0.28, { fontSize: 11.5, bold: true, color: OXIDE });
  txt(s, [
    { text: "Answer time about 2.5 min end to end through the test tunnel (target 60 s)", options: { bullet: true, breakLine: true } },
    { text: "Gate refuses some answerable questions: strict abstention precision .74 (target .90)", options: { bullet: true } },
  ], 8.95, 4.13, 3.5, 0.9, { fontSize: 9.5, paraSpaceAfter: 3 });
  card(s, 0.75, 5.25, 11.85, 0.82);
  txt(s, "PERFORMANCE", 0.95, 5.33, 2.0, 0.22, { fontSize: 8.5, bold: true, color: DEEP });
  [["Provision text", "about 10 ms (under 1 s): met"], ["Warm search", "about 8.6 s (under 10 s): met"], ["Repeated question", "served from the cache: met"], ["Smooth scrolling", "section list: partly met"]].forEach((pf, i) => {
    txt(s, [{ text: pf[0] + "  ", options: { bold: true, color: PINE } }, { text: pf[1], options: { color: INK } }], 0.95 + i * 2.92, 5.6, 2.85, 0.4, { fontSize: 9.5 });
  });
  banner(s, "The remedy for a cautious gate is more annotated data, never a lower threshold (INV-2)", 6.3);
  s.addNotes("About 50 s. Quality requirements are measured on 195 held-out questions scored once. Search recall .951 against a .90 target, ranking .775 against .75, .941 precision on answers given, .952 of unanswerable questions refused, every citation from records. We state what is not met: answers take about 2.5 minutes through the test tunnel, and the gate is cautious. We will not lower its threshold to look better. Transition: these results also answer what the panel asked us last time.");

  // 17. Panel questions answered
  s = newSlide("CONTENT", "PROVE");
  frame(s, "PRESENTATION I FEEDBACK", "PANEL RESPONSES DOCUMENT", "The panel's questions from Presentation I, answered",
    "Each answer is built into the system and measured; the full responses are in the separate panel-response document.");
  const qa = [
    ["Can we trust it to find the right law and not fabricate?", "The model cannot write a reference; a gate refuses thin evidence; every claim is checked before it is shown", "192/192 citations from records"],
    ["Are the sources credible and authentic?", "Official portals and court sites only; address, date and hash for every file; 59-criterion audit before release", "10,887 source records"],
    ["Can the outputs be validated?", "Checks before display, scoring on held-out questions, a source per sentence, and a replay record", "lawyer review: 94.1% faithful"],
    ["Citizens or lawyers?", "Both, on one grounded engine; a reading mode changes the depth, never the law", "4 reading modes"],
    ["Better than international tools for Pakistan?", "Law of every territory as at a date, Pakistan's precedent rules, Urdu and Roman Urdu, no invented citations", "8 jurisdictions, 12 courts"],
    ["How is it kept up to date?", "New laws, amendments and rulings land as new dated versions; daily, weekly and monthly jobs planned", "4,084 → 10,809 laws since Sep"],
  ];
  qa.forEach((q, i) => {
    const x = 0.75 + (i % 3) * 4.0, y = 2.0 + Math.floor(i / 3) * 2.2;
    card(s, x, y, 3.75, 2.02);
    txt(s, "Q" + i, x + 0.2, y + 0.16, 0.5, 0.3, { fontSize: 13, bold: true, color: BRASS, fontFace: HEAD });
    txt(s, q[0], x + 0.68, y + 0.14, 2.9, 0.48, { fontSize: 10.5, bold: true, color: PINE, valign: "middle" });
    txt(s, q[1], x + 0.2, y + 0.7, 3.35, 0.78, { fontSize: 9.5 });
    pill(s, x + 0.2, y + 1.52, 3.35, 0.34, TEAL, q[2], { fontSize: 9.5 });
  });
  s.addNotes("About 50 s. Last time the panel asked how we validate the model, verify sources, check outputs, who the users are, how we compare internationally and how we update. Each is now answered by the design: the model cannot write a reference, sources are official and traced, every claim is checked, one engine serves citizens and lawyers, and updates land as new dated versions. A lawyer reviewed 579 claims and found 94.1 percent faithful; each error class was fixed in the check that missed it. Transition: last chapter, how four people did this.");

  // 18. Task breakdown on GitHub Projects
  s = newSlide("CONTENT", "TEAM");
  frame(s, "TASK BREAKDOWN AND ALLOCATION", "NOTION  →  GITHUB PROJECTS  |  SRS APPENDIX G", "Task breakdown: 20 work packages on GitHub Projects",
    "First distribution planned in Notion; from then on GitHub Projects, branches and the decision log tracked every task.");
  const bw = 7.35, bh = bw * 1862 / 2960;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.71, y: 1.96, w: bw + 0.08, h: bh + 0.08, rectRadius: 0.05, fill: { color: "FFFFFF" }, line: { color: HEX.line, width: 0.75 }, shadow: shadow() });
  s.addImage({ path: path.join(DOCS, "screens", "30-project-board.png"), x: 0.75, y: 2.0, w: bw, h: bh, altText: "GitHub Projects board with 20 work packages" });
  txt(s, [{ text: "github.com/users/bilalahmadsheikh/projects/1", options: { hyperlink: { url: "https://github.com/users/bilalahmadsheikh/projects/1" }, color: TEAL } }, { text: "  (public: owner, status, start and end per package)" }], 0.75, 2.0 + bh + 0.14, bw, 0.25, { fontSize: 9 });
  const owners = [
    ["Wali Mohammad Khan", "Sources and collection", "Official source for every law and court; scrapers; 10,887 source records and 64,273 judgments", TEAL],
    ["Bilal Ahmad Sheikh", "Database, corpus, answer pipeline", "Architecture; PostgreSQL; segmentation and audit; retrieval, gate, generation; API and app shell", PINE],
    ["Muhammad Muzzammil Idrees", "Document factory", "Document research; 44 templates in 9 categories; backend, Documents section, submission guides", BRASS],
    ["Muhammad Ammar", "Nomosphere courtroom", "Supreme Court hearing transcripts and fine-tuning set; courtroom service; Unity 3D app", OXIDE],
  ];
  owners.forEach((o, i) => {
    const y = 1.98 + i * 1.12;
    card(s, 8.65, y, 3.95, 1.0);
    s.addShape(pres.shapes.OVAL, { x: 8.8, y: y + 0.14, w: 0.32, h: 0.32, fill: { color: o[3] }, line: { color: o[3], width: 0 } });
    txt(s, o[0], 9.22, y + 0.1, 3.3, 0.22, { fontSize: 10.5, bold: true, color: PINE });
    txt(s, o[1], 9.22, y + 0.32, 3.3, 0.2, { fontSize: 9, bold: true, color: DEEP });
    txt(s, o[2], 8.82, y + 0.56, 3.68, 0.42, { fontSize: 8.5 });
  });
  txt(s, "Model research and fine-tuning data were shared by all four.", 8.65, 6.47, 3.95, 0.25, { fontSize: 9, italic: true, color: DEEP });
  s.addNotes("About 45 s. Tasks were first distributed in Notion; then GitHub Projects became the tool: 20 work packages, each with an owner, start and end date and status, on a public board linked to the repository. Each member owned one part end to end, including its section of the app: Wali the sources, Bilal the database and answer pipeline, Muzzammil the document factory, Ammar Nomosphere. Transition: and when each part happened.");

  // 19. Timeline
  s = newSlide("CONTENT", "TEAM");
  frame(s, "WORK PLAN AND TIMELINE", "AUG TO DEC 2026  |  LAYER ORDER", "Work plan: four parallel tracks, built in layer order",
    "Dates from the decision log and git history; each member worked on a branch from September and merged on 5 to 8 December.");
  const gx0 = 4.6, gx1 = 12.5, day0 = Date.UTC(2026, 7, 1), dayN = Date.UTC(2026, 11, 10);
  const dx = (d) => gx0 + (d - day0) / (dayN - day0) * (gx1 - gx0);
  const D = (m, d) => Date.UTC(2026, m - 1, d);
  card(s, 0.75, 1.95, 11.85, 4.85);
  const months = [["Aug", D(8, 1)], ["Sep", D(9, 1)], ["Oct", D(10, 1)], ["Nov", D(11, 1)], ["Dec", D(12, 1)]];
  months.forEach((m) => {
    s.addShape(pres.shapes.LINE, { x: dx(m[1]), y: 2.1, w: 0, h: 4.55, line: { color: HEX.line, width: 0.75, dashType: "dash" } });
    txt(s, m[0], dx(m[1]) + 0.05, 2.05, 0.6, 0.22, { fontSize: 9, bold: true, color: DEEP });
  });
  const own = { All: INK, Wali: TEAL, Bilal: PINE, Muzzammil: BRASS, Ammar: OXIDE };
  const tasks = [
    ["Architecture and specification documents", "All", D(8, 28), D(8, 31)],
    ["Source survey and statute scrapers", "Wali", D(8, 1), D(9, 30)],
    ["Extraction, segmentation, audit, release", "Bilal", D(9, 1), D(10, 31)],
    ["Supreme Court hearings transcribed: fine-tune set", "Ammar", D(9, 1), D(10, 31)],
    ["Document research: which documents, why", "Muzzammil", D(10, 1), D(11, 30)],
    ["Data layer: law as at a date", "Bilal", D(11, 11), D(11, 17)],
    ["ICT, AJK and Gilgit-Baltistan landed", "Wali", D(11, 14), D(11, 15)],
    ["Golden sets: 500 test questions", "All", D(11, 16), D(11, 21)],
    ["Retrieval, rerank, gate closed", "Bilal", D(11, 19), D(11, 21)],
    ["Judgment scrapers, twelve courts", "Wali", D(11, 22), D(11, 26)],
    ["Judgments in the database, precedent", "Bilal", D(11, 22), D(11, 28)],
    ["Nomosphere in the app: Unity, service, voice", "Ammar", D(11, 1), D(12, 8)],
    ["Generation: packet, checks, replay", "Bilal", D(11, 29), D(11, 30)],
    ["Model bake-offs and fine-tuning data", "All", D(11, 30), D(12, 8)],
    ["Document factory: 44 templates, backend, app", "Muzzammil", D(12, 1), D(12, 8)],
    ["Integration, live serving, this SRS", "All", D(12, 7), D(12, 9)],
  ];
  tasks.forEach((t, i) => {
    const y = 2.33 + i * 0.255;
    txt(s, t[0], 0.9, y, 3.6, 0.24, { fontSize: 8.5, color: TEXT, valign: "middle" });
    const x1 = dx(t[2]), x2 = Math.max(dx(t[3] + 86400000), x1 + 0.08);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x1, y: y + 0.03, w: x2 - x1, h: 0.18, rectRadius: 0.05, fill: { color: own[t[1]] }, line: { color: own[t[1]], width: 0 } });
  });
  Object.entries({ "Bilal": PINE, "Wali": TEAL, "Muzzammil": BRASS, "Ammar": OXIDE, "All four": INK }).forEach(([k, v], i) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 4.6 + i * 1.5, y: 6.5, w: 0.22, h: 0.14, rectRadius: 0.03, fill: { color: v }, line: { color: v, width: 0 } });
    txt(s, k, 4.88 + i * 1.5, 6.45, 1.1, 0.24, { fontSize: 8.5, bold: true, color: TEXT, valign: "middle" });
  });
  s.addNotes("About 40 s. Four tracks in parallel from September. The corpus came first, in layer order: sources, extraction and audit, the data layer, retrieval, judgments, then generation. Ammar's courtroom dataset ran from September, the app courtroom from November. Muzzammil researched documents in October and November and built the factory in December. Everything was integrated and served live on 7 and 8 December. Transition: what remains.");

  // 20. Next steps + thank you
  s = newSlide("DARK", "CLOSE");
  txt(s, "WHAT COMES NEXT", 0.9, 0.8, 6.0, 0.3, { fontSize: 10, bold: true, color: BRASS });
  txt(s, "Open items, in order", 0.9, 1.12, 6.0, 0.55, { fontSize: 24, bold: true, color: CARD, fontFace: HEAD });
  const nxt = [
    ["Lawyer-labelled test set and annotator agreement (κ)", "closes the generation exit gate"],
    ["Resume the writer's fine-tune from step 110 of 198", "kept only if it beats the base model on unseen laws"],
    ["Production hosting (TBD-2)", "cloud GPU or own hardware; brings answer time toward 60 s"],
    ["Accounts and the offline pack", "the 10 planned requirements"],
    ["Urdu answers, voice, and the 1,025 scanned laws", "TBD-6, TBD-7, TBD-9"],
  ];
  nxt.forEach((n, i) => {
    const y = 1.95 + i * 0.82;
    s.addShape(pres.shapes.OVAL, { x: 0.9, y: y + 0.04, w: 0.42, h: 0.42, fill: { color: TEAL }, line: { color: BRASS, width: 1 } });
    txt(s, String(i + 1), 0.9, y + 0.04, 0.42, 0.42, { fontSize: 12, bold: true, color: CARD, align: "center", valign: "middle", fontFace: HEAD });
    txt(s, [{ text: n[0], options: { bold: true, color: CARD, breakLine: true } }, { text: n[1], options: { color: "D9CDB5" } }], 1.5, y, 5.6, 0.62, { fontSize: 11 });
  });
  s.addShape(pres.shapes.LINE, { x: 7.65, y: 1.0, w: 0, h: 5.4, line: { color: BRASS, width: 1 } });
  txt(s, "Thank You", 7.9, 2.15, 4.8, 0.9, { fontSize: 44, bold: true, color: CARD, align: "center", fontFace: HEAD, valign: "middle" });
  txt(s, "for listening to our presentation on Nizam-e-Qanoon", 7.9, 3.05, 4.8, 0.35, { fontSize: 13, italic: true, color: "D9CDB5", align: "center", fontFace: HEAD });
  for (const ddx of [-0.38, 0, 0.38]) s.addShape(pres.shapes.DIAMOND, { x: 10.22 + ddx, y: 3.62, w: 0.16, h: 0.16, fill: { color: BRASS }, line: { color: BRASS, width: 0 } });
  txt(s, "Questions and Answers", 7.9, 4.05, 4.8, 0.4, { fontSize: 18, bold: true, color: BRASS, align: "center" });
  txt(s, "SRS v2.0 · panel responses · decision log · GitHub board", 7.9, 4.55, 4.8, 0.3, { fontSize: 10.5, color: "D9CDB5", align: "center" });
  s.addNotes("About 30 s. What is open, honestly: the lawyer-labelled test set, resuming the fine-tune, production hosting, accounts and the offline pack, Urdu answers and voice, and the scanned laws. Then thank the panel and invite questions. Supporting documents: SRS v2.0, the panel-response document, the decision log and the GitHub board.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})().catch((e) => { console.error(e); process.exit(1); });

