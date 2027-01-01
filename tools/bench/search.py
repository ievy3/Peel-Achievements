"""Finds out where a game keeps a value, by comparing snapshots of its memory.

The memory comes from a running game (Live) or from files (Dumps). A search is a folder with
the last snapshot and a mark for every place that still fits, so each step can be a command of
its own. numpy makes the steps faster; they work the same without it.
"""
import array
import contextlib
import json
import operator
import os
import sys
from pathlib import Path

try:
    import numpy
except ImportError:
    numpy = None

TYPES = {8: "B", 16: "H", 32: "I"}
COMPARE = {"equal": operator.eq, "changed": operator.ne, "increased": operator.gt, "decreased": operator.lt}
AT_ONCE = 1 << 16             # values compared in one go without numpy
BATCH = 4 << 20               # bytes read in one go


class BenchError(Exception):
    """Something the person at the keyboard has to know."""


# Addresses on the command line

def parse_number(text):
    try:
        return int(text, 0)
    except ValueError:
        raise BenchError(f"{text} is not a number. Write addresses like 0x08012340")


def parse_address(text, size):
    """An address with room for `size` bytes. It can be a sum, such as 0x14137000+0x4C28."""
    address = sum(parse_number(part) for part in text.split("+"))
    if not 0 <= address <= (1 << 32) - size:
        raise BenchError(f"{text} is not an address")
    return address


def parse_range(text):
    """START:END, with the end not included."""
    start, colon, end = text.partition(":")
    if not colon:
        raise BenchError(f"{text} is not a range. Write it like 0x08000000:0x0C000000")
    start, end = parse_number(start), parse_number(end)
    if not 0 <= start < end <= 1 << 32:
        raise BenchError(f"{text} is not a range of addresses")
    return start, end


# Where memory comes from. Both kinds have read_many(), for pieces of max_read at most.

class Live:
    def __init__(self, client):
        self.client = client
        self.max_read = client.max_read

    def read_many(self, parts):
        answers = self.client.read_many(parts)
        if answers is None:
            raise BenchError("the game's memory can not be read any more: the game or Azahar is gone, "
                              "a savestate was loaded, or Azahar does not answer")
        return answers


class Dumps:
    """Files with plain memory, each named with the address it starts at: coins.dump@0x08000000"""

    max_read = BATCH

    def __init__(self, names):
        self.files = []
        for name in names:
            path, at, start = name.rpartition("@")
            if not at:
                raise BenchError(f"where does {name} start? Write it like {name}@0x08000000")
            try:
                data = Path(path).read_bytes()
            except OSError as error:
                raise BenchError(f"can not read {path}: {error.strerror}")
            start = parse_number(start)
            if not data or not 0 <= start <= (1 << 32) - len(data):
                raise BenchError(f"{name} does not fit into the address space")
            self.files.append((start, data))

    def ranges(self):
        return [(start, start + len(data)) for start, data in self.files]

    def read(self, address, size):
        """`size` bytes at `address`, put together from files that lie next to each other."""
        data, end = b"", address + size
        while len(data) < size:
            at = address + len(data)
            pieces = [memory[at - start:end - start] for start, memory in self.files
                      if start <= at < start + len(memory)]
            if not pieces:
                there = min((start for start, _ in self.files if at < start < end), default=end)
                raise BenchError(f"the dump does not have {at:#010x} to {there:#010x}")
            data += pieces[0]
        return data

    def read_many(self, parts):
        return [self.read(address, size) for address, size in parts]


def read_parts(source, parts, progress=None):
    """Reads any number of (address, size) pieces. progress(done, all) is called along the way."""
    at_once = max(1, BATCH // source.max_read)
    answers = []
    for first in range(0, len(parts), at_once):
        answers += source.read_many(parts[first:first + at_once])
        if progress:
            progress(len(answers), len(parts))
    return answers


def read_range(source, start, end, progress=None):
    step = source.max_read
    return b"".join(read_parts(source, [(at, min(step, end - at)) for at in range(start, end, step)], progress))


# Looking through memory

def numbers(data, size):
    """The little-endian values of `size` bits in `data`."""
    values = array.array(TYPES[size])
    values.frombytes(data)
    if sys.byteorder == "big":
        values.byteswap()
    return values


def narrow(marks, old, new, size, how, value=None):
    """Keeps the marks (one byte per value, 1 or 0) of the values that fit. Returns how many are left."""
    width = size // 8
    if numpy:
        now = numpy.frombuffer(new, f"<u{width}")
        fits = now == value if how == "value" else COMPARE[how](now, numpy.frombuffer(old, f"<u{width}"))
        left = numpy.frombuffer(marks, "u1")
        left &= fits
        return int(numpy.count_nonzero(left))
    count = 0
    for first in range(0, len(marks), AT_ONCE):
        part = marks[first:first + AT_ONCE]
        if 1 not in part:
            continue
        here = slice(first * width, (first + len(part)) * width)
        now = numbers(new[here], size)
        fits = bytes(map(value.__eq__, now) if how == "value" else map(COMPARE[how], now, numbers(old[here], size)))
        both = int.from_bytes(part, "little") & int.from_bytes(fits, "little")
        part = both.to_bytes(len(part), "little")
        marks[first:first + len(part)] = part
        count += part.count(1)
    return count


def find_bytes(data, pattern):
    """Every place in `data` where `pattern` starts."""
    place = data.find(pattern)
    while place >= 0:
        yield place
        place = data.find(pattern, place + 1)


def find_values(data, low, high):
    """Every place in `data`, in steps of 4, with a 32-bit value from `low` to `high`."""
    data = data[:len(data) & ~3]
    if low == high:
        yield from (place for place in find_bytes(data, low.to_bytes(4, "little")) if place % 4 == 0)
    elif numpy:
        values = numpy.frombuffer(data, "<u4")
        yield from (int(place) * 4 for place in numpy.flatnonzero((values >= low) & (values <= high)))
    else:
        wanted = range(low, high + 1).__contains__
        for first in range(0, len(data), AT_ONCE * 4):
            fits = bytes(map(wanted, numbers(data[first:first + AT_ONCE * 4], 32)))
            yield from (first + place * 4 for place in find_bytes(fits, b"\1"))


# A search in steps

class Search:
    """Kept in `folder` as search.json, memory-N.bin (the snapshot) and marks-N.bin, for step N."""

    def __init__(self, folder):
        self.folder = Path(folder)
        try:
            state = json.loads((self.folder / "search.json").read_text(encoding="utf-8"))
            self.size, self.ranges, self.title_id = state["size"], state["ranges"], state["title_id"]
            self.step, self.count = state["step"], state["count"]
            self.memory = (self.folder / f"memory-{self.step}.bin").read_bytes()
            self.marks = bytearray((self.folder / f"marks-{self.step}.bin").read_bytes())
        except FileNotFoundError:
            raise BenchError("there is no search to go on with. Begin one with: find start")
        except (OSError, ValueError, KeyError) as error:
            raise BenchError(f"the search in {self.folder} can not be read ({error}). Begin again with: find start")
        self.before = None  # the snapshot before this step, if it was made just now

    @classmethod
    def start(cls, folder, source, ranges, size, title_id=None, progress=None):
        """Begins a search with every place in `ranges`. Replaces the one in `folder`."""
        for start, end in ranges:
            if start % 4 or end % 4:
                raise BenchError(f"{start:#010x}:{end:#010x} does not start and end at a multiple of 4")
        search = cls.__new__(cls)
        search.folder, search.size, search.ranges = Path(folder), size, [list(pair) for pair in ranges]
        search.title_id, search.step, search.before = title_id, 0, None
        search.memory = b"".join(read_range(source, start, end, progress) for start, end in ranges)
        search.count = len(search.memory) * 8 // size
        search.marks = bytearray(b"\1") * search.count
        search.save()
        return search

    def save(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / f"memory-{self.step}.bin").write_bytes(self.memory)
        (self.folder / f"marks-{self.step}.bin").write_bytes(self.marks)
        state = {"size": self.size, "ranges": self.ranges, "title_id": self.title_id,
                 "step": self.step, "count": self.count}
        (self.folder / "search.tmp").write_text(json.dumps(state), encoding="utf-8")
        os.replace(self.folder / "search.tmp", self.folder / "search.json")
        # The step is done. If another program has an old file open, a later step removes it.
        for kind in ("memory", "marks"):
            for path in self.folder.glob(f"{kind}-*.bin"):
                if path.name != f"{kind}-{self.step}.bin":
                    with contextlib.suppress(OSError):
                        path.unlink()

    def narrow(self, source, how, value=None, progress=None):
        """Takes a new snapshot and keeps the places whose value fits. A failed read changes nothing."""
        if how == "value":
            if not -(1 << self.size - 1) <= value < 1 << self.size:
                raise BenchError(f"{value} does not fit into the {self.size} bits this search looks at")
            value &= (1 << self.size) - 1
        # Only what still has a mark has to be read.
        step, width = source.max_read, self.size // 8
        places, parts, offset = [], [], 0
        for start, end in self.ranges:
            at = self.next_mark(offset // width)
            while at is not None and at * width < offset + end - start:
                first = (at * width - offset) // step * step
                places.append(offset + first)
                parts.append((start + first, min(step, end - start - first)))
                at = self.next_mark((offset + first + parts[-1][1]) // width)
            offset += end - start
        memory = bytearray(self.memory)
        for place, data in zip(places, read_parts(source, parts, progress)):
            memory[place:place + len(data)] = data
        self.before, self.memory = self.memory, bytes(memory)
        self.count = narrow(self.marks, self.before, self.memory, self.size, how, value)
        self.step += 1
        self.save()

    def next_mark(self, place):
        place = self.marks.find(1, place)
        return place if place >= 0 else None

    def left(self, limit):
        """(address, value, value before this step or None) of the places that are left."""
        width = self.size // 8
        place = self.next_mark(0)
        while place is not None and limit > 0:
            here = slice(place * width, (place + 1) * width)
            before = None if self.before is None else int.from_bytes(self.before[here], "little")
            yield self.address(place * width), int.from_bytes(self.memory[here], "little"), before
            limit -= 1
            place = self.next_mark(place + 1)

    def address(self, offset):
        for start, end in self.ranges:
            if offset < end - start:
                return start + offset
            offset -= end - start
