"""Tests for Day 7, Part 2, using only synthetic data and temporary files.

Expected coordinates come from hand calculations in the comments, from
coordinates chosen before the equations were written, or from an independent
dense Gauss-Jordan reference that shares no code with part2.
"""

import copy
import io
import random
import re
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

import part1
import part2

EXAMPLES = {
    "reverse relative relationships": (
        "A is at 100,200\nB is +10,+20 from A\nB is +5,+5 from C\nD is +2,+3 from C\nD is +1,+1 from X\n",
        "106,217",
    ),
    "identifiable despite free locations": (
        "A is at 10,20\nA is between B and C\nD is between B and C\nD is +3,+4 from X\n",
        "7,16",
    ),
    "connected but not identifiable": (
        "A is at 10,20\nA is between B and X\n",
        "Error: location X cannot be uniquely determined from its connected equations (equations: 2, locations: 3, rank: 2)",
    ),
    "inconsistent connected equations": (
        "A is at 10,20\nX is +1,+2 from A\nX is +3,+4 from A\n",
        "Error: the equations connected to X are inconsistent: line 3 contradicts the equations before it (it reduces to 0 = (2, 2))",
    ),
    "unrelated inconsistency": ("A is at 10,20\nX is +1,+2 from A\nB is at 30,40\nB is at 50,60\n", "11,22"),
}
EXAMPLE_2 = EXAMPLES["identifiable despite free locations"][0]
EXAMPLE_3 = EXAMPLES["connected but not identifiable"][0]


def solve(text: str, target: str = "X") -> tuple[Fraction, Fraction]:
    return part2.solve_location(part2.parse_equations(text), target)


def run(module, input_text: str | None) -> tuple[int, str, str]:
    """Run module.main() on a temporary input file (missing if None); return exit code, stdout, stderr.

    Both parts' input paths are redirected, so no test can ever read input.txt.
    """
    with tempfile.TemporaryDirectory() as directory:
        input_path = Path(directory) / "input.txt"
        if input_text is not None:
            input_path.write_text(input_text, encoding="utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(part1, "INPUT_PATH", input_path),
            patch.object(part2, "INPUT_PATH", input_path),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            exit_code = module.main()
    return exit_code, stdout.getvalue(), stderr.getvalue()


def cli_result(expected: str) -> tuple[int, str, str]:
    """The (exit code, stdout, stderr) of a run that prints expected: coordinates or an error."""
    if expected.startswith("Error: "):
        return 1, "", expected + "\n"
    return 0, expected + "\n", ""


def location_names(count: int, start: int = 0) -> list[str]:
    """Return count distinct capital-letter names (A, ..., Z, AA, ...), never X or SHOVEL."""
    names = []
    index = start
    while len(names) < count:
        letters = []
        remaining = index + 1
        while remaining:
            remaining, remainder = divmod(remaining - 1, 26)
            letters.append(chr(ord("A") + remainder))
        name = "".join(reversed(letters))
        if name not in ("X", "SHOVEL"):
            names.append(name)
        index += 1
    return names


# Independent reference: dense Gauss-Jordan elimination on the target's component.


class ReferenceResult(NamedTuple):
    locations: int  # locations in the target's component (0 if the target is in no equation)
    rank: int
    consistent_x: bool
    consistent_y: bool
    identifiable: bool
    coordinates: tuple[Fraction, Fraction] | None


def reference_equations(text: str) -> list[tuple[dict[str, Fraction], tuple[Fraction, Fraction]]]:
    """Parse by splitting words, add up repeated locations, and drop zero coefficients."""
    equations = []
    for line in text.splitlines():
        if not line.strip():
            continue
        name, words = line.strip().split(" is ")
        words = words.split(" ")
        terms: Counter[str] = Counter({name: 1})
        if words[0] == "at":
            rhs = tuple(int(value) for value in words[1].split(","))
        elif words[0] == "between":
            terms[name] += 1
            terms[words[1]] -= 1
            terms[words[3]] -= 1
            rhs = (0, 0)
        else:
            terms[words[2]] -= 1
            rhs = tuple(int(value) for value in words[0].split(","))
        coefficients = {location: Fraction(value) for location, value in terms.items() if value}
        equations.append((coefficients, (Fraction(rhs[0]), Fraction(rhs[1]))))
    return equations


def gauss_jordan(matrix: list[list[Fraction]], width: int) -> tuple[list[list[Fraction]], list[int]]:
    """Return the reduced row echelon form over the first width columns, and its pivot columns."""
    rows = [row[:] for row in matrix]
    pivots = []
    for column in range(width):
        top = len(pivots)
        chosen = next((r for r in range(top, len(rows)) if rows[r][column] != 0), None)
        if chosen is None:
            continue
        rows[top], rows[chosen] = rows[chosen], rows[top]
        rows[top] = [value / rows[top][column] for value in rows[top]]
        for r in range(len(rows)):
            if r != top and rows[r][column] != 0:
                factor = rows[r][column]
                rows[r] = [value - factor * pivot_value for value, pivot_value in zip(rows[r], rows[top])]
        pivots.append(column)
    return rows, pivots


def reference_solve(text: str, target: str) -> ReferenceResult:
    """Classify the target, and find its coordinates if they are fixed, with dense matrices."""
    equations = reference_equations(text)
    # Grow the component by sweeping every equation until nothing new joins.
    locations = {target}
    included = [False] * len(equations)
    changed = True
    while changed:
        changed = False
        for position, (coefficients, _) in enumerate(equations):
            if not included[position] and locations & coefficients.keys():
                included[position] = True
                locations |= coefficients.keys()
                changed = True
    rows = [equation for equation, chosen in zip(equations, included) if chosen]
    if not rows:
        return ReferenceResult(0, 0, True, True, False, None)
    columns = sorted(locations)
    width = len(columns)
    matrix = [[coefficients.get(column, Fraction(0)) for column in columns] + list(rhs) for coefficients, rhs in rows]
    reduced, pivots = gauss_jordan(matrix, width)
    rank = len(pivots)
    consistent_x = all(row[width] == 0 for row in reduced[rank:])
    consistent_y = all(row[width + 1] == 0 for row in reduced[rank:])
    # The target is fixed exactly when its column is a pivot whose row has no other location left in it.
    target_column = columns.index(target)
    if target_column in pivots:
        row = reduced[pivots.index(target_column)]
        if all(row[column] == 0 for column in range(width) if column != target_column):
            return ReferenceResult(width, rank, consistent_x, consistent_y, True, (row[width], row[width + 1]))
    return ReferenceResult(width, rank, consistent_x, consistent_y, False, None)


def propagate(text: str) -> dict[str, tuple[Fraction, Fraction]]:
    """Single-unknown propagation, for comparison: solve any equation with exactly one unknown, until stuck."""
    equations = reference_equations(text)
    known: dict[str, tuple[Fraction, Fraction]] = {}
    progress = True
    while progress:
        progress = False
        for coefficients, rhs in equations:
            unknown = [location for location in coefficients if location not in known]
            if len(unknown) == 1:
                (location,) = unknown
                known[location] = tuple(
                    (rhs[axis] - sum(c * known[other][axis] for other, c in coefficients.items() if other != location))
                    / coefficients[location]
                    for axis in (0, 1)
                )
                progress = True
    return known


# Synthetic systems


def planted_system(generator: random.Random, size: int, redundant: int) -> tuple[list[str], dict[str, tuple[int, int]]]:
    """Return shuffled lines that all hold for integer coordinates chosen in advance (the truth).

    Each location is fixed, placed from an earlier location in either
    direction, placed as the far end or the middle of a midpoint, or left
    free with no equation of its own. Redundant lines restate relationships
    that already hold.
    """
    names = location_names(size)
    truth: dict[str, tuple[int, int]] = {}
    lines = []

    def random_point() -> tuple[int, int]:
        return generator.randint(-50, 50), generator.randint(-50, 50)

    for index, name in enumerate(names):
        earlier = names[:index]
        choice = generator.random()
        first, second = (generator.choice(earlier), generator.choice(earlier)) if earlier else (name, name)
        whole_midpoint = all((truth.get(first, (0, 0))[axis] + truth.get(second, (0, 0))[axis]) % 2 == 0 for axis in (0, 1))
        if not earlier or choice < 0.15:
            truth[name] = random_point()
            lines.append(f"{name} is at {truth[name][0]},{truth[name][1]}")
        elif choice < 0.35:
            reference, (dx, dy) = generator.choice(earlier), random_point()
            truth[name] = (truth[reference][0] + dx, truth[reference][1] + dy)
            lines.append(f"{name} is {dx:+d},{dy:+d} from {reference}")
        elif choice < 0.5:
            # An earlier location is placed from this one, so this one appears only on the right.
            other, (dx, dy) = generator.choice(earlier), random_point()
            truth[name] = (truth[other][0] - dx, truth[other][1] - dy)
            lines.append(f"{other} is {dx:+d},{dy:+d} from {name}")
        elif choice < 0.65:
            # This location is the far end: an earlier location lies halfway between it and another.
            middle, end = generator.choice(earlier), generator.choice(earlier)
            truth[name] = (2 * truth[middle][0] - truth[end][0], 2 * truth[middle][1] - truth[end][1])
            lines.append(f"{middle} is between {end} and {name}")
        elif choice < 0.8 and whole_midpoint:
            truth[name] = ((truth[first][0] + truth[second][0]) // 2, (truth[first][1] + truth[second][1]) // 2)
            lines.append(f"{name} is between {first} and {second}")
        else:
            truth[name] = random_point()  # free: no equation of its own
    for _ in range(redundant):
        first, second = generator.choice(names), generator.choice(names)
        kind = generator.random()
        if kind < 0.4:
            dx, dy = truth[first][0] - truth[second][0], truth[first][1] - truth[second][1]
            lines.append(f"{first} is {dx:+d},{dy:+d} from {second}")
        elif kind < 0.7:
            lines.append(f"{first} is at {truth[first][0]},{truth[first][1]}")
        elif lines:
            lines.append(generator.choice(lines))
    generator.shuffle(lines)
    return lines, truth


def perturbed(line: str, dx: int, dy: int) -> str:
    """Return an absolute or relative line with its numbers changed by (dx, dy)."""
    name, words = line.split(" is ")
    if words.startswith("at "):
        x, y = map(int, words[3:].split(","))
        return f"{name} is at {x + dx},{y + dy}"
    numbers, reference = words.split(" from ")
    x, y = map(int, numbers.split(","))
    return f"{name} is {x + dx:+d},{y + dy:+d} from {reference}"


def hidden_pair_system(generator: random.Random, pairs: int) -> tuple[list[str], tuple[Fraction, Fraction]]:
    """Return shuffled lines and X's coordinates, for a system with one free location per pair.

    In each pair, A is fixed, and both A and D lie halfway between B and C, so
    D = A even though B and C are free. X is built from the Ds through
    midpoints and a final reverse offset, so single-unknown propagation
    never reaches it.
    """
    names = iter(location_names(5 * pairs))
    lines = []
    current, value = "", (Fraction(0), Fraction(0))
    for pair in range(pairs):
        a, b, c, d = (next(names) for _ in range(4))
        x, y = generator.randint(-99, 99), generator.randint(-99, 99)
        lines += [f"{a} is at {x},{y}", f"{a} is between {b} and {c}", f"{d} is between {c} and {b}"]
        if pair == 0:
            current, value = d, (Fraction(x), Fraction(y))
        else:
            joined = next(names)
            lines.append(f"{joined} is between {current} and {d}")
            current, value = joined, ((value[0] + x) / 2, (value[1] + y) / 2)
    dx, dy = generator.randint(-9, 9), generator.randint(-9, 9)
    lines.append(f"{current} is {dx:+d},{dy:+d} from X")
    generator.shuffle(lines)
    return lines, (value[0] - dx, value[1] - dy)


def unrelated_lines(count: int) -> list[str]:
    """Lines X never connects to: conflicting pairs, undefined references and loose midpoints."""
    names = location_names(3 * count, start=100_000)
    lines = []
    for index in range(count):
        a, b, c = names[3 * index : 3 * index + 3]
        kind = index % 3
        if kind == 0:
            lines += [f"{a} is at 1,1", f"{a} is at 2,2"]
        elif kind == 1:
            lines.append(f"{a} is +1,-1 from {b}")
        else:
            lines.append(f"{a} is between {b} and {c}")
    return lines


def compare_with_reference(test: unittest.TestCase, text: str, target: str) -> str:
    """Check part2 against the reference for one target, and return the kind of outcome."""
    reference = reference_solve(text, target)
    equations = part2.parse_equations(text)
    if reference.locations == 0:
        with test.assertRaisesRegex(ValueError, "is not constrained by any equation"):
            part2.solve_location(equations, target)
        return "not constrained"
    index = part2.build_index(equations)
    component = [equations[position] for position in part2.connected_equations(equations, index, target)]
    test.assertEqual(len({location for equation in component for location in equation.coefficients}), reference.locations)
    if not (reference.consistent_x and reference.consistent_y):
        with test.assertRaisesRegex(ValueError, "are inconsistent"):
            part2.solve_location(equations, target)
        return "inconsistent"
    test.assertEqual(len(part2.eliminate(component)), reference.rank)
    if not reference.identifiable:
        with test.assertRaisesRegex(ValueError, "cannot be uniquely determined"):
            part2.solve_location(equations, target)
        return "not identifiable"
    test.assertEqual(part2.solve_location(equations, target), reference.coordinates)
    return "fixed, with free locations" if reference.rank < reference.locations else "fixed, fully determined"


class RecordingEquations(list):
    """A list of equations that records which positions are read, and refuses to be scanned."""

    def __init__(self, equations: list[part2.Equation]) -> None:
        super().__init__(equations)
        self.read: set[int] = set()

    def __getitem__(self, position):
        self.read.add(position)
        return super().__getitem__(position)

    def __iter__(self):
        raise AssertionError("component discovery must not scan every equation")


class EquationTests(unittest.TestCase):
    def test_three_instruction_types(self) -> None:
        equations = part2.parse_equations("A is at 10,-20\nA is +3,-4 from B\nA is between B and C")
        self.assertEqual(
            equations,
            [
                part2.Equation(1, {"A": 1}, (10, -20)),
                part2.Equation(2, {"A": 1, "B": -1}, (3, -4)),
                part2.Equation(3, {"A": 2, "B": -1, "C": -1}, (0, 0)),
            ],
        )
        for equation in equations:
            self.assertTrue(all(isinstance(value, Fraction) for value in [*equation.coefficients.values(), *equation.rhs]))

    def test_positive_negative_and_zero_offsets(self) -> None:
        equations = part2.parse_equations("B is +0,-0 from A\nB is -7,+0 from A\nB is 5,06 from A")
        self.assertEqual([equation.rhs for equation in equations], [(0, 0), (-7, 0), (5, 6)])

    def test_every_definition_is_kept(self) -> None:
        equations = part2.parse_equations("\nA is at 1,1\n\nA is at 1,1\nA is at 2,2\nA is +1,+1 from B")
        self.assertEqual([equation.line for equation in equations], [2, 4, 5, 6])
        self.assertEqual(equations[0].coefficients, equations[1].coefficients)

    def test_repeated_locations_are_added_up(self) -> None:
        cases = {
            "A is between B and B": {"A": 2, "B": -2},
            "A is between A and B": {"A": 1, "B": -1},
            "A is between B and A": {"A": 1, "B": -1},
        }
        for line, coefficients in cases.items():
            with self.subTest(line=line):
                self.assertEqual(part2.parse_equations(line), [part2.Equation(1, coefficients, (0, 0))])

    def test_cancelled_coefficients_are_removed(self) -> None:
        self.assertEqual(
            part2.parse_equations("A is +0,+0 from A\nA is +1,+0 from A\nA is between A and A"),
            [part2.Equation(1, {}, (0, 0)), part2.Equation(2, {}, (1, 0)), part2.Equation(3, {}, (0, 0))],
        )

    def test_equations_without_locations_constrain_nothing(self) -> None:
        # A tautology (0 = 0) and contradictions (0 = (1, 0), 0 = (5, -5)) that mention no location after cancellation.
        text = "X is at 1,2\nA is +0,+0 from A\nB is +1,+0 from B\nX is +5,-5 from X"
        self.assertEqual(solve(text), (1, 2))
        with self.assertRaisesRegex(ValueError, "^location X is not constrained by any equation"):
            solve("X is +0,+0 from X\nA is at 1,1")

    def test_any_line_order(self) -> None:
        lines = EXAMPLES["reverse relative relationships"][0].splitlines()
        original = sorted((sorted(e.coefficients.items()), e.rhs) for e in part2.parse_equations("\n".join(lines)))
        generator = random.Random(90)
        for _ in range(20):
            generator.shuffle(lines)
            with self.subTest(lines=lines):
                shuffled = part2.parse_equations("\n".join(lines))
                self.assertEqual(sorted((sorted(e.coefficients.items()), e.rhs) for e in shuffled), original)
                self.assertEqual(part2.solve_location(shuffled, "X"), (106, 217))

    def test_multi_letter_names(self) -> None:
        self.assertEqual(
            part2.parse_equations("LAVA is between ROCK and ASH")[0].coefficients, {"LAVA": 2, "ROCK": -1, "ASH": -1}
        )

    def test_exact_target_matching(self) -> None:
        similar = "XX is at 1,1\nAX is at 2,2\nXA is at 3,3\nSHOVELX is at 5,5\n"
        self.assertEqual(solve(similar + "X is +1,+1 from XX"), (2, 2))
        with self.assertRaisesRegex(ValueError, "^location X is not constrained by any equation"):
            solve(similar)

    def test_malformed_input(self) -> None:
        cases = {
            "": "^the input contains no location definitions$",
            "A is at 1,1\nB is near A": "^line 2: unrecognised instruction 'near A'$",
            "A at 1,1": "^line 1: expected 'NAME is INSTRUCTION'$",
            "a is at 1,1": "^line 1: location names must be capital letters, got 'a'$",
        }
        for text, message in cases.items():
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, message):
                    part2.parse_equations(text)


class ComponentTests(unittest.TestCase):
    def test_target_only_on_the_right_hand_side(self) -> None:
        equations = part2.parse_equations("A is at 1,1\nA is +1,+0 from X")
        self.assertEqual(part2.build_index(equations), {"A": [0, 1], "X": [1]})
        self.assertEqual(part2.solve_location(equations, "X"), (0, 1))

    def test_long_chain_of_reverse_relatives(self) -> None:
        # Each location is placed from the next one, so the chain has to be followed backwards from A to X.
        names = location_names(300) + ["X"]
        lines = [f"{names[0]} is at 1000,-1000"]
        lines += [f"{name} is +3,-2 from {following}" for name, following in zip(names, names[1:])]
        random.Random(91).shuffle(lines)
        self.assertEqual(solve("\n".join(lines)), (1000 - 3 * 300, -1000 + 2 * 300))

    def test_reverse_midpoint(self) -> None:
        # B (4, 6) is halfway between A (0, 0) and X, so X = 2B - A = (8, 12).
        self.assertEqual(solve("A is at 0,0\nB is at 4,6\nB is between A and X"), (8, 12))

    def test_unrelated_undefined_locations(self) -> None:
        equations = part2.parse_equations("X is at 1,1\nG is +0,-0 from H")
        self.assertEqual(part2.connected_equations(equations, part2.build_index(equations), "X"), [0])
        self.assertEqual(part2.solve_location(equations, "X"), (1, 1))

    def test_unrelated_inconsistent_component(self) -> None:
        equations = part2.parse_equations(EXAMPLES["unrelated inconsistency"][0])
        self.assertEqual(part2.connected_equations(equations, part2.build_index(equations), "X"), [0, 1])
        self.assertEqual(part2.solve_location(equations, "X"), (11, 22))
        with self.assertRaisesRegex(ValueError, "the equations connected to B are inconsistent"):
            part2.solve_location(equations, "B")

    def test_disconnected_target(self) -> None:
        with self.assertRaisesRegex(ValueError, re.escape("(equations: 1, locations: 3, rank: 1)")):
            solve("A is at 1,1\nX is between P and Q")
        with self.assertRaisesRegex(ValueError, "^location X is not constrained by any equation"):
            solve("A is at 1,1\nB is +1,+1 from A")

    def test_many_unrelated_equations(self) -> None:
        lines = unrelated_lines(20_000) + EXAMPLE_2.splitlines()
        random.Random(92).shuffle(lines)
        equations = part2.parse_equations("\n".join(lines))
        eliminated: list[list[part2.Equation]] = []
        original = part2.eliminate

        def recording_eliminate(component):
            eliminated.append(list(component))
            return original(eliminated[-1])

        with patch.object(part2, "eliminate", recording_eliminate):
            self.assertEqual(part2.solve_location(equations, "X"), (7, 16))
        self.assertEqual([len(component) for component in eliminated], [4])
        recording = RecordingEquations(equations)
        positions = part2.connected_equations(recording, part2.build_index(equations), "X")
        self.assertEqual(recording.read, set(positions))
        self.assertEqual(len(positions), 4)


class EliminationTests(unittest.TestCase):
    def component_basis(self, text: str, target: str = "X") -> dict[str, part2.Equation]:
        equations = part2.parse_equations(text)
        positions = part2.connected_equations(equations, part2.build_index(equations), target)
        return part2.eliminate(equations[position] for position in positions)

    def test_full_rank_square_system(self) -> None:
        # A (1, 2); B = A + (2, 4) = (3, 6); X halfway = (2, 4).
        text = "A is at 1,2\nB is +2,+4 from A\nX is between A and B"
        self.assertEqual(len(self.component_basis(text)), 3)
        self.assertEqual(solve(text), (2, 4))

    def test_overdetermined_but_consistent(self) -> None:
        text = "A is at 0,0\nX is +2,+2 from A\nX is at 2,2\nB is between A and X\nB is at 1,1"
        self.assertEqual(len(self.component_basis(text)), 3)  # 5 equations, 3 locations
        self.assertEqual(solve(text), (2, 2))

    def test_underdetermined(self) -> None:
        self.assertEqual(len(self.component_basis(EXAMPLE_3)), 2)  # 2 equations, 3 locations
        with self.assertRaisesRegex(ValueError, "cannot be uniquely determined"):
            solve(EXAMPLE_3)

    def test_redundant_equations(self) -> None:
        text = "A is at 3,4\nX is +1,+1 from A\nX is +1,+1 from A\nA is at 3,4\nA is -1,-1 from X\nA is +0,+0 from A"
        self.assertEqual(len(self.component_basis(text)), 2)
        self.assertEqual(solve(text), (4, 5))

    def test_dependent_equations(self) -> None:
        # The fourth line follows from the second and third: C - A = (1, 2) + (3, 4).
        text = "A is at 0,0\nB is +1,+2 from A\nC is +3,+4 from B\nC is +4,+6 from A\nX is between A and C"
        self.assertEqual(len(self.component_basis(text)), 4)
        self.assertEqual(solve(text), (2, 3))

    def test_inconsistent_equations(self) -> None:
        cases = {
            "both coordinates": ("+3,+4", "(2, 2)"),
            "x only": ("+3,+2", "(2, 0)"),
            "y only": ("+1,+1", "(0, -1)"),
        }
        for name, (offset, residual) in cases.items():
            with self.subTest(name):
                text = f"A is at 0,0\nX is +1,+2 from A\nX is {offset} from A"
                message = f"the equations connected to X are inconsistent: line 3 contradicts the equations before it (it reduces to 0 = {residual})"
                with self.assertRaisesRegex(ValueError, f"^{re.escape(message)}$"):
                    solve(text)

    def test_contradiction_after_the_target_is_already_fixed(self) -> None:
        # X is fixed by line 2; line 4 agrees; line 5 contradicts only in y.
        text = "A is at 10,20\nX is +1,+2 from A\nB is +5,+5 from X\nB is at 16,27\nB is at 16,28"
        self.assertEqual(solve("\n".join(text.splitlines()[:4])), (11, 22))
        with self.assertRaisesRegex(ValueError, re.escape("line 5 contradicts the equations before it (it reduces to 0 = (0, 1))")):
            solve(text)

    def test_target_fixed_while_other_locations_are_free(self) -> None:
        equations = part2.parse_equations(EXAMPLE_2)
        self.assertEqual(part2.solve_location(equations, "X"), (7, 16))
        self.assertEqual(part2.solve_location(equations, "D"), (10, 20))
        for free in ("B", "C"):
            with self.assertRaisesRegex(ValueError, f"^location {free} cannot be uniquely determined"):
                part2.solve_location(equations, free)

    def test_pivot_location_can_still_depend_on_a_free_location(self) -> None:
        # B becomes a pivot with the equation B + X = (20, 40), but X is free, so B is not fixed.
        basis = self.component_basis(EXAMPLE_3)
        self.assertEqual(basis["B"], part2.Equation(2, {"B": 1, "X": 1}, (20, 40)))
        self.assertIsNone(part2.reduce_target(basis, "B"))
        with self.assertRaisesRegex(ValueError, "^location B cannot be uniquely determined"):
            solve(EXAMPLE_3, "B")

    def test_propagation_stalls_but_elimination_succeeds(self) -> None:
        self.assertEqual(set(propagate(EXAMPLE_2)), {"A"})
        self.assertEqual(solve(EXAMPLE_2), (7, 16))
        lines, expected = hidden_pair_system(random.Random(93), pairs=4)
        self.assertNotIn("X", propagate("\n".join(lines)))
        self.assertEqual(solve("\n".join(lines)), expected)

    def test_exact_cancellation(self) -> None:
        # 2B - C - D minus 2 × (B - C) leaves C - D: B cancels and C changes sign.
        basis = part2.eliminate(part2.parse_equations("B is +1,+2 from C\nB is between C and D"))
        self.assertEqual(
            basis,
            {"B": part2.Equation(1, {"B": 1, "C": -1}, (1, 2)), "C": part2.Equation(2, {"C": 1, "D": -1}, (-2, -4))},
        )

    def test_normalization_of_non_unit_pivots(self) -> None:
        # 2B - A - C minus (-1) × (A = (1, 3)) leaves 2B - C = (1, 3), normalized to B - C/2 = (1/2, 3/2).
        basis = part2.eliminate(part2.parse_equations("A is at 1,3\nB is between A and C"))
        self.assertEqual(basis["B"], part2.Equation(2, {"B": 1, "C": Fraction(-1, 2)}, (Fraction(1, 2), Fraction(3, 2))))
        # -B - C = (-20, -40) is normalized by -1.
        basis = part2.eliminate(part2.parse_equations("A is at 10,20\nA is between B and C"))
        self.assertEqual(basis["B"], part2.Equation(2, {"B": 1, "C": 1}, (20, 40)))

    def test_fractional_steps_ending_on_whole_numbers(self) -> None:
        # Uses B - C/2 = (1/2, 3/2) from above; with C at (3, 5), B = (2, 4).
        text = "A is at 1,3\nB is between A and C\nC is at 3,5"
        self.assertEqual(solve(text, "B"), (2, 4))
        self.assertEqual(run(part2, text.replace("B is", "X is").replace(" B ", " X ")), cli_result("2,4"))

    def test_fractional_result(self) -> None:
        self.assertEqual(solve("A is at 0,0\nB is at 1,-3\nX is between A and B"), (Fraction(1, 2), Fraction(-3, 2)))

    def test_integers_beyond_floating_point_precision(self) -> None:
        big = 2**70
        text = f"A is at {big + 1},{-(big + 3)}\nB is at {big + 5},{-(big + 9)}\nA is between B and X"
        self.assertEqual(solve(text), (big - 3, -big + 3))  # X = 2A - B
        self.assertNotEqual(float(big - 3), big - 3)

    def test_basis_shape(self) -> None:
        """Every basis equation has pivot coefficient 1, only later locations, and no zero coefficients."""
        generator = random.Random(94)
        for case in range(30):
            lines, _ = planted_system(generator, size=generator.randint(3, 15), redundant=3)
            basis = part2.eliminate(part2.parse_equations("\n".join(lines)))
            with self.subTest(case=case):
                for pivot, row in basis.items():
                    self.assertEqual(row.coefficients[pivot], 1)
                    self.assertTrue(all(location >= pivot for location in row.coefficients))
                    self.assertTrue(all(row.coefficients.values()))

    def test_repeated_independent_calls(self) -> None:
        equations = part2.parse_equations(EXAMPLE_2)
        first = [part2.solve_location(equations, target) for target in ("X", "D", "A", "X")]
        second = [part2.solve_location(equations, target) for target in ("X", "D", "A", "X")]
        self.assertEqual(first, second)
        self.assertEqual(first, [(7, 16), (10, 20), (10, 20), (7, 16)])

    def test_equations_are_not_changed(self) -> None:
        for text in (EXAMPLE_2, EXAMPLE_3, EXAMPLES["inconsistent connected equations"][0]):
            equations = part2.parse_equations(text)
            original = copy.deepcopy(equations)
            for target in ("X", "B", "A"):
                try:
                    part2.solve_location(equations, target)
                except ValueError:
                    pass
            self.assertEqual(equations, original)


class RegressionExampleTests(unittest.TestCase):
    def test_five_examples(self) -> None:
        for name, (text, expected) in EXAMPLES.items():
            with self.subTest(name):
                self.assertEqual(run(part2, text), cli_result(expected))


class ReferenceComparisonTests(unittest.TestCase):
    def test_reference_on_the_examples(self) -> None:
        self.assertEqual(reference_solve(EXAMPLES["reverse relative relationships"][0], "X").coordinates, (106, 217))
        self.assertEqual(reference_solve(EXAMPLE_2, "X"), ReferenceResult(5, 4, True, True, True, (7, 16)))
        self.assertEqual(reference_solve(EXAMPLE_3, "X"), ReferenceResult(3, 2, True, True, False, None))
        self.assertFalse(reference_solve(EXAMPLES["inconsistent connected equations"][0], "X").consistent_x)
        self.assertEqual(reference_solve(EXAMPLES["unrelated inconsistency"][0], "X").coordinates, (11, 22))

    def test_planted_systems(self) -> None:
        """Every location of systems built around known coordinates, compared with the reference and the truth."""
        generator = random.Random(2026)
        outcomes: Counter[str] = Counter()
        for case in range(60):
            lines, truth = planted_system(generator, size=generator.randint(3, 14), redundant=generator.randint(0, 5))
            text = "\n".join(lines)
            for target in truth:
                with self.subTest(case=case, target=target):
                    reference = reference_solve(text, target)
                    self.assertTrue(reference.consistent_x and reference.consistent_y)
                    if reference.identifiable:
                        self.assertEqual(reference.coordinates, truth[target])
                    outcomes[compare_with_reference(self, text, target)] += 1
        self.assertGreater(outcomes["fixed, with free locations"], 20, outcomes)
        self.assertGreater(outcomes["fixed, fully determined"], 20, outcomes)
        self.assertGreater(outcomes["not identifiable"], 20, outcomes)

    def test_hidden_pair_systems(self) -> None:
        """Targets fixed by analysis while one location per pair stays free; propagation never reaches X."""
        generator = random.Random(2027)
        for case in range(16):
            pairs = 1 + case % 8
            lines, expected = hidden_pair_system(generator, pairs)
            text = "\n".join(lines)
            with self.subTest(case=case, pairs=pairs):
                reference = reference_solve(text, "X")
                self.assertEqual(reference.locations - reference.rank, pairs)
                self.assertEqual(reference.coordinates, expected)
                self.assertEqual(solve(text), expected)
                self.assertNotIn("X", propagate(text))

    def test_deliberately_inconsistent_systems(self) -> None:
        generator = random.Random(2028)
        checked = Counter()
        for case in range(60):
            lines, truth = planted_system(generator, size=generator.randint(3, 12), redundant=2)
            candidates = [line for line in lines if (" at " in line or " from " in line) and not self_reference(line)]
            if not candidates:
                continue
            original = generator.choice(candidates)
            dx, dy = generator.choice([(1, 0), (0, -2), (3, 3)])
            text = "\n".join(lines + [perturbed(original, dx, dy)])
            target = original.split(" is ")[0]
            with self.subTest(case=case, line=original, change=(dx, dy)):
                reference = reference_solve(text, target)
                self.assertEqual((reference.consistent_x, reference.consistent_y), (dx == 0, dy == 0))
                self.assertEqual(compare_with_reference(self, text, target), "inconsistent")
                checked[(dx == 0, dy == 0)] += 1
                for other in truth:  # every other location still agrees with the reference
                    compare_with_reference(self, text, other)
        self.assertEqual(len(checked), 3, checked)

    def test_random_small_systems(self) -> None:
        """Unstructured systems over five names, covering every kind of outcome."""
        generator = random.Random(2029)
        pool = ["A", "B", "C", "D", "X"]
        outcomes: Counter[str] = Counter()
        for case in range(300):
            lines = []
            for _ in range(generator.randint(1, 7)):
                name, kind = generator.choice(pool), generator.random()
                if kind < 0.35:
                    lines.append(f"{name} is at {generator.randint(-3, 3)},{generator.randint(-3, 3)}")
                elif kind < 0.7:
                    dx, dy = generator.randint(-3, 3), generator.randint(-3, 3)
                    lines.append(f"{name} is {dx:+d},{dy:+d} from {generator.choice(pool)}")
                else:
                    lines.append(f"{name} is between {generator.choice(pool)} and {generator.choice(pool)}")
            text = "\n".join(lines)
            for target in pool:
                with self.subTest(case=case, target=target, text=text):
                    outcomes[compare_with_reference(self, text, target)] += 1
        self.assertEqual(len(outcomes), 5, outcomes)
        self.assertTrue(all(count >= 20 for count in outcomes.values()), outcomes)


def self_reference(line: str) -> bool:
    """True for a relative line that places a location from itself."""
    name, words = line.split(" is ")
    return words.endswith(f" from {name}")


class CommandLineTests(unittest.TestCase):
    def test_output_is_x_comma_y(self) -> None:
        for text, coordinates in {
            "X is at -4,9": "-4,9",
            "A is at 10,20\nSHOVEL is +2,+4 from A\nX is -5,+10 from SHOVEL": "7,34",
            "X is at -12345678901234567890,+0": "-12345678901234567890,0",
        }.items():
            with self.subTest(text=text):
                exit_code, stdout, stderr = run(part2, text)
                self.assertEqual((exit_code, stdout, stderr), cli_result(coordinates))
                self.assertRegex(stdout, r"^-?[0-9]+,-?[0-9]+\n$")

    def test_errors_go_to_stderr_with_exit_code_one(self) -> None:
        cases = {
            "missing file": (None, "Error: "),
            "empty file": ("", "Error: the input contains no location definitions\n"),
            "malformed line": ("X is at 0,0\nB is near X\n", "Error: line 2: unrecognised instruction 'near X'\n"),
            "no X": ("A is at 0,0\n", "Error: location X is not constrained by any equation, so its coordinates cannot be determined\n"),
            "not identifiable": (EXAMPLE_3, EXAMPLES["connected but not identifiable"][1] + "\n"),
            "inconsistent": (
                "X is +1,+0 from A\nA is at 0,0\nA is at 9,9\n",
                "Error: the equations connected to X are inconsistent: line 3 contradicts the equations before it (it reduces to 0 = (9, 9))\n",
            ),
            "fractional X": (
                "A is at 0,0\nB is at 1,1\nX is between A and B\n",
                "Error: X is at (1/2, 1/2), which is not a pair of whole numbers as the answer format expects\n",
            ),
        }
        for name, (text, message) in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = run(part2, text)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith(message), stderr)

    def test_x_does_not_need_shovel(self) -> None:
        cases = {
            "SHOVEL has a missing dependency": ("X is at 100,200\nSHOVEL is +1,+1 from MISSING", "100,200"),
            "SHOVEL is undefined": ("X is at 1,2", "1,2"),
            "SHOVEL has conflicting definitions": ("X is at 5,5\nSHOVEL is at 1,1\nSHOVEL is at 2,2", "5,5"),
            "SHOVEL is in a cycle": ("X is at 0,0\nSHOVEL is +1,+0 from Y\nY is -1,+0 from SHOVEL", "0,0"),
        }
        for name, (text, coordinates) in cases.items():
            with self.subTest(name):
                self.assertEqual(run(part2, text), cli_result(coordinates))
                self.assertEqual(run(part1, text)[0], 1)

    def test_repeated_definitions_of_x(self) -> None:
        # Part 1 calls these a conflict; as equations they agree, so X = (1, 1).
        agreeing = "A is at 0,0\nX is at 1,1\nX is +1,+1 from A\nX is between A and B\nB is at 2,2"
        self.assertEqual(run(part2, agreeing), cli_result("1,1"))
        self.assertEqual(run(part1, agreeing.replace("X", "SHOVEL"))[0], 1)
        identical = "A is at 0,0\nX is +3,-4 from A\nX is 3,-4 from A\nX is +03,-04 from A"
        self.assertEqual(run(part2, identical), cli_result("3,-4"))

    def test_part1_example_has_no_x(self) -> None:
        official = (
            "A is at 10606,13707\nB is +17,-161 from A\nC is -91,+60 from D\nE is at 10379,13888\n"
            "G is +0,-0 from H\nSHOVEL is between F and C\nF is at 9960,13817\nD is between E and B\n"
        )
        self.assertEqual(run(part1, official), cli_result("10185,13797"))
        self.assertEqual(
            run(part2, official),
            cli_result("Error: location X is not constrained by any equation, so its coordinates cannot be determined"),
        )


class ReuseTests(unittest.TestCase):
    def test_part1_pieces_reused(self) -> None:
        self.assertEqual(part2.INPUT_PATH, part1.INPUT_PATH)
        self.assertIs(part2.parse_instruction, part1.parse_instruction)
        self.assertIs(part2.whole_number_coordinates, part1.whole_number_coordinates)

    def test_part1_merging_parser_and_directed_resolver_not_used(self) -> None:
        self.assertFalse(hasattr(part2, "parse_instructions"))
        self.assertFalse(hasattr(part2, "resolve_location"))

    def test_targets(self) -> None:
        self.assertEqual(part2.TARGET, "X")
        self.assertEqual(part1.TARGET, "SHOVEL")


if __name__ == "__main__":
    unittest.main()
