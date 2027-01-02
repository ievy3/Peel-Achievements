#!/usr/bin/env python3
"""Runs the drafts in the real engine on made-up memory.

Usage: test_sets.py [TITLE_ID]      (needs the library that tools/bench/build_engine.py builds)

For each achievement it checks that it stays locked just below its condition, unlocks on the
event, and does not unlock when a save that is past it is loaded, in several ways of loading,
when the save is of another game, or across a soft reset. What a save is past has to be credited,
without passing for an unlock, and nothing else, and nothing at all once the progress was reset. The events are done twice: to the exact
value with nothing around it, and far past it with ones in every bit around it, so that a read of
too few or too many bits is noticed too.

This shows that the triggers say what they are meant to say. It shows nothing about a game: the
addresses below are the ones the notes in docs/games/ give, written down here a second time so
that a slip in a generator is noticed, and whether the game keeps those values there is not
something this can know.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAMES = ROOT / "tools" / "games"
sys.path[:0] = [str(ROOT / "tools" / "bench"), str(GAMES)]

import pokemon_gen6  # noqa: E402
import ultra_moon  # noqa: E402
from engine import Engine, find_library  # noqa: E402

UNSETTLED, SETTLED = 110, 130       # frames after which no guard and every guard (120 frames) holds


class Memory:
    def __init__(self, ones=()):
        self.bytes = {}
        self.ones = dict(ones)  # address: the bits that are 1 there, whatever is written
        self.known = {}         # what was read since the last change: the engine asks every frame
        self.readable = True

    def clear(self):
        self.bytes.clear()
        self.known.clear()

    def update(self, values):
        self.bytes.update(values)
        self.known.clear()

    def write(self, address, size, value):
        self.update({address + offset: value >> 8 * offset & 0xFF for offset in range(size)})

    def number(self, address, size):
        return int.from_bytes(bytes(self.bytes.get(at, 0) | self.ones.get(at, 0)
                                    for at in range(address, address + size)), "little")

    def read(self, address, size):
        if not self.readable:
            return None
        if (address, size) not in self.known:
            self.known[address, size] = self.number(address, size).to_bytes(size, "little")
        return self.known[address, size]


class Number:
    """A value that has to reach a target."""

    def __init__(self, address, size, target):
        self.address, self.size, self.target = address, size, target
        self.uses = {(address + offset, bit) for offset in range(size) for bit in range(8)}

    def value(self, memory):
        return memory.number(self.address, self.size)

    def below(self, memory):
        memory.write(self.address, self.size, self.target - 1)

    def at(self, memory):
        memory.write(self.address, self.size, self.target)

    def far_past(self, memory):
        """All of the change is in the highest byte, where a read of fewer bits does not see it."""
        step = 1 << 8 * (self.size - 1) if self.size > 1 else 2
        memory.write(self.address, self.size, self.target - 1 + step)


class Bits:
    """Bits of which a number have to be set, all of them unless it is given."""

    def __init__(self, *places, target=None):
        self.places, self.target = places, target or len(places)
        self.uses = set(places)

    def value(self, memory):
        return sum(memory.number(address, 1) >> bit & 1 for address, bit in self.places)

    def put(self, memory, count):
        for index, (address, bit) in enumerate(self.places):
            other = memory.number(address, 1) & ~(1 << bit)
            memory.write(address, 1, other | (index < count) << bit)

    def below(self, memory):
        self.put(memory, self.target - 1)

    def at(self, memory):
        """Sets as many as are missing and clears none, because two groups can share places."""
        missing = self.target - self.value(memory)
        for address, bit in self.places:
            number = memory.number(address, 1)
            if missing > 0 and not number >> bit & 1:
                memory.write(address, 1, number | 1 << bit)
                missing -= 1

    def far_past(self, memory):
        self.put(memory, len(self.places))


class Steps:
    """Several 16-bit steps, all of which have to reach the value given for each."""

    def __init__(self, *places):
        self.places, self.target = places, sum(value for _, value in places)
        self.uses = {(address + offset, bit) for address, _ in places for offset in (0, 1) for bit in range(8)}

    def value(self, memory):
        return sum(memory.number(address, 2) for address, _ in self.places)

    def put(self, memory, last):
        for address, value in self.places[:-1]:
            memory.write(address, 2, value)
        memory.write(self.places[-1][0], 2, last)

    def below(self, memory):
        self.put(memory, self.places[-1][1] - 1)

    def at(self, memory):
        self.put(memory, self.places[-1][1])

    def far_past(self, memory):
        self.put(memory, self.places[-1][1] - 1 + 0x100)


def badges(address, first_id):
    return {first_id + n: Bits(*((address, bit) for bit in range(8)), target=n + 1) for n in range(8)}


def pouch(address, slots, target):
    """Bit 10 of each 32-bit slot: there is one of the item."""
    return Bits(*((address + 4 * slot + 1, 2) for slot in range(slots)), target=target)


def trainer(address, number):
    """Writes trainer ID and game number of save 0, 1, 2 and so on. Save 1 differs from save 0 only in
    the upper half of the ID, save 2 from save 1 only in the lower half, and so on by turns."""
    def identify(memory, which):
        memory.write(address, 2, 1 + which // 2)
        memory.write(address + 2, 2, 0x1234 + (which + 1) // 2)
        memory.write(address + 4, 1, number)
    return identify


def span(first, last):
    return range(first, last + 1)


def gen6(event_work, records_start):
    """Flags, story steps and records of a game of generation 6 by their numbers."""
    def flags(*numbers, target=None):
        return Bits(*((event_work + 0x2F0 + number // 8, number % 8) for number in numbers), target=target)

    def step(number, target):
        return Number(event_work + 2 * number, 2, target)

    def record(number, target):
        """100 of 32 bits, and behind them 100 of 16."""
        if number < 100:
            return Number(records_start + 4 * number, 4, target)
        return Number(records_start + 400 + 2 * (number - 100), 2, target)

    return flags, step, record


def pokemon_y():
    flags, step, _ = gen6(0x08C7A3C8, 0x08C82A94)
    return {
        1: Bits((0x08C7A802, 2)), 2: Bits((0x08C7A6CC, 4)), 3: Number(0x08C7A4B2, 2, 2), 4: Bits((0x08C7A6D2, 7)),
        5: Bits((0x08C7A802, 5)), 6: Bits((0x08C7A6ED, 2)), **badges(0x08C6A6A0, 7), 15: Number(0x08C7A4DC, 2, 1),
        16: Bits((0x08C7A6DF, 7)), 17: Bits((0x08C7A6E0, 1)), 18: Number(0x08C82AB0, 4, 10),
        19: Number(0x08C82AB0, 4, 50), 20: Number(0x08C6A69C, 4, 100000), 21: Bits((0x08C7A802, 0)),
        22: Bits((0x08C7A6D2, 3)),
        23: step(116, 3), 24: flags(370),
        25: flags(1743, 1776, 1777, 1785, 1786, 1787, 1789, 1790, 1792, 1793, 1795, 1797, 1799, 1801),
        26: flags(*span(1306, 1313), 1497, 1501, 1502, 1503), 27: step(153, 2), 28: step(198, 1),
        29: step(211, 1),
        30: flags(1781, 1782, 1796, 1798, 1800, 1807, 1808, 1810, 1811, 1812, 1825, 1828, 1904, 1905, 2199,
                  2200, 2343),
        31: flags(2666), 32: step(126, 5), 33: flags(391), 34: flags(*span(1314, 1334)), 35: flags(252),
        36: flags(1783, 1784, 1809, *span(1817, 1820), 1826, 1827, *span(1829, 1832), 1835), 37: step(136, 5),
        38: flags(191), 39: flags(*span(1335, 1350), 1484, 1509, 1510), 40: step(159, 4), 41: step(158, 7),
        42: flags(300),
        43: flags(1767, 1821, 1822, *span(1853, 1856), *span(1880, 1885), 1893, 1902, 1903, 2224),
        44: flags(*span(1351, 1365)), 45: step(204, 2),
        46: flags(1741, *span(1836, 1842), 1844, *span(1888, 1892), *span(2220, 2223), 2264),
        47: flags(1366, 1367, 1368, *span(1370, 1381), 1505), 48: step(145, 3), 49: step(228, 1),
        50: step(330, 1), 51: flags(487), 52: step(164, 2), 53: flags(2675), 54: flags(282, 402, 482),
        55: flags(1896, 1897, 1898, 1900, 1901, 2102, 2103, 2104, *span(2128, 2132), 2134, 2135, 2136, 2143,
                  2144, 2150, 2151, 2162, 2163, *span(2167, 2171), 2288, 2289),
        56: flags(*span(1382, 1387), *span(1393, 1399), *span(1401, 1410), 1500), 57: step(168, 3),
        58: step(202, 6), 59: step(159, 8),
        60: flags(2093, 2097, 2101, *span(2107, 2112), *span(2116, 2119), 2133, *span(2137, 2142), 2149,
                  *span(2152, 2156), 2159, 2160, 2161, 2165, 2166, 2172, 2173, 2174, *span(2294, 2298)),
        61: flags(185), 62: flags(150, 151, 177),
        63: flags(1805, 1806, 2096, 2100, 2146, 2148, 2164, *span(2267, 2287)),
        64: flags(1760, *span(1857, 1860), *span(2120, 2127), 2262),
        65: flags(1313, 1352, 1364, 1375, 1379, 1400, 1404, 1409, 1421, 1436, 1445, 1449, 1454, 1456, 1477,
                  1489, 1494),
        66: step(217, 1), 67: flags(*span(375, 378)), 68: step(245, 1), 69: flags(304, *span(306, 315)),
        70: flags(201), 71: flags(210), 72: step(230, 1), 73: flags(190, 320), 74: flags(154),
        75: flags(1369, 1486, 1487, 1488, 1495, 1496, 1511), 76: step(190, 1), 77: flags(*span(1411, 1427)),
        78: flags(*span(1441, 1455)), 79: flags(*span(1456, 1470), 1512),
        80: flags(*span(1428, 1440), 1506, 1507),
    }


def alpha_sapphire():
    flags, step, record = gen6(0x08C7DAEC, 0x08C87280)
    return {
        1: Number(0x08C7DBD8, 2, 3), 2: Bits((0x08C7DF34, 7)), 3: Bits((0x08C7DF30, 2)), 4: Number(0x08C7DBD8, 2, 6),
        5: Bits((0x08C7DF35, 5)), 6: Bits((0x08C7DF36, 0)), **badges(0x08C6DDD4, 7), 15: Bits((0x08C7DDF0, 6)),
        16: Number(0x08C8729C, 4, 10), 17: Number(0x08C8729C, 4, 50), 18: Number(0x08C6DDD0, 4, 100000),
        19: Number(0x08C7DC9A, 2, 7), 20: Number(0x08C7DC74, 2, 18), 21: Bits((0x08C7DE01, 5)),
        22: Bits((0x08C7DF30, 0)), 23: Bits((0x08C7DF4B, 2)),
        24: flags(178), 25: step(217, 2), 26: record(3, 1), 27: step(196, 2),
        28: flags(*span(1747, 1754), 1756, 1757, 2015, 2041, 2042, 2379, 2380, 2384),
        29: flags(1816, 2318, 2381, 2382),
        30: flags(1758, 1759, 1763, 1764, 1765, 1789, 1790, 1793, 1794, 1814, 1829, 1866, 2013, 2014, 2045,
                  2046, 2232, 2305, 2325, 2390, 2454, 2455),
        31: flags(2753), 32: flags(297), 33: step(60, 250), 34: flags(2814),
        35: flags(*span(1344, 1348), *span(1402, 1408), 1492), 36: record(118, 1),
        37: flags(*span(1817, 1820), 2019, 2020, 2021, *span(2048, 2052), 2105, *span(2313, 2317), 2461, 2462,
                  2506, 2509, 2530),
        38: flags(*span(157, 163)),
        39: flags(*span(1766, 1773), *span(1776, 1788), 1903, 1948, 1949, 2099, 2100, 2101, 2255, 2290, 2304,
                  2335, 2373, 2456, 2460, 2479, 2492, 2529, 2538, 2546, 2554, 2555, target=30),
        40: step(168, 1), 41: flags(119), 42: flags(167), 43: flags(504, 506, 508),
        44: flags(1840, *span(1842, 1854), 2056, 2057, 2058, 2107, 2291, 2356, 2471, 2539),
        45: flags(*span(1352, 1358), *span(1362, 1369), 1428),
        46: flags(1859, 1860, 1863, 1864, 1865, 1929, 1931, 1959, 2016, 2059, 2061, *span(2063, 2067),
                  *span(2070, 2073), 2092, 2320, 2321, 2324, 2332, 2333, 2357, 2358, 2385, 2463, 2508, 2514,
                  2515, 2516, 2521, 2531, 2532, 2540, 2541),
        47: flags(2983), 48: flags(105, 118, 194), 49: flags(168), 50: record(171, 1), 51: flags(147, 187),
        52: flags(1475, 1476, 1485, 1493, 1494, 1498, 1500, 1502, *span(1520, 1544), target=1),
        53: flags(*span(320, 333), *span(335, 342), *span(344, 347), target=10),
        54: flags(1167, 1175, 1184, 1189, 1190, 1191, 1194, 1195, 1196, 1199, 1200, 1201, *span(1204, 1207)),
        55: flags(1425, 1426, 1427, *span(1429, 1443), 1445, 1446, 1447), 56: flags(303), 57: flags(2910),
        58: flags(3008), 59: flags(2932, 2933, 2934),
        60: flags(1797, 1798, *span(1870, 1881), *span(1883, 1894), 1896, 1905, 1907, 1933, 1934, 1968,
                  *span(2242, 2246), 2273, 2274, 2275, *span(2278, 2282), 2284, 2285, 2371, 2457, 2458, 2459,
                  2464, 2477, 2478, *span(2480, 2485), 2490, 2491, *span(2493, 2498), 2517, 2518, 2519, 2547,
                  2548, 2549, 2556, 2557, 2558, 2567, 2568, target=50),
        61: flags(1755, 1826, 1827, 1830, 1831, 1832, *span(1834, 1839), 1869, 2012, 2054, 2106, 2319, 2331,
                  2372, 2374, 2469, 2503, 2507, 2526),
        62: flags(2083, 2084, 2086, 2088, 2472, 2504, 2505, 2533, 2570, 2575), 63: flags(2897), 64: flags(310),
        65: step(215, 13), 66: step(215, 19), 67: flags(251), 68: flags(2831), 69: flags(2729),
        70: step(205, 10), 71: flags(*span(3071, 3075)), 72: step(218, 7), 73: flags(349),
        74: flags(*span(320, 333), *span(335, 342), *span(344, 347)),
        75: flags(2729, *span(2907, 2910), *span(2912, 2915), *span(2917, 2923), 2925, 2927, 2928, 2929, 2932,
                  2933, 2934, 2936, 2938, target=10),
        76: step(150, 3), 77: flags(1306, 1307, *span(1310, 1317)),
        78: flags(*span(1327, 1335), 1360, 1409, 1410, *span(1412, 1415), 1515, 1516, 1517), 79: step(242, 2),
        80: flags(*span(1370, 1374), *span(1453, 1459)), 81: record(172, 1),
        82: flags(*span(1336, 1343), *span(1416, 1419)), 83: step(190, 1), 84: step(160, 2),
    }


def moon_flags(*numbers, target=None):
    return Bits(*((0x330136D4 + number // 8, number % 8) for number in numbers), target=target)


def moon_step(number):
    return 0x33012F04 + 2 * number


def moon_species(target):
    return Bits(*((0x33013D90 + number // 8, number % 8) for number in range(808)), target=target)


ULTRA_MOON = {
    1: Bits((0x33012890, 1)), 2: Bits((0x33012890, 0)),
    **{3 + n: Bits((0x33015214 + (n + 4) // 8, (n + 4) % 8)) for n in range(1, 15)},
    18: Number(0x33015210, 4, 100000), 19: Number(0x33015210, 4, 1000000), 34: Number(0x33015210, 4, 9999999),
    20: Number(0x33015328, 4, 100), 35: Number(0x33015328, 4, 1000),
    21: pouch(0x330126A4, 35, 1), 22: pouch(0x330126A4, 35, 10), 23: pouch(0x330126A4, 35, 18),
    24: pouch(0x330126A4, 35, 25), 25: pouch(0x330122F8, 108, 25), 26: pouch(0x330122F8, 108, 50),
    27: pouch(0x330122F8, 108, 100), 30: Number(0x33015AA5, 1, 16), 31: Number(0x33015AA5, 1, 32),
    33: Number(0x3307B1E8, 1, 1), 36: Bits((0x330138CF, 5)), 37: Bits((0x330138CF, 4)),
    38: Bits((0x330138D7, 0)), **{39 + n: moon_flags(132 + n) for n in range(5)}, 80: moon_flags(137),
    81: moon_flags(157), **{45 + n: Bits((0x330136E5, 3 + n)) for n in range(4)},
    # Trainers
    49: moon_flags(3037, 3061, 3062, 3064, 3495), 55: moon_flags(412, 413, 419), 74: moon_flags(407, 408, 415, 416, 417),
    75: moon_flags(*range(444, 452)), 83: moon_flags(*range(3106, 3110), *range(3135, 3138), 3141, 3206, 3207, 3367, 3368),
    84: moon_flags(3297, 3298, 3300, 3301, 3310, 3311, 3319, 3325, 3333, 3337, 3338, 3341, 3342, 3344, 3345, 3668),
    85: moon_flags(*range(3648, 3652), *range(3653, 3659), *range(3660, 3665)), 60: moon_flags(547, 607),
    # Items
    50: moon_flags(2525, *range(2527, 2532), 2533, *range(2554, 2557), *range(2595, 2598), 2666, *range(2789, 2792)),
    53: moon_flags(*range(2618, 2621), *range(2622, 2628), *range(2631, 2634), 2650, 2663, 2664, 2797),
    56: moon_flags(141, *range(2842, 2851)),
    62: moon_flags(2710, 2711, 2714, *range(2806, 2810), *range(2811, 2816), 2834, 2840, 2841, 2916),
    64: moon_flags(*range(2735, 2738), 2753, *range(2756, 2759), *range(2760, 2764), 2767, 2769, 2771, *range(2773, 2776),
                   2882, 2883, 2906, 2922, 2923),
    # Places, scenes, gifts
    52: moon_flags(4179), 58: moon_flags(4193), 61: moon_flags(4259), 63: moon_flags(4333), 86: moon_flags(4197),
    87: moon_flags(4341), 51: moon_flags(4458), 59: moon_flags(640), 65: moon_flags(216), 66: moon_flags(198, 200, 202, 203),
    67: moon_flags(4520), 68: moon_flags(275), 71: moon_flags(518), 72: moon_flags(269, 443, 493, 504, 654),
    73: moon_flags(*range(168, 175)), 82: moon_flags(*range(4074, 4081)), 57: Number(moon_step(867), 2, 1),
    79: Number(moon_step(867), 2, 6), 69: Number(moon_step(783), 2, 2), 70: Number(moon_step(769), 2, 9),
    # Pokémon
    54: moon_species(50), 88: moon_species(100), 78: Number(moon_step(755), 2, 3), 89: moon_flags(629),
    90: moon_flags(4505), 91: moon_flags(267, 4500, 4501, 4502),
    92: Number(moon_step(470), 2, 43000), 93: Number(moon_step(470), 2, 58840), 94: Number(moon_step(56), 2, 4),
    76: moon_flags(*range(4261, 4264), *range(4265, 4268), 4269, *range(4271, 4277), 4278, *range(4280, 4284),
                   *range(4285, 4288), 4289, 4290, *range(4420, 4424), 4425, target=1),
    77: Steps((moon_step(432), 5), (moon_step(433), 3), (moon_step(434), 3), (moon_step(404), 5)),
}
class Case:
    """One set, and how each of its achievements comes about in memory."""

    def __init__(self, name, data, events, identify, other_game):
        self.name, self.data, self.events = name, data, events
        self.identify, self.other_game = identify, other_game
        # In the order of their targets, so that putting them all leaves the highest of each.
        self.order = sorted(events, key=lambda number: events[number].target)

    def fresh(self, memory, which=0):
        memory.clear()
        self.identify(memory, which)

    def past(self, memory, which=0, without=()):
        """A save that is past everything, or past everything but some achievements."""
        self.fresh(memory, which)
        for number in self.order:
            self.events[number].at(memory)
        for number in without:
            self.events[number].below(memory)

    def rounds(self):
        """All achievements in groups in which no two look at the same place."""
        rounds = []
        for number in self.order:
            uses = self.events[number].uses
            free = next((group for group in rounds if not any(uses & self.events[n].uses for n in group)), None)
            if free is None:
                free = []
                rounds.append(free)
            free.append(number)
        return rounds

    def met(self, memory):
        return {number for number, event in self.events.items() if event.value(memory) >= event.target}

    def around(self):
        """Every bit next to what the set looks at, and none of those it does: for Memory(ones=...)."""
        mark = Memory()
        self.identify(mark, 0)
        used = {(address, bit) for address in mark.bytes for bit in range(8)}
        used.update(*(event.uses for event in self.events.values()))
        near = {address + step for address, _ in used for step in range(-3, 4)}
        return {address: sum(1 << bit for bit in range(8) if (address, bit) not in used) for address in near}


class Run:
    """A set in the engine, started with nothing unlocked.

    Most checks are about the trigger, so they run as after the player has reset the progress: what
    a save is past already is not credited. With `credit` it is, and `credited` holds the ids.
    """

    def __init__(self, case, folder, ones=(), credit=False):
        self.case, self.memory = case, Memory(ones)
        path, progress = folder / f"{case.data['title_id']}.json", folder / "progress.json"
        path.write_text(json.dumps(case.data, ensure_ascii=False), encoding="utf-8")
        progress.unlink(missing_ok=True)
        self.engine = Engine(path, progress, self.memory.read)
        if not credit:
            self.engine.reset_progress()
        self.unlocked = set()
        self.credited = self.engine.from_save

    def frames(self, count):
        """What unlocks in this many frames, without what was only credited."""
        for _ in range(count):
            self.engine.frame()
        new = set(self.engine.unlocks()) - self.engine.from_save
        self.unlocked |= new
        return new

    def nothing(self, count, why):
        new = self.frames(count)
        assert not new, f"{self.case.name}: {sorted(new)} unlocked, {why}"

    def happens(self, number, why, far_past=False):
        """One event, which is to unlock its achievement and whatever else became true with it."""
        before, event = self.case.met(self.memory), self.case.events[number]
        (event.far_past if far_past else event.at)(self.memory)
        expected = self.case.met(self.memory) - before - self.unlocked
        new = self.frames(3)
        assert number in new and new == expected, \
            f"{self.case.name}: {number} unlocked {sorted(new)} and not {sorted(expected)}, {why}"

    def other_save(self, prepare, which, **options):
        """Another save is loaded. Where saves can not be told apart, there is none for a frame."""
        mark = Memory()
        self.case.identify(mark, which)
        if all(self.memory.bytes.get(address) == value for address, value in mark.bytes.items()):
            self.memory.clear()
            self.nothing(1, "while no save is loaded")
        prepare(self.memory, which, **options)


def check_each_event(run, far_past=False):
    """Locked just below, unlocked by the event, and nothing else with it."""
    case = run.case
    case.fresh(run.memory)
    run.nothing(SETTLED, "on a fresh save")
    for number in case.order:
        if far_past and number in run.unlocked:     # the jump of one before it went past it too
            continue
        case.events[number].below(run.memory)
        run.nothing(3, f"with {number} just below its condition")
        run.happens(number, "when it happened", far_past)
    assert run.unlocked == set(case.events), case.name


def check_after_past(run, which):
    """A new game after a save past everything earns all of it, with no restart in between."""
    case, memory = run.case, run.memory
    case.past(memory, which)
    run.nothing(3 * SETTLED, "when a save past everything was loaded")
    run.other_save(case.fresh, which + 1)
    run.nothing(SETTLED, "in a new game")
    for number in case.order:
        run.happens(number, "in a new game after another save")
    assert run.unlocked == set(case.events), case.name


def check_loading(make_run, credit):
    """A save past everything, loaded in different ways, unlocks nothing. With `credit` all of it is
    credited."""
    def at_once(run):
        run.case.past(run.memory)

    def in_pieces(run):
        done = Memory()
        run.case.past(done)
        run.case.fresh(run.memory)
        places = sorted(done.bytes)
        for start in range(0, len(places), len(places) // 10 + 1):
            run.nothing(10, "while a save was being loaded")
            run.memory.update({a: done.bytes[a] for a in places[start:start + len(places) // 10 + 1]})

    def trainer_last(run):
        done = Memory()
        run.case.past(done)
        mark = Memory()
        run.case.identify(mark, 0)
        run.memory.update({a: b for a, b in done.bytes.items() if a not in mark.bytes})
        run.nothing(200, "before the save could be told")
        run.memory.update(done.bytes)

    def after_lost_memory(run):
        run.case.fresh(run.memory)
        run.nothing(SETTLED, "on a fresh save")
        run.memory.readable = False
        run.nothing(5, "while memory can not be read")
        run.memory.readable = True
        run.case.past(run.memory)

    def savestate(run):
        run.case.fresh(run.memory)
        run.nothing(SETTLED, "on a fresh save")
        run.engine.reset()          # what Peel does when a savestate is loaded
        run.case.past(run.memory)

    for way in (at_once, in_pieces, trainer_last, after_lost_memory, savestate):
        run = make_run()
        run.nothing(200, "with no save loaded")
        way(run)
        assert not run.credited, (run.case.name, way.__name__, run.credited)
        run.nothing(UNSETTLED - 10 if credit else 0, "while the save settles")
        assert not run.credited or way.__name__ == "in_pieces", (run.case.name, way.__name__, run.credited)
        run.nothing(4 * SETTLED, f"when a save past everything was loaded ({way.__name__})")
        assert run.credited == (set(run.case.events) if credit else set()), (run.case.name, way.__name__)
        run.engine.close()


def check_too_early(make_run, credit):
    """What the guard costs, as docs/games/pokemon-y.md says: after a savestate and after a frame on
    which memory could not be read, an event does not count for two seconds, and not later either.
    With `credit` it is credited."""
    def savestate(run):
        run.engine.reset()

    def lost_memory(run):
        run.memory.readable = False
        run.nothing(1, "while memory can not be read")
        run.memory.readable = True

    for start_over in (savestate, lost_memory):
        for wait, unlocked in ((UNSETTLED, False), (SETTLED, True)):
            run = make_run()
            run.case.fresh(run.memory)
            run.nothing(SETTLED, "on a fresh save")
            start_over(run)
            run.nothing(wait, f"on a fresh save ({start_over.__name__})")
            run.case.past(run.memory)
            new = run.frames(4 * SETTLED)
            assert new == (set(run.case.events) if unlocked else set()), \
                f"{run.case.name}: {sorted(new)} unlocked {wait} frames after {start_over.__name__}"
            assert run.credited == (set(run.case.events) - new if credit else set()), run.case.name
            run.engine.close()


def check_credit(run):
    """Saves that lack a few achievements each: they get the others, and can still earn those."""
    case, memory = run.case, run.memory
    case.fresh(memory)
    run.nothing(2 * SETTLED, "in a new game")
    assert not run.credited, (case.name, run.credited)
    missing = case.rounds()[0]
    run.other_save(case.past, 1, without=missing)
    expected = case.met(memory)
    run.nothing(2 * SETTLED, "when a save was loaded")
    assert run.credited == expected and not expected & set(missing), case.name
    run.unlocked |= run.credited
    for number in case.order:
        if number not in run.unlocked:      # those, and what shares a place with one of them
            run.happens(number, "in a save that is past everything else")
    assert run.unlocked == set(case.events) and run.credited == expected, case.name


def check_other_game(run):
    case, memory = run.case, run.memory
    case.fresh(memory)
    case.other_game(memory)
    run.nothing(SETTLED, "with a save of another game")
    for number in case.order:
        case.events[number].at(memory)
        run.nothing(2, "with a save of another game")
    run.nothing(2 * SETTLED, "with a save of another game")
    assert not run.credited, (case.name, run.credited)


def check_soft_reset(run, keeps_mark):
    """The save is cleared and read again without the game being started anew. What was earned
    before stays news to nobody, and what was not can still be earned."""
    case, memory = run.case, run.memory
    for which, missing in enumerate(case.rounds(), 2):
        run.other_save(case.past, which, without=missing)
        run.nothing(SETTLED, "when a save was loaded")
        saved = dict(memory.bytes)
        if keeps_mark:
            case.fresh(memory, which)
        else:
            memory.clear()
        run.nothing(SETTLED, "when a soft reset cleared the save")
        memory.update(saved)
        run.nothing(SETTLED, "when the save was read again after a soft reset")
        for number in missing:
            if number not in run.unlocked:      # it can come true together with another one
                run.happens(number, "after a soft reset")
    assert run.unlocked == set(case.events), case.name


def check_progress(run):
    """What the player sees: nothing until the guard holds, then how far the save is."""
    case, memory = run.case, run.memory
    case.fresh(memory)
    for number in case.order:
        case.events[number].below(memory)
    run.nothing(60, "while the save settles")
    assert all(item["progress_value"] == 0 for item in run.engine.items()), case.name
    run.nothing(SETTLED, "just below everything")
    for item in run.engine.items():
        if item["progress_target"]:
            event = case.events[item["id"]]
            value = event.value(memory)
            # One that the save is past already is shut and shows nothing.
            expected = value if value < event.target else 0
            assert (item["progress_value"], item["progress_target"]) == (expected, event.target), (case.name, item)


def tool(path, *arguments):
    return subprocess.run([sys.executable, "-X", "utf8", str(path), *map(str, arguments)],
                          capture_output=True, text=True, encoding="utf-8")


def check_text(data, notes):
    """What people read about a set fits it."""
    for achievement in data["achievements"]:
        # An unlock is a moment, so what it says has to be one too, and not a state.
        assert achievement["description"].split()[0] not in ("Have", "Hold", "Own", "Be"), achievement
    size = len(data["achievements"]), sum(a["points"] for a in data["achievements"])
    written = "%d achievements, %d points" % size
    assert written in " ".join((ROOT / "docs" / "games" / notes).read_text(encoding="utf-8").split()), (notes, written)
    return "%d, for %d points" % size


def check_validator(folder, data):
    """What validate.py says about the two fields that are not required."""
    path = folder / f"{data['title_id']}.json"
    good = {"ko": {"title": "가", "description": "나"}}
    for fields, answer in (
            ({"missable": True, "translations": good}, None),
            ({"missable": 1}, "missable"),
            ({"past": "0xH08012340=1"}, None),
            ({"past": ""}, "past"),
            ({"past": "0xH08012340=1;"}, "past"),
            ({"translations": {}}, "at least one language"),
            ({"translations": {"kr": good["ko"]}}, "must be one of"),
            ({"translations": {"ko": {"title": "가"}}}, "nothing else"),
            ({"translations": {"ko": {"title": "가" * 43, "description": "나"}}}, "127 bytes"),
            ({"translations": {"ko": {"title": "가", "description": "나" * 86}}}, "255 bytes"),
            ({"translations": {"ko": {"title": "가", "description": "나\n다"}}}, "can not be shown|cannot be shown")):
        plain = {key: data["achievements"][0][key] for key in ("id", "title", "description", "points", "trigger")}
        path.write_text(json.dumps({**data, "achievements": [{**plain, **fields}]}), encoding="utf-8")
        run = tool(ROOT / "tools" / "validate.py", path)
        said = run.stdout + run.stderr
        assert (run.returncode == 0) == (answer is None), (fields, said)
        assert answer is None or any(part in said for part in answer.split("|")), (fields, said)
    for version in (1.0, True, 2):
        path.write_text(json.dumps({**data, "format": version}), encoding="utf-8")
        run = tool(ROOT / "tools" / "validate.py", path)
        assert run.returncode == 1 and '"format" must be 1' in run.stdout, (version, run.stdout, run.stderr)
    path.write_text(json.dumps({**data, "\ud800": 1}), encoding="utf-8")
    run = tool(ROOT / "tools" / "validate.py", path)
    assert run.returncode == 1 and "1 with problems" in run.stdout, (run.stdout, run.stderr)
    path.unlink()


def check_translations(data):
    """Every text is there in every language, and the numbers in it are those of the English one."""
    for achievement in data["achievements"]:
        texts = achievement["translations"]
        assert list(texts) == ["ko", "zh-cn", "zh-hant"], achievement["id"]
        numbers = sorted(re.findall(r"\d+", achievement["description"].replace(",", "")))
        for language, text in texts.items():
            found = re.findall(r"\d+", text["description"].replace(",", ""))
            lost = [number for number in numbers if number not in found]
            assert not lost, (data["title"], achievement["id"], language, lost)


def check_files(folder):
    """The drafts are what the generators write, and what is not a draft does not become one."""
    drafts = {}
    for path in sorted((ROOT / "drafts").glob("*.json")):
        drafts[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    made = [pokemon_gen6.build("y"), pokemon_gen6.build("alpha-sapphire"), ultra_moon.build()]
    for data in made:
        assert drafts.get(data["title_id"]) == data, f"{data['title_id']}: run its generator again"
    missable = {data["title_id"]: [a["id"] for a in data["achievements"] if a.get("missable")] for data in made}
    assert missable == {"0004000000055E00": [4], "000400000011C500": [38], "00040000001B5100": []}, missable
    for data in made:
        check_translations(data)
    check_validator(folder, made[0])
    numbers = {a["id"] for a in drafts[ultra_moon.TITLE_ID]["achievements"]}
    assert not numbers & {3, 28, 29, 32, 44}, "these ids were something else once"

    listed = (ROOT / "drafts" / "README.md").read_text(encoding="utf-8")
    for data, notes in zip(made, ("pokemon-y.md", "alpha-sapphire.md", "ultra-moon.md")):
        size = check_text(data, notes)
        assert any(data["title_id"] in line and size in line for line in listed.splitlines()), ("drafts/README.md", size)

    # Progress is stored by id: a test set must not mark anything else as earned.
    run = tool(ROOT / "tools" / "make_smoke_set.py", "0004000000FFFF00", folder)
    assert run.returncode == 0, run.stderr
    smoke = json.loads((folder / "0004000000FFFF00.json").read_text(encoding="utf-8"))
    smoke_ids = {a["id"] for a in smoke["achievements"]}
    used = {a["id"] for data in drafts.values() for a in data["achievements"]}
    assert smoke_ids == {9001, 9002, 9003} and max(used) < 9000


def cases():
    draft = {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in (ROOT / "drafts").glob("*.json")}
    yield Case("Pokémon Y", draft["0004000000055E00"], pokemon_y(), trainer(0x08C79C2C, 25),
               lambda memory: memory.write(0x08C79C30, 1, 24))
    yield Case("Pokémon Alpha Sapphire", draft["000400000011C500"], alpha_sapphire(), trainer(0x08C7D350, 26),
               lambda memory: memory.write(0x08C7D354, 1, 27))
    yield Case("Pokémon Ultra Moon", draft["00040000001B5100"], ULTRA_MOON, trainer(0x33012818, 33),
               lambda memory: memory.write(0x3301281C, 1, 32))
    known = {"0004000000055E00", "000400000011C500", "00040000001B5100"}
    assert set(draft) == known, f"no events written down here for {sorted(set(draft) - known)}"


def main(only=None):
    sys.stdout.reconfigure(errors="replace")    # the names of games in any console
    with tempfile.TemporaryDirectory() as folder:
        check_files(Path(folder))
    print("PASS files")

    if find_library() is None:
        print("SKIP sets in the engine: no library. Run: python tools/bench/build_engine.py")
        return 1 if os.environ.get("CI") else 0     # GitHub sets CI, and there it has to be built

    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        for case in cases():
            if only and only != case.data["title_id"]:
                continue
            assert set(case.events) == {a["id"] for a in case.data["achievements"]}, case.name

            def start(ones=(), credit=False):
                return Run(case, folder, ones, credit)

            def start_credit():
                return start(credit=True)

            for check in (check_each_event, check_other_game, check_progress,
                          lambda run: check_after_past(run, 0), lambda run: check_after_past(run, 1),
                          lambda run: check_soft_reset(run, True), lambda run: check_soft_reset(run, False)):
                run = start()
                check(run)
                run.engine.close()
            for check in check_each_event, check_credit, check_other_game:
                run = start_credit()
                check(run)
                run.engine.close()
            run = start(case.around())
            check_each_event(run, far_past=True)
            run.engine.close()
            for make_run, credit in (start, False), (start_credit, True):
                check_loading(make_run, credit)
                check_too_early(make_run, credit)
            print(f"PASS {case.name}: {len(case.events)} achievement(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
