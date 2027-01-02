#!/usr/bin/env python3
"""Write a set that unlocks by itself, to see on the device that achievements work at all.

    python tools/make_smoke_set.py 0004000000030800 [output directory]

It knows nothing about the game. Three achievements unlock a few seconds after the game starts:
one by counting frames, one that also needs the start of the game's code to be readable (which
shows that the core hands out the program's own memory), and one with a progress measure. Delete
the title's file under progress/ to see them again. Not something to publish under sets/.

What it does not show: that the heap can be read, which is where nearly every set looks. There
is no heap address that holds something in every game, so a test of it could only say "locked"
without saying why. Use a set made for the game.

The ids start at 9001 because progress is stored by id. With 1 to 3, the first achievements of
the game's real set would count as earned.
"""
import json
import re
import sys
from pathlib import Path


def smoke_set(title_id):
    return {
        "format": 1,
        "title_id": title_id,
        "title": "Smoke test",
        "authors": ["make_smoke_set.py"],
        "achievements": [
            {"id": 9001, "title": "Five seconds in", "points": 0,
             "description": "Unlocks 300 frames after the game starts. Needs no memory.",
             "trigger": "1=1.300."},
            {"id": 9002, "title": "Memory is readable", "points": 0,
             "description": "Unlocks after 600 frames in which the first word of the game's code "
                            "at 0x00100000 was not 0.",
             "trigger": "0xX00100000!=0.600."},
            {"id": 9003, "title": "Fifteen seconds in", "points": 0,
             "description": "Counts 900 frames and reports its progress.",
             "trigger": "M:1=1.900."},
        ],
    }


def main():
    if len(sys.argv) not in (2, 3) or not re.fullmatch(r"[0-9A-Fa-f]{16}", sys.argv[1]):
        sys.exit(__doc__)
    title_id = sys.argv[1].upper()
    out = Path(sys.argv[2] if len(sys.argv) == 3 else ".") / f"{title_id}.json"
    out.write_text(json.dumps(smoke_set(title_id), indent=2) + "\n", encoding="utf-8", newline="\n")
    print(out)


if __name__ == "__main__":
    main()
