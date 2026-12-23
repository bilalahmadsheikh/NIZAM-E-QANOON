"""The courtroom voice bake-off (D-414): the same case lines read by each candidate text-to-speech model, scored the same
way, so a voice is chosen by measurement and by ear, not by reputation.

Candidates, each installed in its own virtual environment so one package pin cannot break another:
  baseline   the voices served today (Piper L2-ARCTIC / ur_PK, D-411), rendered by the service and read from the dataset
  kokoro     Kokoro-82M (Apache-2.0): its best-graded English voices and its Hindi voices reading English
  parler     Parler-TTS Large v1 (Apache-2.0): English, each part described in words (pace, pitch, tone)
  chatterbox Chatterbox (MIT, Resemble AI): English, its own voice; a GPU model, so for lines rendered ahead of time
  mms        MMS-TTS Urdu (facebook/mms-tts-urd-script_arabic, CC BY-NC 4.0): Urdu lines only
  indic      Indic Parler-TTS (Apache-2.0, gated): Indian English and Urdu; runs only when an HF_TOKEN secret is attached
Scores, for every rendering: UTMOS22 (predicted naturalness, 1-5; trained on English, so a guide only for Urdu),
Whisper large-v3 word and character error rates against the text, duration and words per second.
Outputs: /kaggle/working/scores.csv and /kaggle/working/audio.zip (every rendering, for listening).
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import textwrap
import time
import zipfile
from pathlib import Path

WORK = Path("/kaggle/working")
OUT = WORK / "out"
DATA = next(Path("/kaggle/input").rglob("lines.json")).parent
LINES = json.loads((DATA / "lines.json").read_text(encoding="utf-8"))


def log(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def venv(name: str, packages: list[str]) -> Path | None:
    """A candidate's own environment over the system packages; None (the candidate is skipped) if it cannot be made."""
    path = WORK.parent / f"venv-{name}"
    if not path.exists():
        # Kaggle's system Python has no ensurepip, so `-m venv` cannot make a pip; virtualenv carries its own.
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "virtualenv"], check=False)
        made = subprocess.run([sys.executable, "-m", "virtualenv", "-q", "--system-site-packages", str(path)], capture_output=True, text=True)
        if made.returncode:
            log(name, "environment failed, skipped:", made.stderr[-1500:])
            return None
    pip = [str(path / "bin" / "python"), "-m", "pip", "install", "-q"]
    for package in packages:
        result = subprocess.run(pip + package.split(), capture_output=True, text=True)
        if result.returncode:
            log(name, "pip failed for", package, result.stderr[-1500:])
    return path / "bin" / "python"


def uv_venv(name: str, python_version: str, packages: list[str], drop: tuple[str, ...] = ()) -> Path | None:
    """An environment on another Python, made by uv (Kokoro needs Python < 3.13; Kaggle's is 3.13). It does not see
    the system packages, so torch is installed into it."""
    path = WORK.parent / f"venv-{name}"
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "uv"], check=False)
    made = subprocess.run([sys.executable, "-m", "uv", "venv", "-q", "--python", python_version, str(path)], capture_output=True, text=True)
    if made.returncode:
        log(name, "environment failed, skipped:", made.stderr[-1500:])
        return None
    python = path / "bin" / "python"
    result = subprocess.run([sys.executable, "-m", "uv", "pip", "install", "-q", "--python", str(python)] + packages, capture_output=True, text=True)
    if result.returncode:
        log(name, "install failed:", result.stderr[-1500:])
    for package in drop:  # a dependency that breaks the import and is not needed
        subprocess.run([sys.executable, "-m", "uv", "pip", "uninstall", "-q", "--python", str(python), package], check=False)
    return python


def run(name: str, python: Path | None, code: str, timeout: int = 3600) -> bool:
    if python is None:
        return False
    script = WORK.parent / f"render_{name}.py"
    script.write_text(textwrap.dedent(code), encoding="utf-8")
    started = time.time()
    result = subprocess.run([str(python), str(script)], capture_output=True, text=True, timeout=timeout)
    log(name, "exit", result.returncode, f"{time.time() - started:.0f}s")
    print(result.stdout[-3000:], result.stderr[-4000:], flush=True)
    return result.returncode == 0


HEADER = f"""
import json, time, numpy as np, soundfile as sf
from pathlib import Path
LINES = json.loads(Path({str(DATA / 'lines.json')!r}).read_text(encoding='utf-8'))
OUT = Path({str(OUT)!r})
def save(candidate, line, audio, rate, seconds):
    folder = OUT / candidate; folder.mkdir(parents=True, exist_ok=True)
    sf.write(folder / (line['id'] + '.wav'), np.asarray(audio, dtype=np.float32).squeeze(), rate)
    (folder / (line['id'] + '.json')).write_text(json.dumps({{'seconds_to_render': seconds}}))
"""

KOKORO = HEADER + """
import torch
from kokoro import KPipeline
pipelines = {'a': KPipeline(lang_code='a'), 'b': KPipeline(lang_code='b')}
# The best-graded English voices (VOICES.md), and the Hindi voices reading English with English phonemes.
VOICES = {'af_heart': 'a', 'af_bella': 'a', 'am_michael': 'a', 'am_fenrir': 'a', 'am_onyx': 'a', 'am_puck': 'a',
          'bm_george': 'b', 'bm_fable': 'b', 'bm_daniel': 'b', 'bm_lewis': 'b',
          'hm_omega': 'a', 'hm_psi': 'a', 'hf_alpha': 'a', 'hf_beta': 'a'}
def render(voice, code, speed, name, only=None):
    for line in LINES:
        if line['lang'] != 'en' or (only and line['part'] != only): continue
        started = time.time()
        chunks = [audio for _, _, audio in pipelines[code](line['text'], voice=voice, speed=speed)]
        audio = np.concatenate([c.numpy() if hasattr(c, 'numpy') else np.asarray(c) for c in chunks])
        save(name, line, audio, 24000, time.time() - started)
    print('kokoro', name, 'done', flush=True)
for voice, code in VOICES.items():
    render(voice, code, 1.0, 'kokoro-' + voice)
# the storyteller: the deeper voices read the narration more slowly
for voice in ('am_fenrir', 'am_onyx', 'bm_george', 'bm_lewis', 'bm_daniel'):
    render(voice, VOICES[voice], 0.88, 'kokoro-' + voice + '-slow', only='narrator_01')
"""

PARLER_DESCRIPTIONS = {
    "narrator_01": "Jon speaks in a deep, low-pitched voice at a slow, measured pace, calm and grave, like a storyteller. Very clear audio, close-sounding.",
    "judge_01": "Gary speaks in a low-pitched, authoritative voice at a moderate pace, formal and unhurried. Very clear audio, slightly distant-sounding.",
    "prosecutor_01": "Mike speaks in a confident, firm voice at a brisk pace with an expressive delivery. Very clear audio.",
    "defence_01": "Laura speaks in a clear, confident voice at a moderate pace with an expressive delivery. Very clear audio.",
    "witness_01": "Lea speaks softly and a little hesitantly at a slightly slow pace, with a slightly expressive tone. Very clear audio, close-sounding.",
    "clerk_01": "Rick speaks loudly and quickly in a high-pitched, projecting voice. Very clear audio, slightly distant-sounding.",
}

PARLER = HEADER + f"""
import torch
from parler_tts import ParlerTTSForConditionalGeneration
from transformers import AutoTokenizer
DESCRIPTIONS = {json.dumps(PARLER_DESCRIPTIONS)}
device = 'cuda:0'
model = ParlerTTSForConditionalGeneration.from_pretrained('parler-tts/parler-tts-large-v1').to(device)
tokenizer = AutoTokenizer.from_pretrained('parler-tts/parler-tts-large-v1')
torch.manual_seed(7)
for line in LINES:
    if line['lang'] != 'en': continue
    started = time.time()
    description = tokenizer(DESCRIPTIONS[line['part']], return_tensors='pt').to(device)
    prompt = tokenizer(line['text'], return_tensors='pt').to(device)
    audio = model.generate(input_ids=description.input_ids, attention_mask=description.attention_mask,
                           prompt_input_ids=prompt.input_ids, prompt_attention_mask=prompt.attention_mask)
    save('parler-large', line, audio.cpu().numpy(), model.config.sampling_rate, time.time() - started)
    print('parler', line['id'], flush=True)
"""

INDIC_SPEAKERS = {"narrator_01": "Thoma", "judge_01": "Thoma", "prosecutor_01": "Ravi", "defence_01": "Mary",
                  "witness_01": "Priya", "clerk_01": "Vikas"}
INDIC_STYLE = {
    "narrator_01": "speaks in a deep, low-pitched voice at a slow, measured pace, calm and grave, like a storyteller.",
    "judge_01": "speaks in a low-pitched, authoritative voice at a moderate pace, formal and unhurried.",
    "prosecutor_01": "speaks in a confident, firm voice at a brisk pace with an expressive delivery.",
    "defence_01": "speaks in a clear, confident voice at a moderate pace with an expressive delivery.",
    "witness_01": "speaks softly and a little hesitantly at a slightly slow pace.",
    "clerk_01": "speaks loudly and quickly in a projecting voice.",
}

INDIC = HEADER + f"""
import os, torch
from parler_tts import ParlerTTSForConditionalGeneration
from transformers import AutoTokenizer
SPEAKERS = {json.dumps(INDIC_SPEAKERS)}; STYLE = {json.dumps(INDIC_STYLE)}
device = 'cuda:0'
model = ParlerTTSForConditionalGeneration.from_pretrained('ai4bharat/indic-parler-tts', token=os.environ['HF_TOKEN']).to(device)
tokenizer = AutoTokenizer.from_pretrained('ai4bharat/indic-parler-tts', token=os.environ['HF_TOKEN'])
description_tokenizer = AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
torch.manual_seed(7)
for line in LINES:
    female = line['part'] in ('defence_01', 'witness_01')
    who = SPEAKERS[line['part']] if line['lang'] == 'en' else ('A female speaker' if female else 'A male speaker')
    text = who + ' ' + STYLE[line['part']] + ' The recording is of very high quality, with very clear audio.'
    started = time.time()
    description = description_tokenizer(text, return_tensors='pt').to(device)
    prompt = tokenizer(line['text'], return_tensors='pt').to(device)
    audio = model.generate(input_ids=description.input_ids, attention_mask=description.attention_mask,
                           prompt_input_ids=prompt.input_ids, prompt_attention_mask=prompt.attention_mask)
    save('indic-parler', line, audio.cpu().numpy(), model.config.sampling_rate, time.time() - started)
    print('indic', line['id'], flush=True)
"""

CHATTERBOX = HEADER + """
import torch
from chatterbox.tts import ChatterboxTTS
model = ChatterboxTTS.from_pretrained(device='cuda')
torch.manual_seed(7)
# exaggeration raises expressiveness; a lower cfg_weight slows and deepens the delivery (the storyteller)
for name, exaggeration, cfg in (('chatterbox', 0.5, 0.5), ('chatterbox-story', 0.7, 0.3)):
    for line in LINES:
        if line['lang'] != 'en' or (name == 'chatterbox-story' and line['part'] != 'narrator_01'): continue
        started = time.time()
        audio = model.generate(line['text'], exaggeration=exaggeration, cfg_weight=cfg)
        save(name, line, audio.cpu().numpy(), model.sr, time.time() - started)
    print(name, 'done', flush=True)
"""

MMS = HEADER + """
import torch
from transformers import VitsModel, AutoTokenizer
model = VitsModel.from_pretrained('facebook/mms-tts-urd-script_arabic').to('cuda:0')
tokenizer = AutoTokenizer.from_pretrained('facebook/mms-tts-urd-script_arabic')
torch.manual_seed(7)
for line in LINES:
    if line['lang'] != 'ur': continue
    started = time.time()
    inputs = tokenizer(line['text'], return_tensors='pt').to('cuda:0')
    with torch.no_grad(): audio = model(**inputs).waveform
    save('mms-urdu', line, audio.cpu().numpy(), model.config.sampling_rate, time.time() - started)
"""


def score() -> list[dict]:
    import jiwer
    import librosa
    import numpy as np
    import torch
    from transformers import pipeline

    # transformers' Whisper, not faster-whisper: CTranslate2 wants libcublas.so.12, which Kaggle's image lacks
    whisper = pipeline("automatic-speech-recognition", model="openai/whisper-large-v3", torch_dtype=torch.float16, device="cuda:0")
    utmos = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True).cuda().eval()
    by_id = {line["id"]: line for line in LINES}
    rows = []

    def normal(text: str) -> str:
        text = text.lower().replace("-", " ")
        keep = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in text)
        return " ".join(keep.split())

    for folder in sorted(OUT.iterdir()):
        for wav in sorted(folder.glob("*.wav")):
            line = by_id[wav.stem]
            audio, rate = librosa.load(wav, sr=16000, mono=True)
            seconds = len(audio) / 16000
            with torch.no_grad():
                mos = float(utmos(torch.from_numpy(audio).unsqueeze(0).cuda(), 16000).item())
            heard = whisper({"raw": audio.astype(np.float32), "sampling_rate": 16000}, return_timestamps=True,
                            generate_kwargs={"language": {"en": "english", "ur": "urdu"}[line["lang"]], "num_beams": 5})["text"].strip()
            meta = folder / (wav.stem + ".json")
            render = json.loads(meta.read_text())["seconds_to_render"] if meta.exists() else None
            rows.append({
                "candidate": folder.name, "id": line["id"], "part": line["part"], "lang": line["lang"],
                "utmos": round(mos, 3), "wer": round(jiwer.wer(normal(line["text"]), normal(heard) or "-"), 3),
                "cer": round(jiwer.cer(normal(line["text"]), normal(heard) or "-"), 3),
                "seconds": round(seconds, 2), "words_per_second": round(len(line["text"].split()) / max(seconds, .1), 2),
                "render_seconds": render, "heard": heard,
            })
            log(folder.name, wav.stem, rows[-1]["utmos"], rows[-1]["wer"])
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    baseline = OUT / "baseline"; baseline.mkdir(exist_ok=True)
    for wav in (DATA / "baseline").glob("*.wav"):
        (baseline / wav.name).write_bytes(wav.read_bytes())
    subprocess.run("apt-get -qq update && apt-get -qq install -y espeak-ng > /dev/null", shell=True)

    # pip: misaki fetches its spaCy model with it
    # spaCy's curated-transformers plugin calls torch.jit.script, which the current torch lacks; misaki does not need it
    run("kokoro", uv_venv("kokoro", "3.12", ["kokoro>=0.9.4", "soundfile", "torch", "numpy", "pip"],
                          drop=("spacy-curated-transformers", "curated-transformers", "curated-tokenizers")), KOKORO)
    parler_python = venv("parler", ["git+https://github.com/huggingface/parler-tts.git", "soundfile"])
    run("parler", parler_python, PARLER)
    try:
        from kaggle_secrets import UserSecretsClient
        os.environ["HF_TOKEN"] = UserSecretsClient().get_secret("HF_TOKEN")
    except Exception as error:  # no secret attached: Indic Parler is gated and is skipped
        log("indic skipped:", type(error).__name__)
    if os.environ.get("HF_TOKEN") and parler_python:
        run("indic", parler_python, INDIC)
    run("chatterbox", uv_venv("chatterbox", "3.11", ["chatterbox-tts", "soundfile", "numpy"]), CHATTERBOX)
    run("mms", venv("mms", ["transformers soundfile"]), MMS)

    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "jiwer", "librosa"], check=False)
    rows = score()
    with open(WORK / "scores.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    with zipfile.ZipFile(WORK / "audio.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for wav in OUT.rglob("*.wav"):
            archive.write(wav, wav.relative_to(OUT))
    import pandas as pd
    table = pd.DataFrame(rows).groupby(["candidate", "lang"])[["utmos", "wer", "cer", "words_per_second"]].mean().round(3)
    print(table.to_string(), flush=True)


if __name__ == "__main__":
    main()
