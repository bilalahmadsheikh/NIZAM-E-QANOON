# The court's voices (D-434)

How the courtroom's people speak, what that rests on, and how to make or change it. The decision is D-434; the languages of
the court are D-435; the player's own voice is D-431 and D-438.

**The owner's ruling (28 Dec 2026).** The voices were slow, uneven and sounded generated. They should sound like real people,
good to listen to, with authority, wisdom, pace and expression, in the accent of the region, as in *Maamla Legal Hai*, *Suits*
and *Actor in Law*. No voice copies an actor or any other real person: each was designed from a written description.

## What the shows and the advocates teach

No published acoustic study of these shows was found. The pattern below comes from reviews, from interviews and from people
who teach advocacy, so it is a reading, not a measurement.

| Pattern | Seen or taught where | What the court does with it |
|---|---|---|
| Two counsel should not sound alike. The still one makes the loud one interesting | Om Puri's measured delivery against Fahad Mustafa's in *Actor in Law* ([Dawn](https://images.dawn.com/news/1176234/review-actor-in-law-makes-a-strong-case-for-fahad-mustafas-ascent-as-cinemas-golden-boy), [Newsline](https://newslinemagazine.com/?p=20323)) | State counsel presses; defence counsel is quiet and exact |
| Short, flat statements carry authority | Harvey Specter in *Suits* ([Hollywood Reporter](https://www.hollywoodreporter.com/tv/tv-features/gabriel-macht-suits-la-return-interview-1236188568/)) | The Judge's rulings are a few words, said once |
| Ordinary talk, not performance, is what feels real | *Maamla Legal Hai* ([Republic](https://www.republicworld.com/entertainment/ott/web-series/ravi-kishan-reveals-how-his-court-drama-maamla-legal-hai-is-different), [Tribune India](https://www.tribuneindia.com/news/movie-review/legally-hilarious-596476)) | Witnesses, and Urdu lines, are "talking, not reading" |
| A voice that varies in loudness persuades more | [Temple Law](https://law.temple.edu/aer/2020/01/23/its-how-you-say-it/) | Loudness is evened only part of the way, so a warning stays louder than an aside |
| The pause does the work | [Pirzada on Jinnah](https://www.nihcr.edu.pk/downloads/qa.pdf), [Frederick](https://inns.innsofcourt.org/media/164359/davidfrederick.outline.pdf), [the KP Judicial Academy's guide](https://advocatetanmoy.com/2020/05/01/pleading-conveyncing-and-oral-argument-khyber-pakhtunkhwa-judicial-academy-peshawar/) | A held pause before the last words of the question that matters, and after an answer that costs the witness something |
| Pakistani English gives each syllable its weight | [Erevna](https://journals.au.edu.pk/ojserevna/index.php/erevna/article/download/44/35/71) | Voices born in the region's languages, not British or American ones |

Also read: [Holland & Knight on delivery](https://www.hklaw.com/en/insights/media-entities/2024/12/podcast-voice-and-delivery),
[Ancient Art of Advocacy](https://advocacy.website/rhetoric/how-you-deliver-it/8-how-you-deliver-your-speech),
[Sandler](https://www.actl.com/wp-content/uploads/2024/11/The-Art-of-Persuasion-update-6.23.191.pdf),
[hesitation and certainty in speech](https://www.speech.kth.se/stance/papers/kirkland22_interspeech.pdf).

## How a line gets its voice

The service tries these in order (`simulation/service/app/voice.py`):

1. **Recorded.** The lines the case file and the court's rules fix, in the three languages of the court, are performed ahead of
   time by [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) (Apache-2.0) on a GPU and kept whole (`voice_pack.py`). They play
   at once. The pack holds 2,943 of them (296 minutes, 122 MB) for two trials: 1,773 for the murder trial, and
   1,170 more for the narcotics trial (2 Jan 2027, D-498), which also uses 494 lines of the first. In 243 hearings of each, played by
   script, all but a few dozen lines were in it. The online-blackmail trial is being rendered; until then the live voice says it.
2. **Live.** A line that a player's question or a model brings is said by
   [Indic-Mio](https://huggingface.co/SPRINGLab/Indic-Mio) (Apache-2.0) on the laptop's processor, in the same character's
   voice (`live_voice.py`). The first sentence is ready in about a second and a half on an idle laptop, and in 8 to 16 s on one
   that is also drawing the court. With a speech session connected that also holds the voice (D-454), a GPU does the heavy half and a
   sentence is ready in about 2 s, whatever else the laptop is doing; if the session does not answer, the laptop takes over.
3. **The voices before these** (Kokoro for English, Piper for Urdu), when neither is installed or a live line comes out wrong
   twice.

Each line carries a short note of who is speaking and what is happening (`delivery.py`): "calm, precise, low" for defence
counsel, then "slow, pointed, closing one door at a time" for a cross-question. The words are never changed by it.

## The accent

The largest gain came from two things, found by measuring:

- The reference voices were designed speaking Hindi or Urdu, not English. A voice so made keeps its accent in English.
- The words are given to the voice in Devanagari, English ones included (`accent.py`), and Roman Urdu through the court's own
  lexicon (`court_language.py`). Written in Latin letters, the live voice loses the accent.

| Voice | South Asian accent (0–1, by a classifier) | Naturalness (UTMOS, 1–5) |
|---|---|---|
| Before: Kokoro as cast | 0.42 | 4.38 |
| Live voice, English in Latin letters | 0.00 | 3.8 |
| Live voice, the same English in Devanagari | 0.95 | 3.29 |
| Recorded, Hindi-born voices | 1.00 | 4.17–4.36 |

The 4.17–4.36 is for the reference voices. The finished lines, performed with a manner and a moment, average less:

| Part | Lines | Words a second (median; slowest and fastest tenth) | UTMOS |
|---|---|---|---|
| Judge | 897 | 2.8 (2.1–3.5) | 3.94 |
| State counsel | 320 | 3.0 (2.2–3.9) | 3.62 |
| Defence counsel | 269 | 2.6 (2.1–3.4) | 4.01 |
| Narrator | 42 | 2.6 (2.1–2.9) | 3.30 |
| Accused | 26 | 2.5 (1.9–3.5) | 3.88 |
| Five witnesses | 216 | 2.5 to 3.8 | 3.43–3.91 |
| All, with the clerk's three | 1,773 | 2.8 (2.1–3.7) | 3.88 |

State counsel is quicker than defence counsel, and no two witnesses keep the same pace, as intended. These are machine scores:
UTMOS gives real court recordings only 2.2, so it cannot say what sounds human. The owner's ear can.

**Pauses.** The voice model sometimes stops for too long. Defence counsel's objections stood still for up to 1.6 s after "my
Lord!", which nobody objecting does. `build_pack.py` shortens a silence that is too long for its moment (`PAUSE`): 0.35 s in an
objection, 0.6 s in a ruling, up to 1 s where the pause says something, as when a witness concedes. The longest in an objection
is now about 0.55 s, and no word is touched.

## Making the pack

The pack is not in git (it is audio, and can be made again). Without it the court still speaks, by the live voice.

1. Lines: `tools/voices/court_lines.py` writes every fixed line with its part, moment and spoken form. It reads them from the
   case file and the rules in the code, not from hearings played by script, which never reach the unusual rulings.
2. Voices: `tools/kaggle/voice_design_kernel.py` designs candidates; `voice_score_kernel.py` scores them.
3. Render: `tools/kaggle/voice_render_kernel.py` makes three takes of each line and checks the words with a recogniser.
4. Pack: `tools/voices/build_pack.py --lines LINES --render DIR.. --refs REFS --voices voices.json --speaker MODEL --out simulation/voice_pack`.
   It keeps the best take that said the right words and lists every line that has none; the live voice says those. For another trial,
   `court_lines.py --case CASE`, then `build_pack.py --add`, which leaves the lines already held as they are.
5. A second hearing: `tools/voices/listen_again.py` sends each refused take to the court's own recogniser and prints both
   readings. Put the keys of those that were right after all in a file, each with its reason, and pass it to `build_pack.py`
   as `--accept` (`tools/voices/heard-again.txt` holds this pack's).
6. Live voice: `python simulation/service/setup_local_voice.py --live` (about 1.1 GB while installing; Linux or WSL).

`NQ_VOICE_PACK_DIR` and `NQ_LIVE_VOICE` point the service elsewhere.
