# Pokémon Alpha Sapphire: notes for the set

Title ID `000400000011C500`, for a copy **without an update (version 1.0)**. The draft is
[`drafts/000400000011C500.json`](../../drafts/000400000011C500.json): 84 achievements, 563
points, written by `tools/games/pokemon_gen6.py`, which also writes the one for Y. What kind of
thing is in it and what it is worth follows [docs/set-design.md](../set-design.md).

**Played so far** (2027-01-02, version 1.0, a new game up to Petalburg City, in Azahar 2126.0): ids 1
to 5 unlocked, each at the right moment (3 at the end of the scene in the lab, 4 when the Poochyena
ran off). In Peel's Android build the set loads with that save, and the trainer ID is in the same
place. All other ids are read from the lists in the last section and from the scripts and the program
in the game file, and have run only on made-up memory. How the triggers work, what that costs and what
they can not tell apart is in [the notes on Pokémon
Y](pokemon-y.md#loading-a-save-is-not-an-event); it is the same here.

## Before you play

- **One playthrough is enough**, with a second win at the League for id 73. What a save is past
  already is credited without a notice.
- **Only id 38 can be missed**, Seven Closed Doors, until Norman is beaten (fifth Badge). After that the
  Trainers in his rooms do not fight any more. The doors lead back, so all seven can be done first.
  A Legendary Pokémon that was beaten instead of caught comes back after the next win at the League.
- Some things take more than one day: without the internet there is one Mirage spot a day (52), each
  counter of the Food Court takes one order a day (72), and the five Trainers at the Battle Resort (71) have
  to be beaten on the same day, because their flags go back when the date changes.
- A group counts battles. Two Trainers who fight as a pair are one.

Where a description does not say enough:

| Id | |
| --- | --- |
| 35, 37, 78 | Some balls and Trainers need the Mach Bike. The shop in Mauville City changes bikes at any time |
| 43 | The Kecleon on Route 119 needs the Acro Bike or Waterfall |
| 45, 77, 78 | A few balls need Surf; on Route 119 one needs the Acro Bike, and another that or Waterfall |
| 53, 74 | 12 of the stones are there from the start, 14 only after Primal Kyogre. Stones that people give or sell do not count |
| 54 | Whether the Dowsing Machine works under water is not known |
| 56, 57 | Only after Primal Kyogre |
| 61, 82 | Meteor Falls needs Waterfall |
| 72 | Only after the Delta Episode |
| 23 | The Pokémon is Deoxys |
| 75 | At least 13 can be caught with this version alone, Deoxys of 23 among them. Some want company: Raikou, Entei and Suicune want Lugia in the party, Thundurus a Castform, Regigigas the three giants |

## Where the save is while the game runs

| Block | Start on 1.0 | What the draft reads | Confidence |
| --- | --- | --- | --- |
| MyStatus | `0x08C7D350` | trainer ID and secret ID `+0x00` (32 bits), game number `+0x04` (Alpha Sapphire is 26) | Seen in the game: 26 before a game starts, the ID right after the name |
| Misc | `0x08C6DDC8` | money `+0x08` (32 bits), badges `+0x0C` (8 bits) | Money seen in the game: 3,000 at the start. Good for the badges |
| EventWork | `0x08C7DAEC` | story steps, 16 bits each, step `n` at `+2n`; flags from `+0x2F0` | Seen in the game: flags and steps were as the lists say |
| Records | `0x08C87280` | records 0 to 99, 32 bits each, at `+4n`; 100 to 199, 16 bits each, at `+0x190 + 2(n - 100)` | Good: worked out from the blocks before it, cheat codes and a plugin agree on 1.4, and record 1 went up at saving. Those of 16 bits are open |

The blocks were measured on Omega Ruby, which has the same addresses in every source that has
both games. The trainer block was also read on a US cartridge of Alpha Sapphire (`CTR-P-ECLA`).
The source calls its cartridges "Rev 2"; that they are 1.0 in the sense meant here follows from
the cheat code labelled 1.0, which has money at the same address.

**Other versions.** On 1.4 everything is `0x3FF0` further on. For 1.1 to 1.3 no source was found;
one code for money without a label, `0x08C71DB0`, fits neither 1.0 nor 1.4. On a version other
than 1.0 the set is expected to stay silent, because the game number is not where it looks.

## What the draft uses

Flag `n` is bit `n % 8` of the byte at `0x08C7DDDC + n / 8`, step `n` is at `0x08C7DAEC + 2n`. The
rows are in the order of the game, as in the draft; ids 24 and up were added later. "Lists" means that
FlagsEditorEX, and mostly PKHeX as well, says what the number stands for. "Scripts" means that the list
does not say it for every number, and that the script which sets it was read. "Program" means that the
place in the program that counts the record was found.

| Id | Title | Reads | Meaning from |
| --- | --- | --- | --- |
| 1 | Help! | step 118 gets to 3 | lists; seen |
| 2 | Next Town Over | flag 2759 | lists; seen |
| 3 | Page One | flag 2722 | scripts; seen |
| 4 | A Tail in the Grass | step 118 gets to 6 | lists; seen |
| 5 | Family Visit | flag 2765 | lists; seen |
| 6 | Built of Stone | flag 2768 | lists |
| 7 to 14 | First to Eighth Badge | how many bits of Misc `+0x0C` are set | PKHeX |
| 15 | Wide Awake | flag 166 | lists |
| 16 | Good Start | record 7 gets to 10 | PKHeX |
| 24 | Six Bottles to Carry | flag 178 | scripts |
| 19 | Under the Lights | step 215 gets to 7 | lists |
| 25 | Wardrobe Included | step 217 gets to 2 | lists |
| 26 | Two Wheels | record 3 gets to 1 | PKHeX, program |
| 27 | Behind the First Curtain | step 196 gets to 2 | lists |
| 28 | Around the Block | all of flags 1747 to 1754, 1756, 1757, 2015, 2041, 2042, 2379, 2380, 2384 | lists |
| 29 | Four Against One | all of flags 1816, 2318, 2381, 2382 | scripts |
| 30 | Bells and Schoolbags | all of flags 1758, 1759, 1763 to 1765, 1789, 1790, 1793, 1794, 1814, 1829, 1866, 2013, 2014, 2045, 2046, 2232, 2305, 2325, 2390, 2454, 2455 | lists |
| 31 | Nobody Will Find You Here | flag 2753 | scripts |
| 32 | Live From the Roadside | flag 297 | scripts |
| 33 | Enough for a Flute | step 60 gets to 250 | scripts |
| 34 | Ash on Your Shoes | flag 2814 | lists |
| 76 | Heat on the Summit | step 150 gets to 3 | scripts |
| 35 | Stone Pockets | all of flags 1344 to 1348, 1402 to 1408, 1492 | lists |
| 36 | A Few Million Years Later | record 118 gets to 1 | PKHeX, program |
| 37 | Hot Sand, Steep Path | all of flags 1817 to 1820, 2019 to 2021, 2048 to 2052, 2105, 2313 to 2317, 2461, 2462, 2506, 2509, 2530 | lists |
| 38 | Seven Closed Doors | all of flags 157 to 163 | lists |
| 39 | Salt in Your Hair | 30 of the 41 flags 1766 to 1773, 1776 to 1788, 1903, 1948, 1949, 2099 to 2101, 2255, 2290, 2304, 2335, 2373, 2456, 2460, 2479, 2492, 2529, 2538, 2546, 2554, 2555 | scripts |
| 77 | Back Where It Began | all of flags 1306, 1307, 1310 to 1317 | lists |
| 78 | Sand, Ash and Embers | all of flags 1327 to 1335, 1360, 1409, 1410, 1412 to 1415, 1515 to 1517 | lists |
| 79 | One Button, Far Below | step 242 gets to 2 | scripts |
| 40 | Cornered No More | step 168 gets to 1 | lists |
| 41 | Forecast: Clear | flag 119 | lists |
| 42 | Dizzy for a Kitten | flag 167 | lists |
| 43 | Not Just Thin Air | all of flags 504, 506, 508 | lists |
| 44 | Every Kind of Rain | all of flags 1840, 1842 to 1854, 2056 to 2058, 2107, 2291, 2356, 2471, 2539 | lists |
| 45 | Found in the Wet Grass | all of flags 1352 to 1358, 1362 to 1369, 1428 | lists |
| 46 | Long Way to the Summit | all of flags 1859, 1860, 1863 to 1865, 1929, 1931, 1959, 2016, 2059, 2061, 2063 to 2067, 2070 to 2073, 2092, 2320, 2321, 2324, 2332, 2333, 2357, 2358, 2385, 2463, 2508, 2514 to 2516, 2521, 2531, 2532, 2540, 2541 | lists |
| 80 | Incense and Old Paths | all of flags 1370 to 1374, 1453 to 1459 | lists |
| 47 | Through Their Front Door | flag 2983 | lists |
| 48 | Patience in Three Sizes | all of flags 105, 118, 194 | scripts |
| 49 | From Garden to Reef | flag 168 | lists |
| 81 | Down Where It Is Quiet | record 172 gets to 1 | PKHeX, program |
| 21 | Calm Water | flag 301 | lists |
| 50 | Wind in Your Ears | record 171 gets to 1 | PKHeX, program |
| 17 | Steady Hand | record 7 gets to 50 | PKHeX |
| 18 | Well Off | Misc `+0x08` gets to 100,000 | PKHeX, cheat codes |
| 51 | Kept Warm by the Springs | all of flags 147, 187 | lists |
| 52 | Gone Tomorrow | 1 of the 33 flags 1475, 1476, 1485, 1493, 1494, 1498, 1500, 1502, 1520 to 1544 | lists |
| 53 | Ten Sparks | 10 of the 26 flags 320 to 333, 335 to 342, 344 to 347 | scripts |
| 54 | Sixteen on the Seabed | all of flags 1167, 1175, 1184, 1189 to 1191, 1194 to 1196, 1199 to 1201, 1204 to 1207 | lists |
| 55 | Salvage Rights | all of flags 1425 to 1427, 1429 to 1443, 1445 to 1447 | lists |
| 56 | It Was Behind You | flag 303 | lists |
| 57 | The Bell in the Wreck | flag 2910 | lists |
| 58 | Six Dots at a Time | flag 3008 | lists |
| 59 | Three Silent Giants | all of flags 2932 to 2934 | lists |
| 60 | Crowded Horizon | 50 of the 79 flags 1797, 1798, 1870 to 1881, 1883 to 1894, 1896, 1905, 1907, 1933, 1934, 1968, 2242 to 2246, 2273 to 2275, 2278 to 2282, 2284, 2285, 2371, 2457 to 2459, 2464, 2477, 2478, 2480 to 2485, 2490, 2491, 2493 to 2498, 2517 to 2519, 2547 to 2549, 2556 to 2558, 2567, 2568 | lists |
| 61 | Under the Falling Ash | all of flags 1755, 1826, 1827, 1830 to 1832, 1834 to 1839, 1869, 2012, 2054, 2106, 2319, 2331, 2372, 2374, 2469, 2503, 2507, 2526 | lists |
| 82 | High Ground, Deep Caves | all of flags 1336 to 1343, 1416 to 1419 | lists |
| 62 | Nobody Waves You Through | all of flags 2083, 2084, 2086, 2088, 2472, 2504, 2505, 2533, 2570, 2575 | lists |
| 83 | Last One Before the League | step 190 gets to 1 | scripts |
| 63 | One Last Staircase | flag 2897 | lists |
| 84 | Four Rooms, Four Battles | step 160 gets to 2 | scripts |
| 22 | For the Record | flag 2720 | lists |
| 64 | One More Partner | flag 310 | lists |
| 20 | Nothing Left to Hide | step 196 gets to 18 | lists |
| 65 | Standing Room Only | step 215 gets to 13 | lists |
| 66 | Brighter Than the Idol | step 215 gets to 19 | lists |
| 67 | Full Marks on the Test | flag 251 | scripts |
| 68 | Stairs Into the Clouds | flag 2831 | lists |
| 69 | Older Than the Tower | flag 2729 | scripts |
| 23 | Visitor From Above | flag 2938 | lists |
| 70 | Tomorrow Arrives on Time | step 205 gets to 10 | scripts |
| 71 | One Type Only | all of flags 3071 to 3075 | scripts |
| 72 | Compliments to the Kitchen | step 218 gets to 7 | lists |
| 73 | He Never Learns | flag 349 | lists |
| 74 | Every Last Spark | all of flags 320 to 333, 335 to 342, 344 to 347 | scripts |
| 75 | Ten Tall Tales | 10 of the 25 flags 2729, 2907 to 2910, 2912 to 2915, 2917 to 2923, 2925, 2927 to 2929, 2932 to 2934, 2936, 2938 | scripts |

What the scripts settled:

- 21: flag 301 is set right after the won battle against Primal Kyogre.
- 69: flag 2729 is set in the scene that follows only on the catch. The list's flag for the catch, 2937,
  is never set. Nor are 114 (the fossil, 36) and 290 to 294 (the five Trainers of 71).
- 23: flag 2938 is set wherever Deoxys is caught, in the last battle of the Delta Episode or later at the
  Sky Pillar.
- 43: the three flags have names like those of people, but the scripts set them when the scope uncovers
  the Kecleon. Losing that battle takes the flag back; it does not take the achievement back.
- 61: Collector Hector has two numbers, one for each version. 1839 is the one here, and 2055 is left out.
- 84: step 160 is set after the fourth of the Elite Four, who can not be reached without the others.

Badges are counted, so neither their bits nor the order in which the player earns them matters.

## Left out

- **The Trainers of the other seven Gyms.** When a Leader is beaten, the game marks all Trainers of that
  Gym as beaten, so a group would unlock by itself. In Petalburg City each room has a flag of its own.
- Team Aqua, the rival and the Trainers inside the Trick House: they come and go with the story or belong to
  another achievement. Item balls in Team Aqua's hideout: it is not known whether it stays open.
- Item balls of New Mauville, Shoal Cave, the Safari Zone, Victory Road and the towns, so that groups do
  not take over the set.
- Trainers of Granite Cave (2), Rusturf Tunnel (1) and Sea Mauville (4): too few for a group of their own.
- Long streaks in the Battle Maison, rematches, levels, a full Pokédex.
- What needs other people, an event or Omega Ruby. The flags of Giratina, Landorus and Kyurem are in 75,
  so that a player who has what they want gets them counted; nobody needs them.

## Live checks still open

Done on 2027-01-02: the addresses of trainer, money, flags and steps, ids 1 to 5, and that a new game
unlocks nothing by itself.

1. Go on from Petalburg City and watch each id, the first Badge (7) and the 10th catch (16) above all.
2. The records of 16 bits: that id 81 comes with the first dive, 36 with the fossil and 50 with the
   first flight. If a flight of the story counts, 50 comes earlier and is still true.
3. The ash (33): that step 60 counts single grams.
4. 69: how long after the catch the flag comes. 70: that step 205 gets to 10 at the end of the episode.
5. 75: Dialga, Giratina, Thundurus and Landorus. The program sets their flags, not a script.
6. 71: whether all five Trainers are there from the first visit, and when their flags go back.
7. Save, press L + R + Start, and load again: nothing may unlock. Then load a save that is far along,
   unlocks deleted: what it is past has to be credited without a notice, and nothing else.

When things open (51, 52, 56, 57, 67, 73) is partly from guide pages and was not seen. If something does
not unlock right after a savestate was loaded or the bench had lost the game, that is the guard and not
the address; the notes on Pokémon Y say what to do.

## Sources

Addresses are facts taken from these projects, with thanks. No code and no list was copied; the
titles and descriptions are our own.

- Pokeflower, block starts measured in running games: <https://github.com/gamecorner-033/Pokeflower/blob/b315548ee280d35e50856394be77cf96a9350e34/app/src/main/kotlin/com/pokedaisy/app/n3ds/Gen6Reader.kt>
- Cheat codes, money labelled 1.0 and 1.4: <https://github.com/FlagBrew/Sharkive/blob/master/3ds/000400000011C500.txt>, <https://github.com/JourneyOver/CTRPF-AR-CHEAT-CODES>
- Multi-PokemonFramework, badges and the Pokédex flag on 1.4: <https://github.com/semaj14/Multi-PokemonFramework/blob/main/Sources/Folders/Trainer.cpp>
- souldew, boxes seen on Omega Ruby 1.0: <https://github.com/souldewapp/souldew/blob/e125be97ec5aafc0ef80ec625f6b1e57533fc433/shared/data/addresses.json>
- PokeReader, Omega Ruby and Alpha Sapphire on 1.4: <https://github.com/zaksabeast/PokeReader>
- Gen6CTRPluginFramework, records it writes, without a version; the addresses fit 1.4: <https://github.com/biometrix76/Gen6CTRPluginFramework/blob/25ca82746c23ad194c772a2b3266bf5042e3a370/Sources/Codes.cpp>
- PKHeX, blocks of generation 6: <https://github.com/kwsch/PKHeX/tree/1ebc61220682f422ddb9721efef1c8098b065778/PKHeX.Core/Saves/Substructures/Gen6>
- PKHeX, described flags and steps: <https://github.com/kwsch/PKHeX/tree/1ebc61220682f422ddb9721efef1c8098b065778/PKHeX.Core/Resources/text/script/gen6>
- FlagsEditorEX plugin, flags with the game's own names: <https://github.com/fattard/FlagsEditorEXPlugin/blob/main/flagslist/flags_gen6oras_en.txt>
- PKHeX, records: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Substructures/Records.cs>
- The scripts, map data and program in our own copy of the game, read only. Nothing from it is in this
  repository
