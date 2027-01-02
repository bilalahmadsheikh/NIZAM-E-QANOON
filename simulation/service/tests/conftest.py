import os

# D-415: the service loads its English voice when it starts; the tests build many apps and would load it each time.
os.environ.setdefault("NQ_VOICE_WARM", "false")
# D-434: a voice pack on this machine would bring in the live voice too (over 2 GB); a test that needs a pack makes its own.
os.environ["NQ_VOICE_PACK_DIR"] = os.path.join(os.path.dirname(__file__), "no_voice_pack")
# D-454: a connected GPU session is in the local .env; the tests never speak to it.
os.environ["NQ_SPEECH_URL"] = os.environ["NQ_LIVE_VOICE_URL"] = ""
# D-467: a scripted hearing asks faster than any person; the request limits have their own tests (tests/test_limits.py).
os.environ.setdefault("NQ_LIMITS", "off")
