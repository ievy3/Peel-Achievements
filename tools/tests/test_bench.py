#!/usr/bin/env python3
"""Tests of tools/bench/ against a stand-in for Azahar. No emulator is needed.

    python tools/bench/build_engine.py     once, or the tests that judge a set are skipped
    python tools/tests/test_bench.py
"""
import _thread
import contextlib
import functools
import io
import itertools
import json
import os
import re
import signal
import socket
import struct
import sys
import tempfile
import threading
import time
import unittest
import warnings
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "tools" / "bench"))

import bench  # noqa: E402
import build_engine  # noqa: E402
import engine  # noqa: E402
import live  # noqa: E402
import rpc  # noqa: E402
import search  # noqa: E402

TITLE = 0x0004000000FFFF00
EXAMPLE = REPO / "examples" / f"{TITLE:016X}.json"
PID = 41
NOBODY = 0xFFFFFFFF
NEEDS_ENGINE = unittest.skipUnless(engine.find_library(), "run tools/bench/build_engine.py first")


class FakeAzahar:
    """Answers like the RPC server of Azahar, as far as the client can tell the difference."""

    def __init__(self, version, port=0):
        self.version = version
        self.limit = rpc.MAX_READ[version]
        self.pages = {}
        self.processes = [rpc.Process(7, 0x0004013000001702, "ro"), rpc.Process(PID, TITLE, "example")]
        self.chosen = NOBODY
        self.silent = False
        self.lose = lambda count: False     # is packet number `count`, either way, lost?
        self.before_read = lambda address: None
        self.packets = 0
        self.kinds = set()
        self.reads = []
        self.astray = []                    # reads that came while no process was chosen
        self.write(live.PROGRAM, 0xE3A00000)
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(("127.0.0.1", port))
        self.socket.settimeout(0.05)
        self.port = self.socket.getsockname()[1]
        self.open = True
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def write(self, address, value, size=4):
        for offset, byte in enumerate(value.to_bytes(size, "little")):
            page, place = divmod(address + offset, 4096)
            self.pages.setdefault(page, bytearray(4096))[place] = byte

    def read(self, address, size):
        data = bytearray()
        while len(data) < size:
            page, place = divmod(address + len(data), 4096)
            data += self.pages.get(page, bytes(4096))[place:place + size - len(data)]
        return bytes(data)

    def lost(self):
        self.packets += 1
        return self.lose(self.packets)

    def serve(self):
        while self.open:
            try:
                packet, sender = self.socket.recvfrom(0x10000)
            except OSError:
                continue
            version, number, kind, size = struct.unpack_from("<4I", packet)
            self.kinds.add(kind)
            if self.silent or self.lost():
                continue
            data = b""
            right = version == 2 if self.version == 2 else version <= 1
            if right and size >= 8 and size == len(packet) - 16:
                data = self.answer(kind, *struct.unpack_from("<2I", packet, 16))
            if not self.lost():
                with contextlib.suppress(OSError):
                    self.socket.sendto(struct.pack("<4I", version, number, kind, len(data)) + data, sender)

    def answer(self, kind, first, second):
        if kind == 1:
            self.before_read(first)
            self.reads.append((first, second))
            if self.chosen == NOBODY:
                self.astray.append(first)
            there = self.chosen == NOBODY or any(process.pid == self.chosen for process in self.processes)
            return self.read(first, second) if there and 0 < second <= self.limit else b""
        if kind == 3:
            listed = self.processes[first:first + min(second, 1)]  # one at a time, to see that all are asked for
            return struct.pack("<I", len(listed)) + b"".join(
                struct.pack("<IQ8s", process.pid, process.title_id, process.name.encode()) for process in listed)
        if kind == 4:
            if first == 0:
                return struct.pack("<I", self.chosen)
            self.chosen = second
        return b""

    def restart(self):
        """What loading a savestate does: a new server, which knows of no chosen process."""
        self.chosen = NOBODY

    def close(self):
        self.open = False
        self.thread.join()
        self.socket.close()


class WithAzahar(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        # Some of the tests press Ctrl+C, which may be ignored where they run.
        self.addCleanup(signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.default_int_handler))

    def azahar(self, version=2):
        server = FakeAzahar(version)
        self.addCleanup(server.close)
        return server

    def client(self, server, timeout=0.05, tries=10):
        client = rpc.Client(port=server.port, timeout=timeout, tries=tries)
        self.addCleanup(client.close)
        return client

    def reading(self, server, **options):
        client = self.client(server, **options)
        self.assertEqual(client.choose_title(TITLE), server.processes[-1])
        return client

    def write_set(self, *triggers):
        path = self.folder / "set.json"
        path.write_text(json.dumps({
            "format": 1, "title_id": f"{TITLE:016X}", "title": "Test",
            "achievements": [{"id": number, "title": f"Number {number}", "description": "-", "points": 1,
                              "trigger": trigger} for number, trigger in enumerate(triggers, 1)]}), encoding="utf-8")
        return path

    def run_bench(self, *arguments, printed=None):
        """Exit code and everything printed."""
        printed = printed or io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed), warnings.catch_warnings():
            warnings.simplefilter("ignore", ResourceWarning)    # a command keeps its socket until the program ends
            code = bench.main([str(argument) for argument in arguments])
        return code, printed.getvalue()


class ClientTest(WithAzahar):
    def test_both_protocols(self):
        for version in (1, 2):
            with self.subTest(version=version):
                server = self.azahar(version)
                client = self.client(server)
                self.assertEqual(client.processes(), server.processes)
                self.assertEqual((client.version, client.max_read), (version, rpc.MAX_READ[version]))
                self.assertIsNone(client.read(live.PROGRAM, 4))             # nothing chosen yet
                self.assertIsNone(client.choose_title(TITLE + 1))
                self.assertEqual(client.choose_title(TITLE).pid, PID)
                for place in range(0, 100000, 1000):
                    server.write(0x08000000 + place, place + 1)
                self.assertEqual(client.read(0x08000000, 100004), server.read(0x08000000, 100004))
                self.assertLessEqual(max(size for _, size in server.reads), client.max_read)
                self.assertEqual(server.kinds, {1, 3, 4})                   # never a write

    def test_lost_packets_are_sent_again(self):
        for version in (1, 2):
            with self.subTest(version=version):
                server = self.azahar(version)
                client = self.reading(server, timeout=0.02)
                for place in range(0, 60000, 4):
                    server.write(0x08000000 + place, place)
                lost = []
                server.lose = lambda count: count % 7 == 0 and not lost.append(count)
                self.assertEqual(client.read(0x08000000, 60000), server.read(0x08000000, 60000))
                self.assertTrue(lost)

    def test_choosing_a_process_when_a_packet_is_lost(self):
        for version in (1, 2):
            for lost in (1, 2, 3, 4):                       # there are two requests and two answers
                with self.subTest(version=version, lost=lost):
                    server = self.azahar(version)
                    client = self.client(server)
                    process = client.processes()[-1]
                    server.lose = lambda count, packet=server.packets + lost: count == packet
                    self.assertTrue(client.choose(process))
                    self.assertEqual((server.chosen, client.process), (PID, process))

    def test_a_new_server_is_asked_before_anything_is_read(self):
        """It has no process chosen, and Azahar up to 2126.1.2 may crash on a read before one is running."""
        for version in (1, 2):
            with self.subTest(version=version):
                server = self.azahar(version)
                client = self.reading(server)
                server.restart()                            # between two reads
                self.assertIsNone(client.read(live.PROGRAM, 4))
                self.assertTrue(client.choose_title(TITLE))
                request = server.packets + 3                # the read, after the question for the process

                def die(count):
                    if count == request:
                        server.restart()                    # the old server took the request along
                    return count == request
                server.lose = die
                self.assertIsNone(client.read(live.PROGRAM, 4))
                self.assertEqual(server.astray, [])

    def test_everything_that_goes_wrong_is_none(self):
        server = self.azahar()
        client = self.reading(server, tries=4)
        server.silent = True
        self.assertIsNone(client.read(live.PROGRAM, 4))
        self.assertIsNone(client.processes())
        server.silent = False
        self.assertIsNone(client.read(live.PROGRAM, 4))     # the process has to be chosen again
        self.assertTrue(client.choose_title(TITLE))
        game = server.processes.pop()                       # the server answers with size 0 now
        self.assertIsNone(client.read(live.PROGRAM, 4))
        self.assertIsNone(client.choose_title(TITLE))
        server.processes.append(game)
        self.assertTrue(client.choose_title(TITLE))
        server.restart()                                    # it would read from any process now
        self.assertIsNone(client.read(live.PROGRAM, 4))

    def test_a_process_forgotten_between_two_tries_is_noticed(self):
        server = self.azahar()
        client = self.reading(server, timeout=0.2)
        answer = server.packets + 4                         # the one to the read, which gets lost
        server.lose = lambda count: count == answer
        asked = []

        def load(address):
            asked.append(address)
            if len(asked) == 2:                             # the process was asked for and right just before this
                server.restart()
        server.before_read = load
        self.assertIsNone(client.read(live.PROGRAM, 4))
        self.assertEqual(len(asked), 2)

    def test_late_answers_are_not_taken_for_new_ones(self):
        server = self.azahar()
        client = self.reading(server, tries=2)
        server.write(0x08000000, 1)
        server.before_read = lambda address: time.sleep(0.3)
        self.assertIsNone(client.read(0x08000000, 4))
        server.before_read = lambda address: None
        server.write(0x08000000, 2)
        time.sleep(0.4)
        self.assertTrue(client.choose_title(TITLE))
        self.assertEqual(client.read(0x08000000, 4), b"\2\0\0\0")

    def test_no_server(self):
        server = self.azahar()
        client = self.client(server, timeout=0.2, tries=2)
        server.close()
        self.assertIsNone(client.processes())
        again = FakeAzahar(1, server.port)                  # and another version in its place
        self.addCleanup(again.close)
        self.assertTrue(client.choose_title(TITLE))
        self.assertEqual(client.version, 1)
        code, printed = self.run_bench("processes", "--port", again.port)
        self.assertEqual(code, 0, printed)
        self.assertIn(f"{TITLE:016X}  example", printed)
        again.close()
        code, printed = self.run_bench("dump", "--range", "0x08000000:0x08000400", self.folder / "x", "--port", again.port)
        self.assertEqual(code, 1)
        self.assertIn("no answer", printed)
        self.assertFalse((self.folder / "x").exists())


COINS, LEVEL, POINTER = 0x08012344, 0x10, 0x08012350     # what the triggers of the example set read


class LiveTest(WithAzahar):
    def judge(self, server, set_path=EXAMPLE, progress="progress.json"):
        memory = live.LiveMemory(self.reading(server), TITLE, retry=0)
        judge = live.Judge(set_path, self.folder / progress, memory)
        self.addCleanup(judge.close)
        return judge

    def unlocked_in(self, judge, ticks=5):
        return [number for _ in range(ticks) for number in judge.tick()]

    def test_reads_one_kibibyte_blocks_once_a_tick(self):
        server = self.azahar()
        memory = live.LiveMemory(self.reading(server), TITLE)
        self.assertIsNone(memory.read(0, 1))                # before the first tick
        server.write(COINS, 99)
        for tick in range(2):
            server.reads.clear()
            memory.begin()
            self.assertEqual(memory.read(COINS, 4), b"c\0\0\0")
            self.assertEqual(memory.read(COINS + 2, 4), bytes(4))
            self.assertEqual(memory.read(0x080123FE, 4), bytes(4))      # in two blocks
            self.assertEqual(memory.read(0xFFFFFFFE, 4), bytes(4))      # past the end, to address 0
            self.assertEqual(server.reads, [(live.PROGRAM, 4)] + [(block, 1024) for block in
                                                                  (0x08012000, 0x08012400, 0xFFFFFC00)])
        memory.begin()
        server.reads.clear()
        self.assertEqual((memory.read(0, 1), memory.read(0x69008, 4)), (bytes(1), bytes(4)))
        self.assertEqual(server.reads, [])                  # low addresses are answered here
        server.processes.pop()
        memory.begin()
        self.assertEqual((memory.read(0, 1), memory.read(0x69008, 4), memory.read(COINS, 4)), (None, None, None))

    def test_a_process_without_its_program_is_not_readable(self):
        server = self.azahar()
        server.pages.clear()
        memory = live.LiveMemory(self.reading(server), TITLE)
        memory.begin()
        self.assertIsNone(memory.read(0, 1))

    @NEEDS_ENGINE
    def test_unlocks(self):
        for version in (1, 2):
            with self.subTest(version=version):
                server = self.azahar(version)
                judge = self.judge(server)
                server.write(COINS, 99)
                server.write(POINTER, 0x08200000)
                server.write(0x08200000 + LEVEL, 4)
                self.assertEqual(self.unlocked_in(judge), [])
                self.assertEqual(judge.engine.items()[1]["progress_value"], 99)
                server.write(0x08012340, 1)
                server.write(COINS, 100)
                self.assertEqual(self.unlocked_in(judge), [1, 2])
                server.write(0x08345000 + LEVEL, 5)
                server.write(POINTER, 0x08345000)           # the value did not change, the pointer did
                self.assertEqual(self.unlocked_in(judge), [3])
                judge.close()
                self.assertEqual(set(json.loads((self.folder / "progress.json").read_text())["unlocked"]), {"1", "2", "3"})
                (self.folder / "progress.json").unlink()

    @NEEDS_ENGINE
    def test_a_game_that_comes_back_unlocks_nothing(self):
        server = self.azahar()
        judge = self.judge(server)
        server.write(COINS, 5000)                           # there from the start, so not earned
        self.assertEqual(self.unlocked_in(judge), [])
        game = server.processes.pop()
        self.assertEqual(self.unlocked_in(judge), [])
        self.assertFalse(judge.memory.ready)
        server.processes.append(rpc.Process(PID + 1, *game[1:]))
        self.assertEqual(self.unlocked_in(judge), [])
        self.assertTrue(judge.memory.ready)
        server.silent = True
        self.assertEqual(self.unlocked_in(judge, 2), [])
        server.silent = False
        server.restart()
        self.assertEqual(self.unlocked_in(judge), [])
        server.restart()
        self.assertEqual(self.unlocked_in(judge), [])
        self.assertTrue(judge.memory.ready)
        server.write(COINS, 0)                              # and it can still be earned
        self.assertEqual(self.unlocked_in(judge), [])
        server.write(COINS, 100)
        self.assertEqual(self.unlocked_in(judge), [2])

    @NEEDS_ENGINE
    def test_a_read_that_fails_within_a_tick_unlocks_nothing(self):
        own = b'{"format": 1, "title_id": "0004000000FFFF00", "unlocked": {"9": 5}}'
        for name, kept in (("progress.json", None), ("progress.json", own), ("no such folder/progress.json", None)):
            with self.subTest(name=name, kept=kept):
                server = self.azahar()
                progress = self.folder / name
                if kept:
                    progress.write_bytes(kept)
                judge = self.judge(server, self.write_set("I:0xX08012350_0xH00000010=0"), name)
                server.write(POINTER, 0x08200000)
                server.write(0x08200000 + LEVEL, 7)
                self.assertEqual(self.unlocked_in(judge), [])

                def vanish(address):
                    if address == 0x08345000:
                        server.processes = server.processes[:1]
                game, server.before_read = server.processes, vanish
                server.write(0x08345000 + LEVEL, 7)
                server.write(POINTER, 0x08345000)
                self.assertEqual(self.unlocked_in(judge), [])
                self.assertEqual(progress.read_bytes() if progress.exists() else None, kept)
                server.processes, server.before_read = game, lambda address: None
                self.assertEqual(self.unlocked_in(judge), [])
                server.write(0x08345000 + LEVEL, 0)
                self.assertEqual(self.unlocked_in(judge), [1])
                judge.close()

    @NEEDS_ENGINE
    def test_a_savestate_loaded_within_a_tick_unlocks_nothing(self):
        server = self.azahar()
        judge = self.judge(server, self.write_set("I:0xX08012350_0xX00000010>=100"))
        server.write(POINTER, 0x08200000)
        server.write(0x08200000 + LEVEL, 5000)              # there from the start, so not earned
        server.write(0x08345000 + LEVEL, 5000)
        self.assertEqual(self.unlocked_in(judge), [])
        forgotten = []

        def load(address):
            if address == 0x08345000 and not forgotten:
                forgotten.append(True)
                server.restart()
        server.before_read = load
        server.write(POINTER, 0x08345000)                   # the engine sees one tick of 0 instead of 5000
        self.assertEqual(self.unlocked_in(judge), [])
        self.assertTrue(forgotten and judge.memory.ready)

    @NEEDS_ENGINE
    def test_an_error_within_a_tick_unlocks_nothing(self):
        server = self.azahar()
        judge = self.judge(server, self.write_set("0xX08012344=0"))
        server.write(COINS, 7)
        self.assertEqual(self.unlocked_in(judge), [])

        def fail(number):
            if number:
                raise MemoryError                           # and the engine goes on with 0
            return bytes(live.BLOCK)
        with mock.patch.object(judge.memory, "block", fail):
            self.assertRaises(MemoryError, judge.tick)
        self.assertFalse(judge.progress_path.exists())
        self.assertEqual(self.unlocked_in(judge), [])
        server.write(COINS, 0)
        self.assertEqual(self.unlocked_in(judge), [1])

    @NEEDS_ENGINE
    def test_ctrl_c_in_the_middle_of_a_tick(self):
        """The tick is finished with what is in memory. Cut short, it would find 0 coins."""
        server, both = self.azahar(), self.write_set("0xX08012344=0", "0xH08012348=1")
        server.write(COINS, 7)
        read, ticks, pressed = live.LiveMemory.read, itertools.count(1), []

        def press(memory, address, size):
            if address == COINS and next(ticks) == 5:
                pressed.append(True)
                signal.raise_signal(signal.SIGINT)
            # Something else comes true in the same tick. It is not lost.
            return b"\1" if pressed and address == COINS + 4 else read(memory, address, size)
        with mock.patch.object(live.LiveMemory, "read", press):
            code, printed = self.run_bench("watch", both, "--port", server.port, "--seconds", 30,
                                           "--progress", self.folder / "kept.json")
        self.assertEqual(code, 0, printed)
        self.assertRegex(printed, r"unlocked 2: Number 2 .*\n.*judged 5 times.*\n"
                                  r"\[ \]    1  Number 1\n\[x\]    2  Number 2\n$")
        self.assertEqual(list(json.loads((self.folder / "kept.json").read_text())["unlocked"]), ["2"])

    @NEEDS_ENGINE
    def test_progress_that_can_not_be_kept(self):
        server = self.azahar()
        progress = '{"format": 1, "title_id": "%016X", "unlocked": {"1": 5}}'
        files = {"other game.json": progress % (TITLE + 0x100), "list.txt": "milk, eggs", "empty.json": "",
                 "own.json": progress % TITLE, "protected.json": progress % TITLE}
        for name, text in files.items():
            (self.folder / name).write_text(text)
        (self.folder / "folder").mkdir()
        before = sorted(self.folder.iterdir())
        wrong = {"missing/p.json": "no such folder", "folder": "can not be kept", "other game.json": "of its own",
                 "list.txt": "of its own", "empty.json": "of its own"}
        (self.folder / "protected.json").chmod(0o444)
        self.addCleanup((self.folder / "protected.json").chmod, 0o666)
        if not os.access(self.folder / "protected.json", os.W_OK):      # for root it still is
            wrong["protected.json"] = "can not be kept"
        for name, message in wrong.items():
            with self.subTest(name=name):
                code, printed = self.run_bench("watch", EXAMPLE, "--port", server.port, "--seconds", 5,
                                               "--progress", self.folder / name)
                self.assertEqual((code, message in printed), (1, True), printed)
        self.assertEqual(server.packets, 0)                 # the person knows before the game is played
        self.assertEqual(sorted(self.folder.iterdir()), before)
        self.assertEqual({name: (self.folder / name).read_text() for name in files}, files)
        code, printed = self.run_bench("watch", EXAMPLE, "--port", server.port, "--seconds", 0.1,
                                       "--progress", self.folder / "own.json")
        self.assertEqual((code, "1 unlocked before" in printed), (0, True), printed)

    @NEEDS_ENGINE
    def test_watch(self):
        server = self.azahar(1)
        server.write(POINTER, 0x08200000)

        def play():
            time.sleep(0.7)
            server.write(COINS, 120)
        player = threading.Thread(target=play)
        player.start()
        code, printed = self.run_bench("watch", EXAMPLE, "--port", server.port, "--seconds", 1.5,
                                       "--progress", self.folder / "kept.json")
        player.join()
        self.assertEqual(code, 0, printed)
        self.assertRegex(printed, r"\d\d:\d\d:\d\d unlocked 2: Collector \(10 points\)")
        self.assertRegex(printed, r"\[x\]    2  Collector  100/100\n\[ \]    3")
        self.assertIn('"2"', (self.folder / "kept.json").read_text())
        rate = int(re.search(r"(\d+) a second", printed).group(1))
        self.assertTrue(5 <= rate <= 61, printed)           # 60 unless this computer is very busy
        code, printed = self.run_bench("watch", self.write_set("nonsense"), "--port", server.port)
        self.assertEqual(code, 1)
        self.assertIn("trigger", printed)

    @NEEDS_ENGINE
    def test_probe(self):
        server = self.azahar()
        server.write(COINS, 1234)
        server.write(POINTER, 0x08200000)
        server.write(0x08200000 + LEVEL, 5)
        lines = [r"0x08012340  8 +0x00 0 +1", r"0x08012344  32 +0x000004D2 1234 +2",
                 r"0x08012350  32 +0x08200000 136314880 +3", r"0x08200010  8 +0x05 5 +3"]
        code, printed = self.run_bench("probe", EXAMPLE, "--port", server.port)
        self.assertEqual(code, 0, printed)
        self.assertRegex(printed, r"used by\n" + "\n".join(lines) + "\n$")
        (self.folder / "heap.dump").write_bytes(server.read(0x08012000, 4096))
        code, printed = self.run_bench("probe", EXAMPLE, "--dump", f"{self.folder / 'heap.dump'}@0x08012000")
        self.assertEqual(code, 0, printed)
        self.assertRegex(printed, "\n".join(lines[:3]) + "\n0x08200010  8 +not in the dump +3\n$")


@NEEDS_ENGINE
class EngineTest(WithAzahar):
    def test_interface(self):
        memory = {COINS: 0}
        progress = self.folder / "한글 progress.json" if sys.platform != "win32" else self.folder / "progress.json"
        with engine.Engine(EXAMPLE, progress, lambda address, size: memory.get(address, 0).to_bytes(size, "little")) as opened:
            opened.frame()
            self.assertEqual(opened.unlocks(), [])
            memory[COINS] = 100
            opened.frame()
            self.assertEqual((opened.unlocks(), opened.unlocks()), ([2], []))
            self.assertEqual(opened.items()[1], {"id": 2, "title": "Collector", "points": 10, "unlocked": True,
                                                 "description": "Hold 100 coins at once.", "missable": False,
                                                 "progress_value": 100, "progress_target": 100})
            opened.reset()
            other = engine.Engine(EXAMPLE, self.folder / "other.json", lambda address, size: None)
            self.assertRaises(RuntimeError, opened.frame)   # the library holds one set at a time
            opened.close()
            other.frame()
            other.close()
        self.assertRaises(RuntimeError, other.items)

    def test_errors(self):
        def read(address, size):
            raise KeyError("from read")
        with engine.Engine(EXAMPLE, self.folder / "progress.json", read) as opened:
            self.assertRaisesRegex(KeyError, "from read", opened.frame)
        with engine.Engine(EXAMPLE, self.folder / "progress.json", lambda address, size: b"") as opened:
            self.assertRaisesRegex(ValueError, "gave 0 bytes", opened.frame)
        bad = self.folder / "bad.json"
        for text, message in ((None, "no such file"), ("[]", "not a JSON object"), ('{"format": 2}', "format")):
            if text:
                bad.write_text(text, encoding="utf-8")
            self.assertRaisesRegex(ValueError, message, engine.Engine, bad, self.folder / "p.json", read)

    def test_ctrl_c_in_a_read(self):
        """It waits for the end of the frame. A read cut short would count as 0."""
        def read(address, size):
            if address and pressing:
                signal.raise_signal(signal.SIGINT)
            return bytes([7] * size)
        pressing = []
        with engine.Engine(self.write_set("0xX08012344=0"), self.folder / "progress.json", read) as opened:
            opened.frame()
            pressing.append(True)
            self.assertRaises(KeyboardInterrupt, opened.frame)
            self.assertEqual(opened.unlocks(), [])
            pressing.clear()
            opened.frame()


class InterruptTest(WithAzahar):
    def test_ctrl_c_takes_effect_at_the_end(self):
        done = []
        with self.assertRaises(KeyboardInterrupt), engine.interrupt_later() as pressed:
            with engine.interrupt_later():
                signal.raise_signal(signal.SIGINT)
                done.append("inner")
            done.append("outer")                            # handed on to the one around it
            self.assertEqual(len(pressed), 1)
        self.assertEqual(done, ["inner", "outer"])
        with self.assertRaises(ValueError), engine.interrupt_later():
            raise ValueError
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)

    def test_where_ctrl_c_raises_nothing(self):
        done = []

        def try_it():
            with engine.interrupt_later() as pressed:
                done.append(pressed)
        thread = threading.Thread(target=try_it)            # handlers can only be set in the main thread
        thread.start()
        thread.join()
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        try_it()
        self.assertEqual((done, signal.getsignal(signal.SIGINT)), ([[], []], signal.SIG_IGN))


class LibraryTest(unittest.TestCase):
    def test_everything_in_the_header_is_offered(self):
        header = (REPO / "engine/include/peel/achievements_c.h").read_text(encoding="utf-8")
        declared = re.findall(r"(peel_ach_\w+)\(", re.sub(r"/\*.*?\*/", "", header, flags=re.DOTALL))
        listed = (REPO / "tools/bench/peel_ach.def").read_text(encoding="utf-8").split("EXPORTS")[1].split()
        self.assertEqual(sorted(declared), sorted(listed))

    def test_find_library(self):
        with mock.patch.dict("os.environ", PEEL_ACH_LIB=__file__):
            self.assertEqual(engine.find_library(), Path(__file__))
        with mock.patch.dict("os.environ", PEEL_ACH_LIB=__file__ + ".missing"):
            self.assertIsNone(engine.find_library())
            self.assertRaisesRegex(OSError, "PEEL_ACH_LIB", engine.load_library)

    def test_build_engine_can_print_every_path(self):
        printed = io.TextIOWrapper(io.BytesIO(), encoding="cp949")
        with (mock.patch.object(build_engine, "build", lambda *_: "caf\u00e9/peel_ach.dll"),
              mock.patch.object(sys, "argv", ["build_engine.py"]),
              contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed)):
            build_engine.main()
        printed.flush()
        self.assertEqual(printed.buffer.getvalue().split(), [b"caf?/peel_ach.dll"])


class ReadTest(WithAzahar):
    def test_read(self):
        for version in (1, 2):
            with self.subTest(version=version):
                server = self.azahar(version)
                here = ("--port", server.port)
                server.write(COINS, 0x12345)
                self.assertEqual(self.run_bench("read", "0x08012344", "0x08012340+0x5", *here),
                                 (0, "0x08012344  0x2345 9029\n0x08012345  0x0123 291\n"))
                self.assertEqual(self.run_bench("read", COINS, "--size", 32, *here),
                                 (0, "0x08012344  0x00012345 74565\n"))
                self.assertEqual(self.run_bench("read", COINS, "--size", 8, *here), (0, "0x08012344  0x45 69\n"))
                for wrong in ("0x100000000", "0xFFFFFFFF", "coins", "0x08012340+", "0x10+0xFFFFFFF0"):
                    self.assertEqual(self.run_bench("read", wrong, *here)[0], 1, wrong)
                server.processes.pop()
                self.assertEqual(self.run_bench("read", COINS, *here)[0], 1)
        (self.folder / "x.dump").write_bytes(b"\1\2\3\4")
        where = ("--dump", f"{self.folder / 'x.dump'}@0x08000000")
        self.assertEqual(self.run_bench("read", "0x08000002", *where), (0, "0x08000002  0x0403 1027\n"))
        self.assertEqual(self.run_bench("read", "0x08000003", *where)[0], 1)
        self.assertEqual(self.run_bench("read", "0x08000002", "--follow", *where)[0], 1)

    def test_follow(self):
        server = self.azahar()
        game = server.processes.pop()                       # not started yet
        printed = io.StringIO()
        seen = []

        def wait(text):
            """Until this is printed, after what was waited for before."""
            end = time.monotonic() + 20
            while text not in printed.getvalue()[sum(seen):]:
                if time.monotonic() > end:
                    raise TimeoutError(f"{text} was not printed")
                time.sleep(0.005)
            seen.append(len(printed.getvalue()) - sum(seen))

        def play():
            try:
                wait("is not running\n")
                server.write(COINS, 41)
                server.processes.append(game)
                wait("0x08012350  0x00000000 0\n")
                server.write(COINS, 42)
                wait("42  (was 0x00000029 41)\n")
                server.processes.pop()
                wait("is not running\n")
                server.processes.append(game)
                wait("0x08012350  0x00000000 0\n")
            finally:
                _thread.interrupt_main()                    # Ctrl+C
        player = threading.Thread(target=play)
        player.start()
        with mock.patch.object(bench, "LiveMemory", functools.partial(live.LiveMemory, retry=0)):
            code, _ = self.run_bench("read", "0x08012344", "0x08012350", "--size", 32, "--follow",
                                     "--title", f"{TITLE:016X}", "--port", server.port, printed=printed)
        player.join()
        self.assertEqual((code, [line[9:] for line in printed.getvalue().splitlines()]), (0, [
            "Ctrl+C ends this", "0004000000FFFF00 is not running",
            "reading process 41, example", "0x08012344  0x00000029 41", "0x08012350  0x00000000 0",
            "0x08012344  0x0000002A 42  (was 0x00000029 41)",
            "the game is gone, or Azahar does not answer", "0004000000FFFF00 is not running",
            "reading process 41, example", "0x08012344  0x0000002A 42", "0x08012350  0x00000000 0"]))


class SearchTest(WithAzahar):
    """Every test here runs once with numpy, if there is one, and once without."""

    def run(self, result=None):
        for module in {search.numpy, None}:
            with mock.patch.object(search, "numpy", module):
                super().run(result)
        return result

    def find(self, *arguments):
        code, printed = self.run_bench("find", *arguments, "--folder", self.folder / "find")
        return code, re.findall(r"^  (0x\w+)  (.*)$", printed, re.MULTILINE), printed

    def write_dump(self, name, **values):
        """A file with memory from 0x08000000 on, and how to name it."""
        data = bytearray(range(256)) * 1024
        for place, (value, size) in values.items():
            place = int(place[1:], 16)
            data[place:place + size] = value.to_bytes(size, "little")
        (self.folder / name).write_bytes(data)
        return "--dump", f"{self.folder / name}@0x08000000"

    def test_find_in_dumps(self):
        first = self.write_dump("1.dump", x1F0=(41, 2), x3A10=(41, 2), x3FFFC=(70000, 4))
        second = self.write_dump("2.dump", x1F0=(42, 2), x3A10=(41, 2), x3FFFC=(70001, 4))
        third = self.write_dump("3.dump", x1F0=(40, 2), x3A10=(41, 2), x3FFFC=(70001, 4))
        self.assertEqual(self.find("value", 41, *first)[0], 1)                  # nothing begun
        code, _, printed = self.find("start", *first)
        self.assertEqual((code, printed.split()[0]), (0, str(1024 * 256 // 2)))
        self.assertEqual(self.find("value", 41, *first)[1], [("0x080001f0", "41"), ("0x08003a10", "41")])
        self.assertEqual(self.find("increased", *second)[1], [("0x080001f0", "42  (was 41)")])
        self.assertEqual(self.find("show")[1], [("0x080001f0", "42")])
        self.assertEqual(self.find("value", 70000, *second)[0], 1)              # not with 16 bits
        self.assertEqual(self.find("decreased", *third)[1], [("0x080001f0", "40  (was 42)")])
        self.assertEqual(self.find("changed", *third)[1], [])

        negative = self.write_dump("4.dump", x200=(0xFFF9, 2))
        self.find("start", *negative)
        self.assertEqual(self.find("value", -7, *negative)[1], [("0x08000200", "65529")])

        self.find("start", "--size", 32, *first)
        self.assertEqual(self.find("value", "0x11170", *first)[1], [("0x0803fffc", "70000")])
        self.find("start", "--size", 8, "--range", "0x08003A10:0x08003A14", "--range", "0x080001F0:0x080001F4", *first)
        self.assertEqual([address for address, _ in self.find("equal", *second)[1]],
                         ["0x08003a10", "0x08003a11", "0x08003a12", "0x08003a13", "0x080001f1", "0x080001f2", "0x080001f3"])
        self.assertIn("  and 5 more", self.find("show", "--limit", 2)[2])
        short = self.folder / "short.dump"
        short.write_bytes(bytes(0x200))
        code, _, printed = self.find("equal", "--dump", f"{short}@0x08000000")
        self.assertEqual((code, "does not have 0x08003a10" in printed), (1, True), printed)
        self.assertEqual(self.find("show")[2].split()[0], "7")                  # a step that fails changes nothing

    def test_an_old_snapshot_that_another_program_has_open(self):
        """Windows does not delete such a file. The step counts all the same."""
        first, second = self.write_dump("1.dump", x1F0=(41, 2)), self.write_dump("2.dump", x1F0=(42, 2))
        self.find("start", *first)
        self.find("value", 41, *first)
        with open(self.folder / "find" / "memory-1.bin", "rb"):
            code, left, printed = self.find("increased", *second)
        self.assertEqual((code, left), (0, [("0x080001f0", "42  (was 41)")]), printed)
        self.assertEqual(self.find("equal", *second)[1], [("0x080001f0", "42")])
        self.assertEqual(sorted(path.name for path in (self.folder / "find").iterdir()),
                         ["marks-3.bin", "memory-3.bin", "search.json"])

    def test_dumps_next_to_each_other(self):
        data = bytes(range(256)) * 32
        dumps = []
        for number in range(2):
            (self.folder / f"{number}.dump").write_bytes(data[number * 0x1000:][:0x1000])
            dumps += "--dump", f"{self.folder / str(number)}.dump@{0x08000000 + number * 0x1000:#x}"
        self.assertEqual(self.find("start", "--range", "0x08000000:0x08002000", *dumps)[2].split()[0], "4096")
        self.assertEqual(self.find("value", 0x0100, *dumps)[2].split()[0], "32")
        code, printed = self.run_bench("find-bytes", "feff0001", "--range", "0x08000800:0x08001100", *dumps)
        self.assertEqual((code, re.findall("^0x[0-9a-f]+", printed, re.MULTILINE)[-1]), (0, "0x08000ffe"))
        self.assertEqual(self.run_bench("read", "0x08000FFE", "--size", 32, *dumps),
                         (0, "0x08000ffe  0x0100FFFE 16842750\n"))
        apart = ("--dump", f"{self.folder / '0.dump'}@0x08003000", *dumps)
        for end, missing in (("0x08002800", "0x08002000 to 0x08002800"), ("0x08004000", "0x08002000 to 0x08003000")):
            code, printed = self.run_bench("find-bytes", "00", "--range", f"0x08001000:{end}", *apart)
            self.assertEqual((code, f"does not have {missing}\n" in printed), (1, True), printed)

    def test_a_search_goes_on_in_its_own_game(self):
        server = self.azahar()
        here = ("--port", server.port)
        self.find("start", "--range", "0x08000000:0x08000100", *here)
        own, other = server.processes, rpc.Process(PID + 1, TITLE + 0x100, "other")
        for running, title in (([own[0], other], ()), ([*own, other], ("--title", f"{other.title_id:016X}"))):
            server.processes = running
            code, _, printed = self.find("equal", *title, *here)
            self.assertEqual((code, "find start" in printed, "--title" in printed), (1, True, False), printed)
        for title in ((), ("--title", f"{TITLE:016X}")):
            self.assertEqual(self.find("equal", *title, *here)[2].split()[0], "128")

    def test_find_bytes_and_pointers(self):
        name = self.write_dump("heap.dump", xFFFE=(0x43445353, 4), x2001=(0x43445353, 4), x3000=(0x08002001, 4),
                               x3008=(0x08001FF0, 4), x3012=(0x08002001, 4))
        for how in (["53 53 44 43"], ["SSDC", "--text"]):
            code, printed = self.run_bench("find-bytes", *how, *name)
            self.assertEqual((code, re.findall("^0x[0-9a-f]+", printed, re.MULTILINE)), (0, ["0x08002001", "0x0800fffe"]))
            self.assertIn("0x08002001  53 53 44 43 05 06 07 08 09 0a 0b 0c 0d 0e 0f 10\n", printed)
        code, printed = self.run_bench("find-pointer", "0x08002001", *name)
        self.assertEqual((code, re.findall("^0x[0-9a-f]+", printed, re.MULTILINE)), (0, ["0x08003000"]))
        code, printed = self.run_bench("find-pointer", "0x08002001", "--within", "0x20", *name)
        self.assertRegex(printed, r"^0x08003000  holds 0x08002001, and \+0x0 leads there\n"
                                  r"0x08003008  holds 0x08001ff0, and \+0x11 leads there\n2 found\n$")
        for wrong in (["find-bytes", "5353444", *name], ["find-bytes", "53", "--dump", name[1].split("@")[0]],
                      ["find-pointer", "0", *name], ["find-bytes", "53", "--dump", "missing@0"]):
            self.assertEqual(self.run_bench(*wrong)[0], 1, wrong)

    def test_find_in_a_running_game(self):
        for version in (1, 2):
            with self.subTest(version=version):
                server = self.azahar(version)
                here = ("--port", server.port)
                places = [0x08012346, 0x08012400, 0x08018000]   # the first ones of a read too
                for place in places:
                    server.write(place, 7, 2)
                server.write(0x00234560, 0x08012300)
                self.assertEqual(self.find("start", "--range", "0x08000000:0x08020000", *here)[0], 0)
                self.assertEqual(self.find("value", 7, *here)[1], [(f"{place:#010x}", "7") for place in places])
                for place in places:
                    server.write(place, 6, 2)
                self.assertEqual(self.find("decreased", *here)[1],
                                 [(f"{place:#010x}", "6  (was 7)") for place in places])
                server.write(0x08012346, 5, 2)
                self.assertEqual(self.find("value", 5, *here)[1], [("0x08012346", "5  (was 6)")])
                server.reads.clear()
                self.assertEqual(self.find("equal", *here)[1], [("0x08012346", "5")])
                self.assertEqual(len(server.reads), 1)          # only what is still possible is read
                code, printed = self.run_bench("find-pointer", "0x08012346", "--within", "0x100",
                                               "--range", "0x00200000:0x00240000", *here)
                self.assertIn("0x00234560  holds 0x08012300, and +0x46 leads there  in the program", printed)
                file = self.folder / f"{version}.dump"
                code, printed = self.run_bench("dump", "--range", "0x08012000:0x0801B001", file, *here)
                self.assertIn(f"{file}@0x08012000", printed)
                self.assertEqual(file.read_bytes(), server.read(0x08012000, 0x9001))
                self.assertEqual(self.run_bench("dump", "--range", "0x08012000:0x08013000", file, *here)[0], 1)
                server.processes.pop()
                self.assertEqual(self.find("equal", *here)[0], 1)
                self.assertEqual(self.find("show")[1], [("0x08012346", "5")])
                self.assertEqual(server.kinds, {1, 3, 4})


if __name__ == "__main__":
    unittest.main()
