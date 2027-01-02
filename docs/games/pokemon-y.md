# Pokémon Y: notes for the set

Title ID `0004000000055E00`, for a cartridge or eShop copy **without an update (version 1.0)**.
The draft is [`drafts/0004000000055E00.json`](../../drafts/0004000000055E00.json): 80
achievements, 445 points, written by `tools/games/pokemon_gen6.py`. What kind of thing is in it
and what it is worth follows [docs/set-design.md](../set-design.md).

**Played so far** (2027-01-01 and 02, version 1.0, a new game up to the first Badge, in Azahar
2126.0 with `bench.py watch`): ids 1 to 7 unlocked, each once and at the right moment, and nothing
else did. Id 3 was also seen to unlock inside Peel. All other ids are read from the lists in the last
section and from the scripts in the game file, and have run only on made-up memory
(`tools/tests/test_sets.py`).

## Before you play

- **One playthrough is enough**, and it can be one that has begun: what a save is past already is
  credited without a notice two seconds after it is loaded. Which partners and which fossil you choose does not matter. About a fifth of the points comes
  after the Hall of Fame.
- **Only id 4 can be missed**, One to Spare. The neighbor walks ahead through Santalune Forest and
  can be talked to at the far end, in the big clearing in the north west. Leaving the forest for
  Route 3 takes the friends out of it for good; this was seen in the game. Nothing else can be
  missed, as far as the scripts show: Trainers and item balls of the groups stay, and a Legendary
  Pokémon or Snorlax that was beaten comes back after a win at the League.
- Some things go by the clock of the console: the glowing Mega Stones (69, from 8 to 9 pm, after
  the scene at the sundial in Anistar City; one is inside the Gym of Cyllage City) and the jobs at
  the hotel (50, each once a day).
- A group counts battles. Two Trainers who fight as a pair are one.

Where a description does not say enough:

| Id | |
| --- | --- |
| 39 | Two balls need Strength and one Surf |
| 46, 64 | Some Trainers stand on or behind water. A Sky Battle needs a Pokémon that flies or floats |
| 49 | There are two office buildings on that street. It is the one with the Fighting Dojo on the third floor |
| 51 | Three Double Battles in a row for 3,000. It can be tried again, each time for the price of the meal |
| 53 | Two tricks are known from the start. The others: one from a skater on North Boulevard, two in the skaters' café, all in Lumiose City |
| 54 | Take the Old Rod when it is offered: the flag is set by the first talk, even if you say no |
| 67 | The four flags stay set until the next challenge starts. With a save from after the League, start a challenge, save, and start the game again |
| 72 | The Pokémon has to be met in the grass several times first; how often was not read. Finding it counts, catching it does not |

## Where the save is while the game runs

The save is in the heap at a fixed place. Each block of the save file is an object of its own
there, in the order of the file, so an offset from PKHeX is good inside a block.

| Block | Start on 1.0 | What the draft reads | Confidence |
| --- | --- | --- | --- |
| MyStatus | `0x08C79C2C` | trainer ID and secret ID `+0x00` (32 bits), game number `+0x04` (Y is 25) | Seen in the game: the ID is the one on the trainer card |
| Misc | `0x08C6A694` | money `+0x08` (32 bits), badges `+0x0C` (8 bits) | Seen in the game: money as on the trainer card, one bit for each Badge |
| EventWork | `0x08C7A3C8` | story steps, 16 bits each, step `n` at `+2n`; flags from `+0x2F0`, flag `n` is byte `n / 8`, bit `n % 8` | Seen in the game: every change was as the lists say |
| Records | `0x08C82A94` | 32 bits each, record `n` at `+4n`, up to 99 | Seen in the game: battles, saves and catches. Record 7 goes up when the Ball closes, not at saving |

X and Y share these addresses in every source that has both. The blocks were measured on X; the
trainer block was also read on a US cartridge of Y (`CTR-P-EK2A`), and the boxes, which come
after all of these, were seen at the matching address on Y 1.0.

**Other versions.** On 1.5 everything is `0x10` further on: the cheat file for Y has the same
codes once for 1.0 and once for 1.5, exactly that far apart. For 1.1 to 1.4 no source was found.
On a version other than 1.0 the game number is not where the set looks for it, so the set is
expected to stay silent.

## What the draft uses

Flag `n` is bit `n % 8` of the byte at `0x08C7A6B8 + n / 8`, step `n` is at `0x08C7A3C8 + 2n`,
record `n` at `0x08C82A94 + 4n`. The rows are in the order of the game, as in the draft; ids 23 and
up were added later. "Lists" means that FlagsEditorEX, and mostly PKHeX as well, says what the number
stands for. "Scripts" means that the list gives no more than the game's own name for it, and that
the script which sets it was read.

| Id | Title | Reads | Meaning from |
| --- | --- | --- | --- |
| 1 | Page One | flag 2642 | lists; seen |
| 23 | Opening Match | step 116 gets to 3 | lists |
| 2 | On the House | flag 164 | lists; seen |
| 3 | Lesson Learned | step 117 gets to 2 | lists; seen |
| 4 | One to Spare | flag 215 | lists; seen |
| 5 | Wheels on Your Feet | flag 2645 | lists; seen |
| 6 | Bird in the Hand | flag 426 | lists; seen |
| 24 | Window Shopping | flag 370 | lists |
| 25 | Fresh Grass, Fresh Faces | all of flags 1743, 1776, 1777, 1785 to 1787, 1789, 1790, 1792, 1793, 1795, 1797, 1799, 1801 | lists |
| 7 to 14 | First to Eighth Badge | how many bits of Misc `+0x0C` are set | PKHeX; 7 seen |
| 18 | Good Start | record 7 gets to 10 | PKHeX |
| 27 | Bright Lights | step 153 gets to 2 | lists |
| 16 | One More Partner | flag 319 | lists |
| 28 | On Camera | step 198 gets to 1 | lists |
| 29 | Shake on It | step 211 gets to 1 | scripts |
| 31 | The Man Behind the Boxes | flag 2666 | lists |
| 32 | Lost in the Hedges | step 126 gets to 5 | lists |
| 75 | Royal Leftovers | all of flags 1369, 1486 to 1488, 1495, 1496, 1511 | lists |
| 30 | Mind the Skaters | all of flags 1781, 1782, 1796, 1798, 1800, 1807, 1808, 1810 to 1812, 1825, 1828, 1904, 1905, 2199, 2200, 2343 | lists |
| 33 | Smile, Please | flag 391 | lists |
| 34 | Off the Path | all of flags 1314 to 1334 | lists |
| 35 | A Handle to Your Name | flag 252 | scripts |
| 17 | Heavy Sleeper | flag 321 | lists |
| 36 | Tourist Season | all of flags 1783, 1784, 1809, 1817 to 1820, 1826, 1827, 1829 to 1832, 1835 | lists |
| 37 | Pick Your Past | step 136 gets to 5 | lists |
| 15 | Two Wheels | step 138 gets to 1 | lists |
| 38 | From Heart to Steel | flag 191 | lists |
| 40 | A Taste of Things to Come | step 159 gets to 4 | lists |
| 41 | Neighborly Rivalry | step 158 gets to 7 | lists |
| 39 | Between Cliff and Shore | all of flags 1335 to 1350, 1484, 1509, 1510 | lists |
| 42 | It Chose You | flag 300 | lists |
| 43 | Walls That Look Back | all of flags 1767, 1821, 1822, 1853 to 1856, 1880 to 1885, 1893, 1902, 1903, 2224 | lists |
| 44 | Reflected Glory | all of flags 1351 to 1365 | lists |
| 45 | Room for One More | step 204 gets to 2 | lists |
| 46 | Fair-Weather Fighters | all of flags 1741, 1836 to 1842, 1844, 1888 to 1892, 2220 to 2223, 2264 | lists |
| 47 | Sand and Seaweed | all of flags 1366 to 1368, 1370 to 1381, 1505 | lists |
| 48 | Power Back On | step 145 gets to 3 | lists |
| 19 | Steady Hand | record 7 gets to 50 | PKHeX |
| 49 | A Chill on the Second Floor | step 228 gets to 1 | lists |
| 50 | Employee of the Day | step 330 gets to 1 | scripts |
| 51 | Done to a Turn | flag 487 | lists |
| 20 | Well Off | Misc `+0x08` gets to 100,000 | PKHeX, cheat codes |
| 52 | Back in Production | step 164 gets to 2 | scripts |
| 53 | Show-Off | flag 2675 | lists |
| 54 | Rod and Reel | all of flags 282, 402, 482 | scripts |
| 55 | The Long Marsh Walk | all of flags 1896 to 1898, 1900, 1901, 2102 to 2104, 2128 to 2132, 2134 to 2136, 2143, 2144, 2150, 2151, 2162, 2163, 2167 to 2171, 2288, 2289 | lists |
| 56 | Worth the Wet Socks | all of flags 1382 to 1387, 1393 to 1399, 1401 to 1410, 1500 | lists |
| 57 | Out in the Cold | step 168 gets to 3 | scripts |
| 58 | Face to Face | step 202 gets to 6 | scripts |
| 59 | Put Out the Flare | step 159 gets to 8 | scripts |
| 76 | Three in a Row | step 190 gets to 1 | scripts |
| 60 | The Long Way Round | all of flags 2093, 2097, 2101, 2107 to 2112, 2116 to 2119, 2133, 2137 to 2142, 2149, 2152 to 2156, 2159 to 2161, 2165, 2166, 2172 to 2174, 2294 to 2298 | lists |
| 61 | Sharp Exchange | flag 185 | lists |
| 62 | Three Good Reports | all of flags 150, 151, 177 | scripts |
| 26 | Under Every Bush | all of flags 1306 to 1313, 1497, 1501 to 1503 | lists |
| 77 | Cold Hands, Full Pockets | all of flags 1411 to 1427 | lists |
| 78 | Mud, Moss and Treasure | all of flags 1441 to 1455 | lists |
| 63 | Steep Climb, Stiff Company | all of flags 1805, 1806, 2096, 2100, 2146, 2148, 2164, 2267 to 2287 | lists |
| 79 | Heavy Bag, Long Hill | all of flags 1456 to 1470, 1512 | lists |
| 64 | Above It All | all of flags 1760, 1857 to 1860, 2120 to 2127, 2262 | lists |
| 65 | Dinner for Seventeen | all of flags 1313, 1352, 1364, 1375, 1379, 1400, 1404, 1409, 1421, 1436, 1445, 1449, 1454, 1456, 1477, 1489, 1494 | lists |
| 66 | Same Street, Same Summit | step 217 gets to 1 | scripts |
| 67 | Four Down | all of flags 375 to 378 | scripts |
| 21 | For the Record | flag 2640 | lists |
| 68 | Rematch by Rail | step 245 gets to 1 | scripts |
| 69 | Night Shift | all of flags 304, 306 to 315 | scripts |
| 70 | The Last File | flag 201 | scripts |
| 71 | Deep Below | flag 210 | lists |
| 80 | Lights Out, Lamp On | all of flags 1428 to 1440, 1506, 1507 | lists |
| 22 | Nobody Else Made It This Far | flag 211 | lists |
| 72 | Gone to Ground | step 230 gets to 1 | lists |
| 73 | Among Friends | all of flags 190, 320 | lists |
| 74 | Top of the Class | flag 154 | scripts |

The lists were compared with the scripts and the map data of the game:

- Step 211 (29) is only ever set to 1; the list names 2.
- 18 item balls lie one route before the one in the list: 1421 to 1423 on Route 17, 1424 to 1427 on
  Route 18, 1441 to 1446 on Route 19, 1447 to 1451 on Route 20. The generator has the right places.
- Flag 305 is set by nothing, so the glowing Mega Stones (69) are eleven.
- None of the flags used is set by the script of a new game.

Badges are counted and not looked at one by one. The game does the same: with any n bits set, the
trainer card lights the first n.

## Left out

- **The Trainers of the Gyms.** When a Leader is beaten, the game marks all Trainers of that Gym as
  beaten, so a group would unlock by itself.
- Team Flare's people, who leave with the story, and item balls in places that may close with it: the
  Poké Ball Factory, the Lysandre Labs, Geosenge Town.
- Item balls in the other towns, and the 151 hidden items: nothing shows the player where they are.
- The highest rank of the Battle Chateau (hundreds of battles), long streaks in the Battle Maison
  (771), the other restaurants (the same again for more money).
- What needs other people or an event: Friend Safari, gifts by event, a full Pokédex.
- The Lucario that stands on the tower (949): a flag of somebody standing there. The gift has its own,
  300 (42). Flags of people go back and forth, as was seen in the game.
- The last battle with the man behind flag 2342: no script sets that flag.

## Loading a save is not an event

Every achievement has two conditions: `trigger` for the moment itself, which the player is told of,
and `past` for a save that is past it already, which is credited without a word. This section is
about the trigger, and the next one about `past`.

Every trigger is a guard and a change, made by `Save` in `tools/games/common.py`; the example
there explains each part. The guard wants the game number, and a trainer ID that is not 0 and
has been the same for 120 frames. What was tried on made-up memory before settling on it:

| A save past the Pokédex is loaded | only "0, then 1" | and the guard | and money unchanged | and reset when money and badges jump | **guard, and shut once seen set** |
| --- | --- | --- | --- | --- | --- |
| All at once | unlocks | | | | |
| Trainer ID first, the rest 60 frames later | unlocks | | | | |
| Trainer ID first, the rest 200 frames later | unlocks | unlocks | | | **unlocks** |
| Again after a soft reset that clears everything | unlocks | | | | |
| Again after one that leaves the trainer ID | unlocks | unlocks | | | |
| The same, money back a few frames before the flags | unlocks | unlocks | unlocks | unlocks | |
| Again after one that clears only the flags | unlocks | unlocks | unlocks | unlocks | |
| One that leaves the trainer ID, 60 frames after loading | unlocks | unlocks | | | **unlocks** |
| *A real event on the frame on which money changes* | *unlocks* | *unlocks* | ***missed*** | *unlocks* | *unlocks* |
| *A real event one second after a save or savestate was loaded* | *unlocks* | ***missed*** | ***missed*** | ***missed*** | ***missed*** |

The last column is what the drafts use. It needs no other value of the save and leaves two gaps:
a trainer ID that is there two seconds before the rest, and a soft reset within two seconds of
loading. This game was seen to do neither: a save comes with trainer ID, money and flags together, a
soft reset sets the trainer ID to 0, and in a new game the flags come about one second after the ID.
Savestates in Peel unlocked nothing either.

It has a price as well:

- **An event in the first 120 frames, two seconds, comes without a notice**: it looks like a save
  that was past it all along, and is credited as one. The frames
  are counted from the moment a save is loaded, and again each time the engine starts over, which
  it does when a savestate is loaded and when the memory could not be read for a frame.
- After the player has reset the progress nothing is credited any more, and a save that is past
  something can not earn it: the list shows it as locked, with no progress. A save from before it, or
  a new game, can.

## What a save is past already

`past` is the same guard and the state alone: the flag is set, the step or the number is at its
target or beyond. Whoever gets such a save from somebody else gets its achievements too; that is the
price. Two things would make it wrong:

- **Something that is at its target in a new game.** It would be credited after two seconds. So new
  games of Y, Alpha Sapphire and Ultra Moon were looked at change by change, and saves from different
  points of them. In the two games here only what had been done was true, from the minute it was done.
  In Ultra Moon one stamp was true before the game began, and is not in the set any more.
- **Something that can go back.** Money that was spent, or an Egg that was taken, is not credited.
  It can still be earned.

## Live checks still open

Done on 2027-01-01 and 02: the addresses, ids 1 to 7, a new game, loading a save, a soft reset and
savestates.

1. Go on from the first Badge and watch each id. The first ones to come: a clothes shop (24, perhaps
   not if you walk straight out again), the Trainers up to Route 22 (25), 10 catches (18).
2. Make a PR video (28) and read the sign of a photo spot (33). Nobody has tried either in an
   emulator. If a photo can be stored, flag 2665 would be the nicer one for 33.
3. Finish a meal at Restaurant Le Nah (51): how the game counts a turn was only read.
4. The Hall of Fame (21): whether flag 2640 is set before or after the ending.
5. The glowing Mega Stones (69) with the emulator's clock at 8 pm.
6. Master Rank (74): how the rank is worked out is not known, so 25 points is an estimate.
7. Load a save that is far along, unlocks deleted. What it is past has to be credited without a notice,
   and nothing else.
8. Groups of item balls: where a move is needed was read from the map data, not walked.

If something does not unlock, think of the two seconds first. Was it right after a savestate was
loaded, or after `bench.py watch` had said that the game is gone? Then it was credited without a
notice, and the bench says "the save is past".

## Sources

Addresses are facts taken from these projects, with thanks. No code and no list was copied; the
titles and descriptions are our own.

Addresses in memory:

- Pokeflower, block starts measured in running games: <https://github.com/gamecorner-033/Pokeflower/blob/b315548ee280d35e50856394be77cf96a9350e34/app/src/main/kotlin/com/pokedaisy/app/n3ds/Gen6Reader.kt>, <https://github.com/gamecorner-033/Pokeflower/blob/b315548ee280d35e50856394be77cf96a9350e34/docs/3DS_GAMES_PLAN.md>
- souldew, boxes seen on Y 1.0: <https://github.com/souldewapp/souldew/blob/e125be97ec5aafc0ef80ec625f6b1e57533fc433/shared/data/addresses.json>
- PokemonGen1to7OBSTracker, trainer ID and badges: <https://github.com/agent0816/PokemonGen1to7OBSTracker>
- Multi-PokemonFramework, badges and the Pokédex flag on 1.5: <https://github.com/semaj14/Multi-PokemonFramework/blob/main/Sources/Folders/Trainer.cpp>
- Cheat codes, labelled 1.0 and 1.5: <https://github.com/JourneyOver/CTRPF-AR-CHEAT-CODES>, <https://github.com/FlagBrew/Sharkive/blob/master/3ds/0004000000055E00.txt>
- PKMN-NTR, addresses without a version that fit 1.5: <https://github.com/drgoku282/PKMN-NTR/blob/master/PKMN-NTR/Helpers/LookupTable.cs>
- Gen6CTRPluginFramework, records it writes, without a version; the addresses fit 1.5 here and 1.4 on Alpha Sapphire: <https://github.com/biometrix76/Gen6CTRPluginFramework/blob/25ca82746c23ad194c772a2b3266bf5042e3a370/Sources/Codes.cpp>

Layout inside the blocks, and what the numbers mean:

- PKHeX, blocks of generation 6: <https://github.com/kwsch/PKHeX/tree/1ebc61220682f422ddb9721efef1c8098b065778/PKHeX.Core/Saves/Substructures/Gen6>
- PKHeX, described flags and steps: <https://github.com/kwsch/PKHeX/tree/1ebc61220682f422ddb9721efef1c8098b065778/PKHeX.Core/Resources/text/script/gen6>
- PKHeX, records: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Substructures/Records.cs>
- PKHeX, how the blocks of the file lie in memory (removed since): <https://github.com/kwsch/PKHeX/blob/c768124591ac4c74322b0e3aebd1549d717a4461/Misc/ram2sav.cs>
- FlagsEditorEX plugin, flags with the game's own names: <https://github.com/fattard/FlagsEditorEXPlugin/blob/main/flagslist/flags_gen6xy_en.txt>
- The scripts, map data and trade table in our own copy of the game, read only. Nothing from it is in
  this repository
