from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


SIMULATION_ROOT = Path(__file__).resolve().parents[2]


def _load_local_env() -> None:
    env_file = SIMULATION_ROOT / "service" / ".env"
    if not env_file.is_file():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


_load_local_env()


@dataclass(frozen=True)
class Settings:
    ollama_url: str = os.getenv("NQ_OLLAMA_URL", "http://127.0.0.1:11434")
    model: str = os.getenv("NQ_OLLAMA_MODEL", "qwen3:4b")
    llm_mode: str = os.getenv("NQ_LLM_MODE", "ollama")
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    google_model: str = os.getenv("NQ_GOOGLE_MODEL", "gemini-3.6-flash")
    kaggle_tunnel_url: str = os.getenv("NQ_KAGGLE_TUNNEL_URL", "")
    kaggle_tunnel_token: str = os.getenv("NQ_KAGGLE_TUNNEL_TOKEN", "")
    kaggle_model: str = os.getenv("NQ_KAGGLE_MODEL", "Qwen/Qwen3-14B")
    # D-419: where the tunnelled GPU session runs, named in readiness and in error text (the tunnel's contract is the
    # same on a Kaggle notebook and on a Modal L40S, D-418; `provider` stays "kaggle" for the clients' schema)
    tunnel_host: str = os.getenv("NQ_TUNNEL_HOST", "kaggle")
    request_timeout_seconds: float = float(os.getenv("NQ_LLM_TIMEOUT", "650"))
    voice_enabled: bool = os.getenv("NQ_VOICE_ENABLED", "true").lower() == "true"
    voice_stt_model: str = os.getenv("NQ_VOICE_STT_MODEL", "base")
    voice_stt_language: str = os.getenv("NQ_VOICE_STT_LANGUAGE", "en")
    voice_max_audio_bytes: int = int(os.getenv("NQ_VOICE_MAX_AUDIO_BYTES", str(10 * 1024 * 1024)))
    voice_dir: Path = SIMULATION_ROOT / "service" / "voice_models"
    # D-415: the spoken audio of lines fixed by the case file (TrialStore.fixed_lines), kept so a hearing does not make them again
    voice_cache_dir: Path = SIMULATION_ROOT / "service" / "voice_models" / "cache"
    # D-415: load the English voice in the background when the service starts, so the first line spoken does not wait
    voice_warm_on_start: bool = os.getenv("NQ_VOICE_WARM", "true").lower() == "true"
    # Urdu TTS: Piper (the English voice) has no Urdu voice at all, and the free local MMS-TTS model read Urdu with a
    # noticeably non-native accent (ml/urdu_tts_eval/FINDINGS.md); ElevenLabs is the fallback for language="ur*".
    # Optional: Urdu stays text-only (as before) if no key is configured.
    elevenlabs_api_key: str = os.getenv("NQ_ELEVENLABS_API_KEY", "")
    elevenlabs_voice_id: str = os.getenv("NQ_ELEVENLABS_VOICE_ID", "CwhRBWXzGAHq8TQ4Fs17")  # "Roger"; evaluated 2026-10-04
    elevenlabs_model_id: str = os.getenv("NQ_ELEVENLABS_MODEL_ID", "eleven_multilingual_v2")
    elevenlabs_timeout_seconds: float = float(os.getenv("NQ_ELEVENLABS_TIMEOUT", "30"))
    trial_runtime_dir: Path = SIMULATION_ROOT / "service" / "runtime"
    monitor_enabled: bool = os.getenv("NQ_MONITOR_ENABLED", "true").lower() == "true"
    monitor_include_voice_text: bool = os.getenv("NQ_MONITOR_INCLUDE_VOICE_TEXT", "false").lower() == "true"
    monitor_hmac_key: str = os.getenv("NQ_MONITOR_HMAC_KEY", "")
    monitor_dir: Path = SIMULATION_ROOT / "service" / "runtime" / "monitor"
    case_id: str = "ahmed_appeal"
    packet_dir: Path = SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal"
    evidence_articles: Path = SIMULATION_ROOT / "legal" / "evidence" / "qso_examination.yaml"
    decision_rules_dir: Path = SIMULATION_ROOT / "legal" / "decision_rules"
    authority_catalogue: Path = SIMULATION_ROOT / "legal" / "authority_catalogue.yaml"
    prompt_dir: Path = SIMULATION_ROOT / "service" / "prompts"
    config_dir: Path = SIMULATION_ROOT / "service" / "config"
    # Free-form counsel was materially wrong in the 2026-11-24 Qwen3-14B review.
    # Keep the demonstrable, packet-authored path as the default until a lawyer-signed
    # evaluation says otherwise.  This is read when Settings is constructed so a local
    # .env or test can opt in without changing code.
    counsel_freeform: bool = field(default_factory=lambda: os.getenv("NQ_COUNSEL_FREEFORM", "0") == "1")
    law_library_url: str = field(default_factory=lambda: os.getenv("NQ_LAW_LIBRARY_URL", "http://127.0.0.1:8080"))

    def __post_init__(self) -> None:
        if self.llm_mode not in {"ollama", "google", "kaggle_tunnel", "scripted"}:
            raise ValueError("NQ_LLM_MODE must be 'ollama', 'google', 'kaggle_tunnel', or 'scripted'")
        if self.llm_mode == "google" and not self.google_api_key:
            raise ValueError("GOOGLE_API_KEY is required when NQ_LLM_MODE=google")
        if self.llm_mode == "kaggle_tunnel" and (not self.kaggle_tunnel_url or not self.kaggle_tunnel_token):
            raise ValueError("NQ_KAGGLE_TUNNEL_URL and NQ_KAGGLE_TUNNEL_TOKEN are required when NQ_LLM_MODE=kaggle_tunnel")
        if self.tunnel_host not in {"kaggle", "modal"}:
            raise ValueError("NQ_TUNNEL_HOST must be 'kaggle' or 'modal'")
        if self.voice_max_audio_bytes <= 0:
            raise ValueError("NQ_VOICE_MAX_AUDIO_BYTES must be positive")
