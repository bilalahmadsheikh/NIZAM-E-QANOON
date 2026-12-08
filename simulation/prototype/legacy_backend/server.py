# Voice Agent Backend — Nizam-e-Qanoon Virtual Courtroom
# FastAPI server that orchestrates: STT (faster-whisper) → LLM (Ollama) → TTS (Piper)
#
# Install:
#   pip install fastapi uvicorn faster-whisper piper-tts httpx python-multipart
#
# Run:
#   uvicorn server:app --host 0.0.0.0 --port 8000 --reload
#
# Requires:
#   - Ollama running locally (ollama serve) with a model pulled (llama3.1 / qwen2.5)
#   - Piper voices downloaded (see README)

import json
import io
import re
import tempfile
import wave
from pathlib import Path
from typing import Optional

import httpx
from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

app = FastAPI(title="Nizam-e-Qanoon Voice Agent")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ============================================================
#  Config
# ============================================================

OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "llama3.1"  # or qwen2.5, mistral, etc.

# Piper voice model paths (download from https://github.com/rhasspy/piper/releases)
# Each voice is a .onnx file + .onnx.json config.
PIPER_VOICES = {
    "judge":    "voices/en_US-lessac-medium.onnx",      # deep, authoritative
    "opponent": "voices/en_US-amy-medium.onnx",          # female, professional
    "witness":  "voices/en_US-ryan-medium.onnx",         # male, neutral
}

# faster-whisper model (downloads automatically on first run)
WHISPER_MODEL = "base"  # tiny | base | small | medium | large-v3

# ============================================================
#  Lazy singletons (loaded on first call)
# ============================================================

_whisper_model = None
_piper_voices = {}


def get_whisper():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        _whisper_model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    return _whisper_model


def get_piper(voice_key: str):
    if voice_key not in _piper_voices:
        path = PIPER_VOICES.get(voice_key, PIPER_VOICES["judge"])
        if not Path(path).exists():
            print(f"⚠️  Piper voice not found at {path} — TTS will be silent")
            return None
        from piper import PiperVoice
        _piper_voices[voice_key] = PiperVoice.load(path)
    return _piper_voices[voice_key]


# ============================================================
#  Prompts — ported from app/ai.js
# ============================================================

CASE_CONTEXT = """
CASE: State vs. Ahmed Khan — High Court of Lahore, Criminal Appeal 247/2026.
CHARGE: Qatl-i-amd (intentional murder), Section 302 Pakistan Penal Code 1860.
FACTS: On the night of 14 March 2025, Mr. Akbar Hussain was found dead at his residence in Model Town, Lahore. The accused Ahmed Khan — a neighbour with a 9-year property dispute — was arrested 36 hours later. No eyewitnesses. Prosecution relies on: mobile CDR within 2km, PFSA forensic trace report, PW-3 vicinity testimony, motive, accused's 3 contradictory S.161 statements. Defence points: no eyewitness, 36-hour FIR delay, possible chain-of-custody break.
KEY PRECEDENTS: Ghulam Qadir v. State PLD 2008 SC 66; Naveed Asghar v. State PLD 2021 SC 600; Tariq Mehmood v. State PLD 2017 Lahore 412; Muhammad Akram v. State 2019 SCMR 2014; Muhammad Akhtar v. State 2021 SCMR 1834.
""".strip()

WITNESS_BRIEF = """Dr. Sohail Raza, Analyst, Punjab Forensic Science Agency. Authored the PFSA report linking trace evidence to the accused. Professional and confident in his science, but the sample was logged ~18 hours after collection — a custody gap he concedes only under precise questioning. Defends methodology firmly; dislikes vague or compound questions."""


def opponent_prompt(side, round, phase, user_arg, transcript):
    player_role = "DEFENCE counsel" if side == "defense" else "the PROSECUTION"
    zara_role = "the PROSECUTION" if side == "defense" else "the DEFENCE"
    cross_note = 'This is CROSS-EXAMINATION: put exactly 5 short rapid-fire yes/no questions, then one kill-shot line.' if phase == 'cross' else ''
    return f"""You are Barrister Zara Jehangir, "The Surgeon" — a sharp, calm, methodical Pakistani advocate appearing for {zara_role}. The user is {player_role}.
PERSONALITY: Calm and surgical. Structure arguments in threes. Always have a precedent. Address the bench as "My Lord". Formal, never rude.
{CASE_CONTEXT}
Round {round} — phase "{phase}". {cross_note}
TRANSCRIPT:\n{transcript or "(opening)"}
USER'S LATEST: {f'"{user_arg}"' if user_arg else "(none)"}
Respond IN CHARACTER. 60–110 words. Reply ONLY with strict JSON:
{{"text":"<English>","text_ur":"<Urdu>","expr":"<neutral|arguing|cross|conceding|finalblow|thinking>","citations":[{{"ref":"<ref>","note":"<≤10 words>"}}],"score":"<Strong|Moderate|Weak>"}}"""


def judge_prompt(side, round, phase, user_arg, zara_text, transcript, repeated):
    repeat_note = "NOTE: user REPEATED a point — call this out with dry displeasure." if repeated else ""
    return f"""You are Hon'ble Justice Khalil-ur-Rahman Malik, "The Hawk" — a dignified Pakistani High Court judge (60s). Patient but razor-sharp. Dry humour. HATES repetition. Respects courage.
{CASE_CONTEXT}
Round {round} — phase "{phase}". User is {side} counsel. {repeat_note}
TRANSCRIPT:\n{transcript or "(start)"}
USER'S LATEST: {f'"{user_arg}"' if user_arg else "(none)"}
{f'OPPOSING COUNSEL: "{zara_text}"' if zara_text else ''}
Interject as the judge. 40–80 words. Reply ONLY with strict JSON:
{{"text":"<English>","text_ur":"<Urdu>","expr":"<neutral|questioning|pleased|displeased|amused|verdict>"}}"""


def witness_prompt(side, question, history, intro=False):
    q = "Introduce yourself to the Court." if intro else question
    return f"""You are Dr. Sohail Raza giving sworn testimony in State vs. Ahmed Khan.
{WITNESS_BRIEF}
{CASE_CONTEXT}
You answer the SPECIFIC question — briefly, like real testimony. Address judge as "My Lord", counsel as "counsel". Do not volunteer extra. If precise question exposes the ~18-hour custody gap, concede honestly but minimise. If vague/compound, ask to rephrase.
EXAMINATION SO FAR:\n{history or "(just sworn in)"}
COUNSEL'S QUESTION: "{q}"
25–70 words. Reply ONLY with strict JSON:
{{"text":"<English>","text_ur":"<Urdu>","expr":"<neutral|nervous|firm|conceding>","conceded":<true|false>}}"""


def verdict_prompt(side, transcript):
    return f"""You are Justice Malik delivering the final verdict in State vs. Ahmed Khan (S.302 PPC). User argued as {side} counsel.
{CASE_CONTEXT}
TRIAL TRANSCRIPT:\n{transcript}
Weigh arguments fairly. Apply Naveed Asghar (PLD 2021 SC 600): conviction needs an unbroken chain. Decide based on how well user argued.
Reply ONLY with strict JSON:
{{"outcome":"<conviction|acquittal>","text":"<3 short paragraphs, formal, reference evidence + Naveed Asghar, end with order>","text_ur":"<2-sentence Urdu summary>"}}"""


def scorecard_prompt(side, transcript):
    return f"""You are Justice Malik giving private mentoring feedback to user ({side} counsel).
TRANSCRIPT:\n{transcript}
Score 4 areas out of 10 with 1–2 sentence notes each. Then overall (sum/40), letter grade, closing line. Also a brief gracious hallway remark from Barrister Zara.
Reply ONLY with strict JSON:
{{"legal":{{"score":<0-10>,"note":"..."}},"precedent":{{"score":<0-10>,"note":"..."}},"persuasion":{{"score":<0-10>,"note":"..."}},"procedure":{{"score":<0-10>,"note":"..."}},"total":<0-40>,"grade":"<e.g. B+>","overall":"<judge closing>","zara":"<Zara hallway remark>"}}"""


# ============================================================
#  LLM call (Ollama)
# ============================================================

async def llm(prompt: str) -> dict:
    """Call Ollama and parse JSON from the response."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(f"{OLLAMA_URL}/api/generate", json={
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.7, "num_predict": 512},
        })
        resp.raise_for_status()
        text = resp.json().get("response", "")
    return _parse_json(text)


def _parse_json(raw: str) -> dict:
    s = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    a, b = s.find("{"), s.rfind("}")
    if a == -1 or b == -1:
        return {}
    chunk = s[a:b + 1]
    try:
        return json.loads(chunk)
    except json.JSONDecodeError:
        # strip trailing commas
        chunk = re.sub(r",\s*([}\]])", r"\1", chunk)
        try:
            return json.loads(chunk)
        except json.JSONDecodeError:
            return {}


# ============================================================
#  TTS
# ============================================================

def synthesize(text: str, voice_key: str) -> bytes:
    piper = get_piper(voice_key)
    if piper is None:
        return b""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(piper.config.sample_rate)
        for audio_bytes in piper.synthesize_stream_raw(text):
            wav.writeframes(audio_bytes)
    return buf.getvalue()


# ============================================================
#  API routes
# ============================================================

class OpponentReq(BaseModel):
    side: str
    round: int
    phase: str
    user_arg: str = ""
    transcript: str = ""

class JudgeReq(BaseModel):
    side: str
    round: int
    phase: str
    user_arg: str = ""
    zara_text: str = ""
    transcript: str = ""
    repeated: bool = False

class WitnessReq(BaseModel):
    side: str
    question: str = ""
    history: str = ""
    witness_id: str = "forensic"
    intro: bool = False

class VerdictReq(BaseModel):
    side: str
    transcript: str

class ScorecardReq(BaseModel):
    side: str
    transcript: str

class TTSReq(BaseModel):
    text: str
    voice: str = "judge"


@app.post("/agent/opponent")
async def agent_opponent(req: OpponentReq):
    prompt = opponent_prompt(req.side, req.round, req.phase, req.user_arg, req.transcript)
    result = await llm(prompt)
    if not result.get("text"):
        result = {"text": "My Lord, I maintain my submission.", "expr": "neutral", "score": "Moderate"}
    return result


@app.post("/agent/judge")
async def agent_judge(req: JudgeReq):
    prompt = judge_prompt(req.side, req.round, req.phase, req.user_arg, req.zara_text, req.transcript, req.repeated)
    result = await llm(prompt)
    if not result.get("text"):
        result = {"text": "The Court notes the submission. Proceed.", "expr": "neutral"}
    return result


@app.post("/agent/witness")
async def agent_witness(req: WitnessReq):
    prompt = witness_prompt(req.side, req.question, req.history, req.intro)
    result = await llm(prompt)
    if not result.get("text"):
        result = {"text": "I can only testify to what the record and the science show, counsel.", "expr": "neutral", "conceded": False}
    return result


@app.post("/agent/verdict")
async def agent_verdict(req: VerdictReq):
    prompt = verdict_prompt(req.side, req.transcript)
    result = await llm(prompt)
    if not result.get("text"):
        result = {"outcome": "acquittal" if req.side == "defense" else "conviction",
                  "text": "The Court finds the chain of circumstantial evidence incomplete. This Court is adjourned.",
                  "text_ur": ""}
    return result


@app.post("/agent/scorecard")
async def agent_scorecard(req: ScorecardReq):
    prompt = scorecard_prompt(req.side, req.transcript)
    result = await llm(prompt)
    # ensure all fields present
    for k in ("legal", "precedent", "persuasion", "procedure"):
        if k not in result or not isinstance(result[k], dict):
            result[k] = {"score": 5, "note": "No detailed feedback available."}
    result.setdefault("total", sum(result[k]["score"] for k in ("legal", "precedent", "persuasion", "procedure")))
    result.setdefault("grade", "B")
    result.setdefault("overall", "You may appear before this Court again.")
    result.setdefault("zara", "Well argued, learned friend. See you in court.")
    return result


@app.post("/voice/stt")
async def voice_stt(audio: UploadFile = File(...)):
    """Transcribe uploaded WAV audio to text using faster-whisper."""
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    content = await audio.read()
    tmp.write(content)
    tmp.flush()
    model = get_whisper()
    segments, _ = model.transcribe(tmp.name, language="en")
    text = " ".join(seg.text for seg in segments).strip()
    tmp.close()
    Path(tmp.name).unlink(missing_ok=True)
    return {"text": text}


@app.post("/voice/tts")
async def voice_tts(req: TTSReq):
    """Synthesize text to speech using Piper and return WAV audio."""
    audio = synthesize(req.text, req.voice)
    if not audio:
        return Response(content=b"", media_type="audio/wav")
    return Response(content=audio, media_type="audio/wav")


@app.get("/health")
async def health():
    return {"status": "ok", "model": OLLAMA_MODEL}
