"""D-460 (2 Jan 2027), read live: a daughter's share answered from the Succession Act without s. 29, because four provincial
copies of the Shariat Act had taken the five framed places."""
from __future__ import annotations

from types import SimpleNamespace as NS

from nizam.retrieval import assembly as A
from nizam.retrieval import law_frame as LF

S29 = "This Part shall not apply to the property of any Hindu, Muslim, Buddhist, Sikh or Jaina."


def _unit(uid, law, path, text="x"):
    return NS(unit_id=uid, instrument_id=law, path=path, kind="section", label=uid, heading="", ordinal=1,
              nodes=[NS(provision_id=uid, kind="section", label=uid, heading="", text=text, path=path, ordinal=1, depth=0)])


class Store:
    asked: list = []

    def frame_units(self, laws, *_a):
        self.framed = list(laws)
        return []

    def division_units(self, laws, _p):
        self.asked = list(laws)
        return [(i, "s29", {"part": "succ.pt_V"}) for i in laws if i == "succ"]

    def named_by(self, _u):
        return []

    def units_of(self, _u):
        return {}

    def units(self, ids):
        return {"s29": _unit("s29", "succ", "succ.pt_V.s_29", S29)} if "s29" in ids else {}


def test_a_late_laws_part_is_still_asked_what_it_leaves_out(monkeypatch):
    monkeypatch.setattr(A, "render", lambda nodes, path: " ".join(n.text for n in nodes))
    monkeypatch.setattr(A, "_unit_text", lambda u: " ".join(n.text for n in u.nodes))
    laws = [f"copy{i}" for i in range(LF.FRAME_LAWS + 1)] + ["succ"]
    units = {f"g{i}": _unit(f"g{i}", law, f"{law}.pt_V.s_{i}") for i, law in enumerate(laws)}
    live = [NS(unit_id=u) for u in units]
    store, cov = Store(), {}
    got = A._frame(store, live, units, {}, set(), cov)
    assert store.asked == laws and store.framed == laws[:LF.FRAME_LAWS]
    assert cov["frame"]["division"] == {"s29": [f"g{len(laws) - 1}"]}
    assert [c.unit_id for c in got] == ["s29"]
