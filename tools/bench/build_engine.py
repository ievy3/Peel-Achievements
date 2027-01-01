#!/usr/bin/env python3
"""Build the achievement engine as a shared library, for the test bench.

    python tools/bench/build_engine.py [--with cmake|compiler] [--out FOLDER]

Writes build/bench/peel_ach.dll on Windows and build/bench/libpeel_ach.so elsewhere. The
engine is compiled as it is in engine/, together with the releases of rcheevos and
nlohmann/json that CMakeLists.txt names. Those are taken from an earlier build of this
repository if it has them, and downloaded once otherwise (rcheevos with git).

CMake is used if it is on the PATH or comes with Visual Studio. Without it the compiler is
called directly: MSVC on Windows (found through vswhere), cc and c++ elsewhere.
"""
import argparse
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import sysconfig
import tarfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
BUILD = REPO / "build"
OUT = BUILD / "bench"
WINDOWS = sys.platform == "win32"
LIBRARY = "peel_ach.dll" if WINDOWS else "libpeel_ach.so"
# Python and the library have to be built for the same kind of processor.
MACHINE = {"win32": "x86", "win-arm64": "arm64"}.get(sysconfig.get_platform(), "x64")


class BuildError(Exception):
    pass


def run(command, **options):
    """Runs a program and shows what it printed only if it failed."""
    done = subprocess.run([str(part) for part in command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding=None if WINDOWS else "utf-8", errors="replace", **options)
    if done.returncode != 0:
        raise BuildError(f"{done.stdout}\n{Path(str(command[0])).name} failed")
    return done.stdout


# The libraries the engine needs

def pins():
    """What CMakeLists.txt says to use, so that it is written down in one place only."""
    text = (REPO / "CMakeLists.txt").read_text(encoding="utf-8")
    found = [re.search(pattern, text) for pattern in (
        r"GIT_REPOSITORY\s+(\S+/rcheevos\.git)\s+GIT_TAG\s+(v[\d.]+)",
        r"URL\s+(\S+/(v[\d.]+)/json\.tar\.xz)\s+URL_HASH\s+SHA256=([0-9a-f]{64})")]
    if not all(found):
        raise BuildError("CMakeLists.txt does not name rcheevos and nlohmann/json the way this script expects")
    return found[0].groups(), found[1].groups()


def version_in(header, prefix):
    """The version a header defines, as v1.2.3, or None."""
    try:
        text = header.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    numbers = [re.search(rf"#define\s+{prefix}_VERSION_{part}\s+(\d+)", text) for part in ("MAJOR", "MINOR", "PATCH")]
    return "v" + ".".join(number.group(1) for number in numbers) if all(numbers) else None


def rcheevos_version(folder):
    return version_in(folder / "src" / "rc_version.h", "RCHEEVOS")


def json_version(folder):
    return version_in(folder / "include" / "nlohmann" / "detail" / "abi_macros.hpp", "NLOHMANN_JSON")


def earlier(name):
    """Where CMake's FetchContent left a library in an earlier build, if it did."""
    return [path for pattern in (f"_deps/{name}-src", f"*/_deps/{name}-src") for path in sorted(BUILD.glob(pattern))]


def get_rcheevos(repository, tag, deps):
    own = deps / f"rcheevos-{tag}"
    for folder in [*earlier("rcheevos_src"), own]:
        if rcheevos_version(folder) == tag:
            return folder
    if not shutil.which("git"):
        raise BuildError(f"git is needed to download rcheevos {tag}")
    print(f"downloading rcheevos {tag}")
    shutil.rmtree(own, ignore_errors=True)
    run(["git", "-c", "advice.detachedHead=false", "clone", "--quiet", "--depth", "1", "--branch", tag, repository, own])
    if rcheevos_version(own) != tag:
        raise BuildError(f"what was downloaded to {own} is not rcheevos {tag}")
    return own


def get_json(url, tag, sha256, deps):
    own = deps / f"json-{tag}"
    for folder in [*earlier("nlohmann_json"), own]:
        if json_version(folder) == tag:
            return folder
    print(f"downloading nlohmann/json {tag}")
    try:
        with urllib.request.urlopen(url, timeout=60) as answer:
            packed = answer.read()
    except OSError as error:
        raise BuildError(f"can not download {url}: {error}")
    if hashlib.sha256(packed).hexdigest() != sha256:
        raise BuildError(f"{url} is not the file CMakeLists.txt expects (SHA256 differs)")
    shutil.rmtree(own, ignore_errors=True)
    own.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(packed), mode="r:xz") as archive:
        # The archive has one folder, json/.
        members = [member for member in archive.getmembers() if member.isfile() or member.isdir()]
        for member in members:
            member.name = member.name.split("/", 1)[1] if "/" in member.name else "."
        archive.extractall(own, members, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
    if json_version(own) != tag:
        raise BuildError(f"what was downloaded to {own} is not nlohmann/json {tag}")
    return own


# Compilers

def vswhere(*arguments):
    """What Visual Studio's own search tool answers, as a list of lines. Empty without Visual Studio."""
    base = os.environ.get("ProgramFiles(x86)") or os.environ.get("ProgramFiles") or ""
    tool = shutil.which("vswhere") or str(Path(base, "Microsoft Visual Studio", "Installer", "vswhere.exe"))
    if not WINDOWS or not Path(tool).is_file():
        return []
    done = subprocess.run([tool, "-latest", "-products", "*", "-utf8", *arguments], stdout=subprocess.PIPE)
    return done.stdout.decode("utf-8", "replace").split("\r\n") if done.returncode == 0 else []


def msvc_environment():
    """The environment in which cl works for the kind of processor Python runs on, or None."""
    if shutil.which("cl") and os.environ.get("VSCMD_ARG_TGT_ARCH", "").lower() == MACHINE:
        return dict(os.environ)
    needs = "Microsoft.VisualStudio.Component.VC.Tools." + ("ARM64" if MACHINE == "arm64" else "x86.x64")
    for folder in filter(None, vswhere("-requires", needs, "-property", "installationPath")):
        script = Path(folder, "VC", "Auxiliary", "Build", "vcvarsall.bat")
        if script.is_file():
            # cmd's own unicode output, so that a PATH in any language comes through
            done = subprocess.run(f'cmd /u /d /s /c ""{script}" {MACHINE} >nul 2>nul && set"', stdout=subprocess.PIPE)
            lines = done.stdout.decode("utf-16-le", "replace").splitlines()
            environment = dict(line.split("=", 1) for line in lines if "=" in line[1:])
            if shutil.which("cl", path=environment.get("PATH") or environment.get("Path")):
                return environment
    return None


def find_cmake():
    found = shutil.which("cmake")
    if found:
        return found
    pattern = r"Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"
    return next(filter(None, vswhere("-find", pattern)), None)


# The two ways to build. Each returns the path of the new library.

def build_with_cmake(cmake, rcheevos, json, folder):
    run([cmake, "-S", HERE, "-B", folder, "-DCMAKE_BUILD_TYPE=Release",
         f"-DPEEL_ACH_RCHEEVOS_DIR={rcheevos.as_posix()}",
         f"-DFETCHCONTENT_SOURCE_DIR_NLOHMANN_JSON={json.as_posix()}"])
    run([cmake, "--build", folder, "--config", "Release", "--parallel"])
    return folder / "library" / LIBRARY


def build_with_compiler(environment, rcheevos, json, folder):
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    engine = REPO / "engine"
    c_files = [*sorted((rcheevos / "src" / "rcheevos").glob("*.c")), rcheevos / "src" / "rc_compat.c",
               rcheevos / "src" / "rc_util.c", rcheevos / "src" / "rhash" / "md5.c", engine / "src" / "trigger_check.c"]
    cpp_files = [engine / "src" / "achievements.cpp", engine / "src" / "achievements_c.cpp"]
    includes = [f"-I{path}" for path in (rcheevos / "include", rcheevos / "src" / "rcheevos",
                                         json / "include", engine / "include")]
    if WINDOWS:
        path = environment.get("PATH") or environment.get("Path")
        cl, link = shutil.which("cl", path=path), shutil.which("link", path=path)
        flags = ["/nologo", "/c", "/O2", "/MT", "/utf-8", *includes]
        run([cl, *flags, "/w", "/D_CRT_SECURE_NO_WARNINGS", *c_files], cwd=folder, env=environment)
        run([cl, *flags, "/EHsc", "/std:c++17", *cpp_files], cwd=folder, env=environment)
        run([link, "/nologo", "/DLL", f"/DEF:{HERE / 'peel_ach.def'}", f"/OUT:{LIBRARY}", *sorted(folder.glob("*.obj"))],
            cwd=folder, env=environment)
    else:
        flags = ["-c", "-O2", "-fPIC", *includes]
        run([shutil.which("cc"), *flags, "-w", *c_files], cwd=folder)
        run([shutil.which("c++"), *flags, "-std=c++17", *cpp_files], cwd=folder)
        run([shutil.which("c++"), "-shared", "-o", LIBRARY, *sorted(folder.glob("*.o"))], cwd=folder)
    return folder / LIBRARY


def build(out=OUT, how=None):
    """Builds the library and returns its path. `how` is "cmake", "compiler" or None for either."""
    out = Path(out).resolve()
    environment = msvc_environment() if WINDOWS else None
    if WINDOWS and environment is None:
        raise BuildError("no C++ compiler found. Install the Visual Studio Build Tools with the workload "
                         "\"Desktop development with C++\"")
    if not WINDOWS and not (shutil.which("cc") and shutil.which("c++")):
        raise BuildError("no C++ compiler found: cc and c++ are needed (on Ubuntu: the package build-essential)")
    cmake = find_cmake() if how != "compiler" else None
    if how == "cmake" and not cmake:
        raise BuildError("CMake was not found on the PATH or in Visual Studio")

    (repository, rcheevos_tag), (url, json_tag, sha256) = pins()
    rcheevos = get_rcheevos(repository, rcheevos_tag, OUT / "deps")
    json = get_json(url, json_tag, sha256, OUT / "deps")
    print(f"rcheevos {rcheevos_tag}: {rcheevos}\nnlohmann/json {json_tag}: {json}")
    print(f"building with {cmake or 'the compiler directly'}")
    if cmake:
        built = build_with_cmake(cmake, rcheevos, json, out / "cmake")
    else:
        built = build_with_compiler(environment, rcheevos, json, out / "objects")

    library = out / LIBRARY
    try:
        os.replace(built, library)
    except PermissionError:
        raise BuildError(f"{library} can not be replaced. Close the programs that use it and try again")
    return library


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")  # a path may not fit what the console can show
    parser = argparse.ArgumentParser(description="Builds the achievement engine as a shared library, for the test bench.")
    parser.add_argument("--with", dest="how", choices=("cmake", "compiler"),
                        help="build only this way (default: CMake if there is one, the compiler otherwise)")
    parser.add_argument("--out", metavar="FOLDER", default=OUT, help="where to put the library (default: build/bench)")
    arguments = parser.parse_args()
    try:
        print(build(arguments.out, arguments.how))
    except BuildError as error:
        sys.exit(f"error: {error}")


if __name__ == "__main__":
    main()
