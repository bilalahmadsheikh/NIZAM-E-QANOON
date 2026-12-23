"""Drives a built Nomosphere player through CourtroomAutomation's file queue (D-410), for visual QA from a terminal.

The player must be started with  -nq-automation <folder> . Nothing here moves the mouse or needs the window in front.

    python unity/Tools/nq_play.py <folder> ui                     buttons, inputs and texts on screen
    python unity/Tools/nq_play.py <folder> click "<path>"          press a button by its hierarchy path
    python unity/Tools/nq_play.py <folder> press "<label>"         press the one enabled button whose label starts with this
    python unity/Tools/nq_play.py <folder> type "<path>" "<text>"  fill an input
    python unity/Tools/nq_play.py <folder> capture <name>          save the frame as <folder>/captures/<name>.png
    python unity/Tools/nq_play.py <folder> camera <Target> [n]     cut to a camera target (Judge, Witness, ...) and its n-th view
    python unity/Tools/nq_play.py <folder> frame "px,py,pz;lx,ly,lz" [label]  try a camera position and the point it looks at
    python unity/Tools/nq_play.py <folder> skip | directing        skip the line playing; ask whether a reply is still being played
    python unity/Tools/nq_play.py <folder> hud on|off               show or hide the interface (to judge a framing)
"""
import json
import os
import sys
import time
import uuid


def send(folder, command, timeout=30, **fields):
    request_id = "%d-%s" % (time.time() * 1000, uuid.uuid4().hex[:6])
    requests = os.path.join(folder, "requests")
    os.makedirs(requests, exist_ok=True)
    temp = os.path.join(requests, request_id + ".tmp")
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(dict(id=request_id, command=command, **fields), handle)
    os.replace(temp, os.path.join(requests, request_id + ".json"))
    answer = os.path.join(folder, "responses", request_id + ".json")
    deadline = time.time() + timeout
    while time.time() < deadline:
        if os.path.exists(answer):
            try:
                with open(answer, encoding="utf-8") as handle:
                    response = json.load(handle)
                os.remove(answer)
            except PermissionError:  # a scanner may hold the new file for a moment
                time.sleep(0.1)
                continue
            if not response.get("ok"):
                raise SystemExit("player refused %s: %s" % (command, response.get("error")))
            return response.get("result")
        time.sleep(0.05)
    raise SystemExit("no answer from the player within %d s (is it running with -nq-automation %s?)" % (timeout, folder))


def first_line(text):
    return (text or "").split("\n")[0].strip()


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) < 2:
        raise SystemExit(__doc__)
    folder, command, rest = argv[0], argv[1], argv[2:]
    if command == "ui":
        state = json.loads(send(folder, "ui"))
        for button in state["buttons"]:
            print("[%s] %s  <%s>" % ("on" if button["interactable"] else "off", first_line(button["text"]), button["path"]))
        for item in state["inputs"]:
            print("[input %s] %r  <%s>" % ("on" if item["interactable"] else "off", item["text"], item["path"]))
        for item in state["texts"]:
            print("  text: %s  <%s>" % (first_line(item["text"])[:140], item["path"]))
    elif command == "click":
        print(send(folder, "click", path=rest[0]))
    elif command == "press":
        state = json.loads(send(folder, "ui"))
        matches = [b for b in state["buttons"] if b["interactable"] and first_line(b["text"]).lower().startswith(rest[0].lower())]
        if len(matches) != 1:
            raise SystemExit("%d enabled buttons start with %r: %s" % (len(matches), rest[0], [first_line(b["text"]) for b in matches]))
        print(send(folder, "click", path=matches[0]["path"]))
    elif command == "type":
        print(send(folder, "set_input", path=rest[0], text=rest[1]))
    elif command == "camera":
        print(send(folder, "camera", text=rest[0], name=rest[1] if len(rest) > 1 else "0"))
    elif command == "frame":
        print(send(folder, "frame", text=rest[0], name=rest[1] if len(rest) > 1 else ""))
    elif command == "hud":
        print(send(folder, "hud", text=rest[0]))
    elif command in ("skip", "directing", "navprobe"):
        print(send(folder, command))
    elif command == "capture":
        print(send(folder, "capture", name=rest[0]))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
