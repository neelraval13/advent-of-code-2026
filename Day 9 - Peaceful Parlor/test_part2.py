"""Tests for Day 9, Part 2, using only the official examples and synthetic boards.

Expected values come from the official examples, hand-built boards,
single-circuit boards planted complete and then damaged, an independent
repeated-sweep reference with its own graph and breadth-first component
search (no Union-Find, no path ends), and an exhaustive enumeration of every
single-circuit completion of tiny boards. The production code is never used
to generate an expected result.
"""

import io
import random
import tempfile
import unittest
from collections import deque
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

import part1
import part2
from test_part1 import REFERENCE_SHAPES, damage, first_difference, pad, ring_board, tree_loop_board

OFFICIAL_EXAMPLES = [
    (
        "...#..\n......\nF...F.\nL..7..\n......\n...#..\n",
        ["F-7#F7", "L.....", "F..JF.", "L..7..", "F.....", "L-J#LJ"],
        ["F-7#F7", "L7|FJ|", "FJLJFJ", "L7F7L7", "FJ|L7|", "L-J#LJ"],
        662985,
    ),
    (
        "..........\n.|.F..|...\n..|....-..\n...L.F-..J\nL...#...-.\n"
        ".....-...|\n..7#L..|..\n|.........\n..||..-.-.\n..........\n",
        [
            "F7F-.....7",
            "|||F..|L..",
            "..||FJL-..",
            "...LJF-..J",
            "L..7#L..-7",
            "F..JF-.F7|",
            "|F7#L..|||",
            "|||F...JLJ",
            "||||..---7",
            "LJLJL----J",
        ],
        [
            "F7F-7F7F-7",
            "|||FJ||L7|",
            "||||FJL-J|",
            "|LJLJF---J",
            "L--7#L---7",
            "F--JF-7F7|",
            "|F7#L7||||",
            "|||F7|LJLJ",
            "|||||L---7",
            "LJLJL----J",
        ],
        2663193,
    ),
    ("F-7\n|#|\nL-J\n", ["F-7", "|#|", "L-J"], ["F-7", "|#|", "L-J"], 50104),
]

SIDES = ((-1, 0), (0, 1), (1, 0), (0, -1))  # up, right, down, left: the order of REFERENCE_SHAPES

Cell = tuple[int, int]
Pair = tuple[Cell, Cell]


def rows_of(grid: part1.Grid) -> list[str]:
    return ["".join(row) for row in grid]


def grid_of(rows: list[str]) -> part1.Grid:
    return part1.parse_grid("\n".join(rows))


# Independent checks of complete boards.


def reference_single_circuit(rows: list[str]) -> bool:
    """Whether every non-obstruction tile is a trace whose connections are reciprocal and stay on the board,
    and a breadth-first search from one trace reaches all of them."""
    height, width = len(rows), len(rows[0])
    cells = [(r, c) for r in range(height) for c in range(width) if rows[r][c] != "#"]
    if not cells:
        return False
    adjacent: dict[Cell, list[Cell]] = {}
    for r, c in cells:
        if rows[r][c] not in REFERENCE_SHAPES:
            return False
        adjacent[(r, c)] = []
        for side, (dr, dc) in enumerate(SIDES):
            if not REFERENCE_SHAPES[rows[r][c]][side]:
                continue
            nr, nc = r + dr, c + dc
            if not (0 <= nr < height and 0 <= nc < width) or rows[nr][nc] not in REFERENCE_SHAPES:
                return False
            if not REFERENCE_SHAPES[rows[nr][nc]][(side + 2) % 4]:
                return False
            adjacent[(r, c)].append((nr, nc))
    seen, queue = {cells[0]}, deque([cells[0]])
    while queue:
        for neighbour in adjacent[queue.popleft()]:
            if neighbour not in seen:
                seen.add(neighbour)
                queue.append(neighbour)
    return len(seen) == len(cells)


def board_edges(rows: list[str]) -> dict[Pair, str]:
    """Every pair of orthogonally adjacent non-obstruction tiles, upper or left first, with 'connected' or
    'forbidden' read from a complete board."""
    height, width = len(rows), len(rows[0])
    edges = {}
    for r in range(height):
        for c in range(width):
            if rows[r][c] == "#":
                continue
            for side, (dr, dc) in ((1, (0, 1)), (2, (1, 0))):
                nr, nc = r + dr, c + dc
                if nr < height and nc < width and rows[nr][nc] != "#":
                    edges[((r, c), (nr, nc))] = "connected" if REFERENCE_SHAPES[rows[r][c]][side] else "forbidden"
    return edges


# The independent reference: repeated full sweeps over its own graph, with components recomputed by
# breadth-first search after every sweep. It starts from the original board, without Part 1's repair.


class ReferenceResult(NamedTuple):
    outcome: str  # "solved", "stalled" or "contradiction"
    states: dict[Pair, str] | None  # every edge's final state, unless there was a contradiction
    board: list[str] | None  # the repaired board, when solved
    sweeps: int
    recomputations: int  # breadth-first component searches
    cycle_checks: int  # unknown edges examined for rule 3
    visits: int  # tiles examined for rules 1 and 2


class ReferenceContradiction(Exception):
    pass


def reference_circuit(rows: list[str]) -> ReferenceResult:
    height, width = len(rows), len(rows[0])
    cells = sorted((r, c) for r in range(height) for c in range(width) if rows[r][c] != "#")
    total = len(cells)
    neighbours: dict[Cell, list[Cell]] = {cell: [] for cell in cells}
    states: dict[Pair, str] = {}
    for r, c in cells:
        for dr, dc in SIDES:
            other = (r + dr, c + dc)
            if other in neighbours:
                neighbours[(r, c)].append(other)
                states[min((r, c), other), max((r, c), other)] = "unknown"
    sweeps = recomputations = cycle_checks = visits = 0

    def pair(a: Cell, b: Cell) -> Pair:
        return (min(a, b), max(a, b))

    def apply(proposals: dict[Pair, set[str]]) -> bool:
        changed = False
        for edge, wanted in proposals.items():
            if len(wanted) > 1 or (states[edge] != "unknown" and states[edge] not in wanted):
                raise ReferenceContradiction(edge)
            if states[edge] == "unknown":
                states[edge] = wanted.pop()
                changed = True
        return changed

    try:
        if not cells:
            raise ReferenceContradiction("no traces")
        known: dict[Pair, set[str]] = {}
        for r, c in cells:
            if rows[r][c] == ".":
                continue
            for side, (dr, dc) in enumerate(SIDES):
                other = (r + dr, c + dc)
                connects = REFERENCE_SHAPES[rows[r][c]][side]
                if other in neighbours:
                    known.setdefault(pair((r, c), other), set()).add("connected" if connects else "forbidden")
                elif connects:
                    raise ReferenceContradiction((r, c))
        apply(known)
        while True:
            sweeps += 1
            proposals: dict[Pair, set[str]] = {}
            for cell in cells:
                visits += 1
                edges = [pair(cell, other) for other in neighbours[cell]]
                connected = sum(states[edge] == "connected" for edge in edges)
                unknown = [edge for edge in edges if states[edge] == "unknown"]
                if connected > 2 or connected + len(unknown) < 2:
                    raise ReferenceContradiction(cell)
                if unknown and connected == 2:
                    for edge in unknown:
                        proposals.setdefault(edge, set()).add("forbidden")
                elif unknown and connected + len(unknown) == 2:
                    for edge in unknown:
                        proposals.setdefault(edge, set()).add("connected")
            changed = apply(proposals)
            recomputations += 1
            component: dict[Cell, int] = {}
            members: list[list[Cell]] = []
            for cell in cells:
                if cell in component:
                    continue
                component[cell] = len(members)
                members.append([cell])
                queue = deque([cell])
                while queue:
                    current = queue.popleft()
                    for other in neighbours[current]:
                        if states[pair(current, other)] == "connected" and other not in component:
                            component[other] = component[cell]
                            members[-1].append(other)
                            queue.append(other)
            for group in members:
                links = sum(states[pair(a, b)] == "connected" for a in group for b in neighbours[a]) // 2
                if links >= len(group) > 1 and len(group) < total:
                    raise ReferenceContradiction("premature circuit")
            proposals = {}
            for (a, b), state in states.items():
                if state == "unknown":
                    cycle_checks += 1
                    if component[a] == component[b] and len(members[component[a]]) < total:
                        proposals[(a, b)] = {"forbidden"}
            changed = apply(proposals) or changed
            if not changed:
                break
    except ReferenceContradiction:
        return ReferenceResult("contradiction", None, None, sweeps, recomputations, cycle_checks, visits)
    if "unknown" in states.values():
        return ReferenceResult("stalled", dict(states), None, sweeps, recomputations, cycle_checks, visits)
    board = [list(row) for row in rows]
    for r, c in cells:
        sides = tuple(
            (r + dr, c + dc) in neighbours and states[pair((r, c), (r + dr, c + dc))] == "connected" for dr, dc in SIDES
        )
        board[r][c] = next(shape for shape, shape_sides in REFERENCE_SHAPES.items() if shape_sides == sides)
    board_rows = ["".join(row) for row in board]
    if not reference_single_circuit(board_rows):
        raise AssertionError("the reference completed a board that is not one circuit")
    return ReferenceResult("solved", dict(states), board_rows, sweeps, recomputations, cycle_checks, visits)


def reference_printing_time(rows: list[str]) -> int:
    times = {"|": 2, "-": 3, "F": 5, "7": 7, "L": 11, "J": 13}
    return sum(times.get(rows[r][c], 0) * (1 + r + 1000 * c) for c in range(len(rows[0])) for r in range(len(rows)))


# The tiny-board oracle: every single-circuit completion, by backtracking. Test-only: production never searches.


def circuit_completions(rows: list[str]) -> list[list[str]]:
    height, width = len(rows), len(rows[0])
    cells = [(r, c) for r in range(height) for c in range(width)]
    chosen: dict[Cell, str] = {}
    found = []
    no_sides = (False, False, False, False)

    def sides_of(tile: str) -> tuple[bool, bool, bool, bool]:
        return no_sides if tile == "#" else REFERENCE_SHAPES[tile]

    def place(index: int) -> None:
        if index == len(cells):
            board = ["".join(chosen[(r, c)] for c in range(width)) for r in range(height)]
            if reference_single_circuit(board):
                found.append(board)
            return
        row, column = cells[index]
        original = rows[row][column]
        for option in REFERENCE_SHAPES if original == "." else (original,):
            up, right, down, left = sides_of(option)
            if (row == 0 and up) or (column == 0 and left) or (row == height - 1 and down) or (column == width - 1 and right):
                continue
            if row > 0 and up != sides_of(chosen[(row - 1, column)])[2]:
                continue
            if column > 0 and left != sides_of(chosen[(row, column - 1)])[1]:
                continue
            chosen[(row, column)] = option
            place(index + 1)
            del chosen[(row, column)]

    place(0)
    return found


# Planted single-circuit boards: built complete, checked to be one circuit, and only then damaged.


def grown_closed_cells(generator: random.Random, macro_rows: int, macro_columns: int, fraction: float) -> frozenset[Cell]:
    """Macro cells to fill with obstructions, leaving a connected region of about fraction of them open."""
    every = [(i, j) for i in range(macro_rows) for j in range(macro_columns)]
    target = max(1, round(fraction * len(every)))
    start = generator.choice(every)
    open_cells, frontier = {start}, [start]
    while len(open_cells) < target:
        index = generator.randrange(len(frontier))
        i, j = frontier[index]
        options = [
            (i + di, j + dj)
            for di, dj in SIDES
            if 0 <= i + di < macro_rows and 0 <= j + dj < macro_columns and (i + di, j + dj) not in open_cells
        ]
        if not options:
            frontier[index] = frontier[-1]
            frontier.pop()
            continue
        cell = generator.choice(options)
        open_cells.add(cell)
        frontier.append(cell)
    return frozenset(cell for cell in every if cell not in open_cells)


def circuit_board(generator: random.Random, macro_rows: int, macro_columns: int, fraction: float = 1.0) -> list[str]:
    """One winding circuit: Part 1's merged 2x2 loops over a connected region of macro cells, so every
    merge joins two loops and a spanning tree of merges leaves exactly one."""
    closed = grown_closed_cells(generator, macro_rows, macro_columns, fraction)
    return tree_loop_board(generator, macro_rows, macro_columns, 0.0, 1.0, closed)


def serpentine_board(height: int, width: int) -> list[str]:
    """One circuit that snakes through columns 1 onwards, row by row, and returns up column 0. Height must be even."""
    if width == 2:
        return ["F7"] + ["||"] * (height - 2) + ["LJ"]
    board = [["-"] * width for _ in range(height)]
    board[0][0], board[height - 1][0] = "F", "L"
    for row in range(1, height - 1):
        board[row][0] = "|"
    for row in range(height):
        if row % 2 == 0:
            board[row][width - 1] = "7"
            if row > 0:
                board[row][1] = "L"
        else:
            board[row][width - 1] = "J"
            if row < height - 1:
                board[row][1] = "F"
    return ["".join(row) for row in board]


def transpose(rows: list[str]) -> list[str]:
    """Reflect a board in its main diagonal: up becomes left, so | and - swap, and so do 7 and L."""
    swap = {"|": "-", "-": "|", "7": "L", "L": "7"}
    return ["".join(swap.get(rows[r][c], rows[r][c]) for r in range(len(rows))) for c in range(len(rows[0]))]


def planted_circuit(generator: random.Random, kind: str, size: int) -> list[str]:
    """A board of roughly size by size tiles that is one complete circuit, of the given kind."""
    half = max(1, size // 2)
    if kind == "winding":
        board = circuit_board(generator, half, half + generator.randint(0, 2))
    elif kind == "around obstructions":
        board = circuit_board(generator, half + generator.randint(0, 1), half, generator.uniform(0.4, 0.9))
    elif kind == "serpentine":
        board = serpentine_board(max(2, size - size % 2), max(2, size + generator.randint(-1, 2)))
        board = transpose(board) if generator.random() < 0.5 else board
    elif kind == "ring":
        board = ring_board(max(2, size), max(2, size + generator.randint(0, 3)), frozenset(range(1, size + 4)))
    elif kind == "padded":
        inner = circuit_board(generator, half, half, generator.uniform(0.6, 1.0))
        board = pad(inner, *(generator.randint(0, 2) for _ in range(4)))
    else:
        raise ValueError(kind)
    if not reference_single_circuit(board):
        raise AssertionError(f"planted board of kind {kind} is not one circuit")
    return board


CIRCUIT_KINDS = ("winding", "around obstructions", "serpentine", "ring", "padded")


def tiny_planted(generator: random.Random) -> list[str] | None:
    """A tiny board with random obstructions and one of its single-circuit completions, or None if it has none."""
    height, width = generator.randint(2, 4), generator.randint(2, 4)
    density = generator.choice((0.0, 0.1, 0.25))
    blank = ["".join("#" if generator.random() < density else "." for _ in range(width)) for _ in range(height)]
    completions = circuit_completions(blank)
    return generator.choice(completions) if completions else None


# Running production.


class Outcome(NamedTuple):
    outcome: str
    states: dict[Pair, str] | None
    board: list[str] | None
    statistics: part2.CircuitStatistics | None
    message: str


def production(rows: list[str]) -> Outcome:
    try:
        repaired, statistics = part2.repair_circuit(grid_of(rows))
    except part2.PropagationStalled as stall:
        states = {pair: part2.STATE_NAMES[state] for pair, state in stall.solver.edge_states().items()}
        return Outcome("stalled", states, None, stall.statistics, str(stall))
    except part1.ContradictionError as error:
        return Outcome("contradiction", None, None, None, str(error))
    board = rows_of(repaired)
    return Outcome("solved", board_edges(board), board, statistics, "")


def blank_solver(rows: list[str]) -> part2.CircuitSolver:
    """A solver for a board, with known traces applied and nothing propagated."""
    grid = grid_of(rows)
    solver = part2.CircuitSolver(part2.TraceGraph(grid))
    solver.apply_known_traces(grid)
    return solver


def edge_at(solver: part2.CircuitSolver, first: Cell, second: Cell) -> int:
    graph = solver.graph
    edge = graph.edge_between(graph.vertex_at[first[0]][first[1]], graph.vertex_at[second[0]][second[1]])
    assert edge is not None
    return edge


def connect_path(solver: part2.CircuitSolver, path: list[Cell]) -> None:
    for first, second in zip(path, path[1:]):
        solver.decide(edge_at(solver, first, second), part2.CONNECTED, part2.KNOWN_TRACE)


def state_of(solver: part2.CircuitSolver, first: Cell, second: Cell) -> str:
    return part2.STATE_NAMES[solver.state[edge_at(solver, first, second)]]


def ends_of(solver: part2.CircuitSolver, cell: Cell) -> set[Cell]:
    vertex = solver.graph.vertex_at[cell[0]][cell[1]]
    return {solver.graph.cells[end] for end in solver.path_ends[solver.components.find(vertex)]}


def run_main(input_text: str | None) -> tuple[int, str, str]:
    """Run main() on a temporary input file, or on a missing one if input_text is None."""
    with tempfile.TemporaryDirectory() as directory:
        input_path = Path(directory) / "input.txt"
        if input_text is not None:
            input_path.write_text(input_text, encoding="utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(part2, "INPUT_PATH", input_path), redirect_stdout(stdout), redirect_stderr(stderr):
            exit_code = part2.main()
    return exit_code, stdout.getvalue(), stderr.getvalue()


# How a premature circuit is reported: as a decision rule 3 forced, or as a connection that closes the circuit.
PREMATURE = "(rule 3|closes a circuit)"

# A board with exactly one single-circuit completion, which the three rules cannot reach (see the README).
UNIQUE_BUT_STALLED = ["F.-.", "...J", ".J.7", "...|", "L..J"]
UNIQUE_COMPLETION = ["F--7", "L7FJ", "FJL7", "|F7|", "LJLJ"]


class GraphTests(unittest.TestCase):
    def test_vertices_are_the_non_obstruction_tiles_in_reading_order(self) -> None:
        rows = OFFICIAL_EXAMPLES[0][1]
        graph = part2.TraceGraph(grid_of(rows))
        expected = [(r, c) for r in range(6) for c in range(6) if rows[r][c] != "#"]
        self.assertEqual(graph.cells, expected)
        self.assertEqual(len(graph.cells), 34)
        self.assertIsNone(graph.vertex_at[0][3])
        self.assertIsNone(graph.vertex_at[5][3])
        self.assertEqual([graph.vertex_at[r][c] for r, c in expected], list(range(34)))

    def test_edge_counts(self) -> None:
        for height, width in ((1, 1), (1, 5), (2, 2), (3, 7), (6, 4)):
            with self.subTest(height=height, width=width):
                graph = part2.TraceGraph(grid_of(["." * width] * height))
                self.assertEqual(len(graph.edge_vertices), height * (width - 1) + width * (height - 1))
        generator = random.Random(9_101)
        for _ in range(30):
            rows = ["".join(generator.choice("#.F") for _ in range(generator.randint(1, 8))) for _ in range(1)]
            rows += ["".join(generator.choice("#.F") for _ in range(len(rows[0]))) for _ in range(generator.randint(0, 7))]
            graph = part2.TraceGraph(grid_of(rows))
            self.assertEqual(sorted(board_edges(["".join("F" if t != "#" else "#" for t in row) for row in rows])),
                             sorted((graph.cells[a], graph.cells[b]) for a, b in graph.edge_vertices))

    def test_edges_join_orthogonal_non_obstruction_neighbours_only(self) -> None:
        rows = OFFICIAL_EXAMPLES[1][0].split()
        graph = part2.TraceGraph(grid_of(rows))
        for first, second in graph.edge_vertices:
            (r, c), (other_r, other_c) = graph.cells[first], graph.cells[second]
            self.assertIn((other_r - r, other_c - c), ((0, 1), (1, 0)))  # never diagonal, never backwards
            self.assertNotEqual(rows[r][c], "#")
            self.assertNotEqual(rows[other_r][other_c], "#")
        self.assertEqual(len(graph.edge_vertices), 172)

    def test_each_edge_is_numbered_once_and_shared_by_both_tiles(self) -> None:
        graph = part2.TraceGraph(grid_of(OFFICIAL_EXAMPLES[1][0].split()))
        pairs = [(graph.cells[a], graph.cells[b]) for a, b in graph.edge_vertices]
        self.assertEqual(len(pairs), len(set(pairs)))
        for edge, (first, second) in enumerate(graph.edge_vertices):
            direction = (graph.cells[second][0] - graph.cells[first][0], graph.cells[second][1] - graph.cells[first][1])
            self.assertEqual(graph.incident[first][direction], edge)
            self.assertEqual(graph.incident[second][part1.OPPOSITE[direction]], edge)
        for vertex, edges in enumerate(graph.incident):
            self.assertEqual(list(edges), [d for d in part1.DIRECTIONS if d in edges])
            for edge in edges.values():
                self.assertIn(vertex, graph.edge_vertices[edge])

    def test_edge_between(self) -> None:
        graph = part2.TraceGraph(grid_of(["...", ".#.", "..."]))
        at = graph.vertex_at
        self.assertEqual(graph.edge_between(at[0][0], at[0][1]), graph.edge_between(at[0][1], at[0][0]))
        self.assertIsNotNone(graph.edge_between(at[0][0], at[1][0]))
        self.assertIsNone(graph.edge_between(at[0][0], at[2][2]))  # far apart
        self.assertIsNone(graph.edge_between(at[0][1], at[1][0]))  # diagonal
        self.assertIsNone(graph.edge_between(at[0][0], at[0][0]))
        self.assertEqual([len(edges) for edges in graph.incident], [2] * 8)  # the obstruction cuts the centre out

    def test_narrow_boards(self) -> None:
        self.assertEqual(part2.TraceGraph(grid_of(["."])).edge_vertices, [])
        line = part2.TraceGraph(grid_of(["...."]))
        self.assertEqual(sorted(line.edge_vertices), [(0, 1), (1, 2), (2, 3)])
        self.assertEqual(part2.TraceGraph(grid_of(["##", "##"])).cells, [])


class EdgeStateTests(unittest.TestCase):
    def test_known_trace_connects_its_two_directions_and_forbids_the_rest(self) -> None:
        solver = blank_solver(["...", ".F.", "..."])
        self.assertEqual(state_of(solver, (1, 1), (1, 2)), "connected")
        self.assertEqual(state_of(solver, (1, 1), (2, 1)), "connected")
        self.assertEqual(state_of(solver, (0, 1), (1, 1)), "forbidden")
        self.assertEqual(state_of(solver, (1, 0), (1, 1)), "forbidden")
        self.assertEqual(state_of(solver, (0, 0), (0, 1)), "unknown")
        self.assertEqual(solver.decisions[part2.KNOWN_TRACE], 4)
        centre = solver.graph.vertex_at[1][1]
        self.assertEqual((solver.connected[centre], solver.available[centre]), (2, 2))
        self.assertEqual(solver.available[solver.graph.vertex_at[0][1]], 2)  # lost its edge to the centre

    def test_both_tiles_see_one_state(self) -> None:
        solver = blank_solver(["..", ".."])
        graph = solver.graph
        left, right = graph.vertex_at[0][0], graph.vertex_at[0][1]
        self.assertEqual(len(solver.state), 4)
        solver.decide(graph.incident[left][part1.RIGHT], part2.CONNECTED, part2.KNOWN_TRACE)
        self.assertEqual(solver.state[graph.incident[right][part1.LEFT]], part2.CONNECTED)
        self.assertEqual(solver.connected[left], 1)
        self.assertEqual(solver.connected[right], 1)

    def test_repeated_decisions_are_idempotent(self) -> None:
        solver = blank_solver(["...", "..."])
        edge = edge_at(solver, (0, 0), (0, 1))
        self.assertTrue(solver.decide(edge, part2.CONNECTED, part2.RULE_2))
        before = (list(solver.connected), solver.merges, solver.enqueued, dict(solver.decisions), solver.components.components)
        self.assertFalse(solver.decide(edge, part2.CONNECTED, part2.RULE_2))
        self.assertFalse(solver.decide(edge, part2.CONNECTED, part2.KNOWN_TRACE))
        after = (list(solver.connected), solver.merges, solver.enqueued, dict(solver.decisions), solver.components.components)
        self.assertEqual(before, after)
        solver = blank_solver(["...", "...", "..."])
        forbidden = edge_at(solver, (1, 1), (1, 2))
        self.assertTrue(solver.decide(forbidden, part2.FORBIDDEN, part2.RULE_1))
        self.assertFalse(solver.decide(forbidden, part2.FORBIDDEN, part2.RULE_1))
        self.assertEqual(solver.available[solver.graph.vertex_at[1][1]], 3)
        self.assertEqual(solver.available[solver.graph.vertex_at[1][2]], 2)

    def test_the_opposite_decision_is_a_contradiction(self) -> None:
        solver = blank_solver(["...", "..."])
        edge = edge_at(solver, (0, 0), (0, 1))
        solver.decide(edge, part2.CONNECTED, part2.RULE_2)
        message = (
            "^the connection between row 1, column 1 and row 1, column 2 would be forbidden \\(rule 1: the tile already "
            "has two connections\\), but it is already connected \\(rule 2: the tile has exactly two possible connections\\)$"
        )
        with self.assertRaisesRegex(part1.ContradictionError, message):
            solver.decide(edge, part2.FORBIDDEN, part2.RULE_1)
        self.assertEqual(solver.state[edge], part2.CONNECTED)

    def test_conflicting_known_traces(self) -> None:
        """Part 1 rejects this board first; the graph checks it again on its own."""
        # '-' rules out the connection that '|' below it needs, leaving '|' with only one possible connection.
        message = "^row 3, column 2: fewer than two connections remain possible once .* is forbidden \\(known trace\\)$"
        with self.assertRaisesRegex(part1.ContradictionError, message):
            blank_solver(["....", ".-..", ".|..", "...."])
        with self.assertRaisesRegex(part1.ContradictionError, "^row 1, column 1: '7' connects left off the board or into an obstruction$"):
            blank_solver(["7.", ".."])


    def test_shapes_from_two_connections(self) -> None:
        up, right, down, left = part1.UP, part1.RIGHT, part1.DOWN, part1.LEFT
        expected = {(up, down): "|", (left, right): "-", (down, right): "F", (down, left): "7", (up, right): "L", (up, left): "J"}
        self.assertEqual(part2.SHAPE_OF, {frozenset(pair): shape for pair, shape in expected.items()})
        solver = blank_solver(["..", ".."])
        connect_path(solver, [(0, 1), (0, 0), (1, 0), (1, 1), (0, 1)])
        self.assertEqual(rows_of(solver.board(grid_of(["..", ".."]))), ["F7", "LJ"])


class UnionFindTests(unittest.TestCase):
    def test_singletons(self) -> None:
        sets = part2.UnionFind(5)
        self.assertEqual([sets.find(i) for i in range(5)], list(range(5)))
        self.assertEqual([sets.component_size(i) for i in range(5)], [1] * 5)
        self.assertEqual(sets.components, 5)
        self.assertFalse(sets.same(0, 1))

    def test_merges_sizes_and_transitivity(self) -> None:
        sets = part2.UnionFind(6)
        self.assertIsNotNone(sets.union(0, 1))
        self.assertIsNotNone(sets.union(2, 3))
        self.assertFalse(sets.same(1, 2))
        root = sets.union(1, 3)
        self.assertEqual(root, sets.find(0))
        self.assertTrue(sets.same(0, 2))
        self.assertEqual([sets.component_size(i) for i in range(6)], [4, 4, 4, 4, 1, 1])
        self.assertEqual(sets.components, 3)

    def test_repeated_unions_change_nothing(self) -> None:
        sets = part2.UnionFind(4)
        sets.union(0, 1)
        sets.union(1, 2)
        before = (list(sets.size), sets.components)
        self.assertIsNone(sets.union(0, 2))
        self.assertIsNone(sets.union(2, 1))
        self.assertEqual((list(sets.size), sets.components), before)

    def test_path_compression(self) -> None:
        sets = part2.UnionFind(5)
        sets.parent = [0, 0, 1, 2, 3]  # a chain 4 -> 3 -> 2 -> 1 -> 0, built by hand
        sets.size = [5, 1, 1, 1, 1]
        self.assertEqual(sets.find(4), 0)
        self.assertEqual(sets.parent, [0, 0, 0, 0, 0])

    def test_union_by_size(self) -> None:
        for small_first in (True, False):
            sets = part2.UnionFind(5)
            sets.union(1, 2)
            sets.union(2, 3)
            big = sets.find(1)
            root = sets.union(4, 1) if small_first else sets.union(1, 4)
            self.assertEqual(root, big)
            self.assertEqual(sets.parent[4], big)
            self.assertEqual(sets.size[big], 4)

    def test_instances_are_independent(self) -> None:
        first, second = part2.UnionFind(3), part2.UnionFind(3)
        first.union(0, 1)
        self.assertFalse(second.same(0, 1))
        self.assertEqual(second.components, 3)

    def test_against_relabelled_components(self) -> None:
        generator = random.Random(9_102)
        for _ in range(20):
            count = generator.randint(1, 60)
            sets, label = part2.UnionFind(count), list(range(count))
            for _ in range(generator.randint(0, 80)):
                a, b = generator.randrange(count), generator.randrange(count)
                merged = sets.union(a, b)
                self.assertEqual(merged is None, label[a] == label[b])
                old, new = label[b], label[a]
                label = [new if x == old else x for x in label]
                for item in range(count):
                    self.assertEqual(sets.component_size(item), label.count(label[item]))
            self.assertEqual(sets.components, len(set(label)))
            for a in range(count):
                for b in range(count):
                    self.assertEqual(sets.same(a, b), label[a] == label[b])


class DegreeRuleTests(unittest.TestCase):
    def test_two_connections_forbid_the_rest(self) -> None:
        solver = blank_solver(["...", "...", "..."])
        connect_path(solver, [(0, 1), (1, 1), (1, 0)])
        self.assertTrue(solver.process(solver.graph.vertex_at[1][1]))
        self.assertEqual(state_of(solver, (1, 1), (1, 2)), "forbidden")
        self.assertEqual(state_of(solver, (1, 1), (2, 1)), "forbidden")
        self.assertEqual(solver.reason[edge_at(solver, (1, 1), (1, 2))], part2.RULE_1)
        self.assertEqual(solver.decisions[part2.RULE_1], 2)

    def test_two_available_connections_are_both_required(self) -> None:
        solver = blank_solver(["...", "...", "..."])
        self.assertTrue(solver.process(solver.graph.vertex_at[0][0]))  # a corner has only two edges
        self.assertEqual(state_of(solver, (0, 0), (0, 1)), "connected")
        self.assertEqual(state_of(solver, (0, 0), (1, 0)), "connected")
        self.assertEqual(solver.decisions[part2.RULE_2], 2)

    def test_more_than_two_connections(self) -> None:
        solver = blank_solver(["...", "...", "..."])
        connect_path(solver, [(0, 1), (1, 1), (1, 0)])
        with self.assertRaisesRegex(part1.ContradictionError, "^row 2, column 2: more than two connections are required once"):
            solver.decide(edge_at(solver, (1, 1), (1, 2)), part2.CONNECTED, part2.RULE_2)

    def test_fewer_than_two_available_connections(self) -> None:
        solver = blank_solver(["...", "...", "..."])
        solver.decide(edge_at(solver, (0, 1), (1, 1)), part2.FORBIDDEN, part2.RULE_1)
        solver.decide(edge_at(solver, (1, 0), (1, 1)), part2.FORBIDDEN, part2.RULE_1)
        with self.assertRaisesRegex(part1.ContradictionError, "^row 2, column 2: fewer than two connections remain possible once"):
            solver.decide(edge_at(solver, (1, 1), (1, 2)), part2.FORBIDDEN, part2.RULE_1)

    def test_several_possibilities_decide_nothing(self) -> None:
        solver = blank_solver(["...", "...", "..."])
        centre = solver.graph.vertex_at[1][1]
        self.assertFalse(solver.process(centre))
        solver.decide(edge_at(solver, (0, 1), (1, 1)), part2.CONNECTED, part2.RULE_2)
        self.assertFalse(solver.process(centre))  # one connection, three possible: still undecided
        self.assertEqual(solver.state.count(part2.UNKNOWN), 11)

    def test_processing_again_is_idempotent(self) -> None:
        solver = blank_solver(["...", "...", "..."])
        corner = solver.graph.vertex_at[0][0]
        solver.process(corner)
        before = (list(solver.state), dict(solver.decisions))
        self.assertFalse(solver.process(corner))
        self.assertEqual((list(solver.state), dict(solver.decisions)), before)

    def test_deductions_trigger_further_deductions(self) -> None:
        board, statistics = part2.repair_circuit(grid_of(["......"] * 2))
        self.assertEqual(rows_of(board), ["F----7", "L----J"])
        # Part 1 fixes the four corners; rule 2 then works inwards along both rows.
        self.assertEqual(statistics.repaired_locally, 4)
        self.assertGreater(statistics.rule_2, 0)


class CycleRuleTests(unittest.TestCase):
    def test_a_four_tile_circuit_is_forbidden_while_other_tiles_remain(self) -> None:
        solver = blank_solver(["...", "..."])
        connect_path(solver, [(0, 1), (0, 0), (1, 0), (1, 1)])
        self.assertEqual(state_of(solver, (0, 1), (1, 1)), "forbidden")
        self.assertEqual(solver.reason[edge_at(solver, (0, 1), (1, 1))], part2.RULE_3)

    def test_a_larger_premature_circuit(self) -> None:
        solver = blank_solver(["....", "....", "...."])
        connect_path(solver, [(1, 1), (1, 0), (0, 0), (0, 1), (0, 2), (1, 2)])
        self.assertEqual(state_of(solver, (1, 1), (1, 2)), "forbidden")  # would close a circuit of 6
        self.assertEqual(state_of(solver, (1, 1), (0, 1)), "forbidden")  # forbidden earlier: a circuit of 4
        self.assertEqual(solver.decisions[part2.RULE_3], 2)

    def test_a_required_premature_circuit_is_a_contradiction(self) -> None:
        solver = blank_solver(["...", "..."])
        connect_path(solver, [(0, 1), (0, 0), (1, 0), (1, 1)])
        with self.assertRaisesRegex(part1.ContradictionError, "would be connected \\(rule 2.*already forbidden \\(rule 3"):
            solver.decide(edge_at(solver, (0, 1), (1, 1)), part2.CONNECTED, part2.RULE_2)
        # Through the whole repair: Part 1 completes a small loop, so the known traces would close it.
        with self.assertRaisesRegex(part1.ContradictionError, PREMATURE):
            part2.repair_circuit(grid_of(["..", "..", ".7", ".."]))
        # Here no single tile is contradictory, but rule 3 leaves a tile with one possible connection.
        with self.assertRaisesRegex(part1.ContradictionError, PREMATURE):
            part2.repair_circuit(grid_of(["....", ".J.."]))
        part1.repair_grid(grid_of(["....", ".J.."]))  # Part 1 alone finds nothing wrong

    def test_the_closing_check_backs_up_rule_3(self) -> None:
        """With path ends tracked, rule 3 forbids a closing edge before anything could connect it, so the check
        when a connection joins a component to itself is a safety net. With rule 3 switched off it must still work."""
        with patch.object(part2.CircuitSolver, "forbid_premature_closure", lambda self, root: None):
            solver = blank_solver(["...", "..."])
            connect_path(solver, [(0, 1), (0, 0), (1, 0), (1, 1)])
            message = "^the connection between row 1, column 2 and row 2, column 2 closes a circuit of 4 traces, leaving 2 outside it$"
            with self.assertRaisesRegex(part1.ContradictionError, message):
                solver.decide(edge_at(solver, (0, 1), (1, 1)), part2.CONNECTED, part2.RULE_2)

    def test_separate_closed_circuits_are_rejected(self) -> None:
        for rows in (["F7F7", "LJLJ"], ["F7#F7", "LJ#LJ"], ["F-7F7", "L-JLJ"], ["....", "....", "####", "....", "...."]):
            with self.subTest(rows=rows), self.assertRaisesRegex(part1.ContradictionError, PREMATURE):
                part2.repair_circuit(grid_of(rows))

    def test_joining_different_components(self) -> None:
        solver = blank_solver(["....", "...."])
        connect_path(solver, [(0, 0), (0, 1)])
        connect_path(solver, [(1, 1), (1, 2)])
        self.assertEqual(solver.components.components, 6)
        connect_path(solver, [(0, 1), (1, 1)])
        self.assertEqual(solver.components.components, 5)
        self.assertEqual(ends_of(solver, (0, 0)), {(0, 0), (1, 2)})
        self.assertEqual(solver.merges, 3)

    def test_the_final_circuit_may_close(self) -> None:
        for rows, expected in ((["..", ".."], ["F7", "LJ"]), (["...", "..."], ["F-7", "L-J"]), (["...", ".#.", "..."], ["F-7", "|#|", "L-J"])):
            with self.subTest(rows=rows):
                board, statistics = part2.repair_circuit(grid_of(rows))
                self.assertEqual(rows_of(board), expected)
                self.assertEqual(statistics.components, 1)
        solver = blank_solver(["...", "..."])
        connect_path(solver, [(0, 1), (0, 0), (1, 0), (1, 1), (1, 2), (0, 2)])
        self.assertEqual(state_of(solver, (0, 1), (0, 2)), "unknown")  # the path holds every tile: closing is allowed
        connect_path(solver, [(0, 2), (0, 1)])
        self.assertTrue(solver.closed)

    def test_component_sizes_count_tiles_not_board_positions(self) -> None:
        """With obstructions, the final circuit holds fewer tiles than the board has positions."""
        for rows in (["F-7", "|#|", "L-J"], ["....", ".##.", "....", "#..#"], OFFICIAL_EXAMPLES[0][0].split()):
            with self.subTest(rows=rows):
                board, statistics = part2.repair_circuit(grid_of(rows))
                self.assertTrue(reference_single_circuit(rows_of(board)))
                self.assertLess(statistics.vertices, len(rows) * len(rows[0]))

    def test_a_merge_forbids_a_distant_edge(self) -> None:
        """Joining two paths far from their other ends can make those ends adjacent: rule 3 forbids the edge
        between them at once, before any tile near it is processed."""
        solver = blank_solver(["....", "....", "...."])
        connect_path(solver, [(1, 0), (0, 0), (0, 1), (0, 2), (0, 3)])
        connect_path(solver, [(1, 3), (2, 3), (2, 2), (2, 1), (1, 1)])
        far_edge = edge_at(solver, (1, 0), (1, 1))
        self.assertEqual(solver.state[far_edge], part2.UNKNOWN)
        solver.worklist.clear()
        connect_path(solver, [(0, 3), (1, 3)])  # the merge is three tiles away from the edge it decides
        self.assertEqual(solver.state[far_edge], part2.FORBIDDEN)
        self.assertEqual(solver.reason[far_edge], part2.RULE_3)
        self.assertEqual(ends_of(solver, (0, 0)), {(1, 0), (1, 1)})


class EndpointTests(unittest.TestCase):
    def test_single_tiles_are_both_ends_of_their_component(self) -> None:
        solver = blank_solver(["...", "..."])
        self.assertEqual(solver.path_ends, [(v, v) for v in range(6)])

    def test_extending_and_merging_paths(self) -> None:
        solver = blank_solver(["....", "....", "...."])
        connect_path(solver, [(0, 0), (0, 1)])
        self.assertEqual(ends_of(solver, (0, 0)), {(0, 0), (0, 1)})
        connect_path(solver, [(0, 1), (0, 2)])  # (0, 1) now has two connections and is no longer an end
        self.assertEqual(ends_of(solver, (0, 1)), {(0, 0), (0, 2)})
        connect_path(solver, [(2, 0), (2, 1), (2, 2)])
        connect_path(solver, [(0, 2), (1, 2)])
        connect_path(solver, [(1, 2), (1, 3)])
        connect_path(solver, [(1, 3), (2, 3)])
        connect_path(solver, [(2, 3), (2, 2)])  # merges two paths of several tiles
        self.assertEqual(ends_of(solver, (2, 0)), {(0, 0), (2, 0)})
        self.assertEqual(solver.components.component_size(0), 9)

    def test_repeated_decisions_do_not_merge_twice(self) -> None:
        solver = blank_solver(["...", "..."])
        connect_path(solver, [(0, 0), (0, 1), (0, 2)])
        connect_path(solver, [(0, 0), (0, 1)])
        self.assertEqual(solver.merges, 2)
        self.assertEqual(solver.components.components, 4)
        self.assertEqual(ends_of(solver, (0, 1)), {(0, 0), (0, 2)})

    def test_ends_and_components_agree_with_an_independent_search(self) -> None:
        generator = random.Random(9_103)
        checked = 0
        for case in range(80):
            complete = planted_circuit(generator, CIRCUIT_KINDS[case % len(CIRCUIT_KINDS)], generator.randint(4, 14))
            try:
                part2.repair_circuit(grid_of(damage(generator, complete, generator.uniform(0.5, 1.0))))
                continue
            except part2.PropagationStalled as stall:
                solver = stall.solver
            graph, seen = solver.graph, set()
            for start in range(len(graph.cells)):
                if start in seen:
                    continue
                group, queue = {start}, deque([start])
                while queue:
                    vertex = queue.popleft()
                    for edge in graph.incident[vertex].values():
                        if solver.state[edge] == part2.CONNECTED:
                            other = sum(graph.edge_vertices[edge]) - vertex
                            if other not in group:
                                group.add(other)
                                queue.append(other)
                seen |= group
                roots = {solver.components.find(vertex) for vertex in group}
                self.assertEqual(len(roots), 1)
                self.assertEqual(solver.components.component_size(start), len(group))
                open_ends = {vertex for vertex in group if solver.connected[vertex] < 2}
                self.assertEqual(set(solver.path_ends[roots.pop()]), open_ends)
                checked += 1
            self.assertEqual(solver.components.components, len({solver.components.find(v) for v in range(len(graph.cells))}))
        self.assertGreater(checked, 500)


class RepairTests(unittest.TestCase):
    def test_official_examples(self) -> None:
        for text, intermediate, expected, total in OFFICIAL_EXAMPLES:
            with self.subTest(text=text):
                self.assertEqual(rows_of(part1.repair_grid(part1.parse_grid(text))[0]), intermediate)
                for start in (text, "\n".join(intermediate)):
                    board, statistics = part2.repair_circuit(part1.parse_grid(start))
                    self.assertEqual(rows_of(board), expected)
                    self.assertTrue(reference_single_circuit(rows_of(board)))
                    self.assertEqual(part2.solve(start), total)
                    self.assertEqual((statistics.unknown_edges, statistics.components), (0, 1))

    def test_an_already_complete_circuit_is_unchanged(self) -> None:
        board, statistics = part2.repair_circuit(grid_of(["F-7", "|#|", "L-J"]))
        self.assertEqual(rows_of(board), ["F-7", "|#|", "L-J"])
        self.assertEqual(statistics.known_edges, statistics.edges)
        self.assertEqual(part2.solve("F-7\n|#|\nL-J\n"), 50104)

    def test_the_ambiguous_example_from_part_1(self) -> None:
        rows = ["F...7", "....."]
        self.assertEqual(rows_of(part1.repair_grid(grid_of(rows))[0]), ["F...7", "L...J"])  # the middle stays open
        board, statistics = part2.repair_circuit(grid_of(rows))
        self.assertEqual(rows_of(board), ["F---7", "L---J"])
        self.assertGreater(statistics.rule_3, 0)
        self.assertTrue(part1.repair_grid(grid_of(["F7F-7", "LJL-J"])))  # the other completion is locally valid...
        with self.assertRaisesRegex(ValueError, "has 4 traces, but the board has 10"):  # ...but two circuits
            part2.check_single_circuit(grid_of(["F7F-7", "LJL-J"]))
        self.assertEqual(sorted(map(tuple, circuit_completions(rows))), [("F---7", "L---J")])

    def test_planted_boards_of_every_shape(self) -> None:
        generator = random.Random(9_104)
        solved = {kind: 0 for kind in CIRCUIT_KINDS}
        for case in range(100):
            kind = CIRCUIT_KINDS[case % len(CIRCUIT_KINDS)]
            complete = planted_circuit(generator, kind, generator.randint(2, 18))
            damaged = damage(generator, complete, generator.choice((0.1, 0.3, 0.5)))
            try:
                board, statistics = part2.repair_circuit(grid_of(damaged))
            except part2.PropagationStalled:
                continue
            with self.subTest(kind=kind, damaged=damaged):
                self.assertIsNone(first_difference(rows_of(board), complete))
                self.assertEqual(part1.printing_time(board), reference_printing_time(complete))
            solved[kind] += 1
        self.assertTrue(all(count >= 5 for count in solved.values()), solved)

    def test_boards_part_1_leaves_unfinished(self) -> None:
        generator, finished_by_part_2 = random.Random(9_105), 0
        for _ in range(60):
            complete = planted_circuit(generator, "around obstructions", generator.randint(4, 12))
            damaged = damage(generator, complete, 0.6)
            local = rows_of(part1.repair_grid(grid_of(damaged))[0])
            if not any("." in row for row in local):
                continue
            try:
                board, _ = part2.repair_circuit(grid_of(damaged))
            except part2.PropagationStalled:
                continue
            self.assertEqual(rows_of(board), complete)
            finished_by_part_2 += 1
        self.assertGreater(finished_by_part_2, 10)

    def test_odd_numbers_of_tiles(self) -> None:
        """A circuit on a grid alternates between two colours of a chessboard, so it has an even number of tiles.
        The agreed rules do not use this: here Part 1 finds a contradiction in one board, and the other stalls."""
        with self.assertRaises(part1.ContradictionError):
            part2.repair_circuit(grid_of(["...", "...", "..."]))
        with self.assertRaises(part2.PropagationStalled):
            part2.repair_circuit(grid_of([".....", ".....", "....."]))
        self.assertEqual(circuit_completions([".....", ".....", "....."]), [])

    def test_disconnected_regions(self) -> None:
        for rows in (["..#..", "..#.."], ["...#...", "...#...", "...#..."], ["..##", "..##", "##..", "##.."]):
            with self.subTest(rows=rows), self.assertRaises(part1.ContradictionError):
                part2.repair_circuit(grid_of(rows))

    def test_narrow_and_degenerate_boards(self) -> None:
        for rows in (["."], ["...."], ["."] * 4, ["|"], ["#.#"]):
            with self.subTest(rows=rows), self.assertRaises(part1.ContradictionError):
                part2.repair_circuit(grid_of(rows))
        self.assertEqual(rows_of(part2.repair_circuit(grid_of(["#..#", "#..#"]))[0]), ["#F7#", "#LJ#"])

    def test_boards_without_traces_have_no_circuit(self) -> None:
        for rows in (["#"], ["###", "###"]):
            with self.subTest(rows=rows), self.assertRaisesRegex(part1.ContradictionError, "^the board has no traces, so it has no circuit$"):
                part2.repair_circuit(grid_of(rows))

    def test_repeated_calls_are_independent_and_leave_the_input_unchanged(self) -> None:
        text = OFFICIAL_EXAMPLES[1][0]
        grid = part1.parse_grid(text)
        snapshot = [list(row) for row in grid]
        first = part2.repair_circuit(grid)
        second = part2.repair_circuit(grid)
        self.assertEqual(first, second)
        self.assertEqual(grid, snapshot)
        self.assertIsNot(first[0], second[0])

    def test_original_traces_and_obstructions_are_kept(self) -> None:
        generator, checked = random.Random(9_106), 0
        for case in range(80):
            complete = planted_circuit(generator, CIRCUIT_KINDS[case % len(CIRCUIT_KINDS)], generator.randint(2, 14))
            damaged = damage(generator, complete, generator.uniform(0.0, 0.4))
            try:
                board = rows_of(part2.repair_circuit(grid_of(damaged))[0])
            except part2.PropagationStalled:
                continue
            kept = all(old in (".", new) for row, new_row in zip(damaged, board) for old, new in zip(row, new_row))
            self.assertTrue(kept, damaged)
            checked += 1
        self.assertGreater(checked, 40)


class StallTests(unittest.TestCase):
    def test_an_open_board_stalls(self) -> None:
        rows = ["...."] * 4
        with self.assertRaises(part2.PropagationStalled) as caught:
            part2.repair_circuit(grid_of(rows))
        stall = caught.exception
        self.assertNotIsInstance(stall, ValueError)
        self.assertEqual(
            str(stall),
            "the agreed rules cannot decide 16 of 24 connections; 12 tiles have fewer than two connections, "
            "the first at row 1, column 2, and the decided connections form 8 separate pieces. "
            "This does not show that the board has no circuit",
        )
        statistics = stall.statistics
        self.assertEqual((statistics.unknown_edges, statistics.components, statistics.vertices), (16, 8, 16))
        completions = circuit_completions(rows)
        self.assertEqual(len(completions), 6)
        for completion in completions:
            planted = board_edges(completion)
            for pair, state in stall.solver.edge_states().items():
                if state != part2.UNKNOWN:
                    self.assertEqual(planted[pair], part2.STATE_NAMES[state])

    def test_a_board_with_one_circuit_can_still_stall(self) -> None:
        """The three rules are not complete: this board has exactly one single-circuit completion, but they stop short of it."""
        self.assertEqual(circuit_completions(UNIQUE_BUT_STALLED), [UNIQUE_COMPLETION])
        with self.assertRaises(part2.PropagationStalled) as caught:
            part2.repair_circuit(grid_of(UNIQUE_BUT_STALLED))
        self.assertEqual(caught.exception.statistics.unknown_edges, 11)
        planted = board_edges(UNIQUE_COMPLETION)
        for pair, state in caught.exception.solver.edge_states().items():
            if state != part2.UNKNOWN:
                self.assertEqual(planted[pair], part2.STATE_NAMES[state])

    def test_an_impossible_board_can_stall(self) -> None:
        """Nor do they always detect impossibility: 15 tiles cannot form a circuit, but no rule shows it."""
        self.assertEqual(circuit_completions(["..."] * 5), [])
        with self.assertRaises(part2.PropagationStalled):
            part2.repair_circuit(grid_of(["..."] * 5))

    def test_stalled_planted_boards_decide_only_planted_edges(self) -> None:
        generator, stalled = random.Random(9_107), 0
        for case in range(120):
            complete = planted_circuit(generator, CIRCUIT_KINDS[case % len(CIRCUIT_KINDS)], generator.randint(4, 16))
            outcome = production(damage(generator, complete, generator.uniform(0.6, 1.0)))
            self.assertNotEqual(outcome.outcome, "contradiction", outcome.message)
            if outcome.outcome != "stalled":
                continue
            planted = board_edges(complete)
            wrong = [pair for pair, state in outcome.states.items() if state != "unknown" and planted[pair] != state]
            self.assertEqual(wrong, [])
            stalled += 1
        self.assertGreater(stalled, 40)


class CircuitValidationTests(unittest.TestCase):
    def test_valid_single_circuits(self) -> None:
        for _, _, expected, _ in OFFICIAL_EXAMPLES:
            part2.check_single_circuit(grid_of(expected))
        generator = random.Random(9_108)
        for case in range(40):
            part2.check_single_circuit(grid_of(planted_circuit(generator, CIRCUIT_KINDS[case % 5], generator.randint(2, 12))))

    def test_rejected_boards(self) -> None:
        cases = {
            ("F7F7", "LJLJ"): "^the circuit through row 1, column 1 has 4 traces, but the board has 8$",
            ("F7", "L."): "^row 2, column 2: '.' is not a trace$",
            ("F7", "|#"): "^row 1, column 2: '7' connects down into an obstruction$",
            ("F7", "|J"): "^row 2, column 1: '\\|' connects down off the board$",
            ("F-", "LJ"): "^row 1, column 2: '-' connects right off the board$",
            ("F7#", "L-J"): "^row 1, column 2: '7' connects down to '-', which does not connect back$",
            ("###",): "^the board has no traces, so it has no circuit$",
        }
        for rows, message in cases.items():
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, message):
                part2.check_single_circuit(grid_of(list(rows)))

    def test_a_wrong_reconstruction_is_rejected(self) -> None:
        original = grid_of(OFFICIAL_EXAMPLES[0][0].split())
        repaired, _ = part2.repair_circuit(original)
        part2.validate_repair(original, repaired)
        changed = [list(row) for row in repaired]
        changed[2][0] = "|"  # an original F
        with self.assertRaisesRegex(ValueError, "^row 3, column 1: the original 'F' became '\\|'$"):
            part2.validate_repair(original, changed)
        swapped = [["7" if tile == "F" else "F" if tile == "7" else tile for tile in row] for row in repaired]
        with self.assertRaises(ValueError):
            part2.check_single_circuit(swapped)

    def test_final_validation_does_not_trust_union_find(self) -> None:
        """With Union-Find wrongly reporting every component as complete, rule 3 never fires and two circuits
        are both allowed to close; the independent validation still refuses the result."""

        class EverythingAtOnce(part2.UnionFind):
            def __init__(self, count: int) -> None:
                super().__init__(count)
                self.size = [count] * count

            def union(self, first: int, second: int) -> int | None:
                root = super().union(first, second)
                if root is not None:
                    self.size[root] = len(self.parent)
                return root

        with patch.object(part2, "UnionFind", EverythingAtOnce):
            with self.assertRaisesRegex(ValueError, "^the circuit through row 1, column 1 has 4 traces, but the board has 8$"):
                part2.repair_circuit(grid_of(["F7F7", "LJLJ"]))


class ReferenceComparisonTests(unittest.TestCase):
    def test_reference_reproduces_the_official_examples(self) -> None:
        for text, _, expected, total in OFFICIAL_EXAMPLES:
            result = reference_circuit(text.split())
            self.assertEqual((result.outcome, result.board), ("solved", expected))
            self.assertEqual(reference_printing_time(result.board), total)

    def test_planted_boards(self) -> None:
        """Production and the reference must agree on every edge; production never rejects a planted board,
        a solved board is the planted one, and a stalled board decides only planted edges."""
        generator = random.Random(9_109)
        seen = {"solved": 0, "stalled": 0, "edges decided": 0, "edges unknown": 0}
        for case in range(250):
            kind = CIRCUIT_KINDS[case % len(CIRCUIT_KINDS)]
            complete = planted_circuit(generator, kind, generator.randint(2, 16))
            damaged = damage(generator, complete, (0.1, 0.3, 0.6, 0.9, 1.0)[case % 5])
            outcome, reference = production(damaged), reference_circuit(damaged)
            with self.subTest(kind=kind, damaged=damaged):
                self.assertIn(outcome.outcome, ("solved", "stalled"), outcome.message)
                self.assertEqual(outcome.outcome, reference.outcome)
                self.assertTrue(outcome.states == reference.states, "edge states differ")
                planted = board_edges(complete)
                self.assertEqual([pair for pair, state in outcome.states.items() if state not in ("unknown", planted[pair])], [])
                if outcome.outcome == "solved":
                    self.assertIsNone(first_difference(outcome.board, complete))
                    self.assertIsNone(first_difference(reference.board, complete))
                    self.assertEqual(part1.printing_time(grid_of(outcome.board)), reference_printing_time(reference.board))
            seen[outcome.outcome] += 1
            seen["edges decided"] += sum(state != "unknown" for state in outcome.states.values())
            seen["edges unknown"] += sum(state == "unknown" for state in outcome.states.values())
        self.assertTrue(all(count >= 50 for count in seen.values()), seen)

    def test_perturbed_boards(self) -> None:
        """Planted boards with one tile changed at random may have no circuit at all; both must reach the same outcome."""
        generator = random.Random(9_110)
        seen = {"solved": 0, "stalled": 0, "contradiction": 0}
        for _ in range(300):
            complete = planted_circuit(generator, generator.choice(CIRCUIT_KINDS), generator.randint(2, 10))
            rows = [list(row) for row in damage(generator, complete, generator.uniform(0.2, 0.8))]
            r, c = generator.randrange(len(rows)), generator.randrange(len(rows[0]))
            rows[r][c] = generator.choice("|-F7LJ#.")
            board = ["".join(row) for row in rows]
            outcome, reference = production(board), reference_circuit(board)
            with self.subTest(board=board):
                self.assertEqual(outcome.outcome, reference.outcome)
                self.assertTrue(outcome.states == reference.states, "edge states differ")
            seen[outcome.outcome] += 1
        self.assertTrue(seen["stalled"] >= 5 and seen["solved"] >= 30 and seen["contradiction"] >= 30, seen)

    def test_processing_order_does_not_change_the_result(self) -> None:
        class RandomDeque(deque):
            def popleft(self) -> int:
                index = order.randrange(len(self))
                self.rotate(-index)
                vertex = super().popleft()
                self.rotate(index)
                return vertex

        class RandomOrder(part2.CircuitSolver):
            def start(self) -> None:
                super().start()
                self.worklist = RandomDeque(self.worklist)

        generator, order = random.Random(9_111), random.Random(9_112)
        for case in range(60):
            complete = planted_circuit(generator, CIRCUIT_KINDS[case % 5], generator.randint(2, 12))
            damaged = damage(generator, complete, generator.uniform(0.3, 1.0))
            expected = production(damaged)
            with patch.object(part2, "CircuitSolver", RandomOrder):
                shuffled = production(damaged)
            self.assertEqual((shuffled.outcome, shuffled.states), (expected.outcome, expected.states))

    def test_counts_are_consistent(self) -> None:
        generator = random.Random(9_113)
        for case in range(150):
            complete = planted_circuit(generator, CIRCUIT_KINDS[case % 5], generator.randint(2, 14))
            outcome = production(damage(generator, complete, generator.uniform(0.0, 1.0)))
            s = outcome.statistics
            with self.subTest(case=case):
                self.assertEqual(s.edges, s.known_edges + s.rule_1 + s.rule_2 + s.rule_3 + s.unknown_edges)
                self.assertEqual(s.edges, len(board_edges(complete)))
                self.assertEqual(s.processed, s.enqueued)
                self.assertLessEqual(s.enqueued, s.vertices + 2 * (s.edges - s.known_edges))
                self.assertEqual(s.merges, s.vertices - s.components)
                connected = sum(state == "connected" for state in outcome.states.values())
                self.assertEqual(s.merges + (outcome.outcome == "solved"), connected)


class OracleTests(unittest.TestCase):
    def test_tiny_boards_against_every_circuit(self) -> None:
        """Soundness on tiny boards: every connected edge is in every single-circuit completion and every forbidden
        edge in none; a solved board is the only completion; a contradiction means there is none."""
        generator = random.Random(9_114)
        seen = {"solved": 0, "stalled": 0, "contradiction": 0, "boards with no circuit": 0}
        for trial in range(1_500):
            if trial % 2:
                planted = tiny_planted(generator)
                if planted is None:
                    continue
                rows = damage(generator, planted, generator.uniform(0.3, 1.0))
            else:
                height, width = generator.randint(2, 4), generator.randint(2, 4)
                rows = ["".join(generator.choice("........#|-F7LJ") for _ in range(width)) for _ in range(height)]
            completions = circuit_completions(rows)
            outcome = production(rows)
            with self.subTest(rows=rows):
                if outcome.outcome == "contradiction":
                    self.assertEqual(completions, [])
                elif outcome.outcome == "solved":
                    self.assertEqual(completions, [outcome.board])
                for completion in completions:
                    edges = board_edges(completion)
                    if outcome.states is not None:
                        self.assertTrue(all(state in ("unknown", edges[pair]) for pair, state in outcome.states.items()))
            seen[outcome.outcome] += 1
            seen["boards with no circuit"] += not completions
        self.assertTrue(seen["stalled"] >= 20 and all(seen[key] >= 200 for key in ("solved", "contradiction")), seen)


class MainTests(unittest.TestCase):
    def test_official_outputs(self) -> None:
        for text, _, _, total in OFFICIAL_EXAMPLES:
            with self.subTest(text=text):
                self.assertEqual(run_main(text), (0, f"{total}\n", ""))

    def test_errors_go_to_stderr_with_exit_status_one(self) -> None:
        cases = {
            None: "^Error: .*input.txt",
            "": "^Error: the board is empty\n$",
            "F7\nLx\n": "^Error: row 2, column 2: unknown tile 'x'\n$",
            "F7F7\nLJLJ\n": "^Error: .*" + PREMATURE,
            "###\n": "^Error: the board has no traces, so it has no circuit\n$",
            "...\n...\n...\n": "^Error: row 2, column 2: no trace shape fits this damaged tile",
        }
        for text, message in cases.items():
            with self.subTest(text=text):
                exit_code, stdout, stderr = run_main(text)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertRegex(stderr, message)

    def test_a_stall_goes_to_stderr_with_exit_status_two(self) -> None:
        exit_code, stdout, stderr = run_main("....\n....\n....\n....\n")
        self.assertEqual((exit_code, stdout), (2, ""))
        self.assertRegex(stderr, "^Stalled: the agreed rules cannot decide 16 of 24 connections; .* no circuit\n$")


if __name__ == "__main__":
    unittest.main()
