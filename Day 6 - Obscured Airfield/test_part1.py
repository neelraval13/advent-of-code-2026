"""Tests for Day 6, Part 1, using only the official example and synthetic grids."""

import copy
import io
import random
import tempfile
import unittest
from collections import Counter, deque
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import part1

OFFICIAL_INPUT = """\
7-8
6-9,8
1-4,6
5-7,6,2
9-2,4
3-1
8-3
"""
OFFICIAL_LAYOUT = [
    [4, 9, 2],
    [1, 6, 5],
    [3, 8, 7],
]
OFFICIAL_ADJACENCY = {
    1: {3, 4, 6},
    2: {5, 9},
    3: {1, 8},
    4: {1, 9},
    5: {2, 6, 7},
    6: {1, 5, 8, 9},
    7: {5, 8},
    8: {3, 6, 7},
    9: {2, 4, 6},
}
OFFICIAL_CENTRE = 6


def grid_adjacency(layout: list[list[int]]) -> dict[int, set[int]]:
    """Return the adjacency of a rectangular layout, linking orthogonal neighbours."""
    adjacency = {light: set() for row in layout for light in row}
    for row_index, row in enumerate(layout):
        for column_index, light in enumerate(row):
            neighbours = []
            if column_index + 1 < len(row):
                neighbours.append(row[column_index + 1])
            if row_index + 1 < len(layout):
                neighbours.append(layout[row_index + 1][column_index])
            for neighbour in neighbours:
                adjacency[light].add(neighbour)
                adjacency[neighbour].add(light)
    return adjacency


def numbered_layout(rows: int, columns: int, first_id: int = 1) -> list[list[int]]:
    """Return a layout numbered row by row, for readable hand-checked tests."""
    return [[first_id + row * columns + column for column in range(columns)] for row in range(rows)]


def random_layout(rows: int, columns: int, generator: random.Random) -> list[list[int]]:
    """Return a layout of unique, nonconsecutive random IDs."""
    ids = generator.sample(range(1_000_000), rows * columns)
    return [ids[row * columns : (row + 1) * columns] for row in range(rows)]


def declaration_text(
    adjacency: dict[int, set[int]], generator: random.Random, duplicate_probability: float = 0.0
) -> str:
    """Write the connections as input text, in a random but reproducible form.

    Each connection is declared from a random end, sometimes from both ends,
    and sometimes again as a duplicate. A light's declarations are sometimes
    split over two lines, and lines and neighbours are shuffled.
    """
    connections = sorted({(min(light, other), max(light, other)) for light in adjacency for other in adjacency[light]})
    declared: dict[int, list[int]] = {}
    for light, other in connections:
        if generator.random() < 0.5:
            light, other = other, light
        declared.setdefault(light, []).append(other)
        if generator.random() < 0.25:
            declared.setdefault(other, []).append(light)
        if generator.random() < duplicate_probability:
            declared[light].append(other)
    lines = []
    for light, neighbours in declared.items():
        generator.shuffle(neighbours)
        if len(neighbours) > 1 and generator.random() < 0.3:
            split_at = generator.randint(1, len(neighbours) - 1)
            groups = [neighbours[:split_at], neighbours[split_at:]]
        else:
            groups = [neighbours]
        lines.extend(f"{light}-{','.join(map(str, group))}" for group in groups)
    generator.shuffle(lines)
    return "\n".join(lines) + "\n"


def centre_by_boundary_distance(adjacency: dict[int, set[int]]) -> int:
    """Reference: the unique light farthest from the boundary, by multi-source BFS.

    Every light with fewer than four connections starts at distance zero. The
    graph is only read: no light is removed and no degree is changed.
    """
    distance = {light: 0 for light, neighbours in adjacency.items() if len(neighbours) < 4}
    queue = deque(distance)
    while queue:
        light = queue.popleft()
        for neighbour in adjacency[light]:
            if neighbour not in distance:
                distance[neighbour] = distance[light] + 1
                queue.append(neighbour)
    if not distance:
        raise ValueError("no boundary lights")
    farthest = max(distance.values())
    candidates = [light for light, light_distance in distance.items() if light_distance == farthest]
    if len(candidates) != 1:
        raise ValueError(f"{len(candidates)} lights are farthest from the boundary")
    return candidates[0]


def starting_state(adjacency: dict[int, set[int]]) -> tuple[set[int], set[int], dict[int, int]]:
    """Return the first layer, the remaining lights and their remaining degrees."""
    remaining_degrees = part1.calculate_degrees(adjacency)
    layer = {light for light, degree in remaining_degrees.items() if degree < 4}
    return layer, set(adjacency), remaining_degrees


class ParseConnectionsTests(unittest.TestCase):
    def test_official_adjacency(self) -> None:
        self.assertEqual(part1.parse_connections(OFFICIAL_INPUT), OFFICIAL_ADJACENCY)

    def test_official_adjacency_matches_the_physical_arrangement(self) -> None:
        self.assertEqual(grid_adjacency(OFFICIAL_LAYOUT), OFFICIAL_ADJACENCY)

    def test_connection_declared_in_one_direction(self) -> None:
        self.assertEqual(part1.parse_connections("1-2"), {1: {2}, 2: {1}})

    def test_connection_declared_in_both_directions(self) -> None:
        self.assertEqual(part1.parse_connections("1-2\n2-1"), {1: {2}, 2: {1}})

    def test_duplicate_declarations(self) -> None:
        self.assertEqual(part1.parse_connections("1-2,2\n1-2\n2-1,1"), {1: {2}, 2: {1}})

    def test_several_neighbours_on_one_line(self) -> None:
        self.assertEqual(
            part1.parse_connections("5-7,6,2"), {5: {2, 6, 7}, 7: {5}, 6: {5}, 2: {5}}
        )

    def test_lights_listed_only_as_neighbours(self) -> None:
        declared_first = {int(line.split("-")[0]) for line in OFFICIAL_INPUT.split()}
        self.assertEqual(set(OFFICIAL_ADJACENCY) - declared_first, {2, 4})
        adjacency = part1.parse_connections(OFFICIAL_INPUT)
        self.assertEqual(adjacency[2], {5, 9})
        self.assertEqual(adjacency[4], {1, 9})

    def test_a_light_declared_on_several_lines(self) -> None:
        self.assertEqual(
            part1.parse_connections("1-2\n3-4\n1-3"), {1: {2, 3}, 2: {1}, 3: {1, 4}, 4: {3}}
        )

    def test_arbitrary_ids(self) -> None:
        self.assertEqual(
            part1.parse_connections("0-1000000,42\n42-987654321"),
            {0: {42, 1000000}, 1000000: {0}, 42: {0, 987654321}, 987654321: {42}},
        )

    def test_blank_lines_and_line_endings_are_ignored(self) -> None:
        self.assertEqual(
            part1.parse_connections("\n7-8\r\n\n  6-9,8  \n\n"), part1.parse_connections("7-8\n6-9,8")
        )

    def test_order_of_lines_and_neighbours_does_not_matter(self) -> None:
        generator = random.Random(6)
        for _ in range(25):
            lines = []
            for line in OFFICIAL_INPUT.split():
                light, neighbours_text = line.split("-")
                neighbours = neighbours_text.split(",")
                generator.shuffle(neighbours)
                lines.append(f"{light}-{','.join(neighbours)}")
            generator.shuffle(lines)
            text = "\n".join(lines)
            with self.subTest(text=text):
                adjacency = part1.parse_connections(text)
                self.assertEqual(adjacency, OFFICIAL_ADJACENCY)
                self.assertEqual(part1.find_centre(adjacency), OFFICIAL_CENTRE)

    def test_invalid_input(self) -> None:
        cases = {
            "": "no connections",
            "\n  \n": "no connections",
            "7": "expected a light ID, '-'",
            "7:8": "expected a light ID, '-'",
            "7,8": "expected a light ID, '-'",
            "7-": "no connected lights",
            "-8": "light ID made of digits, got ''",
            "7-8,": "light ID made of digits, got ''",
            "7-,8": "light ID made of digits, got ''",
            "7-8,,9": "light ID made of digits, got ''",
            "x-8": "got 'x'",
            "7-y": "got 'y'",
            "7 -8": "got '7 '",
            "7- 8": "got ' 8'",
            "7-8, 9": "got ' 9'",
            "7-8-9": "got '8-9'",
            "7--8": "got '-8'",
            "-7-8": "got ''",
            "7-+8": "got '\\+8'",
            "7-1.5": "got '1.5'",
            "7-٣": "light ID made of digits",
            "07-8": "leading zero",
            "7-08": "leading zero",
            "6-6": "light 6 is connected to itself",
            "6-9,6": "light 6 is connected to itself",
        }
        for text, message in cases.items():
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, message):
                    part1.parse_connections(text)

    def test_errors_name_the_line(self) -> None:
        with self.assertRaisesRegex(ValueError, "^line 3: "):
            part1.parse_connections("7-8\n\n6-x\n")


class DegreeTests(unittest.TestCase):
    def test_official_degrees(self) -> None:
        self.assertEqual(
            part1.calculate_degrees(part1.parse_connections(OFFICIAL_INPUT)),
            {1: 3, 2: 2, 3: 2, 4: 2, 5: 3, 6: 4, 7: 2, 8: 3, 9: 3},
        )

    def test_official_degree_distribution(self) -> None:
        degrees = part1.calculate_degrees(part1.parse_connections(OFFICIAL_INPUT))
        self.assertEqual(Counter(degrees.values()), {2: 4, 3: 4, 4: 1})
        corners = {OFFICIAL_LAYOUT[0][0], OFFICIAL_LAYOUT[0][-1], OFFICIAL_LAYOUT[-1][0], OFFICIAL_LAYOUT[-1][-1]}
        self.assertEqual({light for light, degree in degrees.items() if degree == 2}, corners)
        self.assertEqual({light for light, degree in degrees.items() if degree == 4}, {OFFICIAL_LAYOUT[1][1]})

    def test_corner_boundary_and_interior_degrees(self) -> None:
        generator = random.Random(61)
        for size in (3, 4, 5, 9):
            layout = random_layout(size, size, generator)
            text = declaration_text(grid_adjacency(layout), generator, duplicate_probability=0.3)
            degrees = part1.calculate_degrees(part1.parse_connections(text))
            with self.subTest(size=size):
                for row in range(size):
                    for column in range(size):
                        on_edge = (row in (0, size - 1)) + (column in (0, size - 1))
                        self.assertEqual(degrees[layout[row][column]], 4 - on_edge)
                self.assertEqual(
                    Counter(degrees.values()), {2: 4, 3: 4 * (size - 2), 4: (size - 2) ** 2}
                )

    def test_duplicate_declarations_do_not_inflate_degrees(self) -> None:
        adjacency = part1.parse_connections("1-2,2,2\n2-1\n1-2,3")
        self.assertEqual(part1.calculate_degrees(adjacency), {1: 2, 2: 1, 3: 1})


class PeelLayerTests(unittest.TestCase):
    def test_official_layer_leaves_only_the_centre(self) -> None:
        adjacency = part1.parse_connections(OFFICIAL_INPUT)
        layer, remaining_lights, remaining_degrees = starting_state(adjacency)
        self.assertEqual(layer, {1, 2, 3, 4, 5, 7, 8, 9})
        next_layer = part1.peel_layer(adjacency, layer, remaining_lights, remaining_degrees)
        self.assertEqual(remaining_lights, {6})
        self.assertEqual(next_layer, {6})
        # The centre loses all four of its connections in the same round.
        self.assertEqual(remaining_degrees[6], 0)

    def test_layers_of_a_5x5_grid_are_removed_one_whole_layer_at_a_time(self) -> None:
        #  1  2  3  4  5
        #  6  7  8  9 10
        # 11 12 13 14 15
        # 16 17 18 19 20
        # 21 22 23 24 25
        adjacency = grid_adjacency(numbered_layout(5, 5))
        layer, remaining_lights, remaining_degrees = starting_state(adjacency)
        self.assertEqual(layer, {1, 2, 3, 4, 5, 6, 10, 11, 15, 16, 20, 21, 22, 23, 24, 25})

        next_layer = part1.peel_layer(adjacency, layer, remaining_lights, remaining_degrees)
        # The newly exposed ring is scheduled for the next round, not removed now.
        self.assertEqual(remaining_lights, {7, 8, 9, 12, 13, 14, 17, 18, 19})
        self.assertEqual(next_layer, {7, 8, 9, 12, 14, 17, 18, 19})
        # The ring's corners lose two connections in this round, its other
        # lights lose one, and the centre loses none.
        self.assertEqual(
            {light: remaining_degrees[light] for light in remaining_lights},
            {7: 2, 9: 2, 17: 2, 19: 2, 8: 3, 12: 3, 14: 3, 18: 3, 13: 4},
        )

        final_layer = part1.peel_layer(adjacency, next_layer, remaining_lights, remaining_degrees)
        self.assertEqual(remaining_lights, {13})
        self.assertEqual(final_layer, {13})
        self.assertEqual(remaining_degrees[13], 0)

    def test_does_not_change_the_adjacency(self) -> None:
        adjacency = grid_adjacency(numbered_layout(5, 5))
        original = copy.deepcopy(adjacency)
        layer, remaining_lights, remaining_degrees = starting_state(adjacency)
        part1.peel_layer(adjacency, layer, remaining_lights, remaining_degrees)
        self.assertEqual(adjacency, original)


class FindCentreTests(unittest.TestCase):
    def test_official_centre(self) -> None:
        self.assertEqual(part1.find_centre(part1.parse_connections(OFFICIAL_INPUT)), OFFICIAL_CENTRE)
        self.assertEqual(OFFICIAL_LAYOUT[1][1], OFFICIAL_CENTRE)

    def test_does_not_change_the_adjacency(self) -> None:
        for adjacency in (part1.parse_connections(OFFICIAL_INPUT), grid_adjacency(numbered_layout(7, 7))):
            original = copy.deepcopy(adjacency)
            part1.find_centre(adjacency)
            self.assertEqual(adjacency, original)

    def test_single_light(self) -> None:
        self.assertEqual(part1.find_centre({42: set()}), 42)

    def test_stops_as_soon_as_one_light_remains(self) -> None:
        # An n x n grid has (n - 1) / 2 layers around its centre.
        for size in (1, 3, 5, 7, 9):
            layout = numbered_layout(size, size)
            with self.subTest(size=size):
                with patch.object(part1, "peel_layer", wraps=part1.peel_layer) as peel_layer:
                    centre = part1.find_centre(grid_adjacency(layout))
                self.assertEqual(centre, layout[size // 2][size // 2])
                self.assertEqual(peel_layer.call_count, (size - 1) // 2)

    def test_no_unique_centre(self) -> None:
        graphs = {
            "2 x 2 grid": grid_adjacency(numbered_layout(2, 2)),
            "4 x 4 grid": grid_adjacency(numbered_layout(4, 4)),
            "6 x 6 grid": grid_adjacency(numbered_layout(6, 6)),
            "3 x 5 grid": grid_adjacency(numbered_layout(3, 5)),
            "5 x 7 grid": grid_adjacency(numbered_layout(5, 7)),
            "path of three lights": {1: {2}, 2: {1, 3}, 3: {2}},
            "ring of eight lights": {light: {(light + 1) % 8, (light - 1) % 8} for light in range(8)},
        }
        for name, adjacency in graphs.items():
            with self.subTest(name):
                with self.assertRaisesRegex(ValueError, "no unique centre"):
                    part1.find_centre(adjacency)

    def test_invalid_graphs(self) -> None:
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
        star = {0: {1, 2, 3, 4, 5}, 1: {0}, 2: {0}, 3: {0}, 4: {0}, 5: {0}}
        two_grids = grid_adjacency(numbered_layout(3, 3)) | grid_adjacency(numbered_layout(3, 3, 100))
        grid_and_pair = grid_adjacency(numbered_layout(3, 3)) | {100: {101}, 101: {100}}
        cases = {
            "no lights": ({}, "no lights"),
            "every light has four connections": (torus, "no boundary lights remain, but 16"),
            "five connections": (star, "light 0 has 5 connections"),
            "two separate grids": (two_grids, "single connected grid"),
            "grid and a separate pair": (grid_and_pair, "single connected grid"),
        }
        for name, (adjacency, message) in cases.items():
            with self.subTest(name):
                with self.assertRaisesRegex(ValueError, message):
                    part1.find_centre(adjacency)


class ReferenceComparisonTests(unittest.TestCase):
    def test_official_example(self) -> None:
        adjacency = part1.parse_connections(OFFICIAL_INPUT)
        self.assertEqual(centre_by_boundary_distance(adjacency), OFFICIAL_CENTRE)
        self.assertEqual(part1.find_centre(adjacency), OFFICIAL_CENTRE)

    def test_synthetic_square_grids(self) -> None:
        """Coordinates, peeling and the reference must give the same centre."""
        generator = random.Random(2026)
        cases = [(size, seed) for size in (3, 5, 7, 9, 11, 15, 21, 31, 51) for seed in range(4)]
        cases.append((101, 0))
        for size, seed in cases:
            layout = random_layout(size, size, generator)
            expected_centre = layout[size // 2][size // 2]
            text = declaration_text(grid_adjacency(layout), generator, duplicate_probability=0.2 * (seed % 2))
            adjacency = part1.parse_connections(text)
            with self.subTest(size=size, seed=seed):
                # assertTrue avoids building a very large diff if a big grid differs.
                self.assertTrue(adjacency == grid_adjacency(layout), "parsed adjacency differs from the grid")
                self.assertEqual(part1.find_centre(adjacency), expected_centre)
                self.assertEqual(centre_by_boundary_distance(adjacency), expected_centre)

    def test_both_reject_grids_without_a_centre(self) -> None:
        generator = random.Random(7)
        for rows, columns in ((2, 2), (4, 4), (8, 8), (3, 7)):
            adjacency = grid_adjacency(random_layout(rows, columns, generator))
            with self.subTest(rows=rows, columns=columns):
                with self.assertRaises(ValueError):
                    part1.find_centre(adjacency)
                with self.assertRaises(ValueError):
                    centre_by_boundary_distance(adjacency)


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

    def test_prints_the_centre(self) -> None:
        self.assertEqual(self.run_main(OFFICIAL_INPUT), (0, "6\n", ""))

    def test_prints_the_centre_of_a_synthetic_grid(self) -> None:
        generator = random.Random(11)
        layout = random_layout(9, 9, generator)
        text = declaration_text(grid_adjacency(layout), generator)
        self.assertEqual(self.run_main(text), (0, f"{layout[4][4]}\n", ""))

    def test_reports_failures_on_stderr_with_exit_code_one(self) -> None:
        generator = random.Random(12)
        cases = {
            "missing file": (None, "Error: "),
            "empty file": ("", "Error: the input contains no connections"),
            "malformed line": ("7-8\n6:9\n", "Error: line 2: "),
            "self-connection": ("7-7\n", "Error: line 1: light 7 is connected to itself"),
            "even grid": (
                declaration_text(grid_adjacency(numbered_layout(4, 4)), generator),
                "Error: there is no unique centre",
            ),
            "disconnected": ("1-2\n3-4\n", "Error: the lights do not form a single connected grid"),
        }
        for name, (input_text, message) in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = self.run_main(input_text)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith(message), stderr)


if __name__ == "__main__":
    unittest.main()
