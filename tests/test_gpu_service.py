"""The GPU inference service's HTTP contract (D-178), checked through the REAL clients (RemoteEncoder,
RemoteReranker) against fake backends: the clients' own same-space checks must pass for a faithful service and refuse
a wrong one. The 8B models themselves are proved on a GPU (tools/kaggle/gpu_service_kernel.py), not here."""
from __future__ import annotations

import json

import numpy as np
import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from nizam.inference.gpu_service import create_app  # noqa: E402
from nizam.inference.remote import RemoteEncoder  # noqa: E402
from nizam.inference.reranker import RemoteReranker, qwen_document  # noqa: E402

TEMPLATE = "Instruct: Given a question about Pakistani law, retrieve the statutory provisions that answer it\nQuery:{q}"
QUESTIONS = ["Can my landlord evict me?", "Is theft bailable?", "How do I register a company?"]


def _unit(v):
    v = np.asarray(v, dtype=np.float32)
    return v / np.linalg.norm(v)


class FakeEncoder:
    """returns, for a templated reference question, its reference vector (a faithful service); else noise"""

    def __init__(self, ref: dict, wrong: bool = False):
        self.ref, self.wrong = ref, wrong
        self.calls = []

    def embed(self, texts):
        self.calls.append(list(texts))
        rng = np.random.default_rng(0)
        return [(_unit(rng.normal(size=16)) if self.wrong or t not in self.ref else self.ref[t]).tolist() for t in texts]

    def info(self):
        return {"model": "fake/Qwen3-Embedding-8B", "revision": "r", "precision": "nf4", "dims": 16}


class FakeReranker:
    def __init__(self, scores: dict, reverse: bool = False, precision: str = "fp16"):
        self.scores, self.reverse, self.precision = scores, reverse, precision

    def score(self, texts):
        return [(-1 if self.reverse else 1) * self.scores.get(t, 0.0) for t in texts]

    def info(self):
        return {"model": "fake/Qwen3-Reranker-8B", "revision": "r", "kind": "qwen", "precision": self.precision}


@pytest.fixture()
def encoder_bundle(tmp_path):
    rng = np.random.default_rng(42)
    ref = np.stack([_unit(rng.normal(size=16)) for _ in QUESTIONS])
    (tmp_path / "encoder.json").write_text(json.dumps({
        "model": "fake/Qwen3-Embedding-8B", "revision": "r", "pooling": "lasttoken", "query_template": TEMPLATE,
        "max_tokens": 512, "dims": 16, "precision": "nf4"}), encoding="utf-8")
    np.save(tmp_path / "reference_q.npy", ref)
    (tmp_path / "reference_questions.json").write_text(json.dumps(QUESTIONS), encoding="utf-8")
    by_text = {TEMPLATE.format(q=q): ref[i] for i, q in enumerate(QUESTIONS)}
    return tmp_path, by_text


def _post_to(client, path=None):
    def post(*args):
        p, payload = (path, args[0]) if path else args
        r = client.post(p, json=payload)
        if r.status_code != 200:
            raise OSError(f"HTTP {r.status_code}: {r.text}")
        return r.json()
    return post


def test_a_faithful_encoder_service_passes_the_clients_same_space_check(encoder_bundle):
    d, by_text = encoder_bundle
    fake = FakeEncoder(by_text)
    client = TestClient(create_app(encoder=fake))
    enc = RemoteEncoder(directory=d, url="http://svc", post=_post_to(client, "/v1/embeddings"))
    v = enc.embed(QUESTIONS[1])
    assert v.shape == (16,) and abs(float(np.linalg.norm(v)) - 1) < 1e-5
    assert fake.calls[0] == [TEMPLATE.format(q=QUESTIONS[0])]        # the client applies the template, not the service
    assert len(enc.bits(QUESTIONS[0])) == 16


def test_a_service_running_another_model_is_refused(encoder_bundle):
    d, by_text = encoder_bundle
    client = TestClient(create_app(encoder=FakeEncoder(by_text, wrong=True)))
    with pytest.raises(ValueError, match="does not reproduce"):
        RemoteEncoder(directory=d, url="http://svc", post=_post_to(client, "/v1/embeddings"))


def test_rerank_returns_every_index_best_first_and_the_client_maps_them_back(tmp_path):
    info = {"model": "Qwen/Qwen3-Reranker-8B", "revision": "r", "kind": "qwen", "max_tokens": 1024,
            "instruction": "Given a question about Pakistani law, retrieve the statutory provisions that answer it",
            "api": "tei"}
    (tmp_path / "reranker.json").write_text(json.dumps(info), encoding="utf-8")
    from nizam.inference.reranker import RerankerInfo
    ri = RerankerInfo(info["model"], info["revision"], "qwen", 1024, info["instruction"], "gpu")
    q, ps = "Is theft bailable?", ["s.379 PPC theft", "s.302 PPC murder", "Schedule II CrPC bailable column"]
    truth = [2.5, -1.0, 4.0]
    (tmp_path / "reference.json").write_text(json.dumps({"source": "test", "groups": [
        {"question": q, "passages": ps, "scores": truth}]}), encoding="utf-8")
    good = {qwen_document(ri, q, p): s for p, s in zip(ps, truth)}
    client = TestClient(create_app(reranker=FakeReranker(good)))
    rr = RemoteReranker(directory=tmp_path, url="http://svc", post=_post_to(client))
    assert rr.score(q, ps) == pytest.approx(truth)                    # order restored from the indexes
    raw = client.post("/rerank", json={"query": q, "texts": list(good), "raw_scores": True}).json()
    assert [r["score"] for r in raw] == sorted((r["score"] for r in raw), reverse=True)
    bad = TestClient(create_app(reranker=FakeReranker(good, reverse=True)))
    with pytest.raises(ValueError, match="does not rank"):
        RemoteReranker(directory=tmp_path, url="http://svc", post=_post_to(bad))
    # D-182: a 4-bit service ranks like fp16, so its /health is what tells an fp16 bundle it is the wrong one
    nf4 = TestClient(create_app(reranker=FakeReranker(good, precision="nf4")))
    with pytest.raises(ValueError, match="runs nf4"):
        RemoteReranker(directory=tmp_path, url="http://svc", post=_post_to(nf4), get=lambda p: nf4.get(p).json())
    (tmp_path / "reranker.json").write_text(json.dumps({**info, "precision": "nf4"}), encoding="utf-8")
    rr = RemoteReranker(directory=tmp_path, url="http://svc", post=_post_to(nf4), get=lambda p: nf4.get(p).json())
    assert rr.info.precision == "nf4"


def test_a_missing_model_is_a_503_and_limits_hold(encoder_bundle):
    d, by_text = encoder_bundle
    client = TestClient(create_app(encoder=FakeEncoder(by_text)))
    assert client.post("/rerank", json={"query": "q", "texts": ["a"]}).status_code == 503
    assert client.post("/v1/embeddings", json={"input": []}).status_code == 422
    assert client.post("/v1/embeddings", json={"input": ["x"] * 300}).status_code == 422
    h = client.get("/health").json()
    assert h["encoder"]["precision"] == "nf4" and h["reranker"] is None


def test_behind_a_tunnel_the_service_asks_for_its_bearer_token(monkeypatch):
    """D-336: with NIZAM_GPU_SERVICE_TOKEN_SHA256 set, every route needs the matching bearer; the clients send it from
    NIZAM_GPU_TOKEN"""
    import hashlib
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from nizam.inference import gpu_service as S
    from nizam.inference import remote, reranker
    tok = "t" * 40
    monkeypatch.setenv("NIZAM_GPU_SERVICE_TOKEN_SHA256", hashlib.sha256(tok.encode()).hexdigest())
    c = TestClient(S.create_app(None, None))
    assert c.get("/health").status_code == 401
    assert c.get("/health", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert c.get("/health", headers={"Authorization": f"Bearer {tok}"}).status_code == 200
    monkeypatch.setenv("NIZAM_GPU_TOKEN", tok)
    assert remote._auth({})["Authorization"] == f"Bearer {tok}" == reranker._auth({})["Authorization"]
    monkeypatch.delenv("NIZAM_GPU_TOKEN")
    assert "Authorization" not in remote._auth({})


def test_the_second_copy_serves_only_the_lane_that_asks_for_it():
    """D-388: law ranking stays on the first copy (the card and batch the gate was calibrated on); the judgment search's
    chooser asks for lane "second"; without a second copy the first serves that lane, so nothing changes"""
    class Tagged(FakeReranker):
        def __init__(self, tag, device):
            super().__init__({})
            self.tag, self.device, self.calls = tag, device, 0

        def score(self, texts):
            self.calls += 1
            return [self.tag] * len(texts)

        def info(self):
            return super().info() | {"device": self.device}

    first, second = Tagged(1.0, "cuda:1"), Tagged(2.0, "cuda:0")
    c = TestClient(create_app(reranker=first, second=second))
    assert c.post("/rerank", json={"query": "q", "texts": ["a"]}).json()[0]["score"] == 1.0
    assert c.post("/rerank", json={"query": "q", "texts": ["a"], "lane": "second"}).json()[0]["score"] == 2.0
    assert c.post("/rerank", json={"query": "q", "texts": ["a"], "lane": "first"}).json()[0]["score"] == 1.0
    assert c.post("/rerank", json={"query": "q", "texts": ["a"], "lane": "third"}).status_code == 422
    assert c.get("/health").json()["reranker_second"]["device"] == "cuda:0"
    alone = TestClient(create_app(reranker=Tagged(1.0, "cuda:1")))
    assert alone.post("/rerank", json={"query": "q", "texts": ["a"], "lane": "second"}).json()[0]["score"] == 1.0
    assert alone.get("/health").json()["reranker_second"] is None


def test_the_client_sends_the_lane_only_when_asked(tmp_path):
    info = {"model": "Qwen/Qwen3-Reranker-8B", "revision": "r", "kind": "qwen", "max_tokens": 1024,
            "instruction": "Given a question about Pakistani law, retrieve the statutory provisions that answer it"}
    (tmp_path / "reranker.json").write_text(json.dumps(info), encoding="utf-8")
    (tmp_path / "reference.json").write_text(json.dumps({"source": "t", "groups": []}), encoding="utf-8")
    sent = []

    def post(path, payload):
        sent.append(payload)
        return [{"index": i, "score": 0.0} for i in range(len(payload["texts"]))]
    rr = RemoteReranker(directory=tmp_path, url="http://svc", post=post)
    rr.score("q", ["a"])
    rr.score("q", ["a"], lane="second")
    assert "lane" not in sent[0] and sent[1]["lane"] == "second"


def test_a_request_may_ask_for_the_old_shared_stream_and_nothing_else():
    """D-389: the encoder and each reranker copy run on their own CUDA streams; "stream": "shared" puts one request on
    the card's default stream (the measurement's before-arm). Without the field the backends are called as before"""
    seen = []

    class Enc:
        def embed(self, texts, **kw):
            seen.append(("embed", kw))
            return [[1.0] for _ in texts]

        def info(self):
            return {"model": "m", "device": "cuda:0"}

    class Rr:
        def score(self, texts, **kw):
            seen.append(("score", kw))
            return [0.0] * len(texts)

        def info(self):
            return {"device": "cuda:1"}
    c = TestClient(create_app(encoder=Enc(), reranker=Rr()))
    assert c.post("/v1/embeddings", json={"input": "q"}).status_code == 200
    assert c.post("/v1/embeddings", json={"input": "q", "stream": "shared"}).status_code == 200
    assert c.post("/rerank", json={"query": "q", "texts": ["a"], "stream": "shared"}).status_code == 200
    assert c.post("/rerank", json={"query": "q", "texts": ["a"], "stream": "own"}).status_code == 200
    assert seen == [("embed", {}), ("embed", {"shared_stream": True}), ("score", {"shared_stream": True}),
                    ("score", {})]
    assert c.post("/v1/embeddings", json={"input": "q", "stream": "x"}).status_code == 422
    assert c.post("/rerank", json={"query": "q", "texts": ["a"], "stream": "x"}).status_code == 422


def test_without_cuda_there_is_no_own_stream(monkeypatch):
    """D-389: on a host without CUDA (or NIZAM_GPU_SERVICE_STREAMS=off) the backends run as before"""
    import nizam.inference.gpu_service as S

    class Torch:
        class cuda:
            @staticmethod
            def is_available():
                return False

        class device:
            def __init__(self, d):
                self.type = "cpu"
    assert S.own_stream(Torch, "cpu") is None
    monkeypatch.setenv("NIZAM_GPU_SERVICE_STREAMS", "off")
    assert S.own_stream(Torch, "cpu") is None


def test_on_one_card_the_second_lane_shares_the_weights_and_on_two_it_is_a_copy(monkeypatch):
    """D-420 (D-418 F7): a second copy on the card that holds the first buys no compute, only ~4.8 GB; auto serves the
    lane on the first copy's weights there, and keeps D-388's copy where it brings a second card"""
    from nizam.inference.gpu_service import second_mode
    monkeypatch.delenv("NIZAM_GPU_SERVICE_SECOND_MODE", raising=False)
    assert second_mode("0", 0) == "shared"           # the L40S: one card
    assert second_mode("0", 1) == "copy"             # Kaggle's two T4s: the first copy on card 1, the lane on card 0
    assert second_mode("", 0) == "none"
    monkeypatch.setenv("NIZAM_GPU_SERVICE_SECOND_MODE", "copy")
    assert second_mode("0", 0) == "copy"
    monkeypatch.setenv("NIZAM_GPU_SERVICE_SECOND_MODE", "twice")
    with pytest.raises(ValueError):
        second_mode("0", 0)


def test_a_lane_is_the_same_model_with_its_own_tokenizer_and_stream():
    """the lane holds no second set of weights: the very model object, the same yes/no rows; its own tokenizer (a fast
    tokenizer is not safe across threads) and stream; its info says it shares. A stand-in torch: no GPU here"""
    from types import SimpleNamespace

    from nizam.inference.gpu_service import RerankerBackend

    class Device:
        def __init__(self, *_):
            self.type, self.index = "cpu", None

    torch = SimpleNamespace(device=Device, cuda=SimpleNamespace(is_available=lambda: False))
    param = SimpleNamespace(device=Device())
    inner = SimpleNamespace(embed_tokens=SimpleNamespace(parameters=lambda: iter([param])))
    model = SimpleNamespace(model=inner, parameters=lambda: iter([param]))

    class Tok:
        pass

    first = RerankerBackend.__new__(RerankerBackend)
    first.torch, first.model, first.tok, first.w = torch, model, Tok(), object()
    first.cfg, first.precision, first.tokens_per_batch, first.stream = {"model": "m"}, "nf4", 16_000, None
    lane = first.lane(tokens_per_batch=8_000)
    assert lane.model is first.model and lane.w is first.w
    assert lane.tok is not first.tok
    assert lane.tokens_per_batch == 8_000 and first.tokens_per_batch == 16_000
    assert lane.info()["shared_weights"] is True and first.info()["shared_weights"] is False


def test_the_cards_memory_budget_answers_503_and_any_other_failure_still_raises():
    """D-420: an allocation past NIZAM_GPU_SERVICE_MEMORY_GIB is one request answered 503 (the reader is told the
    model is unavailable), never a crash of the service or of the writer beside it; a real bug is not hidden"""
    class OutOfMemoryError(RuntimeError):
        pass

    class Full(FakeReranker):
        def __init__(self, exc):
            super().__init__({})
            self.exc = exc

        def score(self, texts):
            raise self.exc

    c = TestClient(create_app(reranker=Full(OutOfMemoryError("CUDA out of memory. Tried to allocate 2.00 GiB"))))
    r = c.post("/rerank", json={"query": "q", "texts": ["a"]})
    assert r.status_code == 503 and "memory budget" in r.json()["detail"]
    bug = TestClient(create_app(reranker=Full(KeyError("a real bug"))))
    with pytest.raises(KeyError):
        bug.post("/rerank", json={"query": "q", "texts": ["a"]})


def test_no_budget_is_set_unless_asked(monkeypatch):
    from nizam.inference.gpu_service import memory_budget
    monkeypatch.delenv("NIZAM_GPU_SERVICE_MEMORY_GIB", raising=False)
    assert memory_budget() is None
