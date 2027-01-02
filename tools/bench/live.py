"""Judges a set against a game that is running in Azahar, tick by tick."""
import time
from pathlib import Path

from engine import Engine

BLOCK = 1024                  # as much as every version of the server gives in one read
PROGRAM = 0x00100000          # where the code of every game starts; nothing is mapped below


class LiveMemory:
    """The game's memory as it is during one tick.

    begin() fetches everything the tick before needed in one burst. What is asked for beyond
    that, because a pointer moved, is fetched when it is asked for.
    """

    def __init__(self, client, title_id, retry=1.0):
        self.client = client
        self.title_id = title_id
        self.retry = retry          # seconds between two looks for the game
        self.next_look = 0.0
        self.status = ""            # for people
        self.ready = False          # the game's memory can be read in this tick
        self.broke = False          # it could at the start of the tick, and then no longer
        self.blocks = {}
        self.used = set()

    def begin(self):
        wanted, self.used, self.blocks = sorted(self.used), set(), {}
        self.ready = self.broke = False
        if self.client.process is None and not self.look_for_game():
            return
        answers = self.client.read_many([(PROGRAM, 4)] + [(number * BLOCK, BLOCK) for number in wanted])
        if answers is None:
            self.status = "the game is gone, or Azahar does not answer"
        elif not any(answers[0]):
            # Memory that is not mapped reads as zeros, and the first word of a program is not 0.
            self.status = "the process is there, but not its program"
        else:
            self.status = f"reading process {self.client.process.pid}, {self.client.process.name}"
            self.ready = True
            self.blocks.update(zip(wanted, answers[1:]))

    def look_for_game(self):
        if time.monotonic() < self.next_look:
            return False
        found = self.client.choose_title(self.title_id)
        self.next_look = time.monotonic() + self.retry
        if not found:
            self.status = ("no answer from Azahar. Is a game running, and the RPC server on?"
                           if self.client.version is None else f"{self.title_id:016X} is not running")
        return found

    def read(self, address, size):
        """What the engine calls. None for as long as the game can not be read, at address 0 too."""
        data = b""
        while self.ready and len(data) < size:
            at = (address + len(data)) & 0xFFFFFFFF
            number, offset = divmod(at, BLOCK)
            block = self.block(number)
            if block is not None:
                data += block[offset:offset + size - len(data)]
        return data if self.ready else None

    def block(self, number):
        if number * BLOCK < PROGRAM:
            return bytes(BLOCK)  # what a null pointer leads to. Azahar would log an error for each
        self.used.add(number)
        if number not in self.blocks:
            answers = self.client.read_many([(number * BLOCK, BLOCK)])
            if answers is None:
                self.ready, self.broke = False, True
                self.status = "the game is gone, or Azahar does not answer"
                return None
            self.blocks[number] = answers[0]
        return self.blocks[number]


class Judge:
    """A set, its progress file and the memory it is judged against."""

    def __init__(self, set_path, progress_path, memory, library=None):
        self.set_path, self.progress_path = set_path, Path(progress_path)
        self.memory = memory
        self.library = library
        self.open()

    def open(self):
        self.engine = Engine(self.set_path, self.progress_path, self.memory.read, self.library)
        self.saved = self.progress_path.read_bytes() if self.progress_path.is_file() else None

    def tick(self):
        """Judges once. Returns the ids that unlocked. A tick that raises something did not count."""
        self.memory.begin()
        try:
            self.engine.frame()
        except BaseException:
            self.take_back(self.engine.unlocks())
            raise
        ids = self.engine.unlocks()
        if self.memory.broke:
            self.take_back(ids)
            return []
        if ids:
            self.saved = self.progress_path.read_bytes() if self.progress_path.is_file() else None
        return ids

    def take_back(self, ids):
        """Undoes a tick in which something could not be read.

        The engine took that for 0, so nothing it found counts. It starts over afterwards, as it
        does itself when a tick fails whole.
        """
        if ids:
            self.engine.close()
            if self.saved is None:
                self.progress_path.unlink(missing_ok=True)
            else:
                self.progress_path.write_bytes(self.saved)
            self.open()
        self.engine.reset()

    def close(self):
        self.engine.close()
