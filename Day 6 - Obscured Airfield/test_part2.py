"""Tests for Day 6, Part 2, using only the official example and synthetic grids.

Expected coordinates always come from each synthetic grid's own layout and a
transformation written independently here, never from part2's functions.
"""

import copy
import io
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import part1
import part2
from test_part1 import OFFICIAL_INPUT, declaration_text, grid_adjacency, numbered_layout, random_layout

OFFICIAL_LAYOUT = [
    [4, 9, 2],
    [1, 6, 5],
    [3, 8, 7],
]
OFFICIAL_REFERENCES = {1: (11, 20), 2: (10, 22), 3: (12, 20)}
OFFICIAL_TARGET = 7
OFFICIAL_ANSWER = (12, 22)

# The eight symmetries of a square, on (row, column) with last = n - 1.
SYMMETRIES = {
    "identity": lambda row, column, last: (row, column),
    "quarter turn clockwise": lambda row, column, last: (column, last - row),
    "half turn": lambda row, column, last: (last - row, last - column),
    "quarter turn anticlockwise": lambda row, column, last: (last - column, row),
    "mirror left to right": lambda row, column, last: (row, last - column),
    "mirror top to bottom": lambda row, column, last: (last - row, column),
    "mirror in main diagonal": lambda row, column, last: (column, row),
    "mirror in other diagonal": lambda row, column, last: (last - column, last - row),
}
# part2.orient's documented numbering: four clockwise turns, then a left-to-right
# mirror followed by the same four turns.
ORIENTATION_NAMES = [
    "identity",
    "quarter turn clockwise",
    "half turn",
    "quarter turn anticlockwise",
    "mirror left to right",
    "mirror in other diagonal",
    "mirror top to bottom",
    "mirror in main diagonal",
]


def all_orientations(layout: list[list[int]]) -> list[list[list[int]]]:
    """Return the eight orientations of a square layout, built by rotating lists."""
    orientations = []
    current = layout
    for _ in range(4):
        current = [list(row) for row in zip(*current[::-1])]
        orientations.append(current)
        orientations.append([row[::-1] for row in current])
    return orientations


def placed_coordinates(
    layout: list[list[int]], symmetry: str, offset: tuple[int, int]
) -> dict[int, tuple[int, int]]:
    """Return every light's required coordinates after a symmetry and a shift."""
    last = len(layout) - 1
    coordinates = {}
    for row, lights in enumerate(layout):
        for column, light in enumerate(lights):
            x, y = SYMMETRIES[symmetry](row, column, last)
            coordinates[light] = (x + offset[0], y + offset[1])
    return coordinates


def pick_references(
    coordinates: dict[int, tuple[int, int]], generator: random.Random
) -> dict[int, tuple[int, int]]:
    """Choose three reference lights that do not lie on one straight line."""
    lights = sorted(coordinates)
    while True:
        chosen = generator.sample(lights, 3)
        (x1, y1), (x2, y2), (x3, y3) = (coordinates[light] for light in chosen)
        if (x2 - x1) * (y3 - y1) - (y2 - y1) * (x3 - x1) != 0:
            return {light: coordinates[light] for light in chosen}


def sample_targets(layout: list[list[int]], generator: random.Random) -> dict[str, int]:
    """Return a corner, a boundary light, an interior light and a random light."""
    size = len(layout)
    targets = {"corner": layout[-1][0], "random": generator.choice(generator.choice(layout))}
    if size >= 3:
        targets["boundary"] = layout[0][size // 2]
        targets["interior"] = layout[size // 2][size // 2]
    return targets


class SharedCodeTests(unittest.TestCase):
    def test_reuses_part1_input_path_parser_and_checks(self) -> None:
        self.assertEqual(part2.INPUT_PATH, part1.INPUT_PATH)
        self.assertIs(part2.parse_connections, part1.parse_connections)
        self.assertIs(part2.calculate_degrees, part1.calculate_degrees)
        self.assertIs(part2.is_connected, part1.is_connected)

    def test_puzzle_anchors(self) -> None:
        self.assertEqual(part2.REFERENCE_COORDINATES, {1: (47, 30), 2: (29, 59), 3: (56, 35)})
        self.assertEqual(part2.TARGET_LIGHT, 2026)


class GridSizeTests(unittest.TestCase):
    def test_square_counts(self) -> None:
        for light_count, size in ((1, 1), (4, 2), (9, 3), (16, 4), (10_201, 101), (160_801, 401)):
            self.assertEqual(part2.grid_size(light_count), size)

    def test_other_counts(self) -> None:
        for light_count in (0, 2, 3, 8, 10, 12, 15, 10_200):
            with self.subTest(light_count=light_count):
                with self.assertRaisesRegex(ValueError, "cannot form a square grid"):
                    part2.grid_size(light_count)


class TraceBoundaryTests(unittest.TestCase):
    def trace(self, adjacency: dict[int, set[int]], corner: int, first_step: int) -> list[int]:
        size = part2.grid_size(len(adjacency))
        return part2.trace_boundary(adjacency, part1.calculate_degrees(adjacency), corner, first_step, size)

    def test_official_sides(self) -> None:
        adjacency = part1.parse_connections(OFFICIAL_INPUT)
        self.assertEqual(self.trace(adjacency, 4, 9), [4, 9, 2])
        self.assertEqual(self.trace(adjacency, 4, 1), [4, 1, 3])

    def test_sides_of_a_5x5_grid_never_turn_inwards(self) -> None:
        #  1  2  3  4  5
        #  6  7  8  9 10
        # 11 12 13 14 15
        # 16 17 18 19 20
        # 21 22 23 24 25
        adjacency = grid_adjacency(numbered_layout(5, 5))
        self.assertEqual(self.trace(adjacency, 1, 2), [1, 2, 3, 4, 5])
        self.assertEqual(self.trace(adjacency, 1, 6), [1, 6, 11, 16, 21])
        self.assertEqual(self.trace(adjacency, 25, 24), [25, 24, 23, 22, 21])
        self.assertEqual(self.trace(adjacency, 25, 20), [25, 20, 15, 10, 5])

    def test_2x2_grid(self) -> None:
        self.assertEqual(self.trace(grid_adjacency(numbered_layout(2, 2)), 1, 2), [1, 2])

    def test_sides_of_the_wrong_length(self) -> None:
        # 36 lights, but in 3 rows of 12 rather than 6 rows of 6.
        adjacency = grid_adjacency(numbered_layout(3, 12))
        with self.assertRaisesRegex(ValueError, "longer than 6 lights"):
            self.trace(adjacency, 1, 2)
        with self.assertRaisesRegex(ValueError, "has 3 lights, not 6"):
            self.trace(adjacency, 1, 13)

    def test_way_on_must_be_unique(self) -> None:
        # In 2 rows of 8, every light is on the boundary, so the way on is unclear.
        with self.assertRaisesRegex(ValueError, "cannot be followed past light 2"):
            self.trace(grid_adjacency(numbered_layout(2, 8)), 1, 2)


class CommonNeighbourTests(unittest.TestCase):
    def test_worked_example(self) -> None:
        # Lights 9 and 1 share neighbours 4 and 6; 4 is already placed above-left.
        adjacency = part1.parse_connections(OFFICIAL_INPUT)
        self.assertEqual(adjacency[9] & adjacency[1], {4, 6})
        self.assertEqual(part2.common_neighbour(adjacency, above=9, left=1, upper_left=4), 6)

    def test_every_inner_position_of_a_5x5_grid(self) -> None:
        layout = numbered_layout(5, 5)
        adjacency = grid_adjacency(layout)
        for row in range(1, 5):
            for column in range(1, 5):
                with self.subTest(row=row, column=column):
                    self.assertEqual(
                        part2.common_neighbour(
                            adjacency,
                            above=layout[row - 1][column],
                            left=layout[row][column - 1],
                            upper_left=layout[row - 1][column - 1],
                        ),
                        layout[row][column],
                    )

    def test_does_not_change_the_adjacency(self) -> None:
        adjacency = part1.parse_connections(OFFICIAL_INPUT)
        original = copy.deepcopy(adjacency)
        part2.common_neighbour(adjacency, above=9, left=1, upper_left=4)
        self.assertEqual(adjacency, original)

    def test_no_single_candidate(self) -> None:
        two_candidates = {1: {2, 3}, 2: {1, 4, 5}, 3: {1, 4, 5}, 4: {2, 3}, 5: {2, 3}}
        with self.assertRaisesRegex(ValueError, "share 2 neighbours besides 1"):
            part2.common_neighbour(two_candidates, above=2, left=3, upper_left=1)
        path = {1: {2}, 2: {1, 3}, 3: {2}}
        with self.assertRaisesRegex(ValueError, "share 0 neighbours besides 2"):
            part2.common_neighbour(path, above=1, left=3, upper_left=2)


class ReconstructGridTests(unittest.TestCase):
    def test_official_example(self) -> None:
        grid = part2.reconstruct_grid(part1.parse_connections(OFFICIAL_INPUT))
        self.assertIn(grid, all_orientations(OFFICIAL_LAYOUT))

    def test_official_example_from_corner_4_with_9_to_the_right(self) -> None:
        grid = part2.reconstruct_grid(part1.parse_connections(OFFICIAL_INPUT), corner=4, right_neighbour=9)
        self.assertEqual(grid, OFFICIAL_LAYOUT)

    def test_every_starting_corner_and_neighbour_assignment(self) -> None:
        generator = random.Random(62)
        for layout in (OFFICIAL_LAYOUT, random_layout(5, 5, generator), random_layout(4, 4, generator)):
            adjacency = grid_adjacency(layout)
            orientations = all_orientations(layout)
            corners = [layout[0][0], layout[0][-1], layout[-1][0], layout[-1][-1]]
            grids = []
            for corner in corners:
                for right_neighbour in adjacency[corner]:
                    with self.subTest(corner=corner, right_neighbour=right_neighbour):
                        grid = part2.reconstruct_grid(adjacency, corner=corner, right_neighbour=right_neighbour)
                        self.assertEqual((grid[0][0], grid[0][1]), (corner, right_neighbour))
                        self.assertIn(grid, orientations)
                        grids.append(grid)
            # Four corners with two assignments each give all eight orientations.
            self.assertEqual(sorted(grids), sorted(orientations))

    def test_synthetic_grids(self) -> None:
        generator = random.Random(2026)
        for size in (2, 3, 4, 5, 6, 9, 16, 31, 64):
            layout = random_layout(size, size, generator)
            text = declaration_text(grid_adjacency(layout), generator, duplicate_probability=0.3)
            adjacency = part1.parse_connections(text)
            grid = part2.reconstruct_grid(adjacency)
            with self.subTest(size=size):
                self.assertIn(grid, all_orientations(layout))
                self.assertTrue(grid_adjacency(grid) == adjacency, "a connection was lost or added")
                self.assertEqual(sorted(light for row in grid for light in row), sorted(adjacency))

    def test_light_positions(self) -> None:
        grid = [[4, 9, 2], [1, 6, 5], [3, 8, 7]]
        self.assertEqual(
            part2.light_positions(grid),
            {4: (0, 0), 9: (0, 1), 2: (0, 2), 1: (1, 0), 6: (1, 1), 5: (1, 2), 3: (2, 0), 8: (2, 1), 7: (2, 2)},
        )

    def test_does_not_change_the_adjacency(self) -> None:
        adjacency = part1.parse_connections(OFFICIAL_INPUT)
        original = copy.deepcopy(adjacency)
        part2.reconstruct_grid(adjacency)
        part2.locate_light(adjacency, OFFICIAL_REFERENCES, OFFICIAL_TARGET)
        self.assertEqual(adjacency, original)

    def test_single_light(self) -> None:
        self.assertEqual(part2.reconstruct_grid({42: set()}), [[42]])

    def test_malformed_graphs(self) -> None:
        extra_connection = grid_adjacency(numbered_layout(5, 5))
        extra_connection[14].add(17)
        extra_connection[17].add(14)
        # Moving the wire 17-18 to 14-17 makes the fill reach light 14 a second time.
        moved_connection = copy.deepcopy(extra_connection)
        moved_connection[17].discard(18)
        moved_connection[18].discard(17)
        missing_connection = grid_adjacency(numbered_layout(5, 5))
        missing_connection[7].discard(8)
        missing_connection[8].discard(7)
        # The walk and the fill both succeed here; only the final check sees the extra wire.
        interior_wire = grid_adjacency(numbered_layout(5, 5))
        interior_wire[7].add(19)
        interior_wire[19].add(7)
        diagonal = grid_adjacency(numbered_layout(3, 3))
        diagonal[1].add(5)
        diagonal[5].add(1)
        torus = {
            row * 4 + column: {
                row * 4 + (column + 1) % 4,
                row * 4 + (column - 1) % 4,
                (row + 1) % 4 * 4 + column,
                (row - 1) % 4 * 4 + column,
            }
            for row in range(4)
            for column in range(4)
        }
        cases = {
            "no lights": ({}, {}, "there are no lights"),
            "3 x 4 rectangle": (grid_adjacency(numbered_layout(3, 4)), {}, "12 lights cannot form a square grid"),
            "2 x 8 rectangle": (grid_adjacency(numbered_layout(2, 8)), {}, "cannot be followed|has 2 lights, not 4"),
            "3 x 12 rectangle": (grid_adjacency(numbered_layout(3, 12)), {}, "longer than 6 lights|has 3 lights, not 6"),
            "two separate pairs": ({1: {2}, 2: {1}, 3: {4}, 4: {3}}, {}, "single connected grid"),
            "wraps around": (torus, {}, "no light has exactly two connections"),
            "extra connection": (extra_connection, {}, ""),
            "moved connection": (moved_connection, {"corner": 1, "right_neighbour": 2}, "light 14 would be placed twice"),
            "wire between two interior lights": (interior_wire, {}, "light 7's connections do not match"),
            "missing connection": (missing_connection, {}, ""),
            "diagonal connection": (diagonal, {}, ""),
            "start is not a corner": (grid_adjacency(numbered_layout(3, 3)), {"corner": 2}, "light 2 is not a corner"),
            "start is not beside the corner": (
                grid_adjacency(numbered_layout(3, 3)),
                {"corner": 1, "right_neighbour": 5},
                "light 5 is not connected to corner 1",
            ),
        }
        for name, (adjacency, start, message) in cases.items():
            with self.subTest(name):
                with self.assertRaisesRegex(ValueError, message):
                    part2.reconstruct_grid(adjacency, **start)

    def test_verify_grid_rejects_wrong_grids(self) -> None:
        adjacency = grid_adjacency(OFFICIAL_LAYOUT)
        part2.verify_grid(adjacency, OFFICIAL_LAYOUT)
        swapped = [[9, 4, 2], [1, 6, 5], [3, 8, 7]]
        with self.assertRaisesRegex(ValueError, "connections do not match"):
            part2.verify_grid(adjacency, swapped)
        repeated = [[4, 9, 2], [1, 6, 5], [3, 8, 8]]
        with self.assertRaisesRegex(ValueError, "every light exactly once"):
            part2.verify_grid(adjacency, repeated)


class OrientTests(unittest.TestCase):
    def test_each_orientation_by_number(self) -> None:
        for size in (1, 2, 3, 4, 5):
            for orientation, name in enumerate(ORIENTATION_NAMES):
                for row in range(size):
                    for column in range(size):
                        with self.subTest(size=size, orientation=orientation, row=row, column=column):
                            self.assertEqual(
                                part2.orient((row, column), orientation, size),
                                SYMMETRIES[name](row, column, size - 1),
                            )

    def test_quarter_turns_and_mirrors_of_a_corner(self) -> None:
        # The top-left corner of a 5 x 5 grid, in each orientation.
        corners = [part2.orient((0, 0), orientation, 5) for orientation in range(8)]
        self.assertEqual(corners, [(0, 0), (0, 4), (4, 4), (4, 0), (0, 4), (4, 4), (4, 0), (0, 0)])

    def test_every_orientation_keeps_the_grid_and_its_connections(self) -> None:
        for size in (3, 4):
            cells = [(row, column) for row in range(size) for column in range(size)]
            for orientation in range(8):
                moved = {cell: part2.orient(cell, orientation, size) for cell in cells}
                with self.subTest(size=size, orientation=orientation):
                    self.assertEqual(sorted(moved.values()), cells)
                    for (row, column), (new_row, new_column) in moved.items():
                        for neighbour in ((row + 1, column), (row, column + 1)):
                            if neighbour in moved:
                                other_row, other_column = moved[neighbour]
                                self.assertEqual(abs(new_row - other_row) + abs(new_column - other_column), 1)

    def test_translate(self) -> None:
        self.assertEqual(part2.translate((2, 3), (10, 20)), (12, 23))
        self.assertEqual(part2.translate((2, 3), (0, 0)), (2, 3))
        self.assertEqual(part2.translate((2, 3), (-5, -1)), (-3, 2))
        self.assertEqual(part2.translate((0, 0), (-7, 4)), (-7, 4))


class FindOrientationTests(unittest.TestCase):
    """Positions here come straight from a layout, not from reconstruct_grid."""

    LAYOUT = numbered_layout(5, 5)

    def assert_places_every_light(self, references: dict, expected: dict) -> None:
        positions = part2.light_positions(self.LAYOUT)
        orientation, offset = part2.find_orientation(positions, references, 5)
        for light, coordinates in expected.items():
            self.assertEqual(part2.translate(part2.orient(positions[light], orientation, 5), offset), coordinates)

    def test_all_eight_symmetries_and_offsets(self) -> None:
        for name in SYMMETRIES:
            for offset in ((0, 0), (7, 3), (-25, -40), (100, -250)):
                expected = placed_coordinates(self.LAYOUT, name, offset)
                references = {light: expected[light] for light in (1, 3, 12)}
                with self.subTest(symmetry=name, offset=offset):
                    self.assert_places_every_light(references, expected)

    def test_reference_lights_in_different_places(self) -> None:
        expected = placed_coordinates(self.LAYOUT, "mirror in other diagonal", (31, -9))
        for chosen in ((1, 5, 21), (2, 10, 22), (7, 13, 18), (1, 13, 24), (25, 8, 16)):
            with self.subTest(references=chosen):
                self.assert_places_every_light({light: expected[light] for light in chosen}, expected)

    def test_reference_that_contradicts_the_others(self) -> None:
        # Lights 1 and 8 alone fit just one orientation, but light 23 is one step out.
        expected = placed_coordinates(self.LAYOUT, "half turn", (4, 4))
        references = {1: expected[1], 8: expected[8], 23: part2.translate(expected[23], (0, 1))}
        positions = part2.light_positions(self.LAYOUT)
        with self.assertRaisesRegex(ValueError, "no orientation places every reference light"):
            part2.find_orientation(positions, references, 5)

    def test_references_too_far_apart(self) -> None:
        positions = part2.light_positions(self.LAYOUT)
        with self.assertRaisesRegex(ValueError, "no orientation places every reference light"):
            part2.find_orientation(positions, {1: (0, 0), 2: (0, 2), 7: (1, 1)}, 5)

    def test_ambiguous_references(self) -> None:
        positions = part2.light_positions(self.LAYOUT)
        expected = placed_coordinates(self.LAYOUT, "identity", (10, 10))
        cases = {
            "one light": ((13,), 8),
            "a row": ((11, 12, 14), 2),
            "a column": ((3, 8, 23), 2),
            "a diagonal": ((1, 7, 25), 2),
            "two lights in a row": ((6, 9), 2),
        }
        for name, (chosen, fits) in cases.items():
            with self.subTest(name):
                with self.assertRaisesRegex(ValueError, f"fit {fits} orientations"):
                    part2.find_orientation(positions, {light: expected[light] for light in chosen}, 5)

    def test_references_on_a_steeper_line_still_fix_the_orientation(self) -> None:
        # (0, 0), (1, 2) and (2, 4) lie on a line, but no symmetry of the grid mirrors in it.
        expected = placed_coordinates(self.LAYOUT, "quarter turn anticlockwise", (-3, 8))
        self.assert_places_every_light({light: expected[light] for light in (1, 8, 15)}, expected)


class LocateLightTests(unittest.TestCase):
    def test_official_example(self) -> None:
        adjacency = part1.parse_connections(OFFICIAL_INPUT)
        self.assertEqual(part2.locate_light(adjacency, OFFICIAL_REFERENCES, OFFICIAL_TARGET), OFFICIAL_ANSWER)

    def test_official_example_places_every_light(self) -> None:
        adjacency = part1.parse_connections(OFFICIAL_INPUT)
        for row, lights in enumerate(OFFICIAL_LAYOUT):
            for column, light in enumerate(lights):
                with self.subTest(light=light):
                    self.assertEqual(
                        part2.locate_light(adjacency, OFFICIAL_REFERENCES, light), (10 + row, 20 + column)
                    )

    def test_answer_does_not_depend_on_the_starting_corner(self) -> None:
        generator = random.Random(63)
        layout = random_layout(6, 6, generator)
        expected = placed_coordinates(layout, "mirror top to bottom", (-13, 42))
        cases = [
            (part1.parse_connections(OFFICIAL_INPUT), OFFICIAL_LAYOUT, OFFICIAL_REFERENCES, OFFICIAL_TARGET, OFFICIAL_ANSWER),
            (grid_adjacency(layout), layout, pick_references(expected, generator), layout[2][4], expected[layout[2][4]]),
        ]
        reconstruct = part2.reconstruct_grid
        for adjacency, grid_layout, references, target, answer in cases:
            corners = [grid_layout[0][0], grid_layout[0][-1], grid_layout[-1][0], grid_layout[-1][-1]]
            for corner in corners:
                for right_neighbour in adjacency[corner]:
                    with self.subTest(corner=corner, right_neighbour=right_neighbour):
                        with patch.object(
                            part2,
                            "reconstruct_grid",
                            lambda graph, corner=corner, right=right_neighbour: reconstruct(graph, corner, right),
                        ):
                            self.assertEqual(part2.locate_light(adjacency, references, target), answer)

    def test_synthetic_grids_in_every_orientation(self) -> None:
        """Expected coordinates come from each grid's layout, never from part2."""
        generator = random.Random(2026)
        for size in (2, 3, 4, 5, 8, 13, 31):
            for name in SYMMETRIES:
                layout = random_layout(size, size, generator)
                offset = generator.choice([(0, 0), (generator.randint(1, 500), generator.randint(1, 500)),
                                           (generator.randint(-500, -1), generator.randint(-500, 500))])
                expected = placed_coordinates(layout, name, offset)
                references = pick_references(expected, generator)
                text = declaration_text(grid_adjacency(layout), generator, duplicate_probability=0.2)
                adjacency = part1.parse_connections(text)
                for kind, target in sample_targets(layout, generator).items():
                    with self.subTest(size=size, symmetry=name, offset=offset, target=kind):
                        self.assertEqual(part2.locate_light(adjacency, references, target), expected[target])

    def test_large_synthetic_grid(self) -> None:
        generator = random.Random(101)
        layout = random_layout(101, 101, generator)
        adjacency = part1.parse_connections(declaration_text(grid_adjacency(layout), generator))
        for name in ("mirror in main diagonal", "quarter turn clockwise"):
            expected = placed_coordinates(layout, name, (-1000, 2000))
            references = pick_references(expected, generator)
            target = generator.choice(generator.choice(layout))
            with self.subTest(symmetry=name):
                self.assertEqual(part2.locate_light(adjacency, references, target), expected[target])

    def test_missing_lights_and_references(self) -> None:
        adjacency = part1.parse_connections(OFFICIAL_INPUT)
        cases = {
            "no references": ({}, 7, "at least one reference light"),
            "missing reference": ({1: (11, 20), 99: (0, 0), 3: (12, 20)}, 7, "reference light 99 is not in the grid"),
            "missing target": (OFFICIAL_REFERENCES, 2026, "target light 2026 is not in the grid"),
            "inconsistent references": ({1: (11, 20), 2: (10, 22), 3: (13, 20)}, 7, "no orientation"),
            "ambiguous references": ({1: (11, 20), 3: (12, 20)}, 7, "fit 2 orientations"),
        }
        for name, (references, target, message) in cases.items():
            with self.subTest(name):
                with self.assertRaisesRegex(ValueError, message):
                    part2.locate_light(adjacency, references, target)


class MainTests(unittest.TestCase):
    def run_main(
        self, input_text: str | None, references: dict | None = None, target: int | None = None
    ) -> tuple[int, str, str]:
        """Run main() on a temporary input file, or a missing one if None, with optional anchors."""
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "input.txt"
            if input_text is not None:
                input_path.write_text(input_text, encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with (
                patch.object(part2, "INPUT_PATH", input_path),
                patch.object(part2, "REFERENCE_COORDINATES", references or part2.REFERENCE_COORDINATES),
                patch.object(part2, "TARGET_LIGHT", target or part2.TARGET_LIGHT),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                exit_code = part2.main()
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def test_prints_x_comma_y(self) -> None:
        self.assertEqual(self.run_main(OFFICIAL_INPUT, OFFICIAL_REFERENCES, OFFICIAL_TARGET), (0, "12,22\n", ""))

    def test_prints_negative_coordinates(self) -> None:
        generator = random.Random(64)
        layout = random_layout(7, 7, generator)
        expected = placed_coordinates(layout, "quarter turn anticlockwise", (-40, -3))
        references = pick_references(expected, generator)
        target = layout[6][6]
        x, y = expected[target]
        self.assertEqual(
            self.run_main(declaration_text(grid_adjacency(layout), generator), references, target),
            (0, f"{x},{y}\n", ""),
        )
        self.assertTrue(x < 0)

    def test_reports_failures_on_stderr_with_exit_code_one(self) -> None:
        cases = {
            "missing file": (None, OFFICIAL_REFERENCES, OFFICIAL_TARGET, "Error: "),
            "empty file": ("", OFFICIAL_REFERENCES, OFFICIAL_TARGET, "Error: the input contains no connections"),
            "malformed line": ("7-8\n6:9\n", OFFICIAL_REFERENCES, OFFICIAL_TARGET, "Error: line 2: "),
            "not a square": ("1-2\n2-3\n", {1: (0, 0)}, 3, "Error: 3 lights cannot form a square grid"),
            "inconsistent anchors": (OFFICIAL_INPUT, {1: (11, 20), 2: (10, 22), 3: (13, 20)}, 7, "Error: no orientation"),
            "puzzle target missing from the example": (OFFICIAL_INPUT, None, None, "Error: target light 2026 is not in the grid"),
        }
        for name, (input_text, references, target, message) in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = self.run_main(input_text, references, target)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith(message), stderr)


if __name__ == "__main__":
    unittest.main()
