"""Tests for Day 7, Part 1, using only the official example and synthetic data.

Expected coordinates for synthetic inputs are calculated here with Fraction
directly, never with part1's resolver or arithmetic helpers.
"""

import copy
import io
import random
import re
import sys
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

import part1

OFFICIAL_INPUT = """\
A is at 10606,13707
B is +17,-161 from A
C is -91,+60 from D
E is at 10379,13888
G is +0,-0 from H
SHOVEL is between F and C
F is at 9960,13817
D is between E and B
"""
OFFICIAL_COORDINATES = {
    "A": (10606, 13707),
    "B": (10623, 13546),
    "C": (10410, 13777),
    "D": (10501, 13717),
    "E": (10379, 13888),
    "F": (9960, 13817),
    "SHOVEL": (10185, 13797),
}
OFFICIAL_REACHABLE = set(OFFICIAL_COORDINATES)


def location_name(index: int) -> str:
    """Return the index-th name in the sequence A, ..., Z, AA, AB, ..."""
    letters = []
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        letters.append(chr(ord("A") + remainder))
    return "".join(reversed(letters))


def location_names(count: int, start: int = 0) -> list[str]:
    """Return count distinct capital-letter names, never SHOVEL."""
    names = []
    index = start
    while len(names) < count:
        name = location_name(index)
        if name != "SHOVEL":
            names.append(name)
        index += 1
    return names


def resolve(text: str, target: str = "SHOVEL") -> tuple[Fraction, Fraction]:
    return part1.resolve_location(part1.parse_instructions(text), target)


class RecordingInstructions(dict):
    """An instruction dictionary that records which locations are looked up."""

    def __init__(self, *arguments) -> None:
        super().__init__(*arguments)
        self.looked_up: Counter[str] = Counter()

    def __getitem__(self, name: str) -> part1.Instruction:
        self.looked_up[name] += 1
        return super().__getitem__(name)


def reference_meaning(words: list[str]) -> tuple:
    """A key that is equal for two definitions exactly when they always give the same coordinates."""
    if words[0] == "at":
        x, y = words[1].split(",")
        return ("at", int(x), int(y))
    if words[0] == "between":
        first, second = sorted([words[1], words[3]])
        return ("from", 0, 0, first) if first == second else ("between", first, second)
    dx, dy = words[0].split(",")
    return ("from", int(dx), int(dy), words[2])


def resolve_by_repeated_passes(text: str, target: str) -> tuple[Fraction, Fraction]:
    """Reference: sweep the unresolved lines repeatedly, without a dependency stack.

    Definitions of one location that mean the same count once; a location with
    definitions that mean different things is never resolved. Each pass
    resolves every location whose dependencies are already known. It stops as
    soon as the target is known, and fails if a pass makes no progress.
    """
    meanings: dict[str, dict[tuple, list[str]]] = {}
    for line in text.splitlines():
        if line.strip():
            name, words = line.strip().split(" is ")
            words = words.split(" ")
            meanings.setdefault(name, {}).setdefault(reference_meaning(words), words)
    pending = {name: next(iter(options.values())) for name, options in meanings.items() if len(options) == 1}
    known: dict[str, tuple[Fraction, Fraction]] = {}
    while target not in known:
        progress = False
        for name, words in list(pending.items()):
            if words[0] == "at":
                x, y = words[1].split(",")
                known[name] = (Fraction(int(x)), Fraction(int(y)))
            elif words[0] == "between":
                first, second = words[1], words[3]
                if first not in known or second not in known:
                    continue
                known[name] = tuple((known[first][axis] + known[second][axis]) / 2 for axis in (0, 1))
            else:
                dx, dy = words[0].split(",")
                reference = words[2]
                if reference not in known:
                    continue
                known[name] = (known[reference][0] + int(dx), known[reference][1] + int(dy))
            del pending[name]
            progress = True
        if not progress:
            raise ValueError(f"no progress towards {target}")
    return known[target]


class SyntheticCase(NamedTuple):
    text: str
    expected: dict[str, tuple[Fraction, Fraction]]  # every graph location that can be resolved
    reachable: set[str]  # SHOVEL and every location it depends on
    blocked: set[str]  # graph locations that have, or depend on, conflicting definitions


def write_number(generator: random.Random, value: int) -> str:
    """Write a whole number in one of the ways the input allows: with or without a sign, or as -0."""
    if value == 0:
        return generator.choice(["0", "+0", "-0", "+00"])
    if value > 0:
        return generator.choice(["", "+"]) + str(value)
    return str(value)


def equivalent_line(generator: random.Random, name: str, definition: tuple) -> str:
    """Write a location's definition again, in a form that means the same."""
    kind, *values = definition
    if kind == "at":
        x, y = values
        return f"{name} is at {write_number(generator, x)},{write_number(generator, y)}"
    if kind == "from":
        dx, dy, reference = values
        if dx == dy == 0 and generator.random() < 0.5:
            return f"{name} is between {reference} and {reference}"
        return f"{name} is {write_number(generator, dx)},{write_number(generator, dy)} from {reference}"
    first, second = values
    if first == second and generator.random() < 0.5:
        return f"{name} is {write_number(generator, 0)},{write_number(generator, 0)} from {first}"
    if generator.random() < 0.5:
        first, second = second, first
    return f"{name} is between {first} and {second}"


def synthetic_input(
    generator: random.Random, size: int, unrelated: int, duplicates: int = 0, coordinate_range: int = 10**6
) -> SyntheticCase:
    """Generate a shuffled input whose coordinates are known independently of part1.

    Locations are created in dependency order, each from earlier ones, so the
    expected coordinates are known as they are written. SHOVEL is the last.
    Unrelated lines are added: some depend on the graph, some on undefined
    locations, and some form cycles. Half of the duplicates repeat a graph
    location in an equivalent form, possibly one SHOVEL needs; the other half
    give a location SHOVEL never needs a second, different definition.
    """
    names = location_names(size - 1) + ["SHOVEL"]
    expected: dict[str, tuple[Fraction, Fraction]] = {}
    needs: dict[str, tuple[str, ...]] = {}
    definitions: dict[str, tuple] = {}
    lines = []
    for index, name in enumerate(names):
        choice = generator.random()
        if index < 2 or choice < 0.15:
            x, y = (generator.randint(-coordinate_range, coordinate_range) for _ in range(2))
            expected[name] = (Fraction(x), Fraction(y))
            needs[name] = ()
            definitions[name] = ("at", x, y)
            lines.append(f"{name} is at {x},{y}")
        elif choice < 0.6:
            reference = generator.choice(names[:index])
            dx, dy = generator.randint(-1000, 1000), generator.randint(-1000, 1000)
            expected[name] = (expected[reference][0] + dx, expected[reference][1] + dy)
            needs[name] = (reference,)
            definitions[name] = ("from", dx, dy, reference)
            lines.append(f"{name} is {dx:+d},{dy:+d} from {reference}")
        else:
            first, second = generator.choice(names[:index]), generator.choice(names[:index])
            expected[name] = (
                (expected[first][0] + expected[second][0]) / 2,
                (expected[first][1] + expected[second][1]) / 2,
            )
            needs[name] = (first, second)
            definitions[name] = ("between", first, second)
            lines.append(f"{name} is between {first} and {second}")

    reachable = set()
    to_visit = ["SHOVEL"]
    while to_visit:
        name = to_visit.pop()
        if name not in reachable:
            reachable.add(name)
            to_visit.extend(needs[name])

    extra = location_names(3 * unrelated + duplicates + 1, start=10 * size + 1000)
    missing = extra.pop()
    for index in range(unrelated):
        a, b, c = extra[3 * index : 3 * index + 3]
        kind = index % 3
        if kind == 0:
            lines.append(f"{a} is {generator.randint(-9, 9):+d},+0 from {missing}")
        elif kind == 1:
            lines.append(f"{a} is +1,-1 from {b}")
            lines.append(f"{b} is between {a} and {generator.choice(names)}")
        else:
            lines.append(f"{a} is between {generator.choice(names)} and {generator.choice(names)}")

    fresh_names = iter(extra[3 * unrelated :])
    unreachable = [name for name in names if name not in reachable]
    conflicted = set()
    for index in range(duplicates):
        if index % 2 == 0:
            name = generator.choice(names)
            lines.append(equivalent_line(generator, name, definitions[name]))
            continue
        if unreachable and generator.random() < 0.5:
            name = generator.choice(unreachable)
        else:
            name = next(fresh_names)
            lines.append(f"{name} is at {generator.randint(-9, 9)},{generator.randint(-9, 9)}")
        # An x coordinate outside the generated range differs from every other definition.
        lines.append(f"{name} is at {coordinate_range + generator.randint(1, 99)},0")
        conflicted.add(name)

    blocked = set()
    for name in names:
        if name in conflicted or any(dependency in blocked for dependency in needs[name]):
            blocked.add(name)
    generator.shuffle(lines)
    resolvable = {name: point for name, point in expected.items() if name not in blocked}
    return SyntheticCase("\n".join(lines) + "\n", resolvable, reachable, blocked)


class ParsingTests(unittest.TestCase):
    def test_official_example(self) -> None:
        self.assertEqual(
            part1.parse_instructions(OFFICIAL_INPUT),
            {
                "A": part1.Absolute(10606, 13707),
                "B": part1.Relative(17, -161, "A"),
                "C": part1.Relative(-91, 60, "D"),
                "E": part1.Absolute(10379, 13888),
                "G": part1.Relative(0, 0, "H"),
                "SHOVEL": part1.Midpoint("F", "C"),
                "F": part1.Absolute(9960, 13817),
                "D": part1.Midpoint("E", "B"),
            },
        )

    def test_absolute(self) -> None:
        self.assertEqual(part1.parse_instructions("A is at 10606,13707"), {"A": part1.Absolute(10606, 13707)})
        self.assertEqual(part1.parse_instructions("A is at -5,+0"), {"A": part1.Absolute(-5, 0)})

    def test_relative_offsets(self) -> None:
        self.assertEqual(
            part1.parse_instructions("B is +17,-161 from A\nC is -91,+60 from D\nX is 4,5 from Y"),
            {"B": part1.Relative(17, -161, "A"), "C": part1.Relative(-91, 60, "D"), "X": part1.Relative(4, 5, "Y")},
        )

    def test_signed_zero(self) -> None:
        self.assertEqual(
            part1.parse_instructions("G is +0,-0 from H\nK is -0,+0 from H"),
            {"G": part1.Relative(0, 0, "H"), "K": part1.Relative(0, 0, "H")},
        )

    def test_midpoint(self) -> None:
        self.assertEqual(part1.parse_instructions("D is between E and B"), {"D": part1.Midpoint("E", "B")})

    def test_multi_letter_names(self) -> None:
        self.assertEqual(
            part1.parse_instructions("LAVA is between ROCK and ASH\nROCK is -3,+44 from VOLCANO"),
            {"LAVA": part1.Midpoint("ROCK", "ASH"), "ROCK": part1.Relative(-3, 44, "VOLCANO")},
        )

    def test_shovel_is_matched_exactly(self) -> None:
        text = "SHOVELS is at 1,1\nBIGSHOVEL is at 2,2\nSHOVEL is at 3,3\nSHOVE is at 4,4"
        self.assertEqual(set(part1.parse_instructions(text)), {"SHOVELS", "BIGSHOVEL", "SHOVEL", "SHOVE"})
        self.assertEqual(resolve(text), (3, 3))
        with self.assertRaisesRegex(ValueError, "location SHOVEL is not defined"):
            resolve("SHOVELS is at 1,1\nBIGSHOVEL is at 2,2")

    def test_blank_lines_and_surrounding_whitespace(self) -> None:
        self.assertEqual(
            part1.parse_instructions("\n  A is at 1,2  \r\n\nB is +1,+1 from A\n\n"),
            {"A": part1.Absolute(1, 2), "B": part1.Relative(1, 1, "A")},
        )

    def test_order_does_not_matter(self) -> None:
        generator = random.Random(7)
        lines = OFFICIAL_INPUT.splitlines()
        for _ in range(20):
            generator.shuffle(lines)
            text = "\n".join(lines)
            with self.subTest(text=text):
                self.assertEqual(part1.parse_instructions(text), part1.parse_instructions(OFFICIAL_INPUT))
                self.assertEqual(resolve(text), (10185, 13797))

    def test_undefined_references_are_not_a_parsing_error(self) -> None:
        self.assertEqual(part1.parse_instructions("G is +0,-0 from H"), {"G": part1.Relative(0, 0, "H")})

    def test_duplicate_definitions_are_merged_not_rejected(self) -> None:
        # Identical definitions become one instruction; different ones become a Conflict, not an error.
        self.assertEqual(
            part1.parse_instructions("A is at 1,2\nB is at 0,0\nA is at 1,2"),
            {"A": part1.Absolute(1, 2), "B": part1.Absolute(0, 0)},
        )
        self.assertEqual(
            part1.parse_instructions("A is at 1,2\nB is at 0,0\nA is +1,+1 from B\nA is at +1,+2"),
            {
                "A": part1.Conflict(((part1.Absolute(1, 2), (1, 4)), (part1.Relative(1, 1, "B"), (3,)))),
                "B": part1.Absolute(0, 0),
            },
        )

    def test_a_malformed_duplicate_is_still_a_parsing_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "^line 2: unrecognised instruction 'near B'$"):
            part1.parse_instructions("A is at 1,2\nA is near B")

    def test_empty_input(self) -> None:
        for text in ("", "\n  \n\n"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "no location definitions"):
                    part1.parse_instructions(text)

    def test_malformed_lines(self) -> None:
        cases = {
            "A at 1,2": "expected 'NAME is INSTRUCTION'",
            "A is": "expected 'NAME is INSTRUCTION'",
            "a is at 1,2": "capital letters, got 'a'",
            "A1 is at 1,2": "capital letters, got 'A1'",
            "A  is at 1,2": "capital letters, got 'A '",
            "is at 1,2": "expected 'NAME is INSTRUCTION'",
            "Ä is at 1,2": "capital letters",
            "A is  at 1,2": "unrecognised instruction ' at 1,2'",
            "A is at 1, 2": "unrecognised instruction",
            "A is at 1.5,2": "unrecognised instruction",
            "A is at 1,2,3": "unrecognised instruction",
            "A is at 1": "unrecognised instruction",
            "A is at ++1,2": "unrecognised instruction",
            "A is at ٣,2": "unrecognised instruction",
            "A is at 1,2 is": "unrecognised instruction",
            "A is +1-1 from B": "unrecognised instruction",
            "A is +1,-1 from": "unrecognised instruction",
            "A is +1,-1 from b": "unrecognised instruction",
            "A is +1,-1 from B and C": "unrecognised instruction",
            "A is +1,-1 to B": "unrecognised instruction",
            "A is between B": "unrecognised instruction",
            "A is between B and": "unrecognised instruction",
            "A is between B or C": "unrecognised instruction",
            "A is between B and C and D": "unrecognised instruction",
            "A is near B": "unrecognised instruction",
        }
        for line, message in cases.items():
            with self.subTest(line=line):
                with self.assertRaisesRegex(ValueError, message):
                    part1.parse_instructions(f"B is at 0,0\n{line}")
                with self.assertRaisesRegex(ValueError, "^line 2: "):
                    part1.parse_instructions(f"B is at 0,0\n{line}")


class ArithmeticTests(unittest.TestCase):
    def test_offsets_in_every_direction(self) -> None:
        start = (Fraction(-5), Fraction(7))
        self.assertEqual(part1.offset_point(start, 3, -10), (-2, -3))
        self.assertEqual(part1.offset_point(start, -3, 10), (-8, 17))
        self.assertEqual(part1.offset_point(start, 0, 0), start)

    def test_x_and_y_stay_in_order(self) -> None:
        self.assertEqual(resolve("A is at 1,2\nSHOVEL is +10,+20 from A"), (11, 22))
        self.assertEqual(resolve("A is at 1,2\nB is at 3,8\nSHOVEL is between A and B"), (2, 5))

    def test_midpoint_across_zero(self) -> None:
        self.assertEqual(part1.midpoint((Fraction(-3), Fraction(5)), (Fraction(3), Fraction(-5))), (0, 0))
        self.assertEqual(
            part1.midpoint((Fraction(-3), Fraction(-4)), (Fraction(2), Fraction(1))),
            (Fraction(-1, 2), Fraction(-3, 2)),
        )

    def test_negative_coordinates(self) -> None:
        self.assertEqual(resolve("A is at -100,-200\nSHOVEL is -5,-6 from A"), (-105, -206))

    def test_fractional_steps_can_end_on_whole_numbers(self) -> None:
        text = "\n".join(
            [
                "A is at 0,0",
                "B is at 1,1",
                "C is at 2,1",
                "P is between A and B",  # (1/2, 1/2)
                "Q is +1,+0 from P",  # (3/2, 1/2)
                "R is between P and C",  # (5/4, 3/4)
                "SHOVEL is between Q and R",  # (11/8, 5/8)
            ]
        )
        self.assertEqual(resolve(text, "P"), (Fraction(1, 2), Fraction(1, 2)))
        self.assertEqual(resolve(text), (Fraction(11, 8), Fraction(5, 8)))
        whole = "A is at 0,0\nB is at 1,3\nC is at 1,0\nD is at 2,1\nM is between A and B\nN is between C and D\nSHOVEL is between M and N"
        self.assertEqual(resolve(whole, "M"), (Fraction(1, 2), Fraction(3, 2)))
        self.assertEqual(part1.whole_number_coordinates("SHOVEL", resolve(whole)), (1, 1))

    def test_fractional_result_is_reported_not_rounded(self) -> None:
        point = resolve("A is at 0,0\nB is at 1,-3\nSHOVEL is between A and B")
        self.assertEqual(point, (Fraction(1, 2), Fraction(-3, 2)))
        with self.assertRaisesRegex(ValueError, r"SHOVEL is at \(1/2, -3/2\), which is not a pair of whole numbers"):
            part1.whole_number_coordinates("SHOVEL", point)

    def test_integers_too_large_for_floating_point(self) -> None:
        big = 2**60
        text = f"A is at {big + 1},{-(big + 1)}\nB is at {big + 3},{-(big + 5)}\nM is between A and B\nSHOVEL is +1,-1 from M"
        self.assertEqual(resolve(text, "M"), (big + 2, -(big + 3)))
        self.assertEqual(resolve(text), (big + 3, -(big + 4)))
        self.assertNotEqual(float(big + 1), big + 1)


class ResolutionTests(unittest.TestCase):
    def test_official_example(self) -> None:
        self.assertEqual(resolve(OFFICIAL_INPUT), (10185, 13797))

    def test_every_official_location(self) -> None:
        instructions = part1.parse_instructions(OFFICIAL_INPUT)
        for name, coordinates in OFFICIAL_COORDINATES.items():
            with self.subTest(name=name):
                self.assertEqual(part1.resolve_location(instructions, name), coordinates)

    def test_official_example_never_touches_g_or_h(self) -> None:
        instructions = RecordingInstructions(part1.parse_instructions(OFFICIAL_INPUT))
        with patch.object(part1, "evaluate", wraps=part1.evaluate) as evaluate:
            self.assertEqual(part1.resolve_location(instructions, "SHOVEL"), (10185, 13797))
        self.assertEqual(set(instructions.looked_up), OFFICIAL_REACHABLE)
        self.assertEqual(evaluate.call_count, len(OFFICIAL_REACHABLE))
        with self.assertRaisesRegex(ValueError, "G depends on H, which is not defined"):
            part1.resolve_location(instructions, "G")

    def test_target_kinds(self) -> None:
        self.assertEqual(resolve("SHOVEL is at -4,9"), (-4, 9))
        self.assertEqual(resolve("A is at 1,1\nSHOVEL is -4,+9 from A"), (-3, 10))
        self.assertEqual(resolve("A is at 1,1\nB is at 5,-3\nSHOVEL is between A and B"), (3, -1))

    def test_other_targets(self) -> None:
        text = "A is at 1,1\nB is +2,+2 from A\nSHOVEL is +3,+3 from B"
        self.assertEqual(resolve(text, "A"), (1, 1))
        self.assertEqual(resolve(text, "B"), (3, 3))

    def test_nested_midpoints(self) -> None:
        text = "\n".join(
            [
                "A is at 0,0",
                "B is at 8,0",
                "C is at 0,8",
                "AB is between A and B",  # (4, 0)
                "AC is between A and C",  # (0, 4)
                "INNER is between AB and AC",  # (2, 2)
                "SHOVEL is between INNER and B",  # (5, 1)
            ]
        )
        self.assertEqual(resolve(text, "INNER"), (2, 2))
        self.assertEqual(resolve(text), (5, 1))

    def test_mixed_instructions(self) -> None:
        text = "\n".join(
            [
                "SHOVEL is -10,+3 from TOP",
                "TOP is between LEFT and RIGHT",
                "RIGHT is +20,+0 from BASE",
                "LEFT is between BASE and FAR",
                "FAR is at 100,-50",
                "BASE is at -20,10",
            ]
        )
        # BASE (-20, 10), FAR (100, -50), LEFT (40, -20), RIGHT (0, 10), TOP (20, -5).
        self.assertEqual(resolve(text, "TOP"), (20, -5))
        self.assertEqual(resolve(text), (10, -2))

    def test_midpoint_of_one_location_with_itself(self) -> None:
        self.assertEqual(resolve("A is at 7,-3\nSHOVEL is between A and A"), (7, -3))

    def test_shared_dependency_is_not_a_cycle_and_is_resolved_once(self) -> None:
        text = "ROOT is at 0,0\nLEFT is -2,+0 from ROOT\nRIGHT is +4,+0 from ROOT\nSHOVEL is between LEFT and RIGHT"
        instructions = RecordingInstructions(part1.parse_instructions(text))
        with patch.object(part1, "evaluate", wraps=part1.evaluate) as evaluate:
            self.assertEqual(part1.resolve_location(instructions, "SHOVEL"), (1, 0))
        self.assertEqual(evaluate.call_count, 4)

    def test_converging_branches(self) -> None:
        # Eight branches all start from ROOT, and are combined pairwise up to SHOVEL.
        lines = ["ROOT is at 0,0"]
        layer = []
        for index, name in enumerate(location_names(8, start=100)):
            lines.append(f"{name} is {2 * index:+d},{-2 * index:+d} from ROOT")
            layer.append(name)
        names = iter(location_names(6, start=200))
        while len(layer) > 2:
            next_layer = []
            for first, second in zip(layer[::2], layer[1::2]):
                name = next(names)
                lines.append(f"{name} is between {first} and {second}")
                next_layer.append(name)
            layer = next_layer
        lines.append(f"SHOVEL is between {layer[0]} and {layer[1]}")
        instructions = RecordingInstructions(part1.parse_instructions("\n".join(lines)))
        with patch.object(part1, "evaluate", wraps=part1.evaluate) as evaluate:
            self.assertEqual(part1.resolve_location(instructions, "SHOVEL"), (7, -7))
        self.assertEqual(evaluate.call_count, len(lines))
        self.assertEqual(instructions.looked_up["ROOT"], 1)

    def test_diamond_ladder_evaluates_each_location_once(self) -> None:
        # Each rung joins two paths again, so there are 2**12 routes from SHOVEL to the base.
        lines = ["L is at 0,0"]
        previous = "L"
        for left, right, joined in zip(*[iter(location_names(36, start=500))] * 3):
            lines += [f"{left} is +1,+0 from {previous}", f"{right} is +0,+1 from {previous}"]
            lines.append(f"{joined} is between {left} and {right}")
            previous = joined
        lines.append(f"SHOVEL is +0,+0 from {previous}")
        instructions = RecordingInstructions(part1.parse_instructions("\n".join(lines)))
        with patch.object(part1, "evaluate", wraps=part1.evaluate) as evaluate:
            self.assertEqual(part1.resolve_location(instructions, "SHOVEL"), (6, 6))
        self.assertEqual(evaluate.call_count, len(lines))
        # A location is inspected once, plus once more for each dependency it waits on.
        self.assertTrue(all(count <= 3 for count in instructions.looked_up.values()))

    def test_does_not_change_the_instructions(self) -> None:
        instructions = part1.parse_instructions(OFFICIAL_INPUT)
        original = copy.deepcopy(instructions)
        part1.resolve_location(instructions, "SHOVEL")
        self.assertEqual(instructions, original)

    def test_independent_calls_share_no_state(self) -> None:
        first = part1.parse_instructions("A is at 1,1\nSHOVEL is +1,+0 from A")
        second = part1.parse_instructions("A is at 50,50\nSHOVEL is +1,+0 from A")
        self.assertEqual(part1.resolve_location(first, "SHOVEL"), (2, 1))
        self.assertEqual(part1.resolve_location(second, "SHOVEL"), (51, 50))
        self.assertEqual(part1.resolve_location(first, "SHOVEL"), (2, 1))

    def test_unrelated_missing_references_and_cycles_are_ignored(self) -> None:
        text = "\n".join(
            [
                "SHOVEL is +1,+1 from A",
                "A is at 0,0",
                "X is +1,+0 from NOWHERE",
                "P is between Q and A",
                "Q is -1,+1 from P",
                "SELF is +0,+0 from SELF",
            ]
        )
        instructions = RecordingInstructions(part1.parse_instructions(text))
        self.assertEqual(part1.resolve_location(instructions, "SHOVEL"), (1, 1))
        self.assertEqual(set(instructions.looked_up), {"SHOVEL", "A"})

    def test_many_unrelated_definitions_are_never_looked_up(self) -> None:
        generator = random.Random(70)
        case = synthetic_input(generator, size=50, unrelated=20_000)
        instructions = RecordingInstructions(part1.parse_instructions(case.text))
        self.assertGreater(len(instructions), 20_000)
        self.assertEqual(part1.resolve_location(instructions, "SHOVEL"), case.expected["SHOVEL"])
        self.assertEqual(set(instructions.looked_up), case.reachable)

    def test_missing_required_location(self) -> None:
        cases = {
            "SHOVEL is +1,+1 from A": "location SHOVEL depends on A, which is not defined",
            "A is at 0,0\nSHOVEL is between A and B": "location SHOVEL depends on B, which is not defined",
            "SHOVEL is between A and B\nA is +1,+1 from C": "location A depends on C, which is not defined",
            "A is at 1,1": "location SHOVEL is not defined",
        }
        for text, message in cases.items():
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, f"^{message}$"):
                    resolve(text)

    def test_circular_dependencies(self) -> None:
        cases = {
            "SHOVEL is +1,+1 from SHOVEL": "SHOVEL -> SHOVEL",
            "SHOVEL is between A and SHOVEL\nA is at 0,0": "SHOVEL -> SHOVEL",
            "SHOVEL is +0,+1 from A\nA is +1,+0 from A": "A -> A",
            "SHOVEL is +1,+1 from A\nA is between B and C\nB is at 0,0\nC is -1,+0 from D\nD is +2,+2 from A": "A -> C -> D -> A",
        }
        for text, chain in cases.items():
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, f"^circular dependency: {chain}$"):
                    resolve(text)

    def test_chain_longer_than_the_recursion_limit(self) -> None:
        length = 50_000
        self.assertGreater(length, sys.getrecursionlimit())
        names = location_names(length)
        lines = [f"{names[0]} is at -7,3"]
        lines += [f"{name} is +1,-2 from {previous}" for previous, name in zip(names, names[1:])]
        lines.append(f"SHOVEL is between {names[-1]} and {names[-1]}")
        random.Random(71).shuffle(lines)
        self.assertEqual(resolve("\n".join(lines)), (-7 + length - 1, 3 - 2 * (length - 1)))


class ReferenceComparisonTests(unittest.TestCase):
    def test_reference_on_the_official_example(self) -> None:
        for name, coordinates in OFFICIAL_COORDINATES.items():
            self.assertEqual(resolve_by_repeated_passes(OFFICIAL_INPUT, name), coordinates)

    def test_reference_fails_without_progress(self) -> None:
        for text in (
            "SHOVEL is +1,+0 from A\nA is +0,+1 from SHOVEL",
            "A is at 10,20\nA is at 30,40\nSHOVEL is +2,+4 from A",
        ):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "no progress"):
                    resolve_by_repeated_passes(text, "SHOVEL")

    def test_reference_merges_duplicates_by_meaning(self) -> None:
        text = "A is at 10,20\nA is at +10,+20\nM is between A and B\nM is between B and A\nB is at 0,0\nSHOVEL is +0,-0 from M\nSHOVEL is between M and M\nC is at 1,1\nC is at 2,2"
        self.assertEqual(resolve_by_repeated_passes(text, "SHOVEL"), (5, 10))

    def test_synthetic_graphs(self) -> None:
        """The resolver, the reference and the generated coordinates must agree."""
        generator = random.Random(2026)
        for number in range(60):
            size = generator.choice([2, 5, 20, 100, 400])
            case = synthetic_input(
                generator, size, unrelated=generator.randint(0, 60), duplicates=generator.randint(0, 40)
            )
            instructions = RecordingInstructions(part1.parse_instructions(case.text))
            with self.subTest(case=number, size=size):
                coordinates = part1.resolve_location(instructions, "SHOVEL")
                self.assertEqual(coordinates, case.expected["SHOVEL"])
                self.assertEqual(resolve_by_repeated_passes(case.text, "SHOVEL"), case.expected["SHOVEL"])
                self.assertEqual(set(instructions.looked_up), case.reachable)

    def test_synthetic_graphs_with_large_coordinates(self) -> None:
        # Coordinates up to 10**18 need more precision than a float's 53 bits.
        generator = random.Random(2028)
        for number in range(20):
            case = synthetic_input(generator, size=100, unrelated=10, duplicates=10, coordinate_range=10**18)
            with self.subTest(case=number):
                self.assertEqual(resolve(case.text), case.expected["SHOVEL"])
                self.assertEqual(resolve_by_repeated_passes(case.text, "SHOVEL"), case.expected["SHOVEL"])

    def test_every_location_of_a_synthetic_graph(self) -> None:
        generator = random.Random(2027)
        case = synthetic_input(generator, size=60, unrelated=10, duplicates=30)
        self.assertTrue(case.blocked, "the generated graph should include unreachable conflicts")
        instructions = part1.parse_instructions(case.text)
        for name, coordinates in case.expected.items():
            with self.subTest(name=name):
                self.assertEqual(part1.resolve_location(instructions, name), coordinates)
                self.assertEqual(resolve_by_repeated_passes(case.text, name), coordinates)
        for name in case.blocked:
            with self.subTest(blocked=name):
                with self.assertRaisesRegex(ValueError, "has conflicting definitions"):
                    part1.resolve_location(instructions, name)
                with self.assertRaisesRegex(ValueError, "no progress"):
                    resolve_by_repeated_passes(case.text, name)


def describe_line_numbers(numbers: list[int]) -> str:
    """Expected wording for a list of line numbers in diagnostics."""
    if len(numbers) == 1:
        return f"line {numbers[0]}"
    return "lines " + ", ".join(map(str, numbers[:-1])) + f" and {numbers[-1]}"


class DuplicateDefinitionTests(unittest.TestCase):
    UNRELATED_CONFLICT = "A is at 10,20\nSHOVEL is +2,+4 from A\nB is at 30,40\nB is at 50,60\n"
    REQUIRED_CONFLICT = "A is at 10,20\nA is at 30,40\nSHOVEL is +2,+4 from A\n"

    def assert_conflict(self, text: str, message: str, target: str = "SHOVEL") -> None:
        with self.assertRaisesRegex(ValueError, f"^{re.escape(message)}$"):
            resolve(text, target)

    def test_identical_absolute_definitions(self) -> None:
        text = "A is at 10,-20\nA is at 10,-20\nSHOVEL is +1,+1 from A\nA is at +10,-20\nA is at 010,-020"
        self.assertEqual(part1.parse_instructions(text)["A"], part1.Absolute(10, -20))
        self.assertEqual(resolve(text), (11, -19))

    def test_identical_relative_definitions(self) -> None:
        text = "A is at 0,0\nB is +3,-4 from A\nSHOVEL is +1,+1 from B\nB is 3,-4 from A\nB is +3,-4 from A"
        self.assertEqual(part1.parse_instructions(text)["B"], part1.Relative(3, -4, "A"))
        self.assertEqual(resolve(text), (4, -3))

    def test_identical_midpoint_definitions(self) -> None:
        text = "\n".join(
            [
                "A is at 0,0",
                "B is at 4,8",
                "M is between A and B",
                "M is between A and B",
                "M is between B and A",  # the order of a midpoint's locations does not change it
                "SHOVEL is between M and M",
                "SHOVEL is +0,-0 from M",  # the midpoint of M with itself is M
            ]
        )
        instructions = part1.parse_instructions(text)
        self.assertEqual(instructions["M"], part1.Midpoint("A", "B"))
        self.assertEqual(instructions["SHOVEL"], part1.Midpoint("M", "M"))
        self.assertEqual(resolve(text), (2, 4))

    def test_equivalent_signed_zero_definitions(self) -> None:
        zeros = ["+0,-0", "-0,+0", "0,0", "+0,+0", "-0,-0", "+00,-000"]
        text = "\n".join(
            ["A is at 7,-7"] + [f"SHOVEL is {zero} from A" for zero in zeros] + [f"B is at {zero}" for zero in zeros]
        )
        instructions = part1.parse_instructions(text)
        self.assertEqual(instructions["SHOVEL"], part1.Relative(0, 0, "A"))
        self.assertEqual(instructions["B"], part1.Absolute(0, 0))
        self.assertEqual(resolve(text), (7, -7))
        self.assertEqual(resolve(text, "B"), (0, 0))

    def test_conflict_in_an_unrelated_location_is_ignored(self) -> None:
        instructions = RecordingInstructions(part1.parse_instructions(self.UNRELATED_CONFLICT))
        self.assertEqual(
            instructions["B"], part1.Conflict(((part1.Absolute(30, 40), (3,)), (part1.Absolute(50, 60), (4,))))
        )
        instructions.looked_up.clear()
        self.assertEqual(part1.resolve_location(instructions, "SHOVEL"), (12, 24))
        self.assertEqual(set(instructions.looked_up), {"SHOVEL", "A"})

    def test_conflict_in_a_required_location(self) -> None:
        self.assert_conflict(
            self.REQUIRED_CONFLICT,
            "location A has conflicting definitions: 'at 10,20' on line 1; 'at 30,40' on line 2 (required via SHOVEL -> A)",
        )

    def test_conflict_in_shovel(self) -> None:
        text = "A is at 1,1\nSHOVEL is 1,0 from A\nSHOVEL is between A and B\nSHOVEL is +1,+0 from A"
        self.assert_conflict(
            text, "location SHOVEL has conflicting definitions: '+1,+0 from A' on lines 2 and 4; 'between A and B' on line 3"
        )

    def test_conflict_several_levels_deep(self) -> None:
        text = "\n".join(
            [
                "SHOVEL is between TOP and SIDE",
                "SIDE is at 0,0",
                "TOP is +1,+1 from MID",
                "MID is between SIDE and LOW",  # SIDE is resolved and popped before LOW is reached
                "LOW is -5,+5 from BASE",
                "BASE is at 1,2",
                "BASE is at 1,3",
            ]
        )
        self.assert_conflict(
            text,
            "location BASE has conflicting definitions: 'at 1,2' on line 6; 'at 1,3' on line 7 "
            "(required via SHOVEL -> TOP -> MID -> LOW -> BASE)",
        )
        self.assertEqual(resolve(text, "SIDE"), (0, 0))

    def test_partial_conflict_among_identical_repeats(self) -> None:
        text = "\n".join(
            [
                "SHOVEL is +0,+0 from P",
                "P is at 1,2",
                "P is between A and B",
                "P is at +1,+2",
                "P is -1,+1 from A",
                "P is between B and A",
                "P is at 1,2",
            ]
        )
        self.assertEqual(
            part1.parse_instructions(text)["P"],
            part1.Conflict(
                (
                    (part1.Absolute(1, 2), (2, 4, 7)),
                    (part1.Midpoint("A", "B"), (3, 6)),
                    (part1.Relative(-1, 1, "A"), (5,)),
                )
            ),
        )
        self.assert_conflict(
            text,
            "location P has conflicting definitions: 'at 1,2' on lines 2, 4 and 7; 'between A and B' on lines 3 and 6; "
            "'-1,+1 from A' on line 5 (required via SHOVEL -> P)",
        )

    def test_duplicates_in_any_order(self) -> None:
        generator = random.Random(73)
        resolvable = self.UNRELATED_CONFLICT.splitlines() + ["A is at +10,+20", "C is between A and B", "C is between B and A"]
        required = self.REQUIRED_CONFLICT.splitlines() + ["A is at +10,+020"]
        for _ in range(30):
            generator.shuffle(resolvable)
            generator.shuffle(required)
            with self.subTest(resolvable=resolvable, required=required):
                self.assertEqual(resolve("\n".join(resolvable)), (12, 24))
                b_lines = [index + 1 for index, line in enumerate(resolvable) if line.startswith("B is")]
                self.assertEqual(
                    part1.parse_instructions("\n".join(resolvable))["B"],
                    part1.Conflict(
                        tuple(
                            (part1.Absolute(*map(int, resolvable[line - 1][8:].split(","))), (line,))
                            for line in b_lines
                        )
                    ),
                )
                first = [index + 1 for index, line in enumerate(required) if line.startswith("A is at") and "10" in line]
                second = [index + 1 for index, line in enumerate(required) if line == "A is at 30,40"]
                options = [("'at 10,20'", first), ("'at 30,40'", second)]
                options.sort(key=lambda option: option[1][0])  # listed in order of first appearance
                self.assert_conflict(
                    "\n".join(required),
                    "location A has conflicting definitions: "
                    + "; ".join(f"{wording} on {describe_line_numbers(lines)}" for wording, lines in options)
                    + " (required via SHOVEL -> A)",
                )

    def test_many_unrelated_duplicates_do_not_change_the_result(self) -> None:
        generator = random.Random(74)
        case = synthetic_input(generator, size=60, unrelated=100, duplicates=20_000)
        instructions = RecordingInstructions(part1.parse_instructions(case.text))
        conflicts = sum(isinstance(definition, part1.Conflict) for definition in instructions.values())
        self.assertGreater(conflicts, 4_000)
        self.assertEqual(part1.resolve_location(instructions, "SHOVEL"), case.expected["SHOVEL"])
        self.assertEqual(set(instructions.looked_up), case.reachable)
        # SHOVEL's dependencies are only ever repeated in equivalent forms, so removing every
        # repeated definition (keeping each name's first) must give the same answer.
        first_definitions: dict[str, str] = {}
        for line in case.text.splitlines():
            first_definitions.setdefault(line.split(" is ")[0], line)
        self.assertEqual(resolve("\n".join(first_definitions.values())), case.expected["SHOVEL"])
        self.assertEqual(resolve_by_repeated_passes(case.text, "SHOVEL"), case.expected["SHOVEL"])

    def test_resolution_preserves_instructions_with_duplicates(self) -> None:
        text = "A is at 10,20\nA is at 10,20\nB is at 30,40\nB is at 50,60\nSHOVEL is +2,+4 from A\nC is +1,+1 from B"
        instructions = part1.parse_instructions(text)
        original = copy.deepcopy(instructions)
        self.assertEqual(part1.resolve_location(instructions, "SHOVEL"), (12, 24))
        for target in ("B", "C"):
            with self.assertRaisesRegex(ValueError, "location B has conflicting definitions"):
                part1.resolve_location(instructions, target)
        self.assertEqual(instructions, original)


class MainTests(unittest.TestCase):
    def run_main(self, input_text: str | None) -> tuple[int, str, str]:
        """Run main() against a temporary input file, or a missing one if None."""
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "input.txt"
            if input_text is not None:
                input_path.write_text(input_text, encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with (
                patch.object(part1, "INPUT_PATH", input_path),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                exit_code = part1.main()
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def test_prints_x_comma_y(self) -> None:
        self.assertEqual(self.run_main(OFFICIAL_INPUT), (0, "10185,13797\n", ""))
        self.assertEqual(self.run_main("A is at -3,0\nSHOVEL is -2,-5 from A\n"), (0, "-5,-5\n", ""))
        self.assertEqual(self.run_main(DuplicateDefinitionTests.UNRELATED_CONFLICT), (0, "12,24\n", ""))

    def test_reports_failures_on_stderr_with_exit_code_one(self) -> None:
        cases = {
            "missing file": (None, "Error: "),
            "empty file": ("", "Error: the input contains no location definitions"),
            "malformed line": ("A is at 0,0\nB is near A\n", "Error: line 2: unrecognised instruction 'near A'"),
            "conflicting required location": (
                DuplicateDefinitionTests.REQUIRED_CONFLICT,
                "Error: location A has conflicting definitions: 'at 10,20' on line 1; 'at 30,40' on line 2 (required via SHOVEL -> A)\n",
            ),
            "no shovel": ("A is at 0,0\n", "Error: location SHOVEL is not defined"),
            "missing dependency": ("SHOVEL is +1,+1 from A\n", "Error: location SHOVEL depends on A, which is not defined"),
            "cycle": ("SHOVEL is +1,+1 from A\nA is -1,-1 from SHOVEL\n", "Error: circular dependency: SHOVEL -> A -> SHOVEL"),
            "fractional answer": ("A is at 0,0\nB is at 1,1\nSHOVEL is between A and B\n", "Error: SHOVEL is at (1/2, 1/2)"),
        }
        for name, (input_text, message) in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = self.run_main(input_text)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith(message), stderr)


if __name__ == "__main__":
    unittest.main()
