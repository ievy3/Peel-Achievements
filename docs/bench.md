# The test bench

`tools/bench/` judges a set against a game running in desktop
[Azahar](https://azahar-emu.org/), and helps to find addresses. It uses the same engine as
Peel, compiled from `engine/` as it is, and reads the game's memory through the emulator's RPC
server. It never writes to the game.

> **Tried so far:** Azahar 2126.0 on Windows, for hours, with Pokémon Y
> ([what unlocked](games/pokemon-y.md)). That is protocol 1 in the table below. Protocol 2 was only
> tried against a stand-in that answers like Azahar's server (`tools/tests/test_bench.py`).

You need Python 3.10 or later and a C++ compiler. With numpy installed, searches are faster.

## Getting ready

1. Build the engine as a library. On Windows this takes the Visual Studio Build Tools with the
   workload "Desktop development with C++", on Linux `gcc` and `g++`. `git` is needed the first
   time.

   ```sh
   python tools/bench/build_engine.py
   ```

   Run it again after a change in `engine/`. To use a library from elsewhere, put its path in the
   environment variable `PEEL_ACH_LIB`.

2. Close the game in Azahar and turn on **Enable RPC server** in the settings, under Debug. The
   server starts with the next game. (2121 and 2121.1 do not have this setting. There the server
   is always on.)

3. **Keep others out.** The server listens on every network the PC is in, not only on the PC
   itself, and anyone who reaches it can read *and write* the game's memory. Block UDP port
   45987 for incoming connections, and turn the server off when you are done. On Windows, in
   PowerShell as administrator:

   ```powershell
   New-NetFirewallRule -DisplayName "Azahar RPC" -Direction Inbound -Protocol UDP -LocalPort 45987 -Action Block
   ```

   The bench runs on the same PC, and a connection within the PC does not pass the firewall.

4. With a game running, see whether the bench finds it:

   ```sh
   python tools/bench/bench.py processes
   ```

The server comes in two versions that do not understand each other. The bench notices which one
it has:

| Azahar | Protocol | Bytes a read | Script that comes with it |
| --- | --- | --- | --- |
| 2121 to 2126.1.2 | 1 | 1024 | `scripting/citra.py` |
| 2126.2 and newer | 2 | 32768 | `scripting/AzaharRPC.py` |

With the script of the other version, every answer is empty. Azahar 2120 is too old for the
bench: its server can not say which game is running.

## Judging a set while you play

```sh
python tools/bench/bench.py watch drafts/00040000001B5100.json
```

This judges the set about 60 times a second and prints each unlock with the time. Ctrl+C ends it
and lists every achievement with its progress. "The save is past" in place of "unlocked" means that
it was credited and not seen to happen; a player gets no notice of that.

- Every run starts with everything locked, because progress goes to a temporary file. To keep it
  between runs, name a file of your own with `--progress FILE`. Each game needs its own: the
  bench does not start with the file of another one.
- If the game is closed, a savestate is loaded or Azahar stops answering, the bench waits for
  the game and the engine starts over. Counts begin again, and what is already true when the
  game comes back is credited at most. Up to 2126.1.2 the server answers while a savestate is still
  being loaded. Going by the source code that could crash Azahar, so save in the game before you
  load one.
- The game is found by the title ID in the set. `--title TITLE_ID` takes another one, to try a
  set on another region's version.
- Keep Azahar's window in view. On Windows the game ran slower while other windows covered it.
- Up to 2126.1.2 the server writes two lines to Azahar's log for every request. With the drafts
  here that fills the log in about 10 to 15 minutes: at 100 MB Azahar stops writing to it, until
  you start Azahar again. The game and the bench go on. Going by the source code,
  `*:Info RPC_Server:Warning` as **Global Log Filter** (in the settings, under Debug) leaves these
  lines out.

If nothing unlocks, try a set that needs to know nothing about the game first. It shows whether
the library, the connection and the engine work:

```sh
python tools/make_smoke_set.py 00040000001B5100 build
python tools/bench/bench.py watch build/00040000001B5100.json
```

## What is at the addresses a set reads

```sh
python tools/bench/bench.py probe drafts/00040000001B5100.json
```

This lets the engine judge each achievement once and prints every address it asked for, the
value there and the achievements that use it. Pointers are followed, so their steps are in the
list too. Compare the values with what the game shows.

## What is at one address

```sh
python tools/bench/bench.py read 0x08012340 0x08012344
python tools/bench/bench.py read 0x08012340 --size 32 --follow
```

The first line prints what is at these addresses now. With `--follow` the bench goes on until
Ctrl+C and prints each value again when it changes, with the time. So you can play and see what
the game does to it. `--size` is 8, 16 or 32 bits, and 16 if you leave it out. An address can be
a sum: `0x08123400+0x4C` is `0x4C` bytes into something that starts at `0x08123400`.

## Finding an address

Say the game shows 41 coins:

```sh
python tools/bench/bench.py find start --range 0x08000000:0x0C000000
python tools/bench/bench.py find value 41
```

Get one more coin, then narrow it down. Repeat with any of `value N`, `equal`, `changed`,
`increased` and `decreased` until a few addresses are left:

```sh
python tools/bench/bench.py find value 42
```

`equal` and the others compare with the step before. `find show` prints what is left without a
new step. The search is kept in `build/bench/find`; `--folder` names another place, to have two
at once.

- `--size 8`, `16` or `32` says how many bits to compare (16 if you leave it out). With 16, a
  32-bit number is found too as long as it is below 65536. Use 32 for larger numbers and 8 for
  flags and small counts. Values are looked for at multiples of their own size.
- Pause the game in Azahar while a step runs. Otherwise the memory changes as it is read.
- `--range` can be given more than once. Only what is still possible is read after the first
  step, so later steps are quick.

| Addresses | What is there |
| --- | --- |
| `0x00100000` to `0x04000000` | The program and its own data. The same at every start |
| `0x08000000` to `0x10000000` | Heap |
| `0x14000000` to `0x1C000000` | Linear heap, in older games |
| `0x30000000` to `0x40000000` | Linear heap, in newer games |

A game uses only a part of each. What it does not use reads as zeros, and Azahar writes an error
to its log for every read that hits it: one for each 1 KiB with protocol 1, and one for each
4 KiB with protocol 2. So take a smaller range where you can. With protocol 1 and a game running,
8 MiB took 3 to 6 seconds, so the 64 MiB of the heap take about half a minute. The stand-in
answered about ten times as fast with protocol 2 as with protocol 1.

Up to 2126.1.2 the server reads while the emulator goes on with its work. Going by the source
code, a read of memory that the graphics chip has written to can upset the picture or crash
Azahar. It did: on 2027-01-02 Azahar 2126.0 closed twice while a racing game ran and
large parts of its linear heap (`0x14000000` and up) were read. Small reads there, and the heap at
`0x08000000`, did no harm in hours of play. Save in the game before you search the linear heap.

### Bytes and pointers

Some data starts with known bytes, for example a save with a mark of four letters. With `SAVE` as
that mark, both lines look for it:

```sh
python tools/bench/bench.py find-bytes --text SAVE --range 0x14000000:0x18000000
python tools/bench/bench.py find-bytes 53415645 --range 0x14000000:0x18000000
```

There can be more than one hit, such as a copy that the game does not change. Look at each with
`read`, and again after something changed in the game.

`read` also shows whether a value is still at its address after a restart. If it is not, look for
what points to it. `--within` also finds pointers to a place up to that many bytes before it,
which is where the structure around the value starts:

```sh
python tools/bench/bench.py find-pointer 0x08123456 --within 0x400 --range 0x00100000:0x00800000
```

A pointer in the program itself stays where it is, so a trigger can start from there with
[`I:`](format.md#triggers). Check it after another restart: many of the hits are numbers that
only look like a pointer.

## Memory from a file

`find`, `find-bytes`, `find-pointer`, `probe` and `read` also work on dumps: files with plain
memory and nothing else, from Azahar or from another emulator. Say where each one starts after an
`@`. Here the second dump was made after the coins went from 41 to 42:

```sh
python tools/bench/bench.py dump --range 0x08000000:0x0C000000 coins-41.dump
python tools/bench/bench.py find start --dump coins-41.dump@0x08000000
python tools/bench/bench.py find value 41 --dump coins-41.dump@0x08000000
python tools/bench/bench.py dump --range 0x08000000:0x0C000000 coins-42.dump
python tools/bench/bench.py find value 42 --dump coins-42.dump@0x08000000
```

`--dump` can be given more than once, and a range can go from one dump into the next if they lie
side by side. Do not add dumps to this repository: they hold parts of the game. `.gitignore`
leaves out files that end in `.dump`.

## What the bench can not show

- **It is not exact to the frame.** Peel judges once after every frame. The bench judges about
  60 times a second, next to the emulator and out of step with it. It can miss a value that is
  there for one frame only, judge the same frame twice, or skip one when the PC is busy. Hit
  counts such as `.60.` count times judged. Memory is read in pieces, so that two values of one
  tick may be from two frames.
- An unlock here means that the trigger came true in this version of the game, in Azahar. That
  it stays locked when it should has to be tried too, and whether Peel reads the same memory and
  shows the notice is a test for the device.
- Memory that is not mapped can not be told from zeros.

## In your own scripts

`tools/bench/engine.py` has the engine as a class, with a function of yours in place of the
game's memory. `tools/bench/rpc.py` is the client for Azahar. The tests are in
`tools/tests/test_bench.py`; those that need the library are skipped if it is not built.
