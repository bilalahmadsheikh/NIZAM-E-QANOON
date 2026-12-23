import os

# D-415: the service loads its English voice when it starts; the tests build many apps and would load it each time.
os.environ.setdefault("NQ_VOICE_WARM", "false")
