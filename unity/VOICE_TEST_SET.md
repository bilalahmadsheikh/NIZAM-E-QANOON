# Voice validation set

Run this set only through the configured server-side STT endpoint. Do not put a provider token in Unity or commit recorded audio. Capture consent, date, provider/model, language, exact transcript, latency, and notable errors for each sample.

| ID | Language / condition | Prompt | Accuracy | STT latency | Common/legal error | Status |
|---|---|---|---|---:|---|---|
| LOCAL-01 | English, generated Piper voice | “Counsel, you may proceed.” | 3/4 words exact | 1.006 s warm; 5.780 s model-load | `Counsel` → `Council` | completed 2026-08-21; endpoint self-check only |
| LOCAL-02 | Active HTTP loop, generated Piper voice | Piper WAV → STT → existing scripted `/session/respond` | reply returned | STT 0.916 s warm; TTS 0.214 s warm; backend 0.013 s | `Counsel` → `Council` | completed 2026-08-21; no Unity microphone hardware involved |
| EN-01 | English, live Unity microphone | Student opening response → STT → backend → judge TTS → next player turn | transcript accepted; two judge responses heard | runtime diagnostic available in Unity | none reported | completed 2026-08-21 |
| EN-02 | Pakistani English | “Under the Qanun-e-Shahadat Order, the document is relevant.” | pending | pending | Qanun-e-Shahadat | pending microphone trial |
| EN-03 | English, short | “Objection.” | pending | pending | premature end-of-speech | pending microphone trial |
| EN-04 | English, long | A complete two-minute appellate argument with party names and dates. | pending | pending | truncation/names | pending microphone trial |
| EN-05 | Silence / background noise | Five seconds of silence, then speech in a noisy room. | pending | pending | false transcript | pending microphone trial |
| UR-01 | Urdu | “جنابِ والا، میں گواہ سے سوال کرنا چاہتا ہوں۔” | pending | pending | script switching | pending microphone trial |
| RU-01 | Roman Urdu | “Janab-e-wala, main gawah se sawal karna chahta hoon.” | pending | pending | spelling variants | pending microphone trial |

Acceptance for English is transcript review plus a successful existing-backend turn; no automatic Unity correction is permitted. `LOCAL-01` and `LOCAL-02` prove the installed local endpoint and backend path only—they are not human/accent evaluations. Pakistani English, Urdu, and Roman Urdu remain investigation targets—not a release-quality claim—until this table contains measured results.
