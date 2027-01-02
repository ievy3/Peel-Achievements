"""Reads the memory of a game running in Azahar, through the emulator's RPC server.

The server speaks one of two versions of a small UDP protocol and answers only its own:

    1   Azahar 2121 to 2126.1.2: up to 1024 bytes a read
    2   Azahar 2126.2 and newer: up to 32 KiB a read

(The server of Azahar 2120 can not say what is running, and is of no use here.)

Client finds out which one it has in front of it. It can list processes, choose one and read,
and nothing else: the server would also take writes, but nothing here sends one.

Whatever goes wrong gives None, never zeros. A game whose memory suddenly reads as zeros looks
like one in which every counter dropped to 0.
"""
import socket
import struct
from collections import namedtuple

PORT = 45987
MAX_READ = {1: 1024, 2: 32 * 1024}
READ, LIST, PROCESS = 1, 3, 4                # kinds of request
GET, SET = 0, 1                              # what to do with the chosen process
HEADER = struct.Struct("<4I")                # version, number of the request, kind, size of what follows
REQUEST = struct.Struct("<6I")               # the header and two arguments, which is all these requests need
PROCESS_INFO = struct.Struct("<IQ8s")

Process = namedtuple("Process", "pid title_id name")


class Client:
    def __init__(self, host="127.0.0.1", port=PORT, timeout=0.2, tries=10):
        """Sends again what was not answered for `timeout` seconds, and gives up after `tries` of them.

        Patience matters: Azahar answers from its emulation thread, which can stand still for a
        moment, and a game given up for lost makes the engine start over.
        """
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
        except OSError:
            pass  # smaller bursts then
        self.room = self.socket.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
        self.socket.connect((host, port))  # only its answers arrive, and "nobody there" is reported
        self.timeout = timeout
        self.tries = tries
        self.version = None
        self.process = None  # the chosen Process; None again as soon as a read fails
        self.number = 0

    def close(self):
        self.socket.close()

    @property
    def max_read(self):
        return MAX_READ[self.version or 1]

    # One burst of requests

    def ask(self, requests, may_repeat=lambda: True):
        """Sends (kind, argument, argument) for each request and returns their answers in order.

        None if the server is not there, if one of them stays without an answer, or if
        may_repeat() says no: it is asked each time before something is sent again.
        """
        self.forget_old_answers()
        burst = max(1, min(32, self.room // (2 * self.max_read)))
        answers = [None] * len(requests)
        waiting = {}  # number of the request: its place in the list
        sent = silences = 0
        try:
            while True:
                while sent < len(requests) and len(waiting) < burst:
                    self.number = (self.number + 1) & 0xFFFFFFFF
                    waiting[self.number] = sent
                    self.send(self.number, requests[sent])
                    sent += 1
                if not waiting:
                    return answers
                try:
                    packet = self.socket.recv(0x10000)
                except socket.timeout:
                    silences += 1
                    if silences >= self.tries or not may_repeat():
                        return None
                    for number, place in waiting.items():
                        self.send(number, requests[place])
                    continue
                if len(packet) < HEADER.size:
                    continue
                version, number, kind, size = HEADER.unpack_from(packet)
                place = waiting.get(number)
                if (place is None or version != self.version or kind != requests[place][0]
                        or size != len(packet) - HEADER.size):
                    continue  # the second answer to something sent twice, or not an answer
                answers[place] = packet[HEADER.size:]
                del waiting[number]
                silences = 0
        except OSError:  # nobody has the port open, or the network is gone
            return None

    def send(self, number, request):
        self.socket.send(REQUEST.pack(self.version, number, request[0], 8, request[1], request[2]))

    def forget_old_answers(self):
        """Empties the socket of late answers and of errors about packets nobody received."""
        self.socket.setblocking(False)
        while True:
            try:
                self.socket.recv(0x10000)
            except ConnectionError:
                pass
            except BlockingIOError:
                break
        self.socket.settimeout(self.timeout)

    # Processes

    def processes(self):
        """The running processes, or None if no server answers. Finds the version of the protocol."""
        for version in sorted(MAX_READ, key=lambda version: (version != self.version, -version)):
            self.version = version
            found = []
            while True:
                answers = self.ask([(LIST, len(found), 0x7FFFFFFF)])
                if answers is None:
                    self.version = None
                    return None
                if len(answers[0]) < 4:
                    break  # a server of the other version answers with nothing at all
                count, = struct.unpack_from("<I", answers[0])
                if count == 0:
                    return found
                for place in range(count):
                    pid, title_id, name = PROCESS_INFO.unpack_from(answers[0], 4 + place * PROCESS_INFO.size)
                    found.append(Process(pid, title_id, name.rstrip(b"\0").decode("ascii", "replace")))
        self.version = None
        return None

    def choose(self, process):
        """Makes reads go to this process. False if the server did not take it."""
        self.process = process
        # Not both at once: a request that got lost is sent again after the one behind it.
        if self.ask([(PROCESS, SET, process.pid)]) is None or not self.still_chosen():
            self.process = None
        return self.process is not None

    def still_chosen(self):
        """Asks the server whether reads go to our process."""
        return (self.process is not None
                and self.ask([(PROCESS, GET, 0)]) == [struct.pack("<I", self.process.pid)])

    def choose_title(self, title_id):
        """Chooses the process of a title, given as a number. Returns it, or None if it is not running."""
        for process in self.processes() or ():
            if process.title_id == title_id and self.choose(process):
                return process
        return None

    # Memory

    def read_many(self, parts):
        """Reads (address, size) pairs, each of max_read at most, as close together as possible.

        Returns a list of bytes, or None if any of them could not be read from the chosen process.
        The process then has to be chosen again.
        """
        # Loading a game or a savestate starts a new server, which has no process chosen and reads
        # from whichever is running. Going by the source code, Azahar up to 2126.1.2 can crash on
        # such a read while none is running yet. So nothing is read, and nothing is read again,
        # before the server has said that it knows our process. Asking once more at the end shows
        # whether it still did.
        answers = None
        if self.still_chosen():
            answers = self.ask([(READ, address, size) for address, size in parts], self.still_chosen)
        if (answers is not None and all(len(answer) == size for answer, (_, size) in zip(answers, parts))
                and self.still_chosen()):
            return answers
        self.process = None
        return None

    def read(self, address, size):
        """`size` bytes at `address`, or None."""
        step = self.max_read
        end = address + size
        answers = self.read_many([(start, min(step, end - start)) for start in range(address, end, step)])
        return None if answers is None else b"".join(answers)
