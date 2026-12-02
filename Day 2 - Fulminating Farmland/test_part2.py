"""Tests for Day 2, Part 2, using only example and synthetic data.

Parsing is shared with Part 1 and tested in test_part1.py.
"""

import io
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from itertools import permutations, product
from pathlib import Path
from unittest.mock import patch

import part1
import part2

EXAMPLES = {"rybryb": 32, "vrvbvg": 33, "groovyyoyo": 55, "roygbvroygbvroygbv": 103}


def rearrange_dynamically(program: str) -> list[str]:
    """Build the greedy program by comparing every remaining colour at each step.

    This is Approach 1 from the README. It measures moves with Part 1's
    simulation, so it shares no logic with the Part 2 solution.
    """
    remaining = Counter(program)
    rearranged: list[str] = []
    while remaining:
        furthest = max(
            remaining, key=lambda colour: part1.simulate([*rearranged, colour])
        )
        rearranged.append(furthest)
        remaining -= Counter(furthest)
    return rearranged


class StepsToNextTests(unittest.TestCase):
    def test_agrees_with_part1_for_every_pair_of_colours(self) -> None:
        for current, target in product(part1.WAYPOINTS, repeat=2):
            with self.subTest(current=current, target=target):
                expected = part1.simulate([current, target]) - part1.simulate([current])
                self.assertEqual(part2.steps_to_next(current, target), expected)


class GreedyDistanceTests(unittest.TestCase):
    def assert_distances(self, expected: dict[str, int]) -> None:
        for program, distance in expected.items():
            with self.subTest(program=program):
                self.assertEqual(part2.greedy_distance(list(program)), distance)

    def test_examples(self) -> None:
        self.assert_distances(EXAMPLES)

    def test_single_instructions(self) -> None:
        self.assert_distances({"r": 6, "v": 5, "b": 4, "g": 3, "y": 2, "o": 1})

    def test_repeated_colours_each_add_a_full_lap(self) -> None:
        self.assert_distances({"rrr": 18, "vv": 5 + 6, "ooo": 1 + 6 + 6})

    def test_absent_red_is_skipped(self) -> None:
        self.assert_distances({"bv": 5 + 5, "oygbv": 5 * 5, "gg": 3 + 6})

    def test_transitions_can_skip_several_colours(self) -> None:
        self.assert_distances({"or": 6 + 1, "ov": 5 + 2, "yv": 5 + 3, "yb": 4 + 4})

    def test_instruction_order_does_not_matter(self) -> None:
        distances = {part2.greedy_distance(list(p)) for p in permutations("rvvgo")}
        self.assertEqual(len(distances), 1)

    def test_no_instructions_means_no_movement(self) -> None:
        self.assertEqual(part2.greedy_distance([]), 0)


class CrossCheckTests(unittest.TestCase):
    """Compare with Part 1's simulation of physically rearranged programs."""

    def assert_matches_simulation(self, program: str) -> None:
        rearranged = rearrange_dynamically(program)
        grouped = sorted(program, key=part2.GREEDY_ORDER.index)
        self.assertEqual(rearranged, grouped)
        self.assertEqual(
            part2.greedy_distance(list(program)), part1.simulate(rearranged)
        )

    def test_examples(self) -> None:
        for program in EXAMPLES:
            with self.subTest(program=program):
                self.assert_matches_simulation(program)

    def test_every_mix_of_zero_to_two_of_each_colour(self) -> None:
        for counts in product(range(3), repeat=len(part1.WAYPOINTS)):
            program = "".join(
                colour * count for colour, count in zip(part1.WAYPOINTS, counts)
            )
            with self.subTest(program=program):
                self.assert_matches_simulation(program)


class MainTests(unittest.TestCase):
    def run_main(self, input_text: str | None) -> tuple[int, str, str]:
        """Run main() against a temporary input file, or a missing one if None."""
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "input.txt"
            if input_text is not None:
                input_path.write_text(input_text, encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with (
                patch.object(part2, "INPUT_PATH", input_path),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                exit_code = part2.main()
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def test_uses_the_same_input_file_as_part1(self) -> None:
        self.assertEqual(part2.INPUT_PATH, part1.INPUT_PATH)

    def test_prints_the_result(self) -> None:
        self.assertEqual(self.run_main("rybryb\n"), (0, "32\n", ""))

    def test_reports_failures_on_stderr_with_exit_code_one(self) -> None:
        cases = {"missing file": None, "invalid instruction": "rox\n", "empty file": ""}
        for name, input_text in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = self.run_main(input_text)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith("Error: "))


if __name__ == "__main__":
    unittest.main()
