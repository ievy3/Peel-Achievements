#!/usr/bin/env python3
"""Test bench for achievement sets: judges a set against a game in Azahar, and looks through memory.

    bench.py watch SET.json                 judge a set while you play
    bench.py probe SET.json                 what is at the addresses the set reads
    bench.py read ADDRESS ...               what is at these addresses. --follow shows it change
    bench.py processes                      what Azahar is running
    bench.py dump --range A:B FILE          copy memory to a file
    bench.py find start --range A:B         look for an address in steps:
    bench.py find value N                     what the game shows is N now
    bench.py find equal|changed|increased|decreased
    bench.py find show
    bench.py find-bytes HEX --range A:B     where these bytes are
    bench.py find-pointer ADDRESS --range A:B

probe, read and the find commands also read files: --dump FILE@START instead of the game.
Nothing is ever written to the game. docs/bench.md explains how to use this.
"""
import argparse
import contextlib
import json
import sys
import tempfile
import time
from pathlib import Path

import search
from engine import Engine, interrupt_later
from live import PROGRAM, Judge, LiveMemory
from rpc import PORT, Client
from search import BenchError, Dumps, Live, Search

FIND_FOLDER = Path(__file__).resolve().parent.parent.parent / "build" / "bench" / "find"
RATE = 60                            # times a second; the console draws 59.8 frames in one
PROGRAM_END = 0x04000000             # the code of a game and its own data lie below
GAMES = range(0x00040000, 0x00040003)  # upper half of a title ID: games, download play, demos


def say(text):
    print(time.strftime("%H:%M:%S"), text, flush=True)


def show_progress(done, everything):
    if sys.stderr.isatty() and everything > 1:
        print(f"\rreading {100 * done // everything}%", end="\n" if done == everything else "", file=sys.stderr)


def title_number(text):
    try:
        if len(text) == 16:
            return int(text, 16)
    except ValueError:
        pass
    raise BenchError(f"{text} is not a title ID of 16 hexadecimal digits")


def load_set(path):
    """The set as it is in the file. Whether it is a good one is for the engine to say."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        data["title_id"], data["achievements"][0]
        return data
    except OSError as error:
        raise BenchError(f"can not read {path}: {error.strerror}")
    except (ValueError, KeyError, TypeError, IndexError):
        raise BenchError(f"{path} is not an achievement set")


def list_processes(processes):
    return "\n".join(f"  {process.pid:>4}  {process.title_id:016X}  {process.name}" for process in processes)


def number_text(data):
    """A value from memory, written both ways: 0x002A 42"""
    number = int.from_bytes(data, "little")
    return f"0x{number:0{len(data) * 2}X} {number}"


def connect(arguments, search_title=None):
    """A client with the process of --title chosen, or of the only game there is.

    A search goes on in the game it began in, which is search_title, and in no other.
    """
    title_id = title_number(arguments.title) if arguments.title else search_title
    advice = ("Name one with --title" if search_title is None else
              f"This search began in {search_title:016X}. For another game begin a new one with: find start")
    if search_title not in (None, title_id):
        raise BenchError(f"{title_id:016X} is another game. {advice}")
    client = Client(arguments.host, arguments.port)
    processes = client.processes()
    if processes is None:
        raise BenchError(f"no answer from Azahar at {arguments.host}:{arguments.port}. Is a game running, "
                          "and the RPC server on?")
    if title_id is None:
        found = [process for process in processes if process.title_id >> 32 in GAMES]
    else:
        found = [process for process in processes if process.title_id == title_id]
    if len(found) != 1:
        wanted = "one game" if title_id is None else f"{title_id:016X}"
        raise BenchError(f"{wanted} was looked for, and {len(found)} found. Azahar is running:\n"
                          f"{list_processes(processes)}\n{advice}")
    if not client.choose(found[0]):
        raise BenchError("Azahar did not let this process be chosen")
    return client


def open_source(arguments, search_title=None):
    """Where the memory comes from: the files of --dump, or the running game."""
    return Dumps(arguments.dump) if arguments.dump else Live(connect(arguments, search_title))


def get_ranges(arguments, source):
    if arguments.range:
        return [search.parse_range(text) for text in arguments.range]
    if arguments.dump:
        return [(start, end - (end - start) % 4) for start, end in source.ranges()]
    raise BenchError("say where to look with --range START:END, for example --range 0x08000000:0x0C000000")


# watch

def watch(arguments):
    data = load_set(arguments.set)
    title_id = title_number(arguments.title or str(data["title_id"]))
    with tempfile.TemporaryDirectory(prefix="peel-ach-") as folder:
        progress = Path(folder, "progress.json")
        if arguments.progress:
            check_progress(arguments.set, Path(arguments.progress), progress)
            progress = Path(arguments.progress)
        memory = LiveMemory(Client(arguments.host, arguments.port), title_id)
        judge = Judge(arguments.set, progress, memory)
        try:
            judge_until_stopped(judge, arguments.seconds)
            for item in judge.engine.items():
                measured = f"  {item['progress_value']}/{item['progress_target']}" if item["progress_target"] else ""
                print(f"[{'x' if item['unlocked'] else ' '}] {item['id']:>4}  {item['title']}{measured}")
        finally:
            judge.close()


def check_progress(set_path, path, copy):
    """Ends here if unlocks can not be kept in the file `path`.

    The engine does not say so: it goes on if it can not write, and moves a file aside that is not
    progress of this title. So it gets to see a copy first.
    """
    if not path.parent.is_dir():
        raise BenchError(f"progress can not be kept in {path}: there is no such folder")
    try:
        beside = Path(f"{path}.tmp")  # the engine writes this one, and then gives it the name of the file
        beside.open("ab").close()
        if not beside.stat().st_size:
            beside.unlink()
        if path.exists():
            with open(path, "r+b") as file:
                copy.write_bytes(file.read())
    except OSError as error:
        raise BenchError(f"progress can not be kept in {path}: {error.strerror}")
    if copy.exists():
        Engine(set_path, copy, lambda address, size: None).close()
        if not copy.exists():
            raise BenchError(f"{path} is not progress of the title in {set_path}. Each game needs a file of its own")


def judge_until_stopped(judge, seconds):
    items = {item["id"]: item for item in judge.engine.items()}
    say(f"{len(items)} achievements, {sum(item['unlocked'] for item in items.values())} unlocked before. "
        "Ctrl+C ends this")
    status = None
    judged = slowest = reading = 0
    start = due = time.perf_counter()
    try:
        with interrupt_later() as pressed:  # a tick is done whole or not at all
            while not pressed and (seconds is None or time.perf_counter() - start < seconds):
                begun = time.perf_counter()
                ids = judge.tick()
                if judge.memory.status != status:
                    status = judge.memory.status
                    say(status)
                for number in ids:
                    how = "the save is past" if number in judge.engine.from_save else "unlocked"
                    say(f"{how} {number}: {items[number]['title']} ({items[number]['points']} points)")
                now = time.perf_counter()
                if judge.memory.ready:
                    slowest = max(slowest, now - begun)
                due += 1 / RATE
                if due > now:
                    time.sleep(due - now)
                else:
                    due = now  # late. The ticks that were missed are not made up for
                if judge.memory.ready:
                    judged += 1
                    reading += time.perf_counter() - begun
    except KeyboardInterrupt:
        pass
    if judged:
        say(f"judged {judged} times, {judged / reading:.0f} a second. The slowest took {slowest * 1000:.0f} ms")
    else:
        say("the game was never read")


# probe

def probe(arguments):
    """Lets the engine judge each achievement once and notes what it asks for."""
    data = load_set(arguments.set)
    if arguments.dump:
        dumps = Dumps(arguments.dump)

        def read(address, size):
            try:
                return bytes(size) if address < PROGRAM else dumps.read(address, size)
            except BenchError:
                return None  # not in the dump
    else:
        memory = LiveMemory(Client(arguments.host, arguments.port),
                            title_number(arguments.title or str(data["title_id"])))
        memory.begin()
        if not memory.ready:
            raise BenchError(memory.status)
        read = memory.read  # all within one tick, so that the values belong together

    found = {}  # (address, size): [bytes or None, ids]
    with tempfile.TemporaryDirectory(prefix="peel-ach-") as folder:
        single = Path(folder, "set.json")
        Engine(arguments.set, Path(folder, "progress.json"), read).close()  # is the set good at all?
        for achievement in data["achievements"]:
            single.write_text(json.dumps({**data, "achievements": [achievement]}), encoding="utf-8")
            reads = []

            def note(address, size):
                value = read(address, size)
                reads.append((address, size, value))
                return value

            with Engine(single, Path(folder, "progress.json"), note) as engine:
                engine.frame()
                number = engine.items()[0]["id"]
            for address, size, value in reads[1:]:  # the first only asks whether there is memory
                ids = found.setdefault((address, size), [value, []])[1]
                if number not in ids:
                    ids.append(number)
            Path(folder, "progress.json").unlink(missing_ok=True)
    if not arguments.dump and memory.broke:
        raise BenchError(memory.status)

    print("address     bits  value                   used by")
    for (address, size), (value, ids) in sorted(found.items()):
        if value is None:
            text = "not in the dump"
        else:
            text = number_text(value) + ("  (null pointer)" if address < PROGRAM else "")
        used = " ".join(map(str, ids[:10])) + (f" and {len(ids) - 10} more" if len(ids) > 10 else "")
        print(f"{address:#010x}  {size * 8:<4}  {text:<22}  {used}")


# read

def read(arguments):
    size = arguments.size // 8
    addresses = [search.parse_address(text, size) for text in arguments.address]
    if arguments.follow:
        follow(arguments, addresses, size)
        return
    values = open_source(arguments).read_many([(address, size) for address in addresses])
    for address, value in zip(addresses, values):
        print(f"{address:#010x}  {number_text(value)}")


def follow(arguments, addresses, size):
    """Prints the values, and each one again when it changes, until Ctrl+C."""
    if arguments.dump:
        raise BenchError("--follow is for a running game. A dump does not change")
    if arguments.title:
        # This game does not have to be running yet.
        memory = LiveMemory(Client(arguments.host, arguments.port), title_number(arguments.title))
    else:
        client = connect(arguments)
        memory = LiveMemory(client, client.process.title_id)
    say("Ctrl+C ends this")
    status, before = None, {}
    with contextlib.suppress(KeyboardInterrupt):
        while True:
            due = time.perf_counter() + 1 / RATE
            memory.begin()
            values = {address: memory.read(address, size) for address in addresses}
            if memory.status != status:
                status = memory.status
                say(status)
            if not memory.ready:
                values = {}  # all of them are shown again when the game is back
            for address, value in values.items():
                if value != before.get(address):
                    was = f"  (was {number_text(before[address])})" if address in before else ""
                    say(f"{address:#010x}  {number_text(value)}{was}")
            before = values
            time.sleep(max(0.0, due - time.perf_counter()))


# Looking through memory

def processes(arguments):
    client = Client(arguments.host, arguments.port)
    found = client.processes()
    if found is None:
        raise BenchError(f"no answer from Azahar at {arguments.host}:{arguments.port}. Is a game running, "
                          "and the RPC server on?")
    print(f"protocol {client.version}, up to {client.max_read} bytes a read\n{list_processes(found)}")


def dump(arguments):
    start, end = search.parse_range(arguments.range)
    if Path(arguments.file).exists():
        raise BenchError(f"{arguments.file} is already there")
    data = search.read_range(Live(connect(arguments)), start, end, show_progress)
    Path(arguments.file).write_bytes(data)
    print(f"{len(data)} bytes. Name it to the other commands as --dump {arguments.file}@{start:#010x}")


def find(arguments):
    if arguments.step == "start":
        source = open_source(arguments)
        title_id = None if arguments.dump else source.client.process.title_id
        found = Search.start(arguments.folder, source, get_ranges(arguments, source), arguments.size,
                             title_id, show_progress)
        print(f"{found.count} places of {found.size} bits. Change the value in the game, then go on with "
              "find value, equal, changed, increased or decreased")
        return
    found = Search(arguments.folder)
    if arguments.step != "show":
        if not arguments.dump and found.title_id is None:
            raise BenchError("this search was begun with a dump, so it needs --dump FILE@START to go on")
        value = search.parse_number(arguments.value) if arguments.step == "value" else None
        found.narrow(open_source(arguments, found.title_id), arguments.step, value, show_progress)
    print(f"{found.count} left after step {found.step}")
    for address, value, before in found.left(arguments.limit):
        print(f"  {address:#010x}  {value}" + (f"  (was {before})" if before not in (None, value) else ""))
    if found.count > arguments.limit:
        print(f"  and {found.count - arguments.limit} more")


def print_places(places, limit):
    """Prints the first lines of any number of them."""
    count = 0
    for line in places:
        count += 1
        if count <= limit:
            print(line)
    print(f"{count} found" + (f", {limit} shown" if count > limit else ""))


def find_bytes(arguments):
    try:
        pattern = arguments.bytes.encode("ascii") if arguments.text else bytes.fromhex(arguments.bytes)
    except ValueError:
        raise BenchError(f"{arguments.bytes} is not hexadecimal. Write 53534443, or --text SSDC")
    if not pattern:
        raise BenchError("nothing to look for")
    source = open_source(arguments)

    def places():
        for start, end in get_ranges(arguments, source):
            data = search.read_range(source, start, end, show_progress)
            for place in search.find_bytes(data, pattern):
                yield f"{start + place:#010x}  {data[place:place + 16].hex(' ')}"
    print_places(places(), arguments.limit)


def find_pointer(arguments):
    target = search.parse_number(arguments.address)
    if not (0 < target < 1 << 32 and 0 <= arguments.within < target):
        raise BenchError("that is not an address to look for")
    source = open_source(arguments)

    def places():
        for start, end in get_ranges(arguments, source):
            if start % 4:
                raise BenchError(f"{start:#010x} is not a multiple of 4, and pointers are at those")
            data = search.read_range(source, start, end, show_progress)
            for place in search.find_values(data, target - arguments.within, target):
                value = int.from_bytes(data[place:place + 4], "little")
                fixed = "  in the program: the same at every start" if start + place < PROGRAM_END else ""
                yield f"{start + place:#010x}  holds {value:#010x}, and +{target - value:#x} leads there{fixed}"
    print_places(places(), arguments.limit)


def parse(argv):
    server = argparse.ArgumentParser(add_help=False)
    server.add_argument("--host", default="127.0.0.1", help="where Azahar runs (default: this PC)")
    server.add_argument("--port", type=int, default=PORT, help=f"default: {PORT}")
    server.add_argument("--title", metavar="TITLE_ID", help="which game to read, if it is not clear")
    dumps = argparse.ArgumentParser(add_help=False, parents=[server])
    dumps.add_argument("--dump", metavar="FILE@START", action="append",
                       help="read this file, whose first byte is at address START, and not Azahar. Can be repeated")
    ranges = argparse.ArgumentParser(add_help=False, parents=[dumps])
    ranges.add_argument("--range", metavar="START:END", action="append", help="where to look. Can be repeated")
    limit = argparse.ArgumentParser(add_help=False)
    limit.add_argument("--limit", type=int, default=40, help="how many places to show (default: 40)")
    folder = argparse.ArgumentParser(add_help=False)
    folder.add_argument("--folder", type=Path, default=FIND_FOLDER,
                        help="where the search is kept (default: build/bench/find). One folder is one search")

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    command = commands.add_parser("watch", parents=[server], help="judge a set while you play")
    command.add_argument("set", metavar="SET.json")
    command.add_argument("--progress", metavar="FILE",
                         help="keep unlocks here (default: a temporary file, so that everything starts locked)")
    command.add_argument("--seconds", type=float, help="stop by itself after this time")
    command.set_defaults(run=watch)

    command = commands.add_parser("probe", parents=[dumps], help="what is at the addresses a set reads")
    command.add_argument("set", metavar="SET.json")
    command.set_defaults(run=probe)

    command = commands.add_parser("read", parents=[dumps], help="what is at these addresses")
    command.add_argument("address", metavar="ADDRESS", nargs="+", help="such as 0x08012340, or 0x08012340+0x10")
    command.add_argument("--size", type=int, choices=sorted(search.TYPES), default=16,
                         help="bits of each value (default: 16)")
    command.add_argument("--follow", action="store_true",
                         help="go on until Ctrl+C, and show each value again when it changes. With --title "
                              "this can begin before the game")
    command.set_defaults(run=read)

    command = commands.add_parser("processes", parents=[server], help="what Azahar is running")
    command.set_defaults(run=processes)

    command = commands.add_parser("dump", parents=[server], help="copy memory to a file")
    command.add_argument("--range", metavar="START:END", required=True)
    command.add_argument("file", metavar="FILE")
    command.set_defaults(run=dump)

    command = commands.add_parser("find", help="look for an address in steps")
    command.set_defaults(run=find)
    steps = command.add_subparsers(dest="step", required=True, metavar="STEP")
    step = steps.add_parser("start", parents=[ranges, folder], help="begin with every place in a range")
    step.add_argument("--size", type=int, choices=sorted(search.TYPES), default=16,
                      help="bits of the value (default: 16)")
    step = steps.add_parser("value", parents=[dumps, folder, limit], help="keep the places that hold this number")
    step.add_argument("value", metavar="N")
    for name, text in (("equal", "are as in the step before"), ("changed", "are different"),
                       ("increased", "are higher"), ("decreased", "are lower")):
        steps.add_parser(name, parents=[dumps, folder, limit], help=f"keep the places that {text}")
    steps.add_parser("show", parents=[folder, limit], help="what is left")

    command = commands.add_parser("find-bytes", parents=[ranges, limit], help="where these bytes are")
    command.add_argument("bytes", metavar="HEX")
    command.add_argument("--text", action="store_true", help="HEX is text, such as SSDC")
    command.set_defaults(run=find_bytes)

    command = commands.add_parser("find-pointer", parents=[ranges, limit], help="what points to an address")
    command.add_argument("address", metavar="ADDRESS")
    command.add_argument("--within", type=lambda text: int(text, 0), default=0, metavar="N",
                         help="also find pointers to at most N bytes before it (default: 0)")
    command.set_defaults(run=find_pointer)
    return parser.parse_args(argv)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")  # titles may not fit what the console can show
    arguments = parse(argv)
    try:
        arguments.run(arguments)
    except (BenchError, ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
