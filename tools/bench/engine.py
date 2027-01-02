"""The achievement engine in Python, through its C interface.

    engine = Engine("sets/0004000000030800.json", "progress.json", read)
    for each frame:
        engine.frame()
        for number in engine.unlocks(): ...
    engine.close()

`read(address, size)` gives the game's memory as bytes, or None if it can not be read right now.
The library is made by build_engine.py.
"""
import contextlib
import ctypes
import os
import signal
import sys
import threading
from pathlib import Path

WINDOWS = sys.platform == "win32"
BUILT = (Path(__file__).resolve().parent.parent.parent / "build" / "bench"
         / ("peel_ach.dll" if WINDOWS else "libpeel_ach.so"))

READ = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32)


class Unlock(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("id", ctypes.c_uint32), ("points", ctypes.c_uint32),
                ("unlocked_count", ctypes.c_uint32), ("total_count", ctypes.c_uint32),
                ("title", ctypes.c_char * 128), ("description", ctypes.c_char * 256),
                ("from_save", ctypes.c_uint32)]


class Item(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("id", ctypes.c_uint32), ("points", ctypes.c_uint32),
                ("unlocked", ctypes.c_uint32), ("unlock_time", ctypes.c_int64),
                ("progress_value", ctypes.c_uint32), ("progress_target", ctypes.c_uint32),
                ("title", ctypes.c_char * 128), ("description", ctypes.c_char * 256),
                ("missable", ctypes.c_uint32)]


def find_library():
    """The file PEEL_ACH_LIB names, or else what build_engine.py built. None if it is not there."""
    path = Path(os.environ.get("PEEL_ACH_LIB") or BUILT)
    return path if path.is_file() else None


def load_library(path=None):
    path = path or find_library()
    if path is None:
        named = os.environ.get("PEEL_ACH_LIB")
        raise FileNotFoundError(f"PEEL_ACH_LIB names {named}, which is not there" if named else
                                "the engine is not built yet. Run: python tools/bench/build_engine.py")
    library = ctypes.CDLL(str(Path(path).resolve()))
    for name, result, *arguments in (
            ("language", None, ctypes.c_char_p),
            ("open", ctypes.c_int, ctypes.c_char_p, ctypes.c_char_p, READ),
            ("frame", None),
            ("next_unlock", ctypes.c_int, ctypes.POINTER(Unlock)),
            ("count", ctypes.c_uint32),
            ("item", ctypes.c_int, ctypes.c_uint32, ctypes.POINTER(Item)),
            ("reset", None),
            ("reset_progress", ctypes.c_int),
            ("close", None),
            ("last_error", ctypes.c_char_p)):
        function = getattr(library, f"peel_ach_{name}")
        function.restype, function.argtypes = result, arguments
    return library


def path_bytes(path):
    """A path the way the C library's fopen() takes it."""
    try:
        return os.path.abspath(path).encode("mbcs") if WINDOWS else os.fsencode(os.path.abspath(path))
    except UnicodeEncodeError:
        raise ValueError(f"the engine can not open {path}: this Windows has no narrow form of that name")


@contextlib.contextmanager
def interrupt_later():
    """Inside this, Ctrl+C is only noted, in the list it gives. It takes effect at the end.

    Python raises KeyboardInterrupt wherever it happens to be. In a function that the engine has
    called, that would end one read, and the engine takes a read that failed for 0: an achievement
    that waits for 0 would unlock, and be written to the progress file.
    """
    handler, pressed = signal.getsignal(signal.SIGINT), []
    if not callable(handler) or threading.current_thread() is not threading.main_thread():
        yield pressed  # Ctrl+C raises nothing here
        return
    signal.signal(signal.SIGINT, lambda *arguments: pressed.append(arguments))
    try:
        yield pressed
    finally:
        signal.signal(signal.SIGINT, handler)
    if pressed:
        handler(*pressed[0])


class Engine:
    """One open set. The library holds one at a time, so opening another closes the one before."""

    opened = None  # the Engine the library has open now

    def __init__(self, set_path, progress_path, read, library=None, language=""):
        self.library = load_library(library)
        self.read = read
        self.error = None
        self.from_save = set()
        self.callback = READ(self.copy_memory)  # kept here because the library goes on using it
        if Engine.opened:
            Engine.opened.close()
        self.library.peel_ach_language(language.encode("ascii"))
        if self.library.peel_ach_open(path_bytes(set_path), path_bytes(progress_path), self.callback) != 0:
            # The engine has nothing to say about a file that is not there.
            message = self.library.peel_ach_last_error().decode("utf-8", "replace") or "there is no such file"
            raise ValueError(f"{set_path}: {message}")
        Engine.opened = self

    def copy_memory(self, address, out, size):
        try:
            data = self.read(address, size)
            if data is None:
                return 1
            if len(data) != size:
                raise ValueError(f"read({address:#010x}, {size}) gave {len(data)} bytes")
            ctypes.memmove(out, bytes(data), size)
            return 0
        except BaseException as error:  # it can not pass through the C code; frame() raises it
            self.error = self.error or error
            return 1

    def check(self):
        if Engine.opened is not self:
            raise RuntimeError("this set is closed")

    def frame(self):
        """Judges every locked achievement once."""
        self.check()
        try:
            with interrupt_later():
                self.library.peel_ach_frame()
        finally:
            error, self.error = self.error, None
        if error:
            raise error

    def unlocks(self):
        """The ids that unlocked since the last call, in the order they did. Those that a save was
        past already are in `from_save` as well."""
        self.check()
        unlock = Unlock(size=ctypes.sizeof(Unlock))
        ids = []
        while self.library.peel_ach_next_unlock(ctypes.byref(unlock)):
            ids.append(unlock.id)
            if unlock.from_save:
                self.from_save.add(unlock.id)
        return ids

    def items(self):
        """Every achievement of the set as it stands after the last frame."""
        self.check()
        item = Item(size=ctypes.sizeof(Item))
        items = []
        for index in range(self.library.peel_ach_count()):
            if self.library.peel_ach_item(index, ctypes.byref(item)):
                items.append({"id": item.id, "title": item.title.decode("utf-8"),
                              "description": item.description.decode("utf-8"),
                              "missable": bool(item.missable), "points": item.points,
                              "unlocked": bool(item.unlocked), "progress_value": item.progress_value,
                              "progress_target": item.progress_target})
        return items

    def reset(self):
        """As after a savestate was loaded: counts start over, unlocks are kept."""
        self.check()
        self.library.peel_ach_reset()

    def reset_progress(self):
        """Forgets every unlock, and from then on credits nothing that a save is past already."""
        self.check()
        if not self.library.peel_ach_reset_progress():
            raise OSError("the progress could not be reset")
        self.from_save.clear()

    def close(self):
        if Engine.opened is self:
            self.library.peel_ach_close()
            Engine.opened = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
