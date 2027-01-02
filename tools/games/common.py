"""What the set generators in this folder share: reads, the guard, and writing a set file.

Every achievement made with `Save.event` has two conditions. `trigger` is an event: it unlocks on
the frame on which something reaches a value, and only if the save was in memory and quiet before
that, and the player is told. `past` is the state: a save was loaded that is past it already, so
it is credited without a word. The trigger has these parts, here for one flag, with the trainer
ID as the value that says which save is loaded:

    N:0xX08c79c2c!=0.120._P:d0xO08c7a802=1.1.     already past it: stop
    _0xX08c79c2c!=0.120.                          a save has been there for 120 frames
    _0xH08c79c30=25                               and it is of the right game
    _d0xO08c7a802=0_0xO08c7a802=1                 the change
    SR:0xX08c79c2c!=d0xX08c79c2c                  another save: count again from nothing

and `past` is the guard and the state, with nothing about the frame before:

    N:0xX08c79c2c!=0.120._0xH08c79c30=25_0xO08c7a802=1SR:0xX08c79c2c!=d0xX08c79c2c

The first line of the trigger is what keeps a soft reset from looking like an event. If the game clears its
flags and leaves the trainer ID, reading the save again changes every flag from 0 to 1. A flag
that was already set while this save was loaded can not be news, so the achievement is shut
until the trainer ID changes or the game is started again. A paused group does not look at its
own resets, which is why the reset stands in a group of its own, after the S. The line with the
change follows from the first one; it is there so that the trigger reads as what it means.

What this costs:

- An event within SETTLE frames of a save being loaded comes without a notice: nothing tells it
  from a save that is still arriving. The engine also starts over when a savestate is loaded and
  when memory could not be read for a frame, and the same goes for the time after that.
- Whatever a new game starts with is credited at once. So nothing may be read that is already at
  its target then; look at a new game, and not only at the lists.
- After the player has reset the progress the engine leaves `past` alone. Then a save that is
  past something can not earn it, and the list shows no progress for it.

Not caught by the trigger: a game that puts the trainer ID in memory more than SETTLE frames before the rest of
the save, and a soft reset within SETTLE frames of loading that leaves the trainer ID.
"""

import json
from pathlib import Path
from typing import NamedTuple

SETTLE = 120                # frames a save has to be there unchanged before anything counts
BITS = "MNOPQRST"           # the letters rcheevos gives bits 0 to 7 of a byte
ROOT = Path(__file__).resolve().parents[2]
TEXTS = Path(__file__).resolve().parent / "texts"
LANGUAGES = ("ko", "zh-cn", "zh-hant")
SCRATCH = ROOT / "build" / "probe"      # for sets that are not drafts; git ignores build/


def u8(address):
    return f"0xH{address:08x}"


def u16(address):
    return f"0x {address:08x}"


def u32(address):
    return f"0xX{address:08x}"


def bit(address, number):
    """Bit `number` counted from `address`, so that flag 2642 of a list is bit(list, 2642)."""
    return f"0x{BITS[number % 8]}{address + number // 8:08x}"


def bits_set(address):
    """How many bits of a byte are 1."""
    return f"0xK{address:08x}"


class Event(NamedTuple):
    trigger: str    # it happens now
    past: str       # it had happened when the save was loaded


class Save:
    """How to tell that a save of the right game is in memory.

    `present` is a condition that holds while one is, `changed` one that holds on the frame on
    which it goes away or another takes its place. `checks` are conditions for this game and
    version, such as the number the game goes by.
    """

    def __init__(self, present, changed, *checks):
        self.present, self.changed, self.checks = present, changed, checks

    @classmethod
    def numbered(cls, address, *checks):
        """A save known by 32 bits that are never 0 and differ from save to save."""
        number = u32(address)
        return cls(f"{number}!=0", f"{number}!=d{number}", *checks)

    def event(self, *reads, target=1, progress=False):
        """The conditions for: the sum of `reads` was below `target` and is not any more.

        With `progress` the sum is shown to the player, and nothing is shown while the guard
        does not hold.
        """
        settled = f"{self.present}.{SETTLE}."
        flag = target == 1 and len(reads) == 1 and reads[0][2] in BITS
        above, below = ("=1", "=0") if flag else (f">={target}", f"<{target}")
        *others, last = reads
        now = "".join(f"A:{read}_" for read in others)
        if others:          # the sum of the frame before, kept because it is asked for twice
            remember = "".join(f"A:d{read}_" for read in others) + f"K:d{last}_"
            before = "{recall}"
        else:
            remember, before = "", f"d{last}"
        if_measured, measured = ("Q:", "M:") if progress else ("", "")
        conditions = [f"{if_measured}{condition}" for condition in (settled, *self.checks)]
        conditions += [f"{before}{below}", f"{now}{measured}{last}{above}"]
        again = f"SR:{self.changed}"
        return Event(f"{remember}N:{settled}_P:{before}{above}.1._" + "_".join(conditions) + again,
                     "_".join((f"N:{settled}", *self.checks, f"{now}{last}{above}")) + again)


def translations(name, rows):
    """The texts of texts/<name>.json for these rows, by id.

    The file also holds the English text that each was made from. If that is not what the row says
    any more, the translations say something else than the set, and this stops.
    """
    texts = json.loads((TEXTS / f"{name}.json").read_text(encoding="utf-8"))
    english = {str(row[0]): [row[1], row[2]] for row in rows}
    stale = sorted((number for number in english.keys() | texts.keys()
                    if texts.get(number, {}).get("en") != english.get(number)), key=int)
    if stale:
        raise ValueError(f"tools/games/texts/{name}.json: translate again, and change \"en\", for ids "
                         + ", ".join(stale))
    return {int(number): {language: dict(zip(("title", "description"), text[language])) for language in LANGUAGES}
            for number, text in texts.items()}


def make_set(title_id, title, revision, rows, texts=None, missable=()):
    """A set from rows of (id, title, description, points, event).

    `texts` names the file with the translations, `missable` the ids a player can come too late for.
    """
    rows = list(rows)
    keys = ("id", "title", "description", "points")
    achievements = [dict(zip(keys, row)) | row[4]._asdict() for row in rows]
    translated = translations(texts, rows) if texts else {}
    if set(missable) - {row[0] for row in rows}:
        raise ValueError(f"no such ids: {sorted(set(missable) - {row[0] for row in rows})}")
    for achievement in achievements:
        if achievement["id"] in missable:
            achievement["missable"] = True
        if achievement["id"] in translated:
            achievement["translations"] = translated[achievement["id"]]
    return {
        "format": 1, "title_id": title_id, "title": title, "revision": revision, "authors": ["ievy3"],
        "achievements": achievements,
    }


def write_set(data, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{out}: {len(data['achievements'])} achievement(s), "
          f"{sum(a['points'] for a in data['achievements'])} point(s)")
