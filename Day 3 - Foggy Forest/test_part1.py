"""Tests for Day 3, Part 1, using only example and synthetic data."""

import io
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from itertools import product
from pathlib import Path
from unittest.mock import patch

import part1

SPACED_EXAMPLE = [
    "#.#.#",
    ".....",
    "#.#.#",
    ".....",
    "#.#.#",
]
FULL_EXAMPLE = ["#####"] * 5

# The puzzle's one-square and two-square examples, with "/" between rows.
COMPACT_EXAMPLES = {
    "#...#/...../...../...../#...#": 1,
    ".#..#/...../...../.#..#/.....": 1,
    "...../...../.##../.##../.....": 1,
    "#.###/.##.#/##.##/.#.#./.##.#": 1,
    "#..#/.##./.##./#..#": 2,
    "#...#/...../..#.#/...../#.#.#": 2,
    "#...#../......./..#...#/......./#...#../......./..#...#": 2,
    ".##../.##.#/...../#.##./..##.": 2,
}

# Additional synthetic one-square and two-square grids.
ONE_SQUARE_GRIDS = {
    "unit square": [
        "##",
        "##",
    ],
    "larger square": [
        "#..#",
        "....",
        "....",
        "#..#",
    ],
    "trees inside and along the edges": [
        "##.#",
        "..#.",
        "#...",
        "#..#",
    ],
    "away from the grid edges": [
        "......",
        ".#.#..",
        "......",
        ".#.#..",
        "......",
    ],
}
TWO_SQUARE_GRIDS = {
    "separate": [
        "##.##",
        "##.##",
    ],
    "sharing a corner": [
        "##.",
        "###",
        ".##",
    ],
    "sharing two corners": [
        "###",
        "###",
    ],
    "nested": [
        "#..#",
        ".##.",
        ".##.",
        "#..#",
    ],
    "overlapping": [
        "#.#.",
        ".#.#",
        "#.#.",
        ".#.#",
    ],
}


def count_by_enumeration(grid: list[str]) -> int:
    """Reference count: try every top-left position with every side length."""
    height, width = len(grid), len(grid[0])
    squares = 0
    for top, left in product(range(height), range(width)):
        for side in range(1, min(height - top, width - left)):
            corners = product((top, top + side), (left, left + side))
            squares += all(grid[row][column] == "#" for row, column in corners)
    return squares


class ParseGridTests(unittest.TestCase):
    def test_splits_the_text_into_rows(self) -> None:
        self.assertEqual(part1.parse_grid("#.#\n..#\n"), ["#.#", "..#"])

    def test_ignores_surrounding_whitespace(self) -> None:
        self.assertEqual(part1.parse_grid("\n\n  #.# \r\n..#\t\r\n\n"), ["#.#", "..#"])

    def test_empty_input_is_an_error(self) -> None:
        for text in ("", " \n\t\n"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "grid is empty"):
                    part1.parse_grid(text)

    def test_inconsistent_row_length_is_an_error(self) -> None:
        cases = {"short": "##", "long": "####", "blank": ""}
        for name, row in cases.items():
            with self.subTest(name):
                with self.assertRaisesRegex(
                    ValueError, f"^row 2: expected 3 cells, got {len(row)}$"
                ):
                    part1.parse_grid(f"###\n{row}\n###\n")

    def test_invalid_character_is_reported_with_its_position(self) -> None:
        for invalid in ("x", "1", " ", "O"):
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(
                    ValueError, f"^row 2, column 3: .*got '{invalid}'$"
                ):
                    part1.parse_grid(f"....\n.#{invalid}#\n")


class CountSquaresTests(unittest.TestCase):
    def assert_count(self, grid: list[str], expected: int) -> None:
        self.assertEqual(part1.count_squares(grid), expected)
        self.assertEqual(count_by_enumeration(grid), expected)

    def test_spaced_example(self) -> None:
        self.assert_count(SPACED_EXAMPLE, 5)

    def test_full_example(self) -> None:
        self.assert_count(FULL_EXAMPLE, 30)

    def test_compact_examples(self) -> None:
        for compact_grid, expected in COMPACT_EXAMPLES.items():
            with self.subTest(grid=compact_grid):
                grid = part1.parse_grid(compact_grid.replace("/", "\n"))
                self.assert_count(grid, expected)

    def test_forest_without_trees(self) -> None:
        self.assert_count(["....", "....", "...."], 0)

    def test_single_tree(self) -> None:
        self.assert_count(["#"], 0)
        self.assert_count(["...", ".#.", "..."], 0)

    def test_one_square_grids(self) -> None:
        for name, grid in ONE_SQUARE_GRIDS.items():
            with self.subTest(name):
                self.assert_count(grid, 1)

    def test_two_square_grids(self) -> None:
        for name, grid in TWO_SQUARE_GRIDS.items():
            with self.subTest(name):
                self.assert_count(grid, 2)

    def test_non_square_rectangles_are_not_counted(self) -> None:
        self.assert_count(["#..#", "#..#", "....", "...."], 0)
        self.assert_count(["##..", "....", "....", "##.."], 0)

    def test_rotated_squares_are_not_counted(self) -> None:
        self.assert_count([".#.", "#.#", ".#."], 0)
        self.assert_count([".#..", "...#", "#...", "..#."], 0)

    def test_any_missing_corner_prevents_a_square(self) -> None:
        for missing_row, missing_column in product((0, 2), repeat=2):
            with self.subTest(row=missing_row, column=missing_column):
                rows = [list("#.#"), list("..."), list("#.#")]
                rows[missing_row][missing_column] = "."
                self.assert_count(["".join(row) for row in rows], 0)

    def test_rectangular_grids(self) -> None:
        self.assert_count(["####"] * 3, 6 + 2)
        self.assert_count(["###"] * 4, 6 + 2)

    def test_single_row_or_column_has_no_squares(self) -> None:
        self.assert_count(["######"], 0)
        self.assert_count(["#"] * 6, 0)

    def test_square_can_touch_the_bottom_right_corner(self) -> None:
        self.assert_count([".....", "..#.#", ".....", "..#.#"], 1)

    def test_bottom_row_just_outside_the_grid(self) -> None:
        # The top pair is three columns apart, but only two rows lie below it.
        self.assert_count(["#..#", "....", "#..#"], 0)


class ReferenceComparisonTests(unittest.TestCase):
    def test_every_3_by_3_grid(self) -> None:
        for cells in product("#.", repeat=9):
            grid = ["".join(cells[start : start + 3]) for start in (0, 3, 6)]
            with self.subTest(grid=grid):
                self.assertEqual(part1.count_squares(grid), count_by_enumeration(grid))

    def test_seeded_rectangular_grids(self) -> None:
        generator = random.Random(2026)
        shapes = [(1, 8), (8, 1), (2, 9), (9, 2), (5, 11), (11, 5), (12, 20), (20, 12)]
        for (height, width), density in product(shapes, (0.2, 0.5, 0.8)):
            grid = [
                "".join("#" if generator.random() < density else "." for _ in range(width))
                for _ in range(height)
            ]
            with self.subTest(height=height, width=width, density=density):
                self.assertEqual(part1.count_squares(grid), count_by_enumeration(grid))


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

    def test_prints_the_result(self) -> None:
        text = "\n".join(SPACED_EXAMPLE) + "\n"
        self.assertEqual(self.run_main(text), (0, "5\n", ""))

    def test_reports_failures_on_stderr_with_exit_code_one(self) -> None:
        cases = {
            "missing file": None,
            "empty file": "",
            "invalid character": "#x\n##\n",
            "uneven rows": "##\n#\n",
        }
        for name, input_text in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = self.run_main(input_text)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith("Error: "))


if __name__ == "__main__":
    unittest.main()
