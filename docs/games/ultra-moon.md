# Pokémon Ultra Moon: notes for the set

Title ID `00040000001B5100`. The cartridge the draft was made for has the product code
`CTR-P-A2BA`. The draft is [`drafts/00040000001B5100.json`](../../drafts/00040000001B5100.json),
revision 8: 89 achievements, 891 points, written by `tools/games/ultra_moon.py`.

**Played so far** (2027-01-02, version 1.0, a new game up to the second morning, in Azahar 2126.0):
id 36 unlocked at the moment the Pokédex was handed over, and nothing unlocked that should not. The
game number, trainer ID, money, a caught species (Rowlet), a beaten Trainer, arrivals and the main
story step were all seen at the addresses below. In Peel's Android build a save of this game was
loaded as well: the set loads, and the game number and trainer ID are in the same place.

All other numbers come from the sources in the last section, and most of them have also been looked
up in the scripts and the placement data of a 1.0 copy of the game. The triggers have been run in
the engine on made-up memory (`tools/tests/test_sets.py`). In Pokémon Y and Alpha Sapphire, flags
of the same kinds changed at the moments one expects: an arrival on entering, a Trainer at the end
of the battle won, an item ball when it is picked up.

## Before you play

- **What can be missed:** nothing, as far as the scripts show. Item balls and the Trainers counted
  here stay, and the Tapu, Zygarde and Necrozma come back after the next win at the League if they
  were beaten and not caught. Not checked: that Po Town and the Shady House stay open (62).
- **How many times to play:** once. What a save is past already is credited without a notice.
- **Not possible alone, probably:** the five Pokédex stamps (9 to 13) very likely need species that
  only Ultra Sun has. 14 to 16 are three streaks of 50 wins. Both are against
  [our own rules](../set-design.md) and are older than those; what becomes of them is open.

Where a description does not say enough:

| Id | |
| --- | --- |
| 2, 67, 68, 75 | Only after becoming Champion |
| 54, 88 | Species, not Pokémon: a second Yungoos does not count, an evolved one does |
| 69 | At night by the game's own clock. It is said to run 12 hours ahead of the console's; not checked |
| 79 | Needs all 100 Totem Stickers |
| 84, 85 | A Team Skull Grunt, and Trainers who wait for others to lose, do not count |
| 89 | The Pokémon is Lunala. It is there after the battle of 93 |
| 90 | The Pokémon is Necrozma |
| 92 | It unlocks in the last scene at Aether Paradise, not when a battle there is won |
| 94 | In one go: leaving or losing starts the count again |

## Which version of the game

The draft was made for **version 1.0** (a cartridge with no update), because the copy at hand is
one. In Pokémon Y and Alpha Sapphire an update moves the save in memory; here it does not seem to.
The sources give the same start for 1.0, 1.1 and 1.2, so the draft should work with an update
installed as well. Neither has been tried.

| Version | How the save data is reached | Stated by |
| --- | --- | --- |
| 1.0 | Fixed address `0x33011928`; the cheat codes for money also follow pointers from `0x0066F3DC` | Cheat codes labelled v1.0 that write items to fixed addresses, and souldew, which saw the Bag at `0x33011934` in Ultra Moon 1.0 (a US cartridge) |
| 1.1 | Fixed address `0x33011928` | Cheat codes labelled v1.1 |
| 1.2 | Fixed address `0x33011928` | Cheat codes labelled v1.1 & v1.2 (Mega Evolution, items) and v1.2 (money, `0x33015210`), LiveHeX `UM_v120`. PKMN-NTR agrees but names no version |

For 1.0 this rests on the Bag, money, BP and Mega Evolution, which the codes for 1.0 find in the
same places. The other values of the draft come from sources that are for 1.2 or name no version.

Ultra Sun (`00040000001B5000`) uses the same addresses according to the same cheat database.

## Where the save data is while the game runs

The game keeps the save as one object on the linear heap. Call its start `base`.

`base = 0x33011928` in all three versions, and the draft uses it as it is.

On 1.0 the codes for money, BP and Mega Evolution get there another way,
`base = [[[[0x0066F3DC] + 0x1C] + 0x24] + 0x04]`, each `[...]` a 32-bit read, and up to revision
3 the draft did too. Should step 1 of the live check show that the fixed address moves, the way
back is four `I:` steps in front of every read in every condition, with offsets from `base`
instead of addresses:

```
I:0xX0066f3dc_I:0xX0000001c_I:0xX00000024_I:0xX00000004_0xX000038e8>=100000
```

`0x33xxxxxx` is the linear heap as newer games see it (it starts at `0x30000000`), and
`0x0066F3DC` is in the program's own data. Peel reads both.

### The object is not a copy of the save file

The blocks are in the same order as in the file, but packed differently: the distance between
a block in memory and the same block in the file is not constant. So an offset from the file
is only good **inside** a block whose start in memory is known.

| Block | Start in memory | From `base` | Start in the file | Known from |
| --- | --- | --- | --- | --- |
| MyItem (bag) | `0x33011934` | `+0x000C` | `0x00000` | Cheat codes (1.0, 1.1, 1.2), PKMN-NTR |
| MyStatus (trainer) | `0x33012818` | `+0x0EF0` | `0x01400` | PKMN-NTR, LiveHeX (1.2) |
| Party | `0x330128E4` | `+0x0FBC` | `0x01600` | PKMN-NTR, as a comment ("could also be") |
| EventWork | `0x33012F04` | `+0x15DC` | `0x01E00` | Pokeflower; flags 4060, 4061 and 4128 to 4130 fall on the bytes that Multi-PokemonFramework writes to open the Pokédex |
| ZukanData (Pokédex) | `0x33013D08` | `+0x23E0` | `0x02C00` | Pokeflower; the caught bits at `+0x88` agree with Multi-PokemonFramework |
| Misc | `0x3301520C` | `+0x38E4` | `0x04400` | Money and BP in cheat codes and PKMN-NTR |
| Box layout | `0x330154C4` | `+0x3B9C` | `0x04C00` | PKMN-NTR |
| Box Pokémon | `0x33015AB0` | `+0x4188` | `0x05200` | PKMN-NTR, LiveHeX (1.2) |
| PlayTime | `0x33051804` | `+0x3FEDC` | `0x41000` | Pokeflower, which read 40:20 there in an Ultra Sun save |
| Fashion | `0x33052A30` | `+0x41108` | `0x42600` | Cheat codes for clothes (1.0, 1.1, 1.2), which write PKHeX's default items |
| Festival Plaza data | `0x33060C60` | `+0x4F338` | `0x50E00` | PKMN-NTR (coins) |
| Nursery | `0x3307B010` | `+0x696E8` | `0x6BA00` | PKMN-NTR |

The Misc row is worked out from two fields: money is `Misc + 0x04` in PKHeX and `base + 0x38E8`
in the cheat codes; BP is `Misc + 0x11C` and `base + 0x3A00`. Both give `base + 0x38E4`.

**Not found yet:** the starts of Record (counters) and the Battle Tree block. Counting from the
Festival Plaza block forward and from the Nursery back leaves `0x78` bytes over, so they can not
be placed by arithmetic. The seen bits of the Pokédex are 4 bytes off between two sources; do not
use them before that is explained.

## What the draft uses

Every trigger is an event behind a guard: the byte at `MyStatus + 0x04` is 33, the number of
Ultra Moon in the save, and the trainer ID at `MyStatus` is not 0 and has been the same for 120
frames. What a save is past already when it is loaded is credited without a notice. How that works,
what it costs and which two cases it does not catch is in
[the notes on Pokémon Y](pokemon-y.md#loading-a-save-is-not-an-event).

Progress is shown only while the guard holds, and only for what is still ahead.

| Value | Where | Size | Source |
| --- | --- | --- | --- |
| Trainer ID and secret ID | `MyStatus + 0x00` = `0x33012818` | 32 bits | PKHeX `MyStatus7`, PKMN-NTR |
| Game (30 Sun, 31 Moon, 32 Ultra Sun, 33 Ultra Moon) | `MyStatus + 0x04` = `base + 0xEF4` | 8 bits | PKHeX `MyStatus7`, `GameVersion` |
| Mega Evolution unlocked | `MyStatus + 0x78` bit 0 = `base + 0xF68` | 1 bit | PKHeX `MyStatus7`, cheat code |
| Z-Moves unlocked | `MyStatus + 0x78` bit 1 | 1 bit | PKHeX `MyStatus7` |
| Money | `Misc + 0x04` = `base + 0x38E8` | 32 bits | PKHeX `Misc7`, cheat code |
| Trainer Passport stamps | `Misc + 0x08` = `base + 0x38EC`, bits 4 to 18 | 15 bits | PKHeX `Misc7`, `Stamp7` |
| BP | `Misc + 0x11C` = `base + 0x3A00` | 32 bits | PKHeX `Misc7`, cheat code (writes 16 bits) |
| Mantine Surf scores (not used yet) | `Misc + 0x138`, `+0x13C`, `+0x140`, `+0x144` = `base + 0x3A1C` to `0x3A28` | 32 bits each | PKHeX `Misc7`. Which beach is which is not stated |
| Z-Crystals in the Bag | 35 slots of 4 bytes from `MyItem + 0xD70` = `base + 0xD7C` | see below | PKHeX `PlayerBag7USUM`, cheat code |
| TMs in the Bag | 108 slots of 4 bytes from `MyItem + 0x9C4` = `base + 0x9D0` | see below | PKHeX `PlayerBag7USUM`, cheat code |
| Boxes in the PC | `BoxLayout + 0x5E1` = `base + 0x417D` | 8 bits | PKHeX `BoxLayout7`; PKMN-NTR has the current box two bytes on |
| Festival Plaza rank (not used yet) | `JoinFesta + 0x53A` = `base + 0x4F872` | 16 bits | PKHeX `JoinFesta7` |
| Egg waiting at the Nursery | `Nursery + 0x1D8` = `base + 0x698C0`, value 1 | 8 bits | PKHeX `Daycare7` |
| Caught species | `ZukanData + 0x88` = `0x33013D90`, species `s` is bit `s - 1`, 101 bytes | 1 bit each | Pokeflower, Multi-PokemonFramework |
| Story step `n` | `EventWork + 2n` = `0x33012F04 + 2n` | 16 bits | PKHeX, Pokeflower |
| Flag `n` | `EventWork + 0x7D0 + n / 8` = `0x330136D4 + n / 8`, bit `n % 8` | 1 bit | PKHeX, Pokeflower |

### What each id reads

"Lists" are PKHeX and FlagsEditorEX. "Script" means that a script of the game was read and sets the
flag or step at this moment, "placement" that the group is everything the game puts in these places,
and "name" that only the game's own name for the flag says so.

| Id | What | Reads | Source |
| --- | --- | --- | --- |
| 1, 2 | Z-Moves, Mega Evolution | `MyStatus + 0x78` | See above |
| 4 to 17 | Stamps | Stamp `id - 3`, table below | See above |
| 18, 19, 34 | 100,000, 1,000,000 and 9,999,999 Poké Dollars | Money | See above |
| 20, 35 | 100 and 1,000 BP | BP | See above |
| 21 to 24 | 1, 10, 18 and 25 Z-Crystals | Bag | See above |
| 25 to 27 | 25, 50 and 100 TMs | Bag | See above |
| 30, 31 | 16 and 32 Boxes | Box layout | See above |
| 33 | An Egg at the Nursery | Nursery | See above |
| 36, 37 | Pokédex, Champion | Flags 4061, 4060 | Lists; script for 4061 |
| 38 | Normal trial | Flag 4120 | Script |
| 39 to 43 | Water, Grass, Fire, Electric, Ghost trial | Flags 132 to 136 | Script |
| 80, 81 | Dragon trial in Vast Poni Canyon, Fairy trial of Mina | Flags 137, 157 | Script |
| 45 to 48 | Four grand trials | Flags 139 to 142 | Script |
| 49 | Five Trainers of Route 1 and the Outskirts | Trainers 1, 25, 26, 28, 459 | Lists, placement |
| 83 | 12 Trainers of Routes 7 and 8 | Trainers 70 to 73, 99 to 101, 105, 170, 171, 331, 332 | Placement |
| 84 | 16 Trainers of Vast Poni Canyon | Trainers 261, 262, 264, 265, 274, 275, 283, 289, 297, 301, 302, 305, 306, 308, 309, 632 | Placement |
| 85 | 15 Trainers of Mount Lanakila | Trainers 612 to 615, 617 to 622, 624 to 628 | Placement |
| 55 | Three Trainers who wait for the others | Flags 412, 413, 419 | Script |
| 74 | Five more of them | Flags 407, 408, 415 to 417 | Script |
| 75 | Eight users of Eevee's evolutions | Flags 444 to 451 | Script |
| 50, 53, 62, 64 | 17, 16, 16 and 22 item balls | See `BALLS_...` in the generator | Lists, placement |
| 56 | Nine plates | Flag 141 and flags 2842 to 2850, all ten | Lists, script |
| 52, 87, 58, 61, 63 | Heahea City, Aether Paradise, Malie City, Po Town, Seafolk Village | Arrival flags 4179, 4341, 4193, 4259, 4333 | Lists, name |
| 86 | Pokémon League | Flag 4197, a place to fly to | Script |
| 82 | Seven Ride Pokémon | Flags 4074 to 4080 | Lists, script |
| 51 | Photo Club | Flag 4458 | Script |
| 59 | Quiz in Pikachu Valley | Flag 640 | Script |
| 60 | Bewear and Frillish | Flags 547, 607 | Lists, script |
| 65 | First ride through Ultra Space | Flag 216, set when the explanation at its start is over | Script |
| 66 | Four petals | Flags 198, 200, 202, 203 | Script |
| 67 | The episode after the story | Flag 4520 | Script |
| 68 | Morimoto | Flag 275 | Script |
| 69 | Seven mysteries | Step 783 gets to 2 | Lists, script |
| 70 | Five Ditto | Step 769 gets to 9 | Lists, script |
| 71 | Surfing Pikachu | Flag 518 | Lists, script |
| 72 | Five gifts | Flags 269, 443, 493, 504, 654 | Lists, script |
| 73 | Seven trades | Flags 168 to 174 | Lists, script |
| 57, 79 | First and sixth totem-sized Pokémon | Step 867 gets to 1 and 6 | Lists, script |
| 54, 88 | 50 and 100 species | Caught species | See above |
| 76 | One of 28 legendary Pokémon | `LEGENDARIES` in the generator | Lists, script |
| 77 | Four Tapu | Steps 432, 433, 434, 404 add up to 16 | Lists, script |
| 78 | Zygarde | Step 755 gets to 3 | Script |
| 89 | Lunala | Flag 629 | Script |
| 92 | Rescue at Aether Paradise | Step 470 gets to 43000 | Script |
| 93 | Battle in Ultra Megalopolis | Step 470 gets to 58840 | Script |
| 94 | Elite Four | Step 56 gets to 4 | Lists, script |
| 90 | Necrozma | Flag 4505 | Script, name |
| 91 | Four Ultra Beasts | Flags 267, 4500, 4501, 4502 | Script |

Trainer `t` is flag `3036 + t`.

**What is easy to get wrong here:**

- Stamp 0, "Official Pokémon Trainer", is set before a new game even has a trainer ID. Up to revision
  7 it was id 3, and nobody could have earned it.
- The flags 4121 to 4125 are named after five trials, and no script sets them. Up to revision 4
  ids 39 to 43 read them and could never have unlocked. The script of each trial sets 132 to 136.
- All nine plates count as found from the first minute. The third grand trial lays them out, and
  sets flag 141 right after that. So 56 wants flag 141 as well.
- The Tapu are at step 5, 3, 3 and 5 when caught and one below when beaten, so without one of them
  the sum is 15 at most.
- Zygarde is at step 3 when caught. PKHeX says 5; that is a battle against somebody else later.
- Step 470 is the main story. 578 places in the scripts use it. It does not only rise: two side
  branches set it to 26150 and 55000 from above. Neither goes back past 43000 or 58840.
- Step 56 counts how many of the Elite Four are beaten in this run and is set to 0 when a run begins.
- Each of the Trainers in 55 and 74 has a second flag ending in `_BTL`. It is set before the battle.
- Trainers who wait for a condition stand apart from the others in the game's data, so 83 to 85 do
  not count them.

A slot of the Bag is 32 bits: the item in bits 0 to 9, how many in bits 10 to 19, then a
position and a "new" mark. Z-Crystals and TMs are held once at most, so bit 10, which is bit 2
of the slot's second byte, says whether the slot holds one. The draft counts those bits over
the whole pouch (`A:0xO…` for each slot, `M:0xO…>=N` for the last), which does not depend on
where in the pouch the game puts an item. The same sum of the frame before is kept with `K:` and
asked for twice as `{recall}`.

Change offsets in `tools/games/ultra_moon.py` and run it; do not edit the triggers by hand. The
longest one has 3,300 characters. The engine reads memory 352 times a frame for the whole set and
needs 0.03 ms for it on a PC (0.65 ms with the reads done in Python).

Stamp `n` is bit `n + 4` of the 32-bit value, so:

| Stamp | Name in PKHeX | Byte | Bit | Trigger reads |
| --- | --- | --- | --- | --- |
| 0 | OfficialPokemonTrainer | `base + 0x38EC` | 4 | `0xQ33015214` |
| 1 | MelemeleTrialCompletion | `base + 0x38EC` | 5 | `0xR33015214` |
| 2 | AkalaTrialCompletion | `base + 0x38EC` | 6 | `0xS33015214` |
| 3 | UlaulaTrialCompletion | `base + 0x38EC` | 7 | `0xT33015214` |
| 4 | PoniTrialCompletion | `base + 0x38ED` | 0 | `0xM33015215` |
| 5 | IslandChallengeCompletion | `base + 0x38ED` | 1 | `0xN33015215` |
| 6 | MelemelePokedexCompletion | `base + 0x38ED` | 2 | `0xO33015215` |
| 7 | AkalaPokedexCompletion | `base + 0x38ED` | 3 | `0xP33015215` |
| 8 | UlaulaPokedexCompletion | `base + 0x38ED` | 4 | `0xQ33015215` |
| 9 | PoniPokedexCompletion | `base + 0x38ED` | 5 | `0xR33015215` |
| 10 | AlolaPokedexCompletion | `base + 0x38ED` | 6 | `0xS33015215` |
| 11 | ConsecutiveSingleBattleWins50 | `base + 0x38ED` | 7 | `0xT33015215` |
| 12 | ConsecutiveDoubleBattleWins50 | `base + 0x38EE` | 0 | `0xM33015216` |
| 13 | ConsecutiveMultiBattleWins50 | `base + 0x38EE` | 1 | `0xN33015216` |
| 14 | PokeFinderPro | `base + 0x38EE` | 2 | `0xO33015216` |

BP is read as 32 bits, as PKHeX stores it. The cheat code writes 16.

Other pouches (`MyItem +`): items `0x000` (427 slots), key items `0x6AC` (198), medicine
`0xB74` (60), berries `0xC64` (67), Roto powers `0xDFC` (11). Whether the game keeps a pouch
packed from its first slot is not known, so a trigger for one particular item has to look at
every slot. The Pokémon of the party and the boxes are stored encrypted and can not be read by
a trigger.

## First live check

Back up the save first. Steps 1 and 2 can be done on any save; 3 and 4 want a new game.

1. Done for 1.0. With an update installed: read 8 bits at `0x3301281C`: 33. Then compare 32 bits at
   `0x33015210` with your money. If they do not fit, follow
   `[[[[0x0066F3DC] + 0x1C] + 0x24] + 0x04]` and see where it ends.
2. Buy something: the number at `0x33015210` goes down with it. Start the game again and look
   once more at the same address.
3. Done: in a new game 36 unlocks at the moment itself.
4. On Route 1, beat the three Trainers and pick up an item ball, and see 49 and 50 count up. They
   show whether the flags of Trainers and item balls are where they should be.
5. Go on to the first trial (38) and the first grand trial (45), and note which of 1, 4, 21, 38
   and 45 unlock, and when. 45 and 4 should come in the same scene, and so on for each island.
6. Save, and press L + R + Start. Watch the trainer ID and `0x330138CF` on the way to the title
   screen and back into the game. Nothing may unlock.
7. Start the game again with a save that is far along, unlocks deleted. What it is past has to be
   credited without a notice, and nothing else.
8. At the Water trial, see that 39 unlocks: it stands for the change from 4121 to 132.
9. Enter Heahea City (52). Arrival flags of smaller places were seen to change on entering.
10. On Route 8, two Trainers stand side by side. See whether 83 counts both.
11. 93: lose the battle in Ultra Megalopolis once. It may unlock only when it is won.
12. After the third grand trial, see that 56 stays locked and the nine plates can be found.

What happens in the first two seconds after a save or a savestate was loaded is credited without a
notice, and that is no sign of a wrong address. See the notes on Pokémon Y.

Memory is read with desktop Azahar, its RPC server turned on in the settings, and
`tools/bench/bench.py` of this repository. The cheat files of the databases below can be put in
Azahar's `cheats/00040000001B5100.txt` to see whether a v1.0 code does what its name says.

## What was left out

- **Mantine Surf scores** (`base + 0x3A1C` to `0x3A28`): a beach nobody has surfed may not hold 0.
  **Festival Plaza rank**: it may not be possible to raise it without going online. Ids 28, 29 and
  32 were theirs in revision 2 and stay unused.
- **Id 3** was stamp 0 and stays unused; see above.
- **Id 44** was flag 4126 and stays unused. Its name says Fairy, but the trial in the canyon sets it.
- **"Your first Ultra Beast"**: catching Pheromosa sets no flag. So 91 names the four that have one.
- **The Mimikyu in Pikachu Valley** (flag 646): it comes once in 10,000 tries.
- **The petal of Lana and Mallow** (199, 201): it differs between the two versions.
- **The Team Skull Grunt in Vast Poni Canyon** (Trainer 525): villains may leave.
- **The six battles of the episode after the story** (659 to 664): no script sets the last two.
- **Defending the title** (185, step 78), **shorter streaks at the Battle Tree** (333 to 335), and
  **battle styles**: what sets them was not found, or it is one more streak.
- **More item balls.** Complete by placement, left out to keep collecting small: Brooklet Hill, Wela
  Volcano Park and Lush Jungle (2599, 2600, 2602, 2604 to 2606, 2608, 2609, 2611, 2613 to 2615, 2617,
  2665, 2687, 2688, 2799, 2868, 2910).
- Levels, shiny Pokémon, the Battle Agency, Pokémon from events, and harder twins of boss fights, for
  which the state of a battle would have to be known.

## For later achievements

Offsets inside the block. EventWork, ZukanData and PlayTime have a start in memory, see above;
Record and Battle Tree do not yet.

**EventWork** (`0x33012F04`; `0x01E00` in the file): 1000 16-bit work values at `+ 2 * i`, then 4960 flags
from `+ 0x7D0`: flag `n` is byte `0x7D0 + n / 8`, bit `n % 8`. Flags whose names begin with `FV_` and
name a person go back and forth and are no good for achievements.

**ZukanData** (`0x33013D08`; `0x02C00` in the file): caught bits at `+ 0x88` (species `s` is bit `s - 1`), seen bits in
four parts of `0x8C` bytes from `+ 0xF0`.

**Record** (`0x6A200`): records 0 to 99 are 32 bits at `+ 4 * id`, 100 to 199 are 16 bits at
`+ 0x190 + 2 * (id - 100)`. 6 Pokémon caught, 8 eggs hatched, 9 Pokémon evolved, 72 Totem
Stickers, 100 title defences.

**Battle Tree** (`0x6B800`): 16-bit streaks at `+ 8 * type`, `+ 2` for Super, `+ 4` for the best
one. Which type is single, double or multi is not stated.

**PlayTime** (`0x33051804`; `0x41000` in the file): hours 16 bits at `+ 0`, minutes 8 bits at
`+ 2`, seconds 8 bits at `+ 3`. It may change only when the game is saved.

## Sources

The game itself: scripts, placement data and text of a 1.0 copy, read on 2027-01-02 for facts only. No
sentence of it is used.

Save layout:

- PKHeX, block table of Ultra Sun and Ultra Moon: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Access/SaveBlockAccessor7USUM.cs>
- PKHeX, the blocks of generation 7 (`Misc7`, `MyStatus7`, `Stamp7`, `EventWork7`, `BattleTree7`): <https://github.com/kwsch/PKHeX/tree/master/PKHeX.Core/Saves/Substructures/Gen7>
- PKHeX, Pokédex: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Substructures/PokeDex/Zukan7.cs>
- PKHeX, records: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Substructures/Records.cs> and <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Substructures/Gen6/RecordBlock6.cs>
- PKHeX, game numbers: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Game/Enums/GameVersion.cs>
- PKHeX, play time: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Substructures/Gen6/PlayTime6.cs>
- PKHeX, how its editor uses stickers and flags 333 to 335: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.WinForms/Subforms/Save%20Editors/Gen7/SAV_ZygardeCell.cs>, <https://github.com/kwsch/PKHeX/blob/master/PKHeX.WinForms/Subforms/Save%20Editors/Gen7/SAV_Trainer7.cs>
- PKHeX, the Bag: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Items/Bags/PlayerBag7USUM.cs>
- PKHeX, a slot of the Bag: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Substructures/Inventory/Item/InventoryItem7.cs>
- PKHeX, described flags and works: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Resources/text/script/gen7/flags_usum_en.txt>, <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Resources/text/script/gen7/const_usum_en.txt>
- FlagsEditorEX plugin, every flag and work with the game's internal name: <https://github.com/fattard/FlagsEditorEXPlugin/blob/main/flagslist/flags_gen7usum_en.txt>, and the same for Sun and Moon: <https://github.com/fattard/FlagsEditorEXPlugin/blob/main/flagslist/flags_gen7sm_en.txt>
- Serebii, the trials of Ultra Sun and Ultra Moon and those of Sun and Moon: <https://www.serebii.net/ultrasunultramoon/islandtrials.shtml>, <https://www.serebii.net/sunmoon/islandtrials.shtml>

Addresses in memory:

- CTRPF-AR-CHEAT-CODES, Ultra Moon, codes labelled by version: <https://github.com/JourneyOver/CTRPF-AR-CHEAT-CODES/blob/master/Cheats/Pok%C3%A9mon%20Ultra%20Moon%20(GLO)/00040000001B5100.txt>
- Sharkive, Ultra Moon: <https://github.com/FlagBrew/Sharkive/blob/master/3ds/00040000001B5100.txt>
- PKMN-NTR, addresses for version 1.2: <https://github.com/drgoku282/PKMN-NTR/blob/master/PKMN-NTR/Helpers/LookupTable.cs>
- souldew, the Bag seen on Ultra Moon 1.0, and the battlers: <https://github.com/souldewapp/souldew/blob/e125be97ec5aafc0ef80ec625f6b1e57533fc433/research/live_ram.md>
- Pokeflower, EventWork, ZukanData and PlayTime: <https://github.com/gamecorner-033/Pokeflower/blob/b315548ee280d35e50856394be77cf96a9350e34/app/src/main/kotlin/com/pokedaisy/app/n3ds/Gen6Reader.kt>
- Multi-PokemonFramework, the Pokédex on 1.2: <https://github.com/semaj14/Multi-PokemonFramework/blob/main/Sources/Folders/Trainer.cpp>
- PKHeX-Plugins (LiveHeX), addresses for version 1.2: <https://github.com/architdate/PKHeX-Plugins/blob/master/PKHeX.Core.Injection/LiveHeXOffsets/RamOffsets.cs>

Triggers:

- Condition syntax: <https://docs.retroachievements.org/developer-docs/condition-syntax.html>
- AddAddress (pointers), AddSource, Measured, BitCount: <https://docs.retroachievements.org/developer-docs/>
- rcheevos, the parser: <https://github.com/RetroAchievements/rcheevos/blob/master/src/rcheevos/condition.c>

Azahar:

- Reading memory from a script (2126.2 and newer; for older ones see [docs/bench.md](../bench.md)): <https://github.com/azahar-emu/azahar/blob/master/dist/scripting/AzaharRPC.py>
- Cheat code format: <https://github.com/azahar-emu/azahar/blob/master/src/core/cheats/gateway_cheat.cpp>
- Memory regions: <https://github.com/azahar-emu/azahar/blob/master/src/core/memory.h>
