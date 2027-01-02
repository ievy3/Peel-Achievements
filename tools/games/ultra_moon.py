#!/usr/bin/env python3
"""Writes the draft set for Pokémon Ultra Moon.

Usage: ultra_moon.py [OUT_FILE]   (defaults to drafts/00040000001B5100.json)

It was made for a cartridge with no update (version 1.0). The sources give the same addresses for
1.1 and 1.2.

The triggers repeat themselves, so they are made here from the addresses that
docs/games/ultra-moon.md explains. Change one here, run this, and raise REVISION. The Korean and
Chinese texts are in texts/ultra-moon.json.

Up to revision 3 the start of the save was followed through pointers, as the v1.0 cheat codes
for money do: [[[[0x0066F3DC] + 0x1C] + 0x24] + 0x04]. Should BASE turn out to move, that is how
to go back: make BASE 0 and put "I:0xX0066f3dc_I:0xX0000001c_I:0xX00000024_I:0xX00000004_" in
front of every read in every condition, those of the guard included.
"""

import sys
from pathlib import Path

from common import ROOT, Save, bit, bits_set, make_set, u8, u16, u32, write_set

TITLE_ID = "00040000001B5100"
REVISION = 8

BASE = 0x33011928           # where the save starts in memory
MY_ITEM, MY_STATUS, EVENT_WORK = BASE + 0x000C, BASE + 0x0EF0, BASE + 0x15DC
MISC, BOX_LAYOUT, NURSERY = BASE + 0x38E4, BASE + 0x3B9C, BASE + 0x696E8
FLAGS = EVENT_WORK + 0x7D0  # after 1000 16-bit values, the story steps
CAUGHT = BASE + 0x23E0 + 0x88   # in ZukanData: species s is bit s - 1, in 101 bytes

ULTRA_MOON = 33             # MyStatus + 0x04 says which game the save is of
SAVE = Save.numbered(MY_STATUS, f"{u8(MY_STATUS + 0x04)}={ULTRA_MOON}")

# Trainer Passport: stamp n is bit n + 4 of the 32 bits at Misc + 0x08. These are 1 to 14. Stamp 0,
# "Official Pokémon Trainer", is there before a new game begins. It was id 3; do not give that
# number to anything else.
STAMPS = (
    ("Melemele Trial Completion", 10), ("Akala Trial Completion", 10),
    ("Ula'ula Trial Completion", 10), ("Poni Trial Completion", 10), ("Island Challenge Completion", 25),
    ("Melemele Pokédex Completion", 25), ("Akala Pokédex Completion", 25), ("Ula'ula Pokédex Completion", 25),
    ("Poni Pokédex Completion", 25), ("Alola Pokédex Completion", 50), ("50 Consecutive Single Battle Wins", 25),
    ("50 Consecutive Double Battle Wins", 25), ("50 Consecutive Multi Battle Wins", 25), ("Poké Finder Pro", 10),
)
# The flags 4121 to 4125 are named after the other types, but no script of the game sets them.
TRIALS = (
    ("Nothing Fancy", "Normal", 4120), ("Against the Current", "Water", 132), ("Tall Grass", "Grass", 133),
    ("Hot Ground", "Fire", 134), ("High Voltage", "Electric", 135), ("Lights Out", "Ghost", 136),
)
# Groups: every item ball, or every Trainer, that the game puts in the places the description names.
BALLS_MELEMELE = (2525, 2527, 2528, 2529, 2530, 2531, 2533, 2554, 2555, 2556, 2595, 2596, 2597, 2666, 2789, 2790, 2791)
BALLS_AKALA = (2618, 2619, 2620, 2622, 2623, 2624, 2625, 2626, 2627, 2631, 2632, 2633, 2650, 2663, 2664, 2797)
BALLS_ULAULA = (2710, 2711, 2714, 2806, 2807, 2808, 2809, 2811, 2812, 2813, 2814, 2815, 2834, 2840, 2841, 2916)
BALLS_PONI = (2735, 2736, 2737, 2753, 2756, 2757, 2758, 2760, 2761, 2762, 2763, 2767, 2769, 2771, 2773, 2774, 2775,
              2882, 2883, 2906, 2922, 2923)
PLATES = range(2842, 2851)
TRAINERS_ROUTE_1 = (1, 25, 26, 28, 459)
TRAINERS_ROUTES_7_8 = (70, 71, 72, 73, 99, 100, 101, 105, 170, 171, 331, 332)
TRAINERS_CANYON = (261, 262, 264, 265, 274, 275, 283, 289, 297, 301, 302, 305, 306, 308, 309, 632)
TRAINERS_LANAKILA = (612, 613, 614, 615, 617, 618, 619, 620, 621, 622, 624, 625, 626, 627, 628)
# Legendary Pokémon caught in Ultra Space, without those that only Ultra Sun has.
LEGENDARIES = (4261, 4262, 4263, 4265, 4266, 4267, 4269, 4271, 4272, 4273, 4274, 4275, 4276, 4278, 4280, 4281, 4282,
               4283, 4285, 4286, 4287, 4289, 4290, 4420, 4421, 4422, 4423, 4425)
Z_CRYSTALS, TMS = (0xD70, 35), (0x9C4, 108)           # pouch in MyItem, slots
MONEY, BP, BOXES = u32(MISC + 0x04), u32(MISC + 0x11C), u8(BOX_LAYOUT + 0x5E1)


def gets(read):
    return SAVE.event(read)


def flags(*numbers, target=None, progress=None):
    """All of these flags, or `target` of them, are set."""
    target = target or len(numbers)
    return SAVE.event(*(bit(FLAGS, number) for number in numbers), target=target,
                      progress=target > 1 if progress is None else progress)


def trainers(*numbers):
    """All of these Trainers, by the game's own numbers for them, are beaten."""
    return flags(*(3036 + number for number in numbers))


def step(number, value, progress=False):
    """Story step `number` gets to `value` or past it."""
    return SAVE.event(u16(EVENT_WORK + 2 * number), target=value, progress=progress)


def species(target):
    return SAVE.event(*(bits_set(CAUGHT + offset) for offset in range(101)), target=target, progress=True)


def reach(value, target):
    return SAVE.event(value, target=target, progress=True)


def count(pouch, slots, target):
    """At least `target` slots of a pouch whose items are held once at most hold one.

    Bit 10 of a slot is the lowest bit of how many there are. Every slot is looked at, so it
    does not matter where in the pouch the game puts an item.
    """
    reads = [bit(MY_ITEM + pouch + 4 * slot, 10) for slot in range(slots)]
    return SAVE.event(*reads, target=target, progress=True)


def rows():
    yield 1, "Z-Power", "Become able to use Z-Moves.", 5, gets(bit(MY_STATUS + 0x78, 1))
    yield 2, "Beyond Evolution", "Become able to use Mega Evolution.", 10, gets(bit(MY_STATUS + 0x78, 0))
    for number, (name, points) in enumerate(STAMPS, 1):
        yield (3 + number, name, f'Get the "{name}" stamp in your Trainer Passport.', points,
               gets(bit(MISC + 0x08, number + 4)))
    yield 18, "Pocket Money", "Reach 100,000 Poké Dollars.", 5, reach(MONEY, 100000)
    yield 19, "Millionaire", "Reach 1,000,000 Poké Dollars.", 10, reach(MONEY, 1000000)
    yield 20, "Battle Points", "Reach 100 BP.", 10, reach(BP, 100)
    yield 21, "First Crystal", "Get your first Z-Crystal.", 5, count(*Z_CRYSTALS, 1)
    yield 22, "Crystal Collector", "Get your 10th different Z-Crystal.", 10, count(*Z_CRYSTALS, 10)
    yield 23, "Eighteen Crystals", "Get your 18th different Z-Crystal.", 10, count(*Z_CRYSTALS, 18)
    yield 24, "Crystal Hoard", "Get your 25th different Z-Crystal.", 25, count(*Z_CRYSTALS, 25)
    yield 25, "Technical", "Get your 25th different TM.", 5, count(*TMS, 25)
    yield 26, "Well Taught", "Get your 50th different TM.", 10, count(*TMS, 50)
    yield 27, "Every Move", "Get the last of the 100 TMs.", 25, count(*TMS, 100)
    # 28, 29 (Festival Plaza rank) and 32 (Mantine Surf) are left out until what the game
    # does is known; see docs/games/ultra-moon.md. Do not give their numbers to anything else.
    yield 30, "More Room", "Get 16 Boxes in the PC.", 5, reach(BOXES, 16)
    yield 31, "All the Room", "Get all 32 Boxes in the PC.", 10, reach(BOXES, 32)
    yield (33, "An Egg!", "Leave two Pokémon at the Pokémon Nursery until they have an Egg.", 3,
           gets(u8(NURSERY + 0x1D8)))
    yield 34, "Rich", "Reach 9,999,999 Poké Dollars.", 25, reach(MONEY, 9999999)
    yield 35, "Battle Veteran", "Reach 1,000 BP.", 25, reach(BP, 1000)
    yield 36, "Page One", "Receive the Pokédex.", 1, gets(bit(FLAGS, 4061))
    yield 37, "For the Record", "Become Champion of Alola.", 25, gets(bit(FLAGS, 4060))
    for number, (name, kind, flag) in enumerate(TRIALS):
        yield 38 + number, name, f"Clear the {kind}-type trial.", 5, flags(flag)
    # 44 was flag 4126, which is named after the wrong trial. Do not give its number to anything else.
    for number, word in enumerate(("first", "second", "third", "fourth")):
        yield (45 + number, f"{word.capitalize()} Kahuna", f"Win your {word} grand trial.",
               5 if number < 2 else 10, gets(bit(FLAGS, 139 + number)))

    yield (49, "Neighbors Who Battle", "Beat Jimmy, Oliver and Audrey on Route 1, and Madison and Kevin in the Hau'oli "
           "Outskirts.", 3, trainers(*TRAINERS_ROUTE_1))
    yield (50, "Home Turf Sweep", "Pick up all 17 item balls on Route 1, in the Hau'oli Outskirts, at the Trainers' "
           "School and in Hau'oli City.", 5, flags(*BALLS_MELEMELE))
    yield 51, "Hold That Pose", "See the introduction at the Alola Photo Club to its end.", 2, flags(4458)
    yield 52, "Next Island Over", "Reach Heahea City on Akala Island.", 2, flags(4179)
    yield (53, "Country Walk", "Pick up all 16 item balls on Routes 4, 5 and 6, in Paniola Town and on Paniola Ranch.",
           5, flags(*BALLS_AKALA))
    yield 54, "Steady Hand", "Register your 50th species as caught in the Pokédex.", 5, species(50)
    yield (55, "Last in Line", "Beat the Trainer who waits until all others there have lost: on Route 3, on Route 5 and "
           "on Route 8.", 5, flags(412, 419, 413))
    # Nobody can find the plates before flag 141: until then all nine count as found.
    yield (56, "Set the Table", "After the third grand trial, find the nine plates hidden in Hau'oli City, its "
           "Outskirts, the Trainers' School and Hau'oli Cemetery.", 5, flags(141, *PLATES, progress=False))
    yield (57, "Bigger Than Usual", "Collect 20 Totem Stickers and receive your first totem-sized Pokémon for them on "
           "Heahea Beach.", 5, step(867, 1))
    yield 58, "Far From Home", "Reach Malie City on Ula'ula Island.", 2, flags(4193)
    yield 59, "Full Marks", "Answer all five questions of the quiz in Pikachu Valley correctly.", 2, flags(640)
    yield (60, "Public Nuisance", "Beat the wild Bewear in Hau'oli City's Shopping District and the wild Frillish on "
           "Route 14.", 3, flags(547, 607))
    yield 61, "Bad Neighborhood", "Reach Po Town.", 3, flags(4259)
    yield (62, "House Search", "Pick up all 16 item balls in Ula'ula Meadow, on Route 17, in Po Town and in the Shady "
           "House.", 5, flags(*BALLS_ULAULA))
    yield 63, "Houses That Float", "Reach Seafolk Village on Poni Island.", 3, flags(4333)
    yield (64, "Around Every Bend", "Pick up all 22 item balls in the Poni Wilds and on Poni Beach, on Ancient Poni Path "
           "and Poni Breaker Coast, and in Vast Poni Canyon.", 10, flags(*BALLS_PONI))
    yield 65, "No Road Signs", "Take your first ride through Ultra Space.", 5, flags(216)
    yield (66, "Petal by Petal", "On Mina's trial, win a petal each from Ilima, Kiawe, Sophocles and Nanu.", 5,
           flags(198, 200, 202, 203))
    yield (67, "Uninvited Guests", "After becoming Champion, see the new trouble at Aether Paradise through to its end.",
           25, flags(4520))
    yield (68, "Meet the Makers", "After becoming Champion, beat Morimoto in the GAME FREAK office in Heahea City and "
           "receive the Oval Charm.", 5, flags(275))
    yield (69, "School After Dark", "At night, solve all seven mysteries of the haunted Trainers' School.", 5,
           step(783, 2))
    yield (70, "Five Wrong Faces", "On Route 9 and in Konikoni City, beat or catch the five Ditto that pose as people.",
           5, step(769, 9))
    yield (71, "Pikachu on a Board", "Take first place at all four Mantine Surf beaches and receive the Pikachu that can "
           "surf in Heahea City.", 10, flags(518))
    yield (72, "Open Arms", "Receive five gifts from people: an Eevee Egg, a Porygon, an Aerodactyl, a Type: Null and a "
           "Poipole.", 10, flags(269, 443, 493, 504, 654))
    yield (73, "Fair Trades", "Make the trades offered on Routes 2, 5 and 8, on Royal Avenue, in Tapu Village, in Seafolk "
           "Village and on Poni Gauntlet.", 10, flags(*range(168, 175)))
    yield (74, "Nobody Left Standing", "Beat the Trainer who waits until all others there have lost: on Route 12, Mount "
           "Hokulani, Ula'ula Meadow, the Poni Wilds and the Poni Plains.", 10, flags(415, 408, 416, 417, 407))
    yield (75, "Eight of a Kind", "After becoming Champion, talk to the megamart clerk on Royal Avenue and beat the eight "
           "Trainers who each use a different evolution of Eevee.", 10, flags(*range(444, 452)))
    yield (76, "Not From Around Here", "Catch your first legendary Pokémon in Ultra Space.", 5,
           flags(*LEGENDARIES, target=1))
    # Caught is step 5, 3, 3 and 5. Beaten and not caught is one less, so only all four make 16.
    yield (77, "Four Guardians", "Catch Tapu Koko, Tapu Lele, Tapu Bulu and Tapu Fini.", 10,
           SAVE.event(*(u16(EVENT_WORK + 2 * number) for number in (432, 433, 434, 404)), target=16))
    yield 78, "Quiet Watcher", "Catch Zygarde in Resolution Cave.", 5, step(755, 3)
    yield (79, "All the Giants", "Find all 100 Totem Stickers and receive the last totem-sized Pokémon for them.", 25,
           step(867, 6, progress=True))
    yield 80, "Echoes in the Canyon", "Clear the Dragon-type trial.", 5, flags(137)
    yield 81, "Last Brushstroke", "Clear the Fairy-type trial.", 5, flags(157)
    yield (82, "Call a Ride", "Get the last of the seven Pokémon that the Ride Pager can call.", 5,
           flags(*range(4074, 4081)))
    yield (83, "Surf, Then Turf", "Beat all 12 Trainers on Routes 7 and 8. The one who waits for the others to lose does "
           "not count.", 5, trainers(*TRAINERS_ROUTES_7_8))
    yield (84, "No Shortcut Through", "Beat all 16 Trainers in Vast Poni Canyon. Team Skull does not count.", 10,
           trainers(*TRAINERS_CANYON))
    yield (85, "Cold Shoulders", "Beat all 15 Trainers who stand along the way up Mount Lanakila.", 10,
           trainers(*TRAINERS_LANAKILA))
    yield 86, "Thin Air", "Reach the Pokémon League.", 5, flags(4197)
    yield 87, "An Island Someone Built", "Reach Aether Paradise.", 2, flags(4341)
    yield 88, "A Hundred Strangers", "Register your 100th species as caught in the Pokédex.", 10, species(100)
    yield (89, "Back Where It Started", "After the battle in Ultra Megalopolis, go back to the Mahalo Trail and catch the "
           "Pokémon that waits there.", 5, flags(629))
    yield 90, "Light in the Snow", "Catch the legendary Pokémon that waits on Mount Lanakila.", 5, flags(4505)
    yield (91, "Stranger Than Most", "In Ultra Space, catch Nihilego, Xurkitree, Celesteela and Guzzlord.", 10,
           flags(4500, 4501, 4502, 267))
    # Step 470 is the main story. It goes down in two side branches, but not past these two numbers.
    yield 92, "House Call", "See the rescue at Aether Paradise through to its end.", 5, step(470, 43000)
    yield (93, "Somebody Turn On the Light", "Win the battle at the top of Megalo Tower in Ultra Megalopolis.", 10,
           step(470, 58840))
    yield 94, "Four Chairs", "Beat all of the Elite Four in one run at the Pokémon League.", 5, step(56, 4)


# About the order in which a player meets them, which is how the list shows them.
ORDER = (
    36, 1, 21, 49, 50, 38, 45, 4, 51, 69,                                            # Melemele Island
    52, 53, 33, 39, 41, 40, 54, 25, 22, 83, 55, 59, 46, 5, 70, 57, 18, 30, 87,          # Akala Island
    58, 42, 43, 60, 61, 62, 47, 6, 92, 56,                                               # Ula'ula Island
    63, 82, 64, 84, 80, 93, 65, 66, 81, 89, 48, 7, 90, 85, 86, 94, 8, 37,                 # Poni Island, the League
    2, 88, 67, 68, 71, 72, 73, 74, 75, 76, 91, 77, 78, 79,                              # after the story
    17, 26, 23, 24, 27, 31, 19, 34, 20, 35, 9, 10, 11, 12, 13, 14, 15, 16,
)


def build():
    made = {row[0]: row for row in rows()}
    if sorted(made) != sorted(ORDER):
        raise ValueError(f"ORDER does not fit the rows: {sorted(set(made) ^ set(ORDER))}")
    return make_set(TITLE_ID, "Pokémon Ultra Moon", REVISION, [made[number] for number in ORDER],
                    texts="ultra-moon")


def main(arguments):
    write_set(build(), Path(arguments[0]) if arguments else ROOT / "drafts" / f"{TITLE_ID}.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
