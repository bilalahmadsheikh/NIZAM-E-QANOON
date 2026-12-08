"""D-338 (owner, 8 Dec 2026): the laptop's own encoder and reranker serve only when asked for. With NIZAM_CPU_MODELS=off
a GPU failure degrades to lexical_only / unreranked, marked; the CPU models are never loaded."""
from __future__ import annotations

import datetime as dt
from types import SimpleNamespace

import pytest

from nizam.retrieval import candidates as C
from nizam.retrieval import rerank as R
from nizam.retrieval.candidates import DenseUnavailable
from nizam.storage.lexical import Filters


def test_cpu_models_are_allowed_by_default_and_off_when_set(monkeypatch):
    monkeypatch.delenv("NIZAM_CPU_MODELS", raising=False)
    assert C.cpu_models_allowed()
    monkeypatch.setenv("NIZAM_CPU_MODELS", "off")
    assert not C.cpu_models_allowed()


def test_a_gpu_encoder_failure_never_loads_the_laptop_encoder(monkeypatch):
    monkeypatch.setenv("NIZAM_CPU_MODELS", "off")
    monkeypatch.setenv("NIZAM_DENSE_PROFILE", "gpu")
    loaded = []

    def load(device="cpu"):
        loaded.append(device)
        raise DenseUnavailable(f"{device} encoder not reachable")

    monkeypatch.setattr(C, "_load_encoder", load)
    lexical = SimpleNamespace(degraded=None, trace={})
    monkeypatch.setattr(C, "lexical_candidates", lambda *a, **k: lexical)
    spec = SimpleNamespace(text="punishment for theft")
    r = C._with_dense(spec, Filters(as_of=dt.date(2026, 12, 8)), 10, None, lexical=True)
    assert loaded == ["gpu"] and r.degraded == "lexical_only"


def test_the_cpu_profile_is_refused_when_cpu_models_are_off(monkeypatch):
    monkeypatch.setenv("NIZAM_CPU_MODELS", "off")
    monkeypatch.setenv("NIZAM_DENSE_PROFILE", "cpu")
    monkeypatch.setattr(C, "_load_encoder", lambda device="cpu": pytest.fail("the laptop encoder was loaded"))
    lexical = SimpleNamespace(degraded=None, trace={})
    monkeypatch.setattr(C, "lexical_candidates", lambda *a, **k: lexical)
    r = C._with_dense(SimpleNamespace(text="q"), Filters(as_of=dt.date(2026, 12, 8)), 10, None, lexical=True)
    assert r.degraded == "lexical_only"


@pytest.mark.parametrize("profile", ["cpu", "gpu"])
def test_the_laptop_reranker_is_never_loaded_when_cpu_models_are_off(monkeypatch, profile):
    monkeypatch.setenv("NIZAM_CPU_MODELS", "off")
    monkeypatch.setattr(R, "rerank_profile", lambda: profile)
    loaded = []

    def load(device):
        loaded.append(device)
        raise R.RerankUnavailable(f"{device} reranker not reachable")

    monkeypatch.setattr(R, "_load", load)
    marks = []
    monkeypatch.setattr(R, "_mark", lambda r, mode, reason: marks.append(mode))
    R.rerank(SimpleNamespace(candidates=[object()], trace={}, degraded=None))   # one candidate: the reranker is asked for
    assert "cpu" not in loaded and marks == ["unreranked"]
