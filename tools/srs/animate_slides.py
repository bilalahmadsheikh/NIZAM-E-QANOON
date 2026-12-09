"""Give the Presentation II deck its entrance animations (pptxgenjs cannot write them).

    python tools/srs/animate_slides.py docs/srs/Nizam-e-Qanoon-Presentation-II.pptx

tools/srs/build_slides.js names every shape that should appear later "anim-<group>-<mode>-<label>". Per slide,
groups play in numeric order, each as a fade:
  click  waits for the presenter's click (the first group of a click starts on that click);
  auto   follows the previous group without a click; an auto group first on a slide starts when the slide opens.
Every shape in one group fades in together. The <p:timing> element is written after <p:clrMapOvr>, where the
schema puts it, and the deck is rewritten in place. Running it twice is refused rather than doubling the timing.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
import zipfile
from collections import OrderedDict
from pathlib import Path

FADE_MS = 400
NAME = re.compile(r'<p:cNvPr id="(\d+)" name="anim-(\d+)-(click|auto)-[^"]*"')


def shapes_with_text(xml: str) -> set[str]:
    """Ids of p:sp shapes that carry a text body (they get a bldP entry, as PowerPoint writes)."""
    ids = set()
    for sp in re.findall(r"<p:sp>.*?</p:sp>", xml, flags=re.S):
        m = re.search(r'<p:cNvPr id="(\d+)"', sp)
        if m and "<p:txBody>" in sp:
            ids.add(m.group(1))
    return ids


def timing(groups: "OrderedDict[int, tuple[str, list[str]]]", text_ids: set[str]) -> str:
    n = [2]  # cTn ids: 1 is the root, 2 the main sequence

    def nid() -> int:
        n[0] += 1
        return n[0]

    def effect(spid: str, node_type: str) -> str:
        return (
            f'<p:par><p:cTn id="{nid()}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" grpId="0" '
            f'nodeType="{node_type}"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
            f'<p:set><p:cBhvr><p:cTn id="{nid()}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst>'
            f'</p:cTn><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility'
            f'</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>'
            f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{nid()}" dur="{FADE_MS}"/>'
            f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:animEffect></p:childTnLst></p:cTn></p:par>'
        )

    outers: list[list[str]] = []  # each: [opening-cond xml, inner pars...]
    t = 0
    for i, (mode, ids) in enumerate(groups.values()):
        if mode == "click" or not outers:
            cond = '<p:cond delay="indefinite"/>'
            if mode == "auto":  # first group on the slide and automatic: start with the slide
                cond += '<p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond>'
            outers.append([cond])
            t = 0
            first = "clickEffect" if mode == "click" else "afterEffect"
        else:
            t += FADE_MS
            first = "afterEffect"
        effs = [effect(sp, first if j == 0 else "withEffect") for j, sp in enumerate(ids)]
        outers[-1].append(
            f'<p:par><p:cTn id="{nid()}" fill="hold"><p:stCondLst><p:cond delay="{t}"/></p:stCondLst>'
            f'<p:childTnLst>{"".join(effs)}</p:childTnLst></p:cTn></p:par>'
        )
    # outer cTn ids must be allocated before their children for readability; PowerPoint only needs uniqueness
    body = ""
    for o in outers:
        body += (f'<p:par><p:cTn id="{nid()}" fill="hold"><p:stCondLst>{o[0]}</p:stCondLst>'
                 f'<p:childTnLst>{"".join(o[1:])}</p:childTnLst></p:cTn></p:par>')
    all_ids = [sp for _, ids in groups.values() for sp in ids]
    bld = "".join(f'<p:bldP spid="{sp}" grpId="0" animBg="1"/>' for sp in dict.fromkeys(all_ids) if sp in text_ids)
    return (
        '<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
        '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
        f'{body}</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl>'
        '</p:cond></p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl>'
        '</p:cond></p:nextCondLst></p:seq></p:childTnLst></p:cTn></p:par></p:tnLst>'
        + (f"<p:bldLst>{bld}</p:bldLst>" if bld else "") + "</p:timing>"
    )


def animate(xml: str) -> tuple[str, int]:
    found = NAME.findall(xml)
    if not found:
        return xml, 0
    if "<p:timing>" in xml:
        raise SystemExit("slide already has <p:timing>; rebuild the deck before animating it again")
    groups: "OrderedDict[int, tuple[str, list[str]]]" = OrderedDict()
    for spid, g, mode in sorted(found, key=lambda f: (int(f[1]), int(f[0]))):
        groups.setdefault(int(g), (mode, []))[1].append(spid)
    tag = "</p:clrMapOvr>"
    if tag not in xml:
        raise SystemExit("slide has no <p:clrMapOvr>; cannot place <p:timing>")
    return xml.replace(tag, tag + timing(groups, shapes_with_text(xml)), 1), len(groups)


def main(path: str) -> int:
    src = Path(path)
    fd, name = tempfile.mkstemp(suffix=".pptx", dir=src.parent)
    os.close(fd)
    tmp = Path(name)
    done = []
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            m = re.fullmatch(r"ppt/slides/slide(\d+)\.xml", item.filename)
            if m:
                xml, n = animate(data.decode("utf-8"))
                if n:
                    data = xml.encode("utf-8")
                    done.append(f"slide {m.group(1)}: {n} groups")
            zout.writestr(item, data)
    shutil.move(tmp, src)
    print("\n".join(done) or "no animated shapes found")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
