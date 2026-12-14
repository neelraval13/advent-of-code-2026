"""Tests for Day 12, Part 1, using only the official example and synthetic rooms.

Expected values come from the official example, hand calculations, and two
references that share no code with the solver. The first builds the whole
maze, for small mazes only, and searches it cell by cell. The second walks
through a maze of any size without building it, working out each cell from
its coordinates. The command-line tests replace INPUT_PATH, so no test can
read the real input.txt.
"""

import copy
import io
import random
import tempfile
import tracemalloc
import unittest
from collections import deque
from collections.abc import Iterable, Iterator, Sequence
from contextlib import redirect_stderr, redirect_stdout
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path
from unittest.mock import patch

import part1
from part1 import Limits, Room

OFFICIAL_EXAMPLE = """\
Room "T":

92tt9
2929t
TTt2T
ttt29
99t9t

##.##
##..#
..#..
#...#
##.##


Room "t":

t9tt9
9t2tt
t9t9t
tt22t
9tt29

##.##
##..#
..#..
#..##
##.##


Room "9":

92229
ttt9t
t2ttt
t9t29
9tt9t

##.##
###.#
..#..
#.###
##.##


Room "2":

92299
222t2
222t2
9t222
29229

##.##
#..##
..#..
##..#
##.##
"""
OFFICIAL_DISTANCES = {0: 40, 8: 19_472_200}  # given by the puzzle
DERIVED_DISTANCES = {1: 222, 2: 1_168, 3: 6_006, 4: 30_520, 5: 154_062, 6: 774_688, 7: 3_886_566}  # found by experiment
MAX_CELLS = 400_000  # the largest maze that may be built
RANDOM_MAZES = 2_000
RANDOM_OPEN_MAZES = 1_000
RANDOM_SEED = 12_001


# Reference 1: build the whole maze and search it.


def build_maze(rooms: dict[str, Room], name: str, depth: int, max_cells: int = MAX_CELLS) -> list[str]:
    """Expand the letters depth times and then deploy the floor plans, after checking that the maze is small enough."""
    width = len(rooms[name].floor_plan) * len(rooms[name].blueprint) ** depth
    if width * width > max_cells:
        raise ValueError(f"a maze of {width * width:,} cells is too large to build")
    letters = [name]
    for _ in range(depth):
        letters = ["".join(rooms[letter].blueprint[row] for letter in line) for line in letters for row in range(len(rooms[name].blueprint))]
    return ["".join(rooms[letter].floor_plan[row] for letter in line) for line in letters for row in range(len(rooms[name].floor_plan))]


def distances_from(maze: Sequence[str], starts: Iterable[tuple[int, int]]) -> dict[tuple[int, int], int]:
    """Return the number of steps to every cell that can be reached from one of the starts."""
    distances = dict.fromkeys(starts, 0)
    queue = deque(distances)
    while queue:
        row, col = queue.popleft()
        for r, c in ((row + 1, col), (row, col + 1), (row - 1, col), (row, col - 1)):
            if 0 <= r < len(maze) and 0 <= c < len(maze) and maze[r][c] == "." and (r, c) not in distances:
                distances[r, c] = distances[row, col] + 1
                queue.append((r, c))
    return distances


def maze_crossing(maze: Sequence[str]) -> int | None:
    distances = distances_from(maze, [(row, 0) for row, line in enumerate(maze) if line[0] == "."])
    return min((steps for (_, col), steps in distances.items() if col == len(maze) - 1), default=None)


# Reference 2: walk through the maze without building it.


def walk_crossing(rooms: dict[str, Room], expansions: int) -> tuple[int | None, int]:
    """Return the fewest steps across, and how many cells were visited.

    Every step moves from all cells at one distance to all cells at the
    next. Only the last two distances are kept, which is enough because a
    neighbour is never further back than that.
    """
    size, side, depth = len(rooms["T"].floor_plan), len(rooms["T"].blueprint), expansions + 1
    width = size * side**depth

    @lru_cache(100_000)
    def room_at(level: int, row: int, col: int) -> str:
        if level == 0:
            return "T"
        return rooms[room_at(level - 1, row // side, col // side)].blueprint[row % side][col % side]

    def walkable(row: int, col: int) -> bool:
        return 0 <= row < width and 0 <= col < width and rooms[room_at(depth, row // size, col // size)].floor_plan[row % size][col % size] == "."

    previous, current = set(), {(row, 0) for row in range(width) if walkable(row, 0)}
    steps = visited = 0
    while current:
        visited += len(current)
        if any(col == width - 1 for _, col in current):
            return steps, visited
        around = {cell for row, col in current for cell in ((row + 1, col), (row, col + 1), (row - 1, col), (row, col - 1))}
        previous, current = current, {cell for cell in around if cell not in previous and cell not in current and walkable(*cell)}
        steps += 1
    return None, visited


# Synthetic rooms.

DOORS = {"N": (0, 2), "W": (2, 0), "E": (2, 4), "S": (4, 2)}
PIPES = {
    "NW": ((1, 2), (1, 1), (2, 1)),
    "NE": ((1, 2), (1, 3), (2, 3)),
    "SW": ((3, 2), (3, 1), (2, 1)),
    "SE": ((3, 2), (3, 3), (2, 3)),
    "NS": ((1, 2), (2, 2), (3, 2)),
    "WE": ((2, 1), (2, 2), (2, 3)),
}
# Rooms of 5 by 5 cells in which the listed doorways are connected in four steps, and the others lead nowhere.
PIPE_ROOMS = {
    "-": ("WE",), "|": ("NS",), "J": ("NW",), "L": ("NE",), "7": ("SW",), "F": ("SE",),
    "Z": ("NW", "SE"), "S": ("NE", "SW"), "+": ("NS", "WE"), "x": (),
}  # fmt: skip


def pipe_plan(pipes: Iterable[str]) -> tuple[str, ...]:
    floor = {*DOORS.values(), *(cell for pipe in pipes for cell in PIPES[pipe])}
    return tuple("".join(".#"[(row, col) not in floor] for col in range(5)) for row in range(5))


def pipe_rooms(**blueprints: tuple[str, ...]) -> dict[str, Room]:
    """Return the pipe rooms, and further rooms with these blueprints whose own doorways lead nowhere."""
    closed = ("x" * len(blueprints["T"]),) * len(blueprints["T"])
    rooms = {name: Room(closed, pipe_plan(pipes)) for name, pipes in PIPE_ROOMS.items()}
    return rooms | {name: Room(blueprint, pipe_plan(())) for name, blueprint in blueprints.items()}


def definitions(rooms: dict[str, Room]) -> str:
    return "\n\n".join("\n\n".join([f'Room "{name}":', "\n".join(room.blueprint), "\n".join(room.floor_plan)]) + "\n" for name, room in rooms.items())


def grid(size: int, cells: Iterable[str]) -> tuple[str, ...]:
    cells = "".join(cells)
    return tuple(cells[start : start + size] for start in range(0, size * size, size))


def valid_plan(plan: Sequence[str]) -> bool:
    columns = ["".join(column) for column in zip(*plan)]
    return all(wall.count(".") == 1 for wall in (plan[0], plan[-1], columns[0], columns[-1]))


def all_plans(size: int) -> Iterator[tuple[str, ...]]:
    """Yield every floor plan of this size with exactly one doorway in each wall."""
    return filter(valid_plan, (grid(size, cells) for cells in product("#.", repeat=size * size)))


def random_plan(generator: random.Random, size: int, doors: tuple[int, int]) -> tuple[str, ...]:
    """Return a random floor plan with one doorway in each wall, at these positions or at random ones."""
    if size < 3 or generator.random() < 0.1:
        return generator.choice(SMALL_PLANS[min(size, 4)]) if size <= 4 else random_plan(generator, size, doors)
    row, col = doors if generator.random() < 0.85 else (generator.randrange(1, size - 1), generator.randrange(1, size - 1))
    density = generator.choice((0.0, 0.2, 0.4, 0.7))
    cells = [["#" if 0 in (r, c) or size - 1 in (r, c) or generator.random() < density else "." for c in range(size)] for r in range(size)]
    for r, c in ((row, 0), (row, size - 1), (0, col), (size - 1, col)):
        cells[r][c] = "."
    return tuple(map("".join, cells))


def random_rooms(generator: random.Random) -> tuple[dict[str, Room], int]:
    """Return random rooms of the valid kind, with one doorway in each wall, and a number of expansions."""
    names = "Ttab"[: generator.randint(1, 4)]
    if generator.random() < 0.4:
        side, expansions = generator.choice(((2, 0), (2, 1), (2, 2), (3, 0), (3, 1)))
        plans = [pipe_plan(generator.choice(list(PIPE_ROOMS.values()))) for _ in names]
    else:
        size = generator.randint(1, 6)
        side, expansions = generator.choice(((1, 0), (1, 2), (2, 0), (2, 1), (2, 2), (3, 0), (3, 1)))
        doors = (generator.randrange(size), generator.randrange(size)) if size < 3 else (generator.randrange(1, size - 1), generator.randrange(1, size - 1))
        plans = [random_plan(generator, size, doors) for _ in names]
    return {name: Room(grid(side, generator.choices(names, k=side * side)), plan) for name, plan in zip(names, plans)}, expansions


def random_open_rooms(generator: random.Random) -> tuple[dict[str, Room], int]:
    """Return random rooms with any number of doorways, also in corners. The parser would reject most of them."""
    names = "Ttab"[: generator.randint(1, 4)]
    size, side, expansions = generator.randint(1, 4), generator.randint(1, 3), generator.randint(0, 1)
    density = generator.choice((0.2, 0.35, 0.5))
    return {
        name: Room(
            grid(side, generator.choices(names, k=side * side)),
            grid(size, ("#" if generator.random() < density else "." for _ in range(size * size))),
        )
        for name in names
    }, expansions


SMALL_PLANS = {size: list(all_plans(size)) for size in (1, 2, 3, 4)}


# Checks on graphs.


def graph_distances(graph: part1.Graph, start: part1.Cell) -> dict[part1.Cell, int]:
    """Return all distances from one vertex, by repeating every possible improvement until there is none."""
    distances, changed = {start: 0}, {start}
    while changed:
        changed_next = set()
        for cell in changed:
            for neighbour, steps in graph[cell].items():
                if neighbour not in distances or distances[cell] + steps < distances[neighbour]:
                    distances[neighbour] = distances[cell] + steps
                    changed_next.add(neighbour)
        changed = changed_next
    return distances


def outward(cell: part1.Cell, width: int) -> int:
    return sum(value == wall for value in cell for wall in (0, width - 1))


def edge(graph: part1.Graph, first: part1.Cell, second: part1.Cell, steps: int) -> None:
    graph.setdefault(first, {})[second] = steps
    graph.setdefault(second, {})[first] = steps


def simplified(graph: part1.Graph, width: int) -> part1.Graph:
    graph = copy.deepcopy(graph)
    part1.simplify(graph, width)
    return graph


class GraphTestCase(unittest.TestCase):
    def check_invariants(self, graph: part1.Graph, width: int) -> None:
        for cell, neighbours in graph.items():
            self.assertTrue(all(0 <= value < width for value in cell))
            self.assertNotIn(cell, neighbours)
            for neighbour, steps in neighbours.items():
                self.assertGreater(steps, 0)
                self.assertEqual(graph[neighbour][cell], steps)
            self.assertTrue(outward(cell, width) or len(neighbours) >= 3, f"{cell} should have been removed")

    def check_boundary(self, graph: part1.Graph, width: int, boundary: Iterable[part1.Cell], distances_before) -> int:
        """Check that simplification kept exactly the right cells at the outer walls, and every distance between them.

        distances_before gives all distances from one cell before
        simplification. A cell may only be missing if its component offers
        a single step to the outside. Returns the number of distances checked.
        """
        self.check_invariants(graph, width)
        boundary = list(boundary)
        checked = 0
        for cell in boundary:
            before = {other: steps for other, steps in distances_before(cell).items() if outward(other, width)}
            if sum(outward(other, width) for other in before) <= 1:
                self.assertNotIn(cell, graph)
                continue
            after = graph_distances(graph, cell)
            self.assertEqual({other: steps for other, steps in after.items() if outward(other, width)}, before)
            checked += len(before)
        return checked


# The tests themselves.


class OfficialExampleTests(GraphTestCase):
    def test_published_distances(self) -> None:
        for expansions, distance in OFFICIAL_DISTANCES.items():
            with self.subTest(expansions=expansions):
                self.assertEqual(part1.solve(OFFICIAL_EXAMPLE, expansions), distance)
        self.assertEqual(part1.solve(OFFICIAL_EXAMPLE), OFFICIAL_DISTANCES[8])

    def test_derived_distances(self) -> None:
        for expansions, distance in DERIVED_DISTANCES.items():
            with self.subTest(expansions=expansions):
                self.assertEqual(part1.solve(OFFICIAL_EXAMPLE, expansions), distance)

    def test_both_references_agree(self) -> None:
        rooms = part1.parse_rooms(OFFICIAL_EXAMPLE)
        distances = OFFICIAL_DISTANCES | DERIVED_DISTANCES
        for expansions in range(3):
            self.assertEqual(maze_crossing(build_maze(rooms, "T", expansions + 1)), distances[expansions])
        for expansions in range(5):
            self.assertEqual(walk_crossing(rooms, expansions)[0], distances[expansions])

    def test_mundane_room_t(self) -> None:
        """Top to right and left to bottom, four steps each, with no connection between the two."""
        graph = simplified(part1.build_mundane_graph(part1.parse_rooms(OFFICIAL_EXAMPLE)["t"].floor_plan), 5)
        self.assertEqual(graph, {(0, 2): {(2, 4): 4}, (2, 4): {(0, 2): 4}, (2, 0): {(4, 2): 4}, (4, 2): {(2, 0): 4}})

    def test_graphs_stay_small_at_every_depth(self) -> None:
        rooms = part1.parse_rooms(OFFICIAL_EXAMPLE)
        for depth in range(1, 10):
            for name, vertices in {"T": 2, "t": 4, "9": 0, "2": 4}.items():
                with self.subTest(depth=depth, name=name):
                    graph, width = part1.build_room_graph(rooms, name, depth)
                    self.check_invariants(graph, width)
                    self.assertEqual((len(graph), width), (vertices, 5 ** (depth + 1)))

    def test_the_maze_is_never_built(self) -> None:
        levels = []
        rooms = part1.parse_rooms(OFFICIAL_EXAMPLE)
        tracemalloc.start()
        self.addCleanup(tracemalloc.stop)
        part1.build_workshop_graph(rooms, 8, observe=levels.append)
        self.assertLess(tracemalloc.get_traced_memory()[1], 1_000_000)
        self.assertEqual(max(level.before[0] for level in levels), 76)


class ParsingTests(unittest.TestCase):
    def test_rooms(self) -> None:
        rooms = part1.parse_rooms(OFFICIAL_EXAMPLE)
        self.assertEqual(list(rooms), ["T", "t", "9", "2"])
        self.assertEqual(rooms["T"].blueprint, ("92tt9", "2929t", "TTt2T", "ttt29", "99t9t"))
        self.assertEqual(rooms["T"].floor_plan, ("##.##", "##..#", "..#..", "#...#", "##.##"))
        self.assertEqual(rooms["2"], Room(("92299", "222t2", "222t2", "9t222", "29229"), ("##.##", "#..##", "..#..", "##..#", "##.##")))

    def test_order_of_definitions(self) -> None:
        rooms = part1.parse_rooms(OFFICIAL_EXAMPLE)
        for names in (reversed(rooms), sorted(rooms)):
            self.assertEqual(part1.solve(definitions({name: rooms[name] for name in names}), 3), DERIVED_DISTANCES[3])

    def test_names_are_case_sensitive(self) -> None:
        """Room t is closed and room T is open, so there is only a route if the two are told apart."""
        rooms = pipe_rooms(T=("--", "tt"), t=("xx", "xx"))
        self.assertEqual(part1.solve(definitions(rooms), 0), 9)
        rooms["T"], rooms["t"] = Room(("tt", "xx"), pipe_plan(["WE"])), Room(("TT", "xx"), pipe_plan(()))
        self.assertEqual([part1.solve(definitions(rooms), expansions) for expansions in range(4)], [None, 19, None, 79])

    def test_blank_lines_spaces_and_line_endings(self) -> None:
        rooms = part1.parse_rooms(OFFICIAL_EXAMPLE)
        variants = {
            "no final line ending": OFFICIAL_EXAMPLE.rstrip("\n"),
            "single blank lines": OFFICIAL_EXAMPLE.replace("\n\n\n", "\n\n"),
            "extra blank lines": "\n\n" + OFFICIAL_EXAMPLE.replace("\n\n", "\n \n\t\n\n"),
            "spaces around lines": "".join(f"  {line} \n" for line in OFFICIAL_EXAMPLE.split("\n")),
            "Windows line endings": OFFICIAL_EXAMPLE.replace("\n", "\r\n"),
            "old Mac line endings": OFFICIAL_EXAMPLE.replace("\n", "\r"),
        }
        for name, text in variants.items():
            with self.subTest(name):
                self.assertEqual(part1.parse_rooms(text), rooms)

    def test_malformed_definitions(self) -> None:
        one = 'Room "T":\n\nT\n\n.\n'
        self.assertEqual(part1.parse_rooms(one), {"T": Room(("T",), (".",))})
        two = 'Room "T":\n\nTT\nTT\n\n#.#\n...\n#.#\n'
        self.assertEqual(part1.parse_rooms(two), {"T": Room(("TT", "TT"), ("#.#", "...", "#.#"))})
        for text, message in (
            ("", "room 'T' is not defined"),
            (one.replace("T", "t"), "room 'T' is not defined"),
            (one.replace("Room", "room"), "line 1: expected a header such as .*, not 'room \"T\":'"),
            (one.replace('":', '"'), "line 1: expected a header .*"),
            (one.replace('":', '": T'), "line 1: expected a header .*"),
            (one.replace("Room", "A Room"), "line 1: expected a header .*"),
            (one.replace('"T"', '""'), "line 1: expected a header .*"),
            (one.replace('"T"', '"TT"'), "line 1: expected a header .*"),
            (one.replace('"T"', '" "'), "line 1: expected a header .*"),
            (one.replace('"T"', "T"), "line 1: expected a header .*"),
            (one.replace(":\n\n", ":\n"), "line 2: expected a blank line after the header"),
            ("T\n\n" + one, "line 1: expected a header .*, not 'T'"),
            (one + "\n.\n", "line 7: expected a header .*, not '.'"),
            ('Room "T":\n', "line 1: room 'T' has no recursive blueprint"),
            ('Room "T":\n\nT\n', "line 1: room 'T' has no mundane blueprint"),
            ('\nRoom "T":\n\nT\n\n' + one, "line 2: room 'T' has no mundane blueprint"),
            ('Room "t":\n\n' + one, "line 1: room 't' has no recursive blueprint"),
            (one + "\n" + one, "line 7: room 'T' is defined twice"),
            (two.replace("TT\nTT", "TT"), "line 3: the recursive blueprint of room 'T' is not square"),
            (two.replace("TT\nTT", "TT\nT"), "line 4: the recursive blueprint of room 'T' is not square"),
            (two.replace("TT\nTT", "TT\n\nTT"), "line 3: the recursive blueprint of room 'T' is not square"),
            (two.replace("...\n", "...\n\n"), "line 6: the mundane blueprint of room 'T' is not square"),
            (two.replace("...", "...."), "line 7: the mundane blueprint of room 'T' is not square"),
            (two.replace("TT\nTT", "Tu\nTT"), "room 'T' refers to room 'u', which is not defined"),
            (two.replace("TT\nTT", "Tt\nTT"), "room 'T' refers to room 't', which is not defined"),
            (two.replace("...", ".o."), "room 'T' has 'o' in its mundane blueprint"),
            (two.replace("#.#\n...", "###\n..."), "room 'T' has 0 doorways in its top wall instead of one"),
            (two.replace("#.#\n...", "#..\n..#"), "room 'T' has 2 doorways in its top wall instead of one"),
            (two.replace("...\n#.#", "...\n###"), "room 'T' has 0 doorways in its bottom wall instead of one"),
            (two.replace("...", "#.."), "room 'T' has 0 doorways in its left wall instead of one"),
            (two.replace("...", "..#"), "room 'T' has 0 doorways in its right wall instead of one"),
        ):
            with self.subTest(text=text):
                self.assertRaisesRegex(ValueError, f"^({message})$", part1.parse_rooms, text)

    def test_sizes_must_match_between_rooms(self) -> None:
        """Rooms of different sizes would leave gaps. The two grids of one room may have different sizes."""
        closed = pipe_plan(())
        self.assertEqual(part1.solve(definitions(pipe_rooms(T=("--", "xx"))), 0), 9)  # 2 by 2 rooms of 5 by 5 cells
        for other in (Room(("T",), closed), Room(("TTT",) * 3, closed), Room(("TT", "TT"), ("#.#", "...", "#.#"))):
            with self.subTest(other=other):
                text = definitions({"T": Room(("TT", "TT"), closed), "u": other})
                self.assertRaisesRegex(ValueError, "^the blueprints of room 'u' do not have the same size as those of room 'T'$", part1.parse_rooms, text)

    def test_rooms_that_are_not_needed_are_checked_too(self) -> None:
        rooms = pipe_rooms(T=("--", "xx")) | {"u": Room(("??", "??"), pipe_plan(()))}
        self.assertRaisesRegex(ValueError, r"^room 'u' refers to room '\?', which is not defined$", part1.parse_rooms, definitions(rooms))


class MundaneGraphTests(GraphTestCase):
    def test_cells_and_steps(self) -> None:
        graph = part1.build_mundane_graph(("#.#", "...", "##."))
        self.assertEqual(
            graph,
            {
                (0, 1): {(1, 1): 1},
                (1, 0): {(1, 1): 1},
                (1, 1): {(0, 1): 1, (1, 0): 1, (1, 2): 1},
                (1, 2): {(1, 1): 1, (2, 2): 1},
                (2, 2): {(1, 2): 1},
            },
        )

    def test_connections_between_doorways(self) -> None:
        """Each expected entry is worked out by hand: the doorways that are connected, and in how many steps."""
        for name, plan, expected in (
            ("straight lines", pipe_plan(["WE"]), {"WE": 4}),
            ("two independent pairs", pipe_plan(["NW", "SE"]), {"NW": 4, "SE": 4}),
            ("no connection at all", pipe_plan(()), {}),
            ("all four through one junction", pipe_plan(["NS", "WE"]), dict.fromkeys(("NS", "WE", "NW", "NE", "SW", "SE"), 4)),
            ("a cycle", ("##.##", "#...#", "..#..", "#...#", "##.##"), {"NS": 6, "WE": 6, "NW": 4, "NE": 4, "SW": 4, "SE": 4}),
            ("an open floor", ("##.##", "#...#", ".....", "#...#", "##.##"), dict.fromkeys(("NS", "WE", "NW", "NE", "SW", "SE"), 4)),
            ("a blocked side", ("##.##", "#...#", ".##..", "#...#", "##.##"), {"NE": 4, "SE": 4, "NS": 6}),
            ("dead ends on a corridor", ("##.##", "#.###", "...#.", "##..#", "##.##"), {"SW": 4}),
        ):
            with self.subTest(name):
                graph = simplified(part1.build_mundane_graph(plan), 5)
                self.check_invariants(graph, 5)
                found = {}
                for one, other in combinations("NSWE", 2):
                    steps = graph_distances(graph, DOORS[one]).get(DOORS[other]) if DOORS[one] in graph else None
                    if steps is not None:
                        found[one + other] = steps
                self.assertEqual(found, expected)

    def test_components_without_doorways(self) -> None:
        """The open square in the middle is not connected to any doorway."""
        plan = ("###.###", "#######", "##...##", ".#...#.", "##...##", "#######", "###.###")
        graph = part1.build_mundane_graph(plan)
        self.assertEqual(len(graph), 13)
        self.assertEqual(simplified(graph, 7), {})

    def test_doorway_positions(self) -> None:
        """One long corridor between doorways that do not face each other."""
        plan = ("#.####", "#.####", "#....#", "####..", ".###.#", "####.#")
        graph = simplified(part1.build_mundane_graph(plan), 6)
        self.assertEqual(graph[3, 4], {(0, 1): 6, (3, 5): 1, (5, 4): 2})
        self.assertNotIn((4, 0), graph)


class SimplificationTests(GraphTestCase):
    WIDTH = 100

    def chain(self, *cells_and_steps) -> part1.Graph:
        """Build a graph from (first, second, steps) triples."""
        graph: part1.Graph = {}
        for first, second, steps in cells_and_steps:
            edge(graph, first, second, steps)
        return graph

    def check(self, graph: part1.Graph, expected: part1.Graph, counts: tuple[int, int] | None = None) -> None:
        found = part1.simplify(graph, self.WIDTH)
        self.assertEqual(graph, expected)
        if counts is not None:
            self.assertEqual(found, counts)

    LEFT, RIGHT, TOP = (5, 0), (5, 99), (0, 5)
    A, B, C, D, E = (10, 10), (10, 20), (20, 10), (20, 20), (30, 30)

    def test_a_chain_becomes_one_edge(self) -> None:
        graph = self.chain((self.LEFT, self.A, 2), (self.A, self.B, 3), (self.B, self.C, 4), (self.C, self.RIGHT, 5))
        self.check(graph, self.chain((self.LEFT, self.RIGHT, 14)), (3, 0))

    def test_dead_ends_disappear_step_by_step(self) -> None:
        """The branch at A disappears from its end inwards, which then leaves A with two neighbours."""
        graph = self.chain((self.LEFT, self.A, 2), (self.A, self.RIGHT, 3), (self.A, self.B, 1), (self.B, self.C, 1), (self.C, self.D, 1))
        self.check(graph, self.chain((self.LEFT, self.RIGHT, 5)))

    def test_parallel_routes_keep_the_shorter_one(self) -> None:
        for direct, through, expected in ((9, (2, 3), 5), (4, (2, 3), 4), (5, (2, 3), 5)):
            with self.subTest(direct=direct):
                graph = self.chain((self.LEFT, self.RIGHT, direct), (self.LEFT, self.A, through[0]), (self.A, self.RIGHT, through[1]))
                self.check(graph, self.chain((self.LEFT, self.RIGHT, expected)), (1, 0))

    def test_cycles(self) -> None:
        """A cycle that hangs on a single vertex leads nowhere. One that is part of the route keeps its shorter side."""
        hanging = self.chain((self.LEFT, self.A, 1), (self.A, self.RIGHT, 1), (self.A, self.B, 1), (self.B, self.C, 1), (self.C, self.A, 1))
        self.check(hanging, self.chain((self.LEFT, self.RIGHT, 2)))
        within = self.chain((self.LEFT, self.A, 1), (self.A, self.B, 7), (self.B, self.D, 1), (self.A, self.C, 2), (self.C, self.D, 3), (self.D, self.RIGHT, 1))
        self.check(within, self.chain((self.LEFT, self.RIGHT, 7)))

    def test_junctions_are_kept(self) -> None:
        star = self.chain((self.LEFT, self.A, 1), (self.A, self.RIGHT, 2), (self.A, self.TOP, 3))
        self.check(star, copy.deepcopy(star), (0, 0))

    def test_cells_at_the_walls_are_kept(self) -> None:
        """Another room may be connected to a wall cell, however many neighbours it has so far."""
        for middle in ((0, 50), (99, 50), (50, 0), (50, 99), (0, 0), (99, 99)):
            graph = self.chain((self.LEFT, middle, 1), (middle, self.RIGHT, 1))
            with self.subTest(middle=middle):
                self.check(graph, copy.deepcopy(graph), (0, 0))
        dangling = self.chain((self.LEFT, self.TOP, 1), (self.TOP, self.RIGHT, 1))
        self.check(dangling, copy.deepcopy(dangling))

    def test_components_that_can_be_discarded(self) -> None:
        complete = list(combinations((self.A, self.B, self.C, self.D), 2))  # nothing in here can be contracted
        inside = [(one, other, 1) for one, other in complete]
        self.check(self.chain(*inside), {}, (0, 4))
        self.check(self.chain(*inside, (self.A, self.LEFT, 1)), {}, (0, 5))
        self.check({self.LEFT: {}}, {}, (0, 1))
        self.check({self.E: {}}, {}, (0, 1))
        self.check({}, {}, (0, 0))

    def test_components_that_must_be_kept(self) -> None:
        for name, cells in {
            "opposite walls": (self.LEFT, self.RIGHT),
            "neighbouring walls": (self.LEFT, self.TOP),
            "the same wall": (self.LEFT, (60, 0)),
            "next to each other": (self.LEFT, (6, 0)),
            "a corner and a wall": ((0, 0), self.RIGHT),
        }.items():
            with self.subTest(name):
                self.check(self.chain((cells[0], self.A, 4), (self.A, cells[1], 4)), self.chain((*cells, 8)), (1, 0))

    def test_a_single_corner_is_kept(self) -> None:
        """A route can enter a corner cell from one neighbouring room and leave it for another."""
        for corner in ((0, 0), (0, 99), (99, 0), (99, 99)):
            with self.subTest(corner=corner):
                self.check({corner: {}}, {corner: {}}, (0, 0))
                self.check(self.chain((corner, self.A, 1), (self.A, self.B, 1)), {corner: {}})

    def test_a_room_of_one_cell(self) -> None:
        graph: part1.Graph = {(0, 0): {}}
        self.assertEqual((part1.simplify(graph, 1), graph), ((0, 0), {(0, 0): {}}))

    def test_components_are_judged_separately(self) -> None:
        graph = self.chain((self.LEFT, self.RIGHT, 1), (self.TOP, self.A, 1))
        self.check(graph, self.chain((self.LEFT, self.RIGHT, 1)), (0, 2))

    def test_random_weighted_graphs(self) -> None:
        """Distances between all cells at the walls, before and after, with edges that need not be next to each other."""
        generator = random.Random(RANDOM_SEED)
        checked = 0
        for _ in range(500):
            width = generator.randint(1, 6)
            cells = generator.sample(list(product(range(width), repeat=2)), generator.randint(1, min(14, width * width)))
            graph: part1.Graph = {cell: {} for cell in cells}
            for _ in range(generator.randint(0, 2 * len(cells)) if len(cells) > 1 else 0):
                edge(graph, *generator.sample(cells, 2), generator.choice((1, 2, 5, 10**30)))
            boundary = [cell for cell in cells if outward(cell, width)]
            checked += self.check_boundary(simplified(graph, width), width, boundary, lambda cell: graph_distances(graph, cell))
        self.assertGreater(checked, 5_000)


class CompositionTests(GraphTestCase):
    def test_coordinates_and_joints(self) -> None:
        """Two children of width 10: one with a corridor from left to right, one from top to bottom."""
        across, down = {(4, 0): {(4, 9): 9}, (4, 9): {(4, 0): 9}}, {(0, 6): {(9, 6): 9}, (9, 6): {(0, 6): 9}}
        graph = part1.compose_room_graph(("aad", "daa", "aad"), {"a": across, "d": down}, 10)
        expected: part1.Graph = {}
        for top, left in ((0, 0), (0, 10), (10, 10), (10, 20), (20, 0), (20, 10)):
            edge(expected, (top + 4, left), (top + 4, left + 9), 9)
        for top, left in ((0, 20), (10, 0), (20, 20)):
            edge(expected, (top, left + 6), (top + 9, left + 6), 9)
        for row, col in ((4, 9), (14, 19), (24, 9)):  # only a pair of corridors next to each other is joined
            edge(expected, (row, col), (row, col + 1), 1)
        self.assertEqual(graph, expected)
        down_twice = part1.compose_room_graph(("dd", "dd"), {"d": down}, 10)
        joints = {(one, other) for one in down_twice for other, steps in down_twice[one].items() if steps == 1 and one < other}
        self.assertEqual(joints, {((9, 6), (10, 6)), ((9, 16), (10, 16))})

    def test_doorways_must_face_each_other(self) -> None:
        for row, joined in ((3, False), (4, True), (5, False)):
            left, right = {(4, 9): {}}, {(row, 0): {}}
            with self.subTest(row=row):
                graph = part1.compose_room_graph(("lr", "ee"), {"l": left, "r": right, "e": {}}, 10)
                self.assertEqual(graph, {(4, 9): {(row, 10): 1}, (row, 10): {(4, 9): 1}} if joined else {(4, 9): {}, (row, 10): {}})
                turned = part1.compose_room_graph(("le", "re"), {"l": {(9, 4): {}}, "r": {(0, row): {}}, "e": {}}, 10)
                self.assertEqual(turned, {(9, 4): {(10, row): 1}, (10, row): {(9, 4): 1}} if joined else {(9, 4): {}, (10, row): {}})

    def test_several_doorways_in_one_wall(self) -> None:
        left, right = {(row, 9): {} for row in (1, 2, 5, 8)}, {(row, 0): {} for row in (0, 2, 5, 6, 8)}
        graph = part1.compose_room_graph(("lr", "ee"), {"l": left, "r": right, "e": {}}, 10)
        self.assertEqual({row for (row, col), neighbours in graph.items() if col == 9 and neighbours == {(row, 10): 1}}, {2, 5, 8})
        self.assertEqual(sum(map(len, graph.values())), 6)

    def test_corners_are_not_joined_diagonally(self) -> None:
        corners: part1.Graph = {(0, 0): {}, (9, 9): {}}
        graph = part1.compose_room_graph(("cc", "cc"), {"c": corners}, 10)
        self.assertEqual((len(graph), sum(map(len, graph.values()))), (8, 0))

    def test_rooms_of_one_cell(self) -> None:
        graph = part1.compose_room_graph(("oo", "oe"), {"o": {(0, 0): {}}, "e": {}}, 1)
        self.assertEqual(graph, {(0, 0): {(0, 1): 1, (1, 0): 1}, (0, 1): {(0, 0): 1}, (1, 0): {(0, 0): 1}})

    def test_children_are_never_changed(self) -> None:
        """The first child keeps its coordinates, so it is the one most easily shared by accident."""
        rooms = part1.parse_rooms(OFFICIAL_EXAMPLE)
        children = {name: part1.build_mundane_graph(room.floor_plan) for name, room in rooms.items()}
        before = copy.deepcopy(children)
        for room in rooms.values():
            graph = part1.compose_room_graph(room.blueprint, children, 5)
            part1.simplify(graph, 25)
            self.assertEqual(children, before)

    def test_sizes_are_known_in_advance(self) -> None:
        generator = random.Random(RANDOM_SEED)
        for _ in range(300):
            rooms, _ = random_open_rooms(generator)
            width = len(rooms["T"].floor_plan)
            children = {name: part1.build_mundane_graph(room.floor_plan) for name, room in rooms.items()}
            graph = part1.compose_room_graph(rooms["T"].blueprint, children, width)
            expected = len(graph), sum(map(len, graph.values())) // 2
            self.assertEqual(part1.composed_size(rooms["T"].blueprint, children, width), expected)


class DepthTests(GraphTestCase):
    def test_depths_and_expansions(self) -> None:
        """T alternates with u, and only the mundane T is open, so each depth shows which rooms were deployed."""
        rooms = part1.parse_rooms(definitions(pipe_rooms(T=("uuu",) * 3, u=("TTT",) * 3) | {"T": Room(("uuu",) * 3, pipe_plan(["WE"]))}))
        for depth, crossing in ((0, 4), (1, None), (2, 44), (3, None)):
            with self.subTest(depth=depth):
                graph, width = part1.build_room_graph(rooms, "T", depth)
                self.assertEqual((width, part1.shortest_crossing(graph, width)), (5 * 3**depth, crossing))
        for expansions, crossing in ((0, None), (1, 44), (2, None), (3, 404)):
            with self.subTest(expansions=expansions):
                graph, width = part1.build_workshop_graph(rooms, expansions)
                self.assertEqual((width, part1.shortest_crossing(graph, width)), (5 * 3 ** (expansions + 1), crossing))
        self.assertRaises(ValueError, part1.build_workshop_graph, rooms, -1)

    def test_eight_expansions_by_default(self) -> None:
        text = definitions({"T": Room(("TT", "TT"), pipe_plan(["WE"]))})
        self.assertEqual(part1.solve(text), 5 * 2**9 - 1)
        self.assertEqual(part1.build_workshop_graph(part1.parse_rooms(text))[1], 5 * 2**9)

    def test_rooms_that_refer_to_each_other(self) -> None:
        rooms = pipe_rooms(T=("ab", "ba"), a=("Tb", "aT"), b=("-T", "--")) | {"c": Room(("cc", "cc"), pipe_plan(["WE"]))}
        for expansions in range(5):
            with self.subTest(expansions=expansions):
                self.assertEqual(part1.solve(definitions(rooms), expansions), maze_crossing(build_maze(rooms, "T", expansions + 1)))

    def test_each_graph_is_built_once_and_only_if_needed(self) -> None:
        rooms = part1.parse_rooms(OFFICIAL_EXAMPLE)
        levels = []
        with patch.object(part1, "compose_room_graph", wraps=part1.compose_room_graph) as compose:
            part1.build_workshop_graph(rooms, 8, observe=levels.append)
        self.assertEqual([level.rooms for level in levels], [4] * 9 + [1])
        self.assertEqual(compose.call_count, 8 * 4 + 1)
        self.assertEqual([level.depth for level in levels], list(range(10)))

    def test_levels(self) -> None:
        """Two straight corridors next to each other, worked out by hand."""
        rooms = {"T": Room(("--", "xx"), pipe_plan(())), "-": Room(("xx", "xx"), pipe_plan(["WE"])), "x": Room(("xx", "xx"), pipe_plan(()))}
        levels = []
        part1.build_workshop_graph(rooms, 0, observe=levels.append)
        # Room - has 7 cells: 5 in the corridor, of which 3 are contracted, and 2 doorways that lead nowhere. Room x has 4.
        self.assertEqual(levels[0][:-1], (0, 2, (0, 0), (7, 4), (2, 1), (7, 4), 3, 6))
        self.assertEqual(levels[1][:-1], (1, 1, (2, 1), (4, 3), (2, 1), (6, 4), 2, 0))
        self.assertTrue(all(level.seconds >= 0 for level in levels))


class CrossingTests(GraphTestCase):
    def test_fewer_edges_can_mean_more_steps(self) -> None:
        graph: part1.Graph = {}
        for first, second, steps in (((0, 0), (0, 9), 10), ((0, 0), (1, 1), 2), ((1, 1), (2, 2), 3), ((2, 2), (0, 9), 4)):
            edge(graph, first, second, steps)
        self.assertEqual(part1.shortest_crossing(graph, 10), 9)

    def test_every_start_and_every_destination(self) -> None:
        """Only one of the pairs is the shortest, whichever position it has."""
        for best in product(range(3), repeat=2):
            graph: part1.Graph = {}
            for row in range(3):
                edge(graph, (row, 0), (5, 5), 1 if row == best[0] else 7)
                edge(graph, (row, 9), (5, 5), 2 if row == best[1] else 8)
            with self.subTest(best=best):
                self.assertEqual(part1.shortest_crossing(graph, 10), 3)

    def test_a_separate_second_start(self) -> None:
        graph: part1.Graph = {}
        edge(graph, (0, 0), (0, 9), 50)
        edge(graph, (9, 0), (9, 9), 20)
        self.assertEqual(part1.shortest_crossing(graph, 10), 20)

    def test_no_route(self) -> None:
        graph: part1.Graph = {}
        self.assertIsNone(part1.shortest_crossing(graph, 10))
        edge(graph, (0, 0), (5, 5), 1)
        self.assertIsNone(part1.shortest_crossing(graph, 10))
        edge(graph, (0, 9), (6, 6), 1)
        self.assertIsNone(part1.shortest_crossing(graph, 10))

    def test_enormous_distances(self) -> None:
        graph: part1.Graph = {}
        edge(graph, (0, 0), (5, 5), 10**400)
        edge(graph, (5, 5), (0, 9), 1)
        edge(graph, (0, 0), (0, 9), 10**400 + 2)
        self.assertEqual(part1.shortest_crossing(graph, 10), 10**400 + 1)

    def test_a_start_can_be_the_destination(self) -> None:
        text = 'Room "T":\n\nT\n\n.\n'
        self.assertEqual([part1.solve(text, expansions) for expansions in (0, 1, 8)], [0, 0, 0])
        self.assertEqual(part1.solve(text.replace("\nT\n", "\nTTT\nTTT\nTTT\n"), 1), 8)

    def test_a_route_that_passes_one_room_twice(self) -> None:
        """Eight rooms of four steps and seven steps between them; the one in the middle is used on two separate ways."""
        rooms = pipe_rooms(T=("-7x", "FZ-", "LJx"))
        self.assertEqual(part1.solve(definitions(rooms), 0), 8 * 4 + 7)
        self.assertEqual(maze_crossing(build_maze(rooms, "T", 1)), 39)
        rooms["T"] = Room(("-7x", "FJ-", "LJx"), pipe_plan(()))  # only one of its two ways is open
        self.assertIsNone(part1.solve(definitions(rooms), 0))

    def test_a_room_without_its_own_crossing_can_be_needed(self) -> None:
        """Room U only leads from one doorway in its left wall to another, and the only route turns around in it."""
        rooms = pipe_rooms(T=("VUx", "PQQ", "xxx"), V=("---", "xxF", "xx|"), U=("7xx", "Jxx", "xxx"), P=("xxL", "xxx", "xxx"), Q=("---", "xxx", "xxx"))
        u, width = part1.build_room_graph(rooms, "U", 1)
        self.assertEqual((u, part1.shortest_crossing(u, width)), ({(2, 0): {(7, 0): 9}, (7, 0): {(2, 0): 9}}, None))
        self.assertEqual(part1.solve(definitions(rooms), 1), 14 + 1 + 9 + 1 + 9 + 1 + 4 + 1 + 14 + 1 + 14)
        self.assertEqual(maze_crossing(build_maze(rooms, "T", 2)), 69)

    def test_a_route_through_a_corner(self) -> None:
        """The way from a to y passes the corner cell of b, which is not connected to anything inside b.

        The parser would reject these rooms, because they have walls with
        several doorways, but the graph functions support them.
        """
        plans = {"a": ("...", "###", "###"), "b": (".##", "###", "###"), "x": ("###", "###", "###"), "y": ("###", "###", "...")}
        rooms = {name: Room(("xx", "xx"), plan) for name, plan in plans.items()} | {"T": Room(("xy", "ab"), plans["x"])}
        self.assertEqual(part1.shortest_crossing(*part1.build_workshop_graph(rooms, 0)), 6)
        self.assertEqual(maze_crossing(build_maze(rooms, "T", 1)), 6)


class ReferenceComparisonTests(GraphTestCase):
    def test_the_maze_size_is_checked_before_building(self) -> None:
        rooms = part1.parse_rooms(OFFICIAL_EXAMPLE)
        self.assertRaisesRegex(ValueError, "^a maze of 95,367,431,640,625 cells is too large to build$", build_maze, rooms, "T", 9)

    def test_random_rooms(self) -> None:
        generator = random.Random(RANDOM_SEED)
        solvable = 0
        for index in range(RANDOM_MAZES):
            rooms, expansions = random_rooms(generator)
            expected = maze_crossing(build_maze(rooms, "T", expansions + 1))
            solvable += expected is not None
            if part1.solve(definitions(rooms), expansions) != expected:
                self.fail(f"maze {index}: expected {expected} after {expansions} expansions of\n{definitions(rooms)}")
            if index % 10 == 0 and walk_crossing(rooms, expansions)[0] != expected:
                self.fail(f"maze {index}: the two references disagree")
        self.assertTrue(500 < solvable < 1_500, solvable)

    def test_random_rooms_with_any_doorways(self) -> None:
        generator = random.Random(RANDOM_SEED)
        solvable = 0
        for index in range(RANDOM_OPEN_MAZES):
            rooms, expansions = random_open_rooms(generator)
            expected = maze_crossing(build_maze(rooms, "T", expansions + 1))
            solvable += expected is not None
            if part1.shortest_crossing(*part1.build_workshop_graph(rooms, expansions)) != expected:
                self.fail(f"maze {index}: expected {expected} after {expansions} expansions of\n{definitions(rooms)}")
        self.assertTrue(250 < solvable < 750, solvable)

    def test_every_small_floor_plan(self) -> None:
        """Every valid floor plan of up to four by four cells, repeated two by two, for up to two expansions."""
        for plan in (plan for plans in SMALL_PLANS.values() for plan in plans):
            rooms = {"T": Room(("TT", "TT"), plan)}
            for expansions in range(3):
                if part1.solve(definitions(rooms), expansions) != maze_crossing(build_maze(rooms, "T", expansions + 1)):
                    self.fail(f"{expansions} expansions of {plan}")

    def test_every_arrangement_of_two_small_rooms(self) -> None:
        """Every pair of valid floor plans of three by three cells, in every two by two arrangement."""
        for plans in product(SMALL_PLANS[3], repeat=2):
            for cells in product("Tt", repeat=4):
                rooms = {"T": Room(grid(2, cells), plans[0]), "t": Room(("TT", "TT"), plans[1])}
                if part1.shortest_crossing(*part1.build_workshop_graph(rooms, 0)) != maze_crossing(build_maze(rooms, "T", 1)):
                    self.fail(f"{rooms}")

    def test_distances_between_all_doorways(self) -> None:
        """At every depth and for every room, the graph has exactly the distances of the real maze between its walls."""
        generator = random.Random(RANDOM_SEED)
        checked = 0
        for index in range(400):
            rooms, _ = (random_rooms if index % 2 else random_open_rooms)(generator)
            for name, depth in product(rooms, range(3)):
                maze = build_maze(rooms, name, depth)
                if len(maze) > 24:
                    continue
                boundary = [(row, col) for row, line in enumerate(maze) for col, cell in enumerate(line) if cell == "." and outward((row, col), len(maze))]
                graph, width = part1.build_room_graph(rooms, name, depth)
                self.assertEqual(width, len(maze))
                checked += self.check_boundary(graph, width, boundary, lambda cell: distances_from(maze, [cell]))
        self.assertGreater(checked, 50_000)


class LimitTests(unittest.TestCase):
    def test_exact_limits(self) -> None:
        """No single graph of the official example has more than 76 vertices, but up to 92 are held at once."""
        rooms = part1.parse_rooms(OFFICIAL_EXAMPLE)
        exact = part1.build_workshop_graph(rooms, 8, Limits(92, 73))
        self.assertEqual(part1.shortest_crossing(*exact), OFFICIAL_DISTANCES[8])
        for limits, depth in ((Limits(91, 73), 1), (Limits(92, 72), 1), (Limits(0, 0), 0)):
            with self.subTest(limits=limits):
                self.assertRaisesRegex(part1.GraphLimitExceeded, f"^depth {depth} needs ", part1.build_workshop_graph, rooms, 8, limits)

    def test_the_limit_applies_before_anything_is_built(self) -> None:
        """A room of one open cell keeps every cell, so this maze would need 4 ** 9 vertices."""
        rooms = {"T": Room(("TT", "TT"), (".",))}
        built = []

        def compose(*arguments):
            built.append(len(graph := compose_room_graph(*arguments)))
            return graph

        compose_room_graph = part1.compose_room_graph
        with patch.object(part1, "compose_room_graph", compose):
            with self.assertRaises(part1.GraphLimitExceeded) as caught:
                part1.build_workshop_graph(rooms, 8, Limits(1_100, 10_000))
        # 1,024 vertices at depth 5 would be allowed on their own, but the 256 of depth 4 are still needed.
        self.assertEqual(str(caught.exception), "depth 5 needs 1,280 vertices and 2,464 edges at once, but the limits are 1,100 and 10,000")
        self.assertEqual(built, [4, 16, 64, 256])

    def test_all_room_types_count_together(self) -> None:
        """Three types of room with the same corridors: each needs little, but their graphs are all kept."""
        blueprint = ("Tab", "bTa", "abT")
        rooms = {name: Room(blueprint, pipe_plan(["WE"])) for name in "Tab"}
        levels = []
        part1.build_workshop_graph(rooms, 2, observe=levels.append)
        # Depth 2: three children of 6 vertices, two finished graphs of 18, and the third before simplification, 54.
        self.assertEqual((levels[2].before, levels[2].held), ((54, 45), (3 * 6 + 2 * 18 + 54, 3 * 3 + 2 * 9 + 45)))
        # Depth 3 is the last one and the largest, but only T is needed: three children of 18, and nine of them in one graph.
        self.assertEqual(levels[3].held, (3 * 18 + 9 * 18, 3 * 9 + (9 * 9 + 6 * 9)))
        part1.build_workshop_graph(rooms, 2, Limits(216, 162))
        for limits in (Limits(215, 162), Limits(216, 161)):
            with self.subTest(limits=limits):
                self.assertRaisesRegex(part1.GraphLimitExceeded, "^depth 3 needs 216 vertices and 162 edges ", part1.build_workshop_graph, rooms, 2, limits)

    def test_limits_by_default(self) -> None:
        self.assertEqual(Limits(), (1_000_000, 2_000_000))
        with patch.object(part1, "composed_size", return_value=(1_000_001, 1)), self.assertRaises(part1.GraphLimitExceeded):
            part1.solve(OFFICIAL_EXAMPLE)


def run_main(*arguments: str, default: Path) -> tuple[int, str, str]:
    """Run the command line with this default path instead of the real input.txt; return exit code, stdout and stderr."""
    stdout, stderr = io.StringIO(), io.StringIO()
    with patch.object(part1, "INPUT_PATH", default), patch("sys.argv", ["part1.py", *arguments]):
        with redirect_stdout(stdout), redirect_stderr(stderr):
            exit_code = part1.main()
    return exit_code, stdout.getvalue(), stderr.getvalue()


class MainTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.missing = self.directory / "missing.txt"

    def write(self, text: str, name: str = "rooms.txt") -> Path:
        path = self.directory / name
        path.write_bytes(text.encode())
        return path

    def test_prints_only_the_answer(self) -> None:
        for text in (OFFICIAL_EXAMPLE, OFFICIAL_EXAMPLE.replace("\n", "\r\n")):
            path = self.write(text)
            self.assertEqual(run_main(str(path), default=self.missing), (0, "19472200\n", ""))  # explicit path
            self.assertEqual(run_main(default=path), (0, "19472200\n", ""))  # default path

    def test_an_explicit_path_is_used_instead_of_the_default(self) -> None:
        default = self.write(OFFICIAL_EXAMPLE, "default.txt")
        explicit = self.write(definitions({"T": Room(("TT", "TT"), pipe_plan(["WE"]))}), "explicit.txt")
        self.assertEqual(run_main(str(explicit), default=default), (0, "2559\n", ""))

    def test_the_default_path_is_next_to_the_script(self) -> None:
        self.assertEqual(part1.INPUT_PATH, Path(part1.__file__).resolve().parent / "input.txt")

    def test_diagnostics(self) -> None:
        exit_code, stdout, stderr = run_main(str(self.write(OFFICIAL_EXAMPLE)), "--diagnostics", default=self.missing)
        self.assertEqual((exit_code, stdout), (0, "19472200\n"))
        lines = stderr.splitlines()
        self.assertEqual(len(lines), 10)
        for depth, line in enumerate(lines):
            self.assertRegex(line, rf"^depth {depth}: [14] room types in \d+\.\d{{3}} s, \d+ vertices contracted, \d+ pruned; vertices/edges of the largest ")
        self.assertTrue(lines[1].endswith("child 6/5, composed 76/64, simplified 4/2, all at once 92/73"), lines[1])

    def test_limits(self) -> None:
        path = str(self.write(OFFICIAL_EXAMPLE))
        message = "Stopped without an answer: depth 1 needs {} vertices and {} edges at once, but the limits are {} and {}\n"
        for arguments, found in (
            (("--max-vertices", "91"), (92, 72, "91", "2,000,000")),
            (("--max-edges", "72"), (90, 73, "1,000,000", "72")),
        ):
            self.assertEqual(run_main(path, *arguments, default=self.missing), (2, "", message.format(*found)))
        self.assertEqual(run_main(path, "--max-vertices", "92", "--max-edges", "73", default=self.missing), (0, "19472200\n", ""))

    def test_no_route(self) -> None:
        path = self.write(definitions(pipe_rooms(T=("-x", "x-"))))
        self.assertEqual(run_main(str(path), default=self.missing), (1, "", "Error: there is no route from the left edge to the right edge\n"))

    def test_errors(self) -> None:
        path = str(self.write(OFFICIAL_EXAMPLE))
        for arguments, message in (
            ((str(self.write("T\n", "bad.txt")),), "Error: line 1: expected a header such as 'Room \"T\":', not 'T'\n"),
            ((path, "extra"), "Error: unexpected argument 'extra'\n"),
            ((path, "--unknown"), "Error: unexpected argument '--unknown'\n"),
            ((path, "--max-vertices", "many"), "Error: argument --max-vertices: invalid int value: 'many'\n"),
        ):
            with self.subTest(arguments=arguments):
                self.assertEqual(run_main(*arguments, default=self.missing), (1, "", message))
        for arguments in ((str(self.missing),), ()):
            exit_code, stdout, stderr = run_main(*arguments, default=self.missing)
            self.assertEqual((exit_code, stdout), (1, ""))
            self.assertTrue(stderr.startswith("Error: ") and "missing.txt" in stderr, stderr)
        self.directory.joinpath("binary.txt").write_bytes(b"\xff\xfe")
        self.assertIn("'utf-8' codec", run_main(str(self.directory / "binary.txt"), default=self.missing)[2])


if __name__ == "__main__":
    unittest.main()
