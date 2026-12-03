"""Tests for Day 3, Part 2, using only example and synthetic data.

Grid parsing is shared with Part 1 and tested in test_part1.py.
"""

import io
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from itertools import combinations, product
from pathlib import Path
from unittest.mock import patch

import part1
import part2

# The official examples, with "/" between rows.
COMPACT_EXAMPLES = {
    "#...#/...../...../...../#...#": 1,
    ".#.../....#/...../#..../...#.": 1,
    "..#../...../#...#/...../..#..": 1,
    "....#../......./#....../......./......#/......./..#....": 1,
    "#..#..#/......./......./#..#..#/......./......./#..#..#": 6,
    "..#..../....#../.#....#/...#.../#....#./..#..../....#..": 6,
    "#.###/.##.#/##.##/.#.#./.##.#": 5,
    "#######/#######/#######/#######/#######/#######/#######": 196,
}

# The tilted official example: from A to B is 3 rows down and 1 column left.
TILTED_TREES = {(0, 1), (3, 0), (1, 4), (4, 3)}


def count_by_distances(grid: list[str]) -> int:
    """Reference count: test every set of four trees by its pairwise distances.

    Four distinct points form a square exactly when, of their six squared
    distances, the four smallest are equal (the sides) and the two largest
    are twice that (the diagonals).
    """
    trees = [
        (row, column)
        for row, line in enumerate(grid)
        for column, cell in enumerate(line)
        if cell == "#"
    ]
    squares = 0
    for corners in combinations(trees, 4):
        distances = sorted(
            (first[0] - second[0]) ** 2 + (first[1] - second[1]) ** 2
            for first, second in combinations(corners, 2)
        )
        side = distances[0]
        squares += distances[:4] == [side] * 4 and distances[4:] == [2 * side] * 2
    return squares


def all_3_by_3_grids() -> list[list[str]]:
    """Return all 512 grids of three rows and three columns."""
    return [
        ["".join(cells[start : start + 3]) for start in (0, 3, 6)]
        for cells in product("#.", repeat=9)
    ]


def seeded_grids() -> list[list[str]]:
    """Return reproducible random grids, small enough for the reference count."""
    generator = random.Random(2026)
    shapes = [(1, 9), (9, 1), (2, 8), (8, 2), (4, 7), (7, 4), (6, 6), (5, 7)]
    return [
        [
            "".join("#" if generator.random() < density else "." for _ in range(width))
            for _ in range(height)
        ]
        for (height, width), density in product(shapes, (0.3, 0.6, 0.9))
    ]


def grid_from_trees(trees: set[tuple[int, int]], height: int, width: int) -> list[str]:
    """Draw a grid with trees at the given coordinates."""
    return [
        "".join("#" if (row, column) in trees else "." for column in range(width))
        for row in range(height)
    ]


class CollectTreesTests(unittest.TestCase):
    def test_returns_row_and_column_of_each_tree(self) -> None:
        self.assertEqual(part2.collect_trees([".#.", "#.."]), {(0, 1), (1, 0)})

    def test_grid_without_trees_gives_an_empty_set(self) -> None:
        self.assertEqual(part2.collect_trees(["...", "..."]), set())


class SquaresFromSideTests(unittest.TestCase):
    def test_worked_example(self) -> None:
        squares = part2.squares_from_side((0, 1), (3, 0), TILTED_TREES)
        self.assertEqual(squares, [((0, 1), (1, 4), (3, 0), (4, 3))])

    def test_finds_squares_on_both_sides_of_a_pair(self) -> None:
        trees = part2.collect_trees(["##", "##", "##"])
        above = ((0, 0), (0, 1), (1, 0), (1, 1))
        below = ((1, 0), (1, 1), (2, 0), (2, 1))
        for tree_a, tree_b in [((1, 0), (1, 1)), ((1, 1), (1, 0))]:
            with self.subTest(tree_a=tree_a, tree_b=tree_b):
                squares = part2.squares_from_side(tree_a, tree_b, trees)
                self.assertCountEqual(squares, [above, below])

    def test_finds_a_one_sided_square_whichever_tree_comes_first(self) -> None:
        # Reversing the pair swaps which of the two rotations finds the square.
        corners = tuple(sorted(TILTED_TREES))
        for tree_a, tree_b in [((0, 1), (3, 0)), ((3, 0), (0, 1))]:
            with self.subTest(tree_a=tree_a, tree_b=tree_b):
                squares = part2.squares_from_side(tree_a, tree_b, TILTED_TREES)
                self.assertEqual(squares, [corners])

    def test_diagonal_pair_is_not_a_side(self) -> None:
        self.assertEqual(part2.squares_from_side((0, 1), (4, 3), TILTED_TREES), [])

    def test_each_square_is_found_from_all_four_sides(self) -> None:
        discoveries = [
            square
            for tree_a, tree_b in combinations(TILTED_TREES, 2)
            for square in part2.squares_from_side(tree_a, tree_b, TILTED_TREES)
        ]
        self.assertEqual(discoveries, [tuple(sorted(TILTED_TREES))] * 4)


class CountSquaresTests(unittest.TestCase):
    def assert_count(self, grid: list[str], expected: int) -> None:
        self.assertEqual(part2.count_squares(grid), expected)
        self.assertEqual(count_by_distances(grid), expected)

    def test_official_examples(self) -> None:
        for compact_grid, expected in COMPACT_EXAMPLES.items():
            with self.subTest(grid=compact_grid):
                grid = part2.parse_grid(compact_grid.replace("/", "\n"))
                self.assert_count(grid, expected)

    def test_forest_without_trees(self) -> None:
        self.assert_count(["....", "....", "...."], 0)

    def test_one_or_two_trees(self) -> None:
        self.assert_count(["#"], 0)
        self.assert_count(["...", ".#.", "..."], 0)
        self.assert_count(["#..", "..#"], 0)

    def test_grid_aligned_squares(self) -> None:
        self.assert_count(["##", "##"], 1)
        self.assert_count(["#..#", "....", "....", "#..#"], 1)

    def test_diamond(self) -> None:
        self.assert_count([".#.", "#.#", ".#."], 1)

    def test_tilted_squares(self) -> None:
        self.assert_count([".#..", "...#", "#...", "..#."], 1)
        self.assert_count(grid_from_trees(TILTED_TREES, 5, 5), 1)

    def test_two_squares_sharing_a_side_are_both_counted(self) -> None:
        self.assert_count(["##", "##", "##"], 2)

    def test_squares_sharing_a_corner_are_both_counted(self) -> None:
        # A unit square and a tilted square meet at (1, 1).
        self.assert_count(["##..", "##..", "...#", "#...", "..#."], 2)

    def test_nested_squares(self) -> None:
        self.assert_count(["#..#", ".##.", ".##.", "#..#"], 2)
        # A diamond inside a grid-aligned square.
        self.assert_count(["###", "#.#", "###"], 2)

    def test_overlapping_squares(self) -> None:
        # Two grid-aligned squares overlap, and so do two diamonds.
        self.assert_count(["#.#.", ".#.#", "#.#.", ".#.#"], 4)

    def test_rectangles_and_rhombuses_are_not_counted(self) -> None:
        cases = {
            "grid-aligned rectangle": ["#..#", "#..#"],
            "tilted rectangle": [".#..", "#...", "...#", "..#."],
            "rhombus": ["#...", "..#.", ".#..", "...#"],
        }
        for name, grid in cases.items():
            with self.subTest(name):
                self.assert_count(grid, 0)

    def test_any_missing_corner_prevents_a_square(self) -> None:
        for missing_tree in TILTED_TREES:
            with self.subTest(missing_tree=missing_tree):
                grid = grid_from_trees(TILTED_TREES - {missing_tree}, 5, 5)
                self.assert_count(grid, 0)

    def test_rectangular_grids(self) -> None:
        self.assert_count(["#####", "#####"], 4)
        self.assert_count(["##"] * 5, 4)
        # Six unit squares, two of side 2, and two diamonds.
        self.assert_count(["####"] * 3, 6 + 2 + 2)

    def test_corners_beyond_the_grid_edges(self) -> None:
        self.assert_count(["######"], 0)
        self.assert_count(["#"] * 6, 0)
        self.assert_count(["#..", "...", "..#"], 0)


class ReferenceComparisonTests(unittest.TestCase):
    def assert_matches_reference(self, grids: list[list[str]]) -> None:
        for grid in grids:
            with self.subTest(grid=grid):
                self.assertEqual(part2.count_squares(grid), count_by_distances(grid))

    def test_every_3_by_3_grid(self) -> None:
        self.assert_matches_reference(all_3_by_3_grids())

    def test_seeded_grids(self) -> None:
        self.assert_matches_reference(seeded_grids())

    def test_never_fewer_squares_than_part1(self) -> None:
        for grid in all_3_by_3_grids() + seeded_grids():
            with self.subTest(grid=grid):
                self.assertGreaterEqual(part2.count_squares(grid), part1.count_squares(grid))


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

    def test_shares_input_file_and_parsing_with_part1(self) -> None:
        self.assertEqual(part2.INPUT_PATH, part1.INPUT_PATH)
        self.assertIs(part2.parse_grid, part1.parse_grid)

    def test_prints_the_result(self) -> None:
        text = "#..#..#\n.......\n.......\n#..#..#\n.......\n.......\n#..#..#\n"
        self.assertEqual(self.run_main(text), (0, "6\n", ""))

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
