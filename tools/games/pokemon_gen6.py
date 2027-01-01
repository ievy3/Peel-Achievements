#!/usr/bin/env python3
"""Writes the draft sets for Pokémon Y and Pokémon Alpha Sapphire, both version 1.0.

Usage: pokemon_gen6.py [y | alpha-sapphire] [OUT_FILE]
       (both games without arguments; OUT_FILE defaults to drafts/<TITLE_ID>.json)

Both games keep the blocks of their save in the same form, so the two sets come from here and
differ in where the blocks start and in the numbers of the flags. docs/games/pokemon-y.md and
docs/games/alpha-sapphire.md explain every address. Change one here, run this, and raise the
revision; do not edit the triggers by hand. The Korean and Chinese texts are in texts/.

The rows stand in the order in which the game can be played, so the ids are mixed. A new row
gets the next free id.

Installed updates move every address: +0x10 on Y 1.5, +0x3FF0 on Alpha Sapphire 1.4. The sets
are for a game without an update.
"""

import sys
from pathlib import Path

from common import ROOT, Save, bit, bits_set, make_set, u8, u16, u32, write_set

WORKS = 0x178               # 16-bit values at the start of EventWork; the flags follow them
LARGE_RECORDS = 100         # so many records of 32 bits, and after them those of 16 bits


class Game:
    """Where the blocks of the save start in memory, and the number the game goes by in it.

    `trainers` and `items` say which flags belong to the Trainers and item balls of a place.
    """

    def __init__(self, title_id, title, revision, number, status, misc, event_work, records,
                 trainers, items):
        self.title_id, self.title, self.revision = title_id, title, revision
        self.misc, self.event_work, self.records = misc, event_work, records
        self.places = {"trainers": trainers, "items": items}
        # The first 32 bits of MyStatus are the trainer ID and the secret ID.
        self.save = Save.numbered(status, f"{u8(status + 4)}={number}")

    def flag(self, number):
        return self.save.event(bit(self.event_work + 2 * WORKS, number))

    def flags(self, *numbers, target=None):
        """So many of these flags are set, all of them unless a target is given."""
        assert len(set(numbers)) == len(numbers), numbers
        target = target or len(numbers)
        return self.save.event(*(bit(self.event_work + 2 * WORKS, number) for number in numbers),
                               target=target, progress=target > 1)

    def trainers(self, *places, target=None):
        """A pair that fights together has one flag, so this counts battles and not people."""
        return self.flags(*(n for place in places for n in self.places["trainers"][place]), target=target)

    def items(self, *places):
        return self.flags(*(n for place in places for n in self.places["items"][place]))

    def work(self, number, value, progress=False):
        """Story step `number` gets to `value` or past it."""
        return self.save.event(u16(self.event_work + 2 * number), target=value, progress=progress)

    def record(self, number, target):
        small = number - LARGE_RECORDS
        read = u32(self.records + 4 * number) if small < 0 else u16(self.records + 4 * LARGE_RECORDS + 2 * small)
        return self.save.event(read, target=target, progress=target > 1)

    def money(self, target):
        return self.save.event(u32(self.misc + 0x08), target=target, progress=True)

    def badges(self, count):
        """Counted, not looked at one by one, so that it does not matter which bit is which badge."""
        return self.save.event(bits_set(self.misc + 0x0C), target=count, progress=count > 1)


def span(first, last):
    return range(first, last + 1)


# The flags of each place, only for places that a row asks for. Left out are Trainers who leave
# with the story (Team Flare, Team Aqua, rivals), Sky Trainers, and those of the Gyms, whom the game
# marks as beaten when their Leader is. Numbers and places are from the lists that the notes name;
# places that the list has wrong are corrected after the map data of the game.

Y_TRAINERS = {
    "Route 2": [1777],
    "Route 3": [1789, 1792, 1795, 1797],
    "Route 4": [1796, 1798, 1807, 1808, 1810, 1811, 1812, 2199, 2200],
    "Route 5": [1781, 1782, 1800, 1825, 1828, 1904, 1905, 2343],
    "Route 6": [1783, 1784, 1809, *span(1817, 1820), 1826, 1827, 1829],
    "Route 7": [1830, 1831, 1832],
    "Route 8": [1836, 1837, *span(1839, 1842), 1844, 2220, 2221],
    "Route 10": [1821, 1822, 1853, 2224],
    "Route 11": [1854, 1855, 1856],
    "Route 12": [1741, *span(1888, 1892)],
    "Route 14": [1896, 1897, 1898, 1900, 1901],
    "Route 15": [2102, 2103, 2143, 2150, *span(2168, 2171)],
    "Route 16": [2104, 2134, 2135, 2136, 2144, 2151, 2162, 2163, 2288, 2289],
    "Route 18": [2109, 2133, 2139, 2149, 2159],
    "Route 19": [2101, 2142, 2152, 2166, 2172, 2173, 2174],
    "Route 20": [*span(2294, 2298)],
    "Route 21": [2096, 2100, 2146, 2148, 2164],
    "Route 22": [1786, 1787, 1790, 1793, 1799, 1801],
    "Route 22, below the waterfall": [1805, 1806],
    "Azure Bay": [1838, 2222, 2223, 2264],
    "Connecting Cave": [1835],
    "Frost Cavern": [2093, 2097, 2107, 2108, 2112, 2119, 2137, 2138, *span(2153, 2156)],
    "Lost Hotel": [*span(2128, 2132), 2167],
    "Reflection Cave": [1767, *span(1880, 1885), 1893, 1902, 1903],
    "Santalune Forest": [1743, 1776, 1785],
    "Terminus Cave": [2110, 2111, 2116, 2117, 2118, 2140, 2141, 2160, 2161, 2165],
    "Victory Road": [*span(2267, 2287)],
}
Y_ITEMS = {
    "Route 3": [1308, 1309, 1310],
    "Route 4": [*span(1314, 1320)],
    "Route 5": [*span(1321, 1326)],
    "Route 6": [*span(1327, 1334)],
    "Route 7": [*span(1335, 1338), 1484, 1509],
    "Route 8": [*span(1340, 1344)],
    "Route 9": [*span(1345, 1348)],
    "Route 10": [*span(1351, 1354)],
    "Route 11": [1355, 1356],
    "Route 12": [1366, 1367, 1368, 1370],
    "Route 13": [*span(1376, 1381)],
    "Route 14": [*span(1382, 1387), 1500],
    "Route 15": [*span(1393, 1399), 1401],
    "Route 16": [*span(1402, 1405)],
    "Route 17": [1421, 1422, 1423],
    "Route 18": [*span(1424, 1427)],
    "Route 19": [*span(1441, 1446)],
    "Route 20": [*span(1447, 1451)],
    "Route 21": [*span(1456, 1460)],
    "Route 22": [1311, 1312, 1313, 1503],
    "Azure Bay": [*span(1371, 1375), 1505],
    "Connecting Cave": [1339],
    "Frost Cavern": [*span(1411, 1420)],
    "Glittering Cave": [1349, 1350, 1510],
    "Lost Hotel": [*span(1406, 1410)],
    "Parfum Palace": [1369, 1486, 1487, 1488, 1495, 1496, 1511],
    "Pokémon Village": [*span(1452, 1455)],
    "Reflection Cave": [*span(1357, 1365)],
    "Santalune Forest": [1306, 1307, 1497, 1501, 1502],
    "Terminus Cave": [*span(1428, 1440), 1506, 1507],
    "Victory Road": [*span(1461, 1470), 1512],
}
AS_TRAINERS = {
    "Route 102": [1747, 1748, 1750, 2041],
    "Route 103": [1751, 1752, 1753, 2384],
    "Route 104": [1754, 1756, 1757, 2015, 2379, 2380],
    "Route 105": [*span(1766, 1769), 2335, 2456],
    "Route 106": [*span(1770, 1773), 1903, 2460],
    "Route 107": [*span(1776, 1779), 2290],
    "Route 108": [*span(1780, 1783), 2546, 2554],
    "Route 109": [*span(1784, 1788), 1948, 1949, 2099, 2100, 2101, 2255, 2304, 2373, 2529, 2538, 2555],
    "Route 110": [1789, 1790, 1793, 1794, 1814, 2014, 2045, 2305, 2390, 2454, 2455],
    "Route 111": [*span(2048, 2051), 2461, 2462, 2506],
    "Route 112": [*span(1817, 1820), 2530],
    "Route 113": [1826, 1827, 2054, 2319, 2331, 2507],
    "Route 114": [1755, 1830, 1831, 1832, 1834, 2012, 2106, 2372],
    "Route 115": [*span(1835, 1839), 2526],
    "Route 116": [1758, 1759, 1763, 1764, 1765, 2013],
    "Route 117": [1829, 1866, 2046, 2232, 2325],
    "Route 118": [1840, 1842, 2056, 2057, 2058, 2107, 2539],
    "Route 119": [*span(1843, 1854), 2291, 2356, 2471],
    "Route 120": [1859, 1860, 1863, 1864, 1865, 2063, 2064, 2065, 2332, 2357, 2358, 2531, 2540],
    "Route 121": [2066, 2067, 2324, 2333, 2385],
    "Route 123": [1959, 2016, 2059, 2061, 2092, 2320, 2321, 2514, 2515, 2516, 2532, 2541],
    "Routes 124 to 134": [1797, 1798, *span(1870, 1881), *span(1883, 1894), 1896, 1905, 1907, 1933, 1934, 1968,
            *span(2242, 2246), 2273, 2274, 2275, *span(2278, 2282), 2284, 2285, 2371, 2457, 2458, 2459, 2464,
            2477, 2478, *span(2480, 2485), 2490, 2491, *span(2493, 2498), 2517, 2518, 2519, 2547, 2548, 2549,
            2556, 2557, 2558, 2567, 2568],
    "Desert": [2052, *span(2313, 2317)],
    "Jagged Pass": [2019, 2020, 2021, 2105, 2509],
    "Meteor Falls": [1869, 2374, 2469, 2503],
    "Mt. Pyre": [1929, 1931, *span(2070, 2073), 2463, 2508, 2521],
    "Petalburg Woods": [1749, 2042],
    "Under water at Route 107": [2479, 2492],
    "Victory Road": [2083, 2084, 2086, 2088, 2472, 2504, 2505, 2533, 2570, 2575],
}
AS_ITEMS = {
    "Route 102": [1306],
    "Route 103": [1307],
    "Route 104": [*span(1310, 1313)],
    "Route 111": [*span(1327, 1330)],
    "Route 112": [1331, 1360],
    "Route 113": [*span(1332, 1335)],
    "Route 114": [1336, 1337, 1338],
    "Route 115": [*span(1339, 1343)],
    "Route 116": [*span(1344, 1348)],
    "Route 119": [*span(1352, 1358)],
    "Route 120": [*span(1362, 1366)],
    "Route 121": [1367, 1368, 1369, 1428],
    "Route 123": [*span(1370, 1374)],
    "Fiery Path": [1414, 1415],
    "Granite Cave": [*span(1404, 1408), 1492],
    "Jagged Pass": [1410, 1412, 1413, 1515, 1516, 1517],
    "Meteor Falls": [*span(1416, 1419)],
    "Mt. Chimney": [1409],
    "Mt. Pyre": [*span(1453, 1459)],
    "Petalburg Woods": [*span(1314, 1317)],
    "Rusturf Tunnel": [1402, 1403],
    "Sea Mauville": [1425, 1426, 1427, *span(1429, 1443), 1445, 1446, 1447],
}
# Alpha Sapphire: what lies on the ground or can be caught all over the region.
SPARKLING_STONES = [*span(320, 333), *span(335, 342), *span(344, 347)]
MIRAGE_ITEMS = [1475, 1476, 1485, 1493, 1494, 1498, 1500, 1502, *span(1520, 1544)]
LEGENDARY = [2729, *span(2907, 2910), *span(2912, 2915), *span(2917, 2923), 2925, 2927, 2928, 2929, 2932,
    2933, 2934, 2936, 2938]

Y = Game("0004000000055E00", "Pokémon Y", 4, number=25,
         status=0x08C79C2C, misc=0x08C6A694, event_work=0x08C7A3C8, records=0x08C82A94,
         trainers=Y_TRAINERS, items=Y_ITEMS)
ALPHA_SAPPHIRE = Game("000400000011C500", "Pokémon Alpha Sapphire", 4, number=26,
                      status=0x08C7D350, misc=0x08C6DDC8, event_work=0x08C7DAEC, records=0x08C87280,
                      trainers=AS_TRAINERS, items=AS_ITEMS)

CAUGHT = 7                  # record: how many Pokémon have been caught


def y_rows(game):
    yield 1, "Page One", "Receive the Pokédex.", 1, game.flag(2642)
    yield (23, "Opening Match",
           "Finish your first Trainer battle, against Shauna in Aquacorde Town.",
           1, game.work(116, 3))
    yield (2, "On the House",
           "Take the Potion from the man in the apron who walks about outside the shop in Aquacorde "
           "Town.",
           1, game.flag(164))
    yield (3, "Lesson Learned",
           "See the lesson on catching Pokémon on Route 2 to its end.",
           1, game.work(117, 2))
    yield (4, "One to Spare",
           "Catch up with your neighbor at the far end of Santalune Forest and take the free Poké "
           "Ball, before you leave for Route 3.",
           1, game.flag(215))
    yield 5, "Wheels on Your Feet", "Get the Roller Skates in Santalune City.", 2, game.flag(2645)
    yield 6, "Bird in the Hand", "Trade a Bunnelby for a Farfetch'd in Santalune City.", 3, game.flag(426)
    yield 24, "Window Shopping", "Walk into a clothes shop for the first time.", 1, game.flag(370)
    yield (25, "Fresh Grass, Fresh Faces",
           "Beat every Trainer waiting on Routes 2, 3 and 22 and in Santalune Forest: 14 battles. "
           "The two below the waterfall on Route 22 do not count.",
           5, game.trainers("Route 2", "Route 3", "Route 22", "Santalune Forest"))
    yield 7, "First Badge", "Earn your first Gym Badge.", 5, game.badges(1)
    yield 18, "Good Start", "Catch your 10th Pokémon.", 2, game.record(CAUGHT, 10)
    yield 27, "Bright Lights", "Reach Lumiose City for the first time.", 2, game.work(153, 2)
    yield (16, "One More Partner",
           "Choose a second partner Pokémon from Professor Sycamore in Lumiose City.",
           3, game.flag(319))
    yield (28, "On Camera",
           "Make your first PR video at the studio on South Boulevard in Lumiose City.",
           1, game.work(198, 1))
    yield (29, "Shake on It",
           "Meet Mr. Bonding at the gate to Route 5 and get your first O-Powers.",
           1, game.work(211, 1))
    yield (31, "The Man Behind the Boxes",
           "Meet the man who looks after everybody's Pokémon boxes, in Camphrier Town.",
           1, game.flag(2666))
    yield (32, "Lost in the Hedges",
           "Corner the runaway Furfrou in the gardens of Parfum Palace.",
           3, game.work(126, 5))
    yield (75, "Royal Leftovers",
           "Pick up all 7 item balls in Parfum Palace and its gardens.",
           3, game.items("Parfum Palace"))
    yield (30, "Mind the Skaters",
           "Beat every Trainer waiting on Routes 4 and 5: 17 battles.",
           5, game.trainers("Route 4", "Route 5"))
    yield (33, "Smile, Please",
           "Read the sign at a photo spot, for example at Parfum Palace, once you have your first "
           "Gym Badge.",
           1, game.flag(391))
    yield (34, "Off the Path",
           "Pick up all 21 item balls on Routes 4, 5 and 6.",
           5, game.items("Route 4", "Route 5", "Route 6"))
    yield (35, "A Handle to Your Name",
           "Receive your first title at the Battle Chateau on Route 7.",
           2, game.flag(252))
    yield 17, "Heavy Sleeper", "Catch the Snorlax on Route 7.", 5, game.flag(321)
    yield (36, "Tourist Season",
           "Beat every Trainer waiting on Routes 6 and 7 and in Connecting Cave: 14 battles.",
           5, game.trainers("Route 6", "Route 7", "Connecting Cave"))
    yield 37, "Pick Your Past", "Choose a fossil in Glittering Cave.", 3, game.work(136, 5)
    yield 15, "Two Wheels", "Get the Bicycle in Cyllage City.", 2, game.work(138, 1)
    yield 38, "From Heart to Steel", "Trade a Luvdisc for a Steelix in Cyllage City.", 3, game.flag(191)
    yield 8, "Second Badge", "Earn your second Gym Badge.", 5, game.badges(2)
    yield (40, "A Taste of Things to Come",
           "Win your first battle against Korrina, in Geosenge Town.",
           3, game.work(159, 4))
    yield (41, "Neighborly Rivalry",
           "Beat your neighbor at the Tower of Mastery in Shalour City.",
           3, game.work(158, 7))
    yield 9, "Third Badge", "Earn your third Gym Badge.", 5, game.badges(3)
    yield (39, "Between Cliff and Shore",
           "Pick up all 19 item balls on Routes 7, 8 and 9 and in Connecting Cave and Glittering "
           "Cave.",
           5, game.items("Route 7", "Route 8", "Route 9", "Connecting Cave", "Glittering Cave"))
    yield (42, "It Chose You",
           "Receive the Lucario that has taken to you, at the top of the Tower of Mastery.",
           3, game.flag(300))
    yield (43, "Walls That Look Back",
           "Beat every Trainer waiting on Routes 10 and 11 and in Reflection Cave: 17 battles. Team "
           "Flare and Sky Trainers do not count.",
           5, game.trainers("Route 10", "Route 11", "Reflection Cave"))
    yield (44, "Reflected Glory",
           "Pick up all 15 item balls on Routes 10 and 11 and in Reflection Cave.",
           5, game.items("Route 10", "Route 11", "Reflection Cave"))
    yield (45, "Room for One More",
           "Accept the Lapras that is offered to you on Route 12.",
           2, game.work(204, 2))
    yield (46, "Fair-Weather Fighters",
           "Beat every Trainer waiting on Routes 8 and 12 and at Azure Bay: 19 battles. Sky Trainers "
           "do not count.",
           5, game.trainers("Route 8", "Route 12", "Azure Bay"))
    yield 10, "Fourth Badge", "Earn your fourth Gym Badge.", 5, game.badges(4)
    yield (47, "Sand and Seaweed",
           "Pick up all 16 item balls on Routes 12 and 13 and at Azure Bay.",
           5, game.items("Route 12", "Route 13", "Azure Bay"))
    yield 48, "Power Back On", "Drive Team Flare out of the Kalos Power Plant.", 5, game.work(145, 3)
    yield 11, "Fifth Badge", "Earn your fifth Gym Badge.", 10, game.badges(5)
    yield 19, "Steady Hand", "Catch your 50th Pokémon.", 5, game.record(CAUGHT, 50)
    yield (49, "A Chill on the Second Floor",
           "Meet the strange visitor on the second floor of an office building on North Boulevard in "
           "Lumiose City.",
           2, game.work(228, 1))
    yield (50, "Employee of the Day",
           "Do a job at Hotel Richissime in Lumiose City perfectly.",
           3, game.work(330, 1))
    yield (51, "Done to a Turn",
           "Finish a meal at Restaurant Le Nah in Lumiose City with every battle won in exactly the "
           "advised number of turns and nobody fainting.",
           10, game.flag(487))
    yield 12, "Sixth Badge", "Earn your sixth Gym Badge.", 10, game.badges(6)
    yield 20, "Well Off", "Reach 100,000 Poké Dollars.", 5, game.money(100000)
    yield 52, "Back in Production", "Free the Poké Ball Factory from Team Flare.", 5, game.work(164, 2)
    yield (53, "Show-Off",
           "Learn the last Roller Skate trick from the boss in the Lost Hotel. He wants you to know "
           "all the others first.",
           5, game.flag(2675))
    yield (54, "Rod and Reel",
           "Get all three fishing rods: in Ambrette Town, in Coumarine City and on Route 16.",
           3, game.flags(282, 402, 482))
    yield (55, "The Long Marsh Walk",
           "Beat every Trainer waiting on Routes 14, 15 and 16 and in the Lost Hotel: 29 battles. "
           "Sky Trainers do not count.",
           10, game.trainers("Route 14", "Route 15", "Route 16", "Lost Hotel"))
    yield (56, "Worth the Wet Socks",
           "Pick up all 24 item balls on Routes 14, 15 and 16 and in the Lost Hotel. The Plate above "
           "the waterfall on Route 15 does not count.",
           10, game.items("Route 14", "Route 15", "Route 16", "Lost Hotel"))
    yield 57, "Out in the Cold", "Beat Team Flare in Frost Cavern.", 5, game.work(168, 3)
    yield 13, "Seventh Badge", "Earn your seventh Gym Badge.", 10, game.badges(7)
    yield 58, "Face to Face", "Catch the Legendary Pokémon that Team Flare is after.", 5, game.work(202, 6)
    yield 59, "Put Out the Flare", "Put an end to Team Flare's plans.", 10, game.work(159, 8)
    yield (76, "Three in a Row",
           "Beat your three friends on Route 19, one after the other.",
           5, game.work(190, 1))
    yield (60, "The Long Way Round",
           "Beat every Trainer waiting in Frost Cavern and Terminus Cave and on Routes 18, 19 and "
           "20: 39 battles. Team Flare and Sky Trainers do not count.",
           10, game.trainers("Route 18", "Route 19", "Route 20", "Frost Cavern",
                             "Terminus Cave"))
    yield 61, "Sharp Exchange", "Trade a Jigglypuff for a Bisharp in Snowbelle City.", 3, game.flag(185)
    yield (62, "Three Good Reports",
           "Get the gifts for seeing 20 Pokémon of Central Kalos, 40 of Coastal Kalos and 70 of "
           "Mountain Kalos, in Lumiose City, Shalour City and Dendemille Town.",
           5, game.flags(150, 151, 177))
    yield 14, "Eighth Badge", "Earn your eighth Gym Badge.", 10, game.badges(8)
    yield (26, "Under Every Bush",
           "Pick up all 12 item balls in Santalune Forest and on Routes 3 and 22. The last ones need "
           "Surf, Strength and Waterfall.",
           5, game.items("Route 3", "Route 22", "Santalune Forest"))
    yield (77, "Cold Hands, Full Pockets",
           "Pick up all 17 item balls in Frost Cavern and on Routes 17 and 18. Two of them lie "
           "behind a waterfall.",
           5, game.items("Route 17", "Route 18", "Frost Cavern"))
    yield (78, "Mud, Moss and Treasure",
           "Pick up all 15 item balls on Routes 19 and 20 and in the Pokémon Village.",
           5, game.items("Route 19", "Route 20", "Pokémon Village"))
    yield (63, "Steep Climb, Stiff Company",
           "Beat every Trainer waiting on Route 21, on Victory Road and below the waterfall on Route "
           "22: 28 battles. Your neighbor does not count.",
           10, game.trainers("Route 21", "Route 22, below the waterfall", "Victory Road"))
    yield (79, "Heavy Bag, Long Hill",
           "Pick up all 16 item balls on Route 21 and on Victory Road.",
           5, game.items("Route 21", "Victory Road"))
    yield (64, "Above It All",
           "Beat all 14 Sky Trainers.",
           10, game.flags(1760, *span(1857, 1860), *span(2120, 2127), 2262))
    yield (65, "Dinner for Seventeen",
           "Pick up all 17 Plates that lie around in Kalos.",
           10, game.flags(1313, 1352, 1364, 1375, 1379, 1400, 1404, 1409, 1421, 1436, 1445,
                          1449, 1454, 1456, 1477, 1489, 1494))
    yield 66, "Same Street, Same Summit", "Beat your neighbor on Victory Road.", 5, game.work(217, 1)
    yield 67, "Four Down", "Beat all of the Elite Four in one challenge.", 10, game.flags(*span(375, 378))
    yield 21, "For the Record", "Enter the Hall of Fame.", 25, game.flag(2640)
    yield (68, "Rematch by Rail",
           "After the Hall of Fame, beat your neighbor in Kiloude City.",
           5, game.work(245, 1))
    yield (69, "Night Shift",
           "Find all 11 Mega Stones that glow on the ground from 8 to 9 pm, once your Mega Ring has "
           "been made stronger.",
           10, game.flags(304, *span(306, 315)))
    yield (70, "The Last File",
           "After the Hall of Fame, solve all of Looker's cases in Lumiose City.",
           10, game.flag(201))
    yield (71, "Deep Below",
           "After the Hall of Fame, catch the Legendary Pokémon at the bottom of Terminus Cave.",
           10, game.flag(210))
    yield (80, "Lights Out, Lamp On",
           "After the Hall of Fame, pick up all 15 item balls in Terminus Cave.",
           5, game.items("Terminus Cave"))
    yield 22, "Nobody Else Made It This Far", "Catch Mewtwo.", 10, game.flag(211)
    yield (72, "Gone to Ground",
           "Find the roaming Legendary Pokémon where it comes to rest, in the Sea Spirit's Den.",
           10, game.work(230, 1))
    yield (73, "Among Friends",
           "After the Hall of Fame, trade Pokémon with Shauna in Vaniville Town and with the film "
           "star in Café Soleil in Lumiose City.",
           5, game.flags(190, 320))
    yield (74, "Top of the Class",
           "After the Hall of Fame, reach Master Rank in a Battle Test at the Battle Institute in "
           "Lumiose City.",
           25, game.flag(154))


def alpha_sapphire_rows(game):
    yield 1, "Help!", "Save Professor Birch on Route 101.", 1, game.work(118, 3)
    yield 2, "Next Town Over", "Reach Oldale Town.", 1, game.flag(2759)
    yield 3, "Page One", "Receive the Pokédex.", 1, game.flag(2722)
    yield (4, "A Tail in the Grass",
           "Creep up on the Poochyena hiding in the grass on Route 101. It counts even if it runs "
           "away.",
           1, game.work(118, 6))
    yield 5, "Family Visit", "Reach Petalburg City.", 1, game.flag(2765)
    yield 6, "Built of Stone", "Reach Rustboro City.", 1, game.flag(2768)
    yield 7, "First Badge", "Earn your first Gym Badge.", 5, game.badges(1)
    yield 15, "Wide Awake", "Trade a Slakoth for a Makuhita in Rustboro City.", 3, game.flag(166)
    yield 16, "Good Start", "Catch your 10th Pokémon.", 2, game.record(CAUGHT, 10)
    yield 8, "Second Badge", "Earn your second Gym Badge.", 5, game.badges(2)
    yield (24, "Six Bottles to Carry",
           "Beat everyone in the Seashore House on Route 109 and take the drinks you are given.",
           3, game.flag(178))
    yield 19, "Under the Lights", "Win a Contest Spectacular at Normal Rank.", 5, game.work(215, 7)
    yield (25, "Wardrobe Included",
           "Get the Pikachu that loves costumes, after your first Contest Spectacular.",
           3, game.work(217, 2))
    yield 26, "Two Wheels", "Ride a bike for the first time.", 2, game.record(3, 1)
    yield (27, "Behind the First Curtain",
           "Solve the first puzzle of the Trick House on Route 110.",
           3, game.work(196, 2))
    yield (28, "Around the Block",
           "Beat every Trainer waiting on Routes 102, 103 and 104 and in Petalburg Woods: 16 "
           "battles.",
           5, game.trainers("Route 102", "Route 103", "Route 104", "Petalburg Woods"))
    yield 9, "Third Badge", "Earn your third Gym Badge.", 5, game.badges(3)
    yield (29, "Four Against One",
           "Beat the whole Winstrate family on Route 111, one after the other.",
           3, game.flags(1816, 2318, 2381, 2382))
    yield (30, "Bells and Schoolbags",
           "Beat every Trainer waiting on Routes 110, 116 and 117 and on the Seaside Cycling Road: "
           "22 battles, without the Trick House.",
           5, game.trainers("Route 110", "Route 116", "Route 117"))
    yield (31, "Nobody Will Find You Here",
           "Learn from the expert on Route 111 how a Secret Base is made.",
           2, game.flag(2753))
    yield (32, "Live From the Roadside",
           "Beat Gabby and Ty, the TV reporters who stop Trainers on the road.",
           2, game.flag(297))
    yield (33, "Enough for a Flute",
           "Gather 250 grams of volcanic ash on Route 113, enough for your first glass flute.",
           3, game.work(60, 250, progress=True))
    yield 34, "Ash on Your Shoes", "Reach the top of Mt. Chimney.", 2, game.flag(2814)
    yield (76, "Heat on the Summit",
           "Beat the leader of Team Aqua at the top of Mt. Chimney.",
           5, game.work(150, 3))
    yield 10, "Fourth Badge", "Earn your fourth Gym Badge.", 5, game.badges(4)
    yield (35, "Stone Pockets",
           "Pick up all 13 item balls in Granite Cave, in Rusturf Tunnel and on Route 116.",
           5, game.items("Route 116", "Granite Cave", "Rusturf Tunnel"))
    yield (36, "A Few Million Years Later",
           "Bring a fossil back to life at the Devon Corporation in Rustboro City.",
           5, game.record(118, 1))
    yield (37, "Hot Sand, Steep Path",
           "Beat every Trainer waiting on Routes 111 and 112, in the desert and on the Jagged Pass: "
           "23 battles. The Winstrates and the TV reporters do not count.",
           5, game.trainers("Route 111", "Route 112", "Desert", "Jagged Pass"))
    yield (38, "Seven Closed Doors",
           "Beat all seven Trainers in the rooms of the Petalburg Gym before you face Norman.",
           5, game.flags(*span(157, 163)))
    yield 11, "Fifth Badge", "Earn your fifth Gym Badge.", 10, game.badges(5)
    yield (39, "Salt in Your Hair",
           "Beat 30 different Trainers on Routes 105 to 109. A pair counts as one.",
           10, game.trainers("Route 105", "Route 106", "Route 107", "Route 108", "Route 109",
                             "Under water at Route 107", target=30))
    yield (77, "Back Where It Began",
           "Pick up all 10 item balls on Routes 102, 103 and 104 and in Petalburg Woods.",
           5, game.items("Route 102", "Route 103", "Route 104", "Petalburg Woods"))
    yield (78, "Sand, Ash and Embers",
           "Pick up all 19 item balls on Routes 111, 112 and 113, on Mt. Chimney and the Jagged Pass "
           "and in the Fiery Path.",
           5, game.items("Route 111", "Route 112", "Route 113", "Fiery Path", "Jagged Pass",
                         "Mt. Chimney"))
    yield (79, "One Button, Far Below",
           "Press the button on the computer at the very back of New Mauville.",
           5, game.work(242, 2))
    yield (40, "Cornered No More",
           "Help the Pokémon in danger on Southern Island and let it join you.",
           5, game.work(168, 1))
    yield (41, "Forecast: Clear",
           "Free the Weather Institute on Route 119 and receive a Castform.",
           5, game.flag(119))
    yield 42, "Dizzy for a Kitten", "Trade a Spinda for a Skitty in Fortree City.", 3, game.flag(167)
    yield 12, "Sixth Badge", "Earn your sixth Gym Badge.", 10, game.badges(6)
    yield (43, "Not Just Thin Air",
           "Uncover the three invisible Kecleon on Routes 119 and 120 that the story does not lead "
           "you to.",
           5, game.flags(504, 506, 508))
    yield (44, "Every Kind of Rain",
           "Beat every Trainer waiting on Routes 118 and 119: 22 battles. Team Aqua and the TV "
           "reporters do not count.",
           5, game.trainers("Route 118", "Route 119"))
    yield (45, "Found in the Wet Grass",
           "Pick up all 16 item balls on Routes 119, 120 and 121.",
           5, game.items("Route 119", "Route 120", "Route 121"))
    yield (46, "Long Way to the Summit",
           "Beat every Trainer waiting on Routes 120, 121 and 123 and on Mt. Pyre: 39 battles. Team "
           "Aqua and the TV reporters do not count.",
           10, game.trainers("Route 120", "Route 121", "Route 123", "Mt. Pyre"))
    yield (80, "Incense and Old Paths",
           "Pick up all 12 item balls on Route 123 and on Mt. Pyre.",
           5, game.items("Route 123", "Mt. Pyre"))
    yield 47, "Through Their Front Door", "Enter Team Aqua's hideout near Lilycove City.", 3, game.flag(2983)
    yield (48, "Patience in Three Sizes",
           "Get all three fishing rods: in Dewford Town, on Route 118 and in Mossdeep City.",
           3, game.flags(105, 118, 194))
    yield 13, "Seventh Badge", "Earn your seventh Gym Badge.", 10, game.badges(7)
    yield 49, "From Garden to Reef", "Trade a Bellossom for a Corsola in Pacifidlog Town.", 3, game.flag(168)
    yield 81, "Down Where It Is Quiet", "Dive under the sea for the first time.", 3, game.record(172, 1)
    yield 21, "Calm Water", "Win the story's battle against Primal Kyogre.", 10, game.flag(301)
    yield 50, "Wind in Your Ears", "Soar over Hoenn for the first time.", 3, game.record(171, 1)
    yield 14, "Eighth Badge", "Earn your eighth Gym Badge.", 10, game.badges(8)
    yield 17, "Steady Hand", "Catch your 50th Pokémon.", 5, game.record(CAUGHT, 50)
    yield 18, "Well Off", "Reach 100,000 Poké Dollars.", 5, game.money(100000)
    yield (51, "Kept Warm by the Springs",
           "Get both Eggs from the old woman at the hot springs in Lavaridge Town. She has the "
           "second one only late in the story.",
           3, game.flags(147, 187))
    yield (52, "Gone Tomorrow",
           "Soar to a Mirage spot and pick up the item ball that lies there.",
           5, game.flags(*MIRAGE_ITEMS, target=1))
    yield (53, "Ten Sparks",
           "Pick up ten of the Mega Stones that lie sparkling all over Hoenn.",
           5, game.flags(*SPARKLING_STONES, target=10))
    yield (54, "Sixteen on the Seabed",
           "Find all 16 Plates hidden on the sea floor.",
           10, game.flags(1167, 1175, 1184, 1189, 1190, 1191, 1194, 1195, 1196, 1199, 1200,
                          1201, *span(1204, 1207)))
    yield 55, "Salvage Rights", "Pick up all 21 item balls in Sea Mauville.", 10, game.items("Sea Mauville")
    yield 56, "It Was Behind You", "Catch the Spiritomb hidden in Sea Mauville.", 5, game.flag(303)
    yield 57, "The Bell in the Wreck", "Catch Lugia in Sea Mauville.", 10, game.flag(2910)
    yield (58, "Six Dots at a Time",
           "Solve the last riddle of the Sealed Chamber and open the three ruins.",
           5, game.flag(3008))
    yield 59, "Three Silent Giants", "Catch Regirock, Regice and Registeel.", 10, game.flags(2932, 2933, 2934)
    yield (60, "Crowded Horizon",
           "Beat 50 different Trainers on Routes 124 to 134. Those under water count too, and a pair "
           "counts as one.",
           10, game.trainers("Routes 124 to 134", target=50))
    yield (61, "Under the Falling Ash",
           "Beat every Trainer waiting on Routes 113, 114 and 115 and in Meteor Falls: 24 battles.",
           10, game.trainers("Route 113", "Route 114", "Route 115", "Meteor Falls"))
    yield (82, "High Ground, Deep Caves",
           "Pick up all 12 item balls on Routes 114 and 115 and in Meteor Falls. The last ones need "
           "Waterfall.",
           5, game.items("Route 114", "Route 115", "Meteor Falls"))
    yield (62, "Nobody Waves You Through",
           "Beat every Trainer waiting on Victory Road: 10 battles. The one at the exit does not "
           "count.",
           5, game.trainers("Victory Road"))
    yield (83, "Last One Before the League",
           "Beat the Trainer who waits for you at the exit of Victory Road.",
           5, game.work(190, 1))
    yield 63, "One Last Staircase", "Reach the Pokémon League.", 5, game.flag(2897)
    yield (84, "Four Rooms, Four Battles",
           "Beat all of the Elite Four in one challenge.",
           10, game.work(160, 2))
    yield 22, "For the Record", "Enter the Hall of Fame.", 25, game.flag(2720)
    yield (64, "One More Partner",
           "After entering the Hall of Fame, choose a second partner Pokémon from Professor Birch.",
           3, game.flag(310))
    yield 20, "Nothing Left to Hide", "Solve all the puzzles of the Trick House.", 10, game.work(196, 18)
    yield 65, "Standing Room Only", "Win a Contest Spectacular at Master Rank.", 10, game.work(215, 13)
    yield (66, "Brighter Than the Idol",
           "Beat Lisia in a contest, after winning at Master Rank in all five kinds.",
           25, game.work(215, 19))
    yield (67, "Full Marks on the Test",
           "After the Hall of Fame, reach Master Rank in a Battle Test at the Battle Institute in "
           "Mauville City.",
           25, game.flag(251))
    yield 68, "Stairs Into the Clouds", "Reach the Sky Pillar.", 5, game.flag(2831)
    yield (69, "Older Than the Tower",
           "Catch the legendary Pokémon at the top of the Sky Pillar.",
           10, game.flag(2729))
    yield (23, "Visitor From Above",
           "Catch what the meteoroid brought, when you first face it or later at the top of the Sky Pillar.",
           10, game.flag(2938))
    yield 70, "Tomorrow Arrives on Time", "Finish the Delta Episode.", 10, game.work(205, 10)
    yield (71, "One Type Only",
           "Beat all five Trainers at the Battle Resort who use a single type of Pokémon, on the "
           "same day.",
           10, game.flags(*span(3071, 3075)))
    yield (72, "Compliments to the Kitchen",
           "Beat the Fare Prince in the Food Court of Mauville City.",
           10, game.work(218, 7))
    yield (73, "He Never Learns",
           "Win at the Pokémon League once more and choose the last extra partner from Professor "
           "Birch.",
           10, game.flag(349))
    yield (74, "Every Last Spark",
           "Pick up all 26 Mega Stones that lie sparkling around Hoenn.",
           25, game.flags(*SPARKLING_STONES))
    yield (75, "Ten Tall Tales",
           "Catch ten different legendary Pokémon. The one in the Delta Episode counts too, the ones from "
           "Southern Island do not.",
           25, game.flags(*LEGENDARY, target=10))


# The game, its rows, its file in texts/, and the ids a player can come too late for (see the notes).
SETS = {
    "y": (Y, y_rows, "pokemon-y", {4}),
    "alpha-sapphire": (ALPHA_SAPPHIRE, alpha_sapphire_rows, "alpha-sapphire", {38}),
}


def build(name):
    game, rows, texts, missable = SETS[name]
    return make_set(game.title_id, game.title, game.revision, rows(game), texts, missable)


def main(arguments):
    if len(arguments) > 2 or (arguments and arguments[0] not in SETS):
        print(__doc__, file=sys.stderr)
        return 2
    for name in arguments[:1] or SETS:
        data = build(name)
        out = Path(arguments[1]) if len(arguments) == 2 else ROOT / "drafts" / f"{data['title_id']}.json"
        write_set(data, out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
