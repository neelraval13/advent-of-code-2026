"""Advent of Code 2026, Day 9: Peaceful Parlor (Part 2).

Every non-obstruction tile must now lie on one single closed circuit: a
Hamiltonian cycle of the board's grid graph that agrees with the traces
already known. Part 1's local repair runs first. The board then becomes a
graph whose edges are UNKNOWN, CONNECTED or FORBIDDEN, and three agreed rules
decide edges until none can be decided:

1. a tile with two connected edges forbids its other edges;
2. a tile with exactly two edges still available connects both;
3. an edge that would close a circuit through fewer than every tile is
   forbidden.

Components of connected edges are tracked with Union-Find. Until the final
circuit closes, every component is a single tile or a simple path, so rule 3
only ever needs the edge between a path's two ends. If every edge is decided,
the circuit is checked independently and its printing time is the answer;
otherwise propagation has stalled, which is reported without an answer.
"""

import sys
from collections import deque
from typing import NamedTuple

from part1 import (
    CONNECTIONS,
    DIRECTION_NAMES,
    DIRECTIONS,
    INPUT_PATH,
    LEFT,
    OBSTRUCTION,
    OPPOSITE,
    UP,
    ContradictionError,
    Direction,
    Grid,
    parse_grid,
    printing_time,
    repair_grid,
)

Cell = tuple[int, int]

UNKNOWN, CONNECTED, FORBIDDEN = 0, 1, 2
STATE_NAMES = {UNKNOWN: "unknown", CONNECTED: "connected", FORBIDDEN: "forbidden"}

# Why an edge was decided.
KNOWN_TRACE = "known trace"
RULE_1 = "rule 1: the tile already has two connections"
RULE_2 = "rule 2: the tile has exactly two possible connections"
RULE_3 = "rule 3: it would close a circuit that leaves out other tiles"
REASONS = (KNOWN_TRACE, RULE_1, RULE_2, RULE_3)

SHAPE_OF = {directions: shape for shape, directions in CONNECTIONS.items()}


def where(cell: Cell) -> str:
    """A tile's position for messages, counted from 1."""
    return f"row {cell[0] + 1}, column {cell[1] + 1}"


class PropagationStalled(Exception):
    """The agreed rules can decide no more edges, but some are still unknown.

    This does not show that the board has no valid circuit: only that these
    rules have run out of deductions. The solver and its counts are kept for
    diagnostics.
    """

    def __init__(self, message: str, solver: "CircuitSolver", statistics: "CircuitStatistics") -> None:
        super().__init__(message)
        self.solver = solver
        self.statistics = statistics


class CircuitStatistics(NamedTuple):
    """Counts from one repair. Every edge is decided at most once, by exactly one reason, so
    edges == known_edges + rule_1 + rule_2 + rule_3 + unknown_edges."""

    damaged: int  # damaged tiles in the original board
    repaired_locally: int  # damaged tiles repaired by Part 1's local rule
    vertices: int  # V: non-obstruction tiles
    edges: int  # E: orthogonally adjacent pairs of non-obstruction tiles
    known_edges: int  # edges decided by known traces, original or repaired by Part 1
    rule_1: int  # edges forbidden by rule 1
    rule_2: int  # edges connected by rule 2
    rule_3: int  # edges forbidden by rule 3
    unknown_edges: int  # edges still unknown at the end: 0 when solved
    merges: int  # Union-Find unions that joined two components
    finds: int  # Union-Find find operations
    enqueued: int  # worklist entries added, including the initial V
    processed: int  # worklist entries removed
    components: int  # components of connected edges at the end: 1 when solved


class UnionFind:
    """Disjoint sets of the integers 0 to count - 1, with path compression and union by size."""

    def __init__(self, count: int) -> None:
        self.parent = list(range(count))
        self.size = [1] * count
        self.components = count
        self.finds = 0

    def find(self, item: int) -> int:
        """Return the representative of item's set, and point every element on the way directly at it."""
        self.finds += 1
        root = item
        while self.parent[root] != root:
            root = self.parent[root]
        while item != root:
            following = self.parent[item]
            self.parent[item] = root
            item = following
        return root

    def union(self, first: int, second: int) -> int | None:
        """Merge the sets of first and second; return the new representative, or None if they were one set already."""
        first, second = self.find(first), self.find(second)
        if first == second:
            return None
        if self.size[first] < self.size[second]:
            first, second = second, first
        self.parent[second] = first
        self.size[first] += self.size[second]
        self.components -= 1
        return first

    def same(self, first: int, second: int) -> bool:
        return self.find(first) == self.find(second)

    def component_size(self, item: int) -> int:
        return self.size[self.find(item)]


class TraceGraph:
    """The grid graph of a board.

    Each non-obstruction tile is a vertex, numbered in reading order. Each
    pair of orthogonally adjacent vertices is one undirected edge, numbered
    once, by its upper or left tile; both tiles refer to that same number.
    There are no edges off the board, into obstructions or between diagonal
    neighbours.
    """

    def __init__(self, grid: Grid) -> None:
        self.rows, self.columns = len(grid), len(grid[0])
        self.cells: list[Cell] = []
        self.vertex_at: list[list[int | None]] = [[None] * self.columns for _ in range(self.rows)]
        for row, tiles in enumerate(grid):
            for column, tile in enumerate(tiles):
                if tile != OBSTRUCTION:
                    self.vertex_at[row][column] = len(self.cells)
                    self.cells.append((row, column))
        self.edge_vertices: list[tuple[int, int]] = []  # (upper or left vertex, lower or right vertex)
        self.incident: list[dict[Direction, int]] = []  # in the order of DIRECTIONS
        for vertex, (row, column) in enumerate(self.cells):
            edges: dict[Direction, int] = {}
            for direction in DIRECTIONS:
                neighbour = self.vertex_in(row + direction[0], column + direction[1])
                if neighbour is None:
                    continue
                if direction in (UP, LEFT):  # the neighbour comes first, so it numbered this edge already
                    edges[direction] = self.incident[neighbour][OPPOSITE[direction]]
                else:
                    edges[direction] = len(self.edge_vertices)
                    self.edge_vertices.append((vertex, neighbour))
            self.incident.append(edges)

    def vertex_in(self, row: int, column: int) -> int | None:
        """The vertex at (row, column), or None off the board or at an obstruction."""
        if 0 <= row < self.rows and 0 <= column < self.columns:
            return self.vertex_at[row][column]
        return None

    def edge_between(self, first: int, second: int) -> int | None:
        """The edge joining two vertices, or None if they are not orthogonal neighbours."""
        (row, column), (other_row, other_column) = self.cells[first], self.cells[second]
        return self.incident[first].get((other_row - row, other_column - column))

    def describe(self, edge: int) -> str:
        first, second = self.edge_vertices[edge]
        return f"between {where(self.cells[first])} and {where(self.cells[second])}"


class CircuitSolver:
    """The state of every edge of one board, with what the three rules need: connected and available
    counts per tile, Union-Find components of connected edges, and the two ends of each component.

    decide() is the only way an edge's state changes, and every decision schedules both of the edge's
    tiles on the worklist. Rules 1 and 2 are applied when a tile is taken from the worklist; rule 3 is
    applied by decide() itself, as soon as a merge makes a path's ends adjacent.
    """

    def __init__(self, graph: TraceGraph) -> None:
        self.graph = graph
        self.state = [UNKNOWN] * len(graph.edge_vertices)
        self.reason: list[str | None] = [None] * len(graph.edge_vertices)
        self.connected = [0] * len(graph.cells)
        self.available = [len(edges) for edges in graph.incident]
        self.components = UnionFind(len(graph.cells))
        # For a component's representative: its two ends, the only tiles with fewer than two connections.
        # A single tile is both ends of its own component.
        self.path_ends = [(vertex, vertex) for vertex in range(len(graph.cells))]
        self.closed = False
        self.worklist: deque[int] = deque()
        self.decisions = dict.fromkeys(REASONS, 0)
        self.merges = self.enqueued = self.processed = 0

    def decide(self, edge: int, state: int, reason: str) -> bool:
        """Make an unknown edge CONNECTED or FORBIDDEN, and return whether its state changed.

        Deciding an edge again with the same state changes nothing. Raises
        ContradictionError for the opposite state, and when the decision
        leaves a tile with more than two connections or fewer than two
        possible ones, or closes a circuit that leaves out other tiles.
        """
        current = self.state[edge]
        if current == state:
            return False
        if current != UNKNOWN:
            raise ContradictionError(
                f"the connection {self.graph.describe(edge)} would be {STATE_NAMES[state]} ({reason}), "
                f"but it is already {STATE_NAMES[current]} ({self.reason[edge]})"
            )
        self.state[edge] = state
        self.reason[edge] = reason
        self.decisions[reason] += 1
        first, second = self.graph.edge_vertices[edge]
        self.schedule(first)
        self.schedule(second)
        cause = f"once the connection {self.graph.describe(edge)} is {STATE_NAMES[state]} ({reason})"
        if state == CONNECTED:
            for vertex in (first, second):
                self.connected[vertex] += 1
                if self.connected[vertex] > 2:
                    raise ContradictionError(f"{where(self.graph.cells[vertex])}: more than two connections are required {cause}")
            self.join(edge)
        else:
            for vertex in (first, second):
                self.available[vertex] -= 1
                if self.available[vertex] < 2:
                    raise ContradictionError(f"{where(self.graph.cells[vertex])}: fewer than two connections remain possible {cause}")
        return True

    def join(self, edge: int) -> None:
        """Merge the components of a newly connected edge's tiles, or close the circuit if they are one already."""
        first, second = self.graph.edge_vertices[edge]
        first_root, second_root = self.components.find(first), self.components.find(second)
        if first_root == second_root:
            size = self.components.size[first_root]
            if size < len(self.graph.cells):
                raise ContradictionError(
                    f"the connection {self.graph.describe(edge)} closes a circuit of {size} traces, "
                    f"leaving {len(self.graph.cells) - size} outside it"
                )
            self.closed = True
            return
        # Both tiles had at most one connection before this edge, so each is an end of its own path.
        ends = (other_end(self.path_ends[first_root], first), other_end(self.path_ends[second_root], second))
        root = self.components.union(first_root, second_root)
        self.merges += 1
        self.path_ends[root] = ends
        self.forbid_premature_closure(root)

    def forbid_premature_closure(self, root: int) -> None:
        """Rule 3: forbid the edge between a path's two ends, unless the path already holds every tile."""
        first, second = self.path_ends[root]
        if first == second or self.components.size[root] == len(self.graph.cells):
            return
        edge = self.graph.edge_between(first, second)
        if edge is not None and self.state[edge] == UNKNOWN:
            self.decide(edge, FORBIDDEN, RULE_3)

    def schedule(self, vertex: int) -> None:
        self.worklist.append(vertex)
        self.enqueued += 1

    def apply_known_traces(self, grid: Grid) -> None:
        """Connect each known trace's two directions and forbid its others.

        Every forbidden edge is decided before any connection, so that rule 3,
        which runs as connections join paths, cannot forbid an edge that a
        known trace already rules out; each such edge is counted as decided by
        the trace.
        """
        known = []
        for vertex, (row, column) in enumerate(self.graph.cells):
            tile = grid[row][column]
            if tile not in CONNECTIONS:
                continue
            for direction in CONNECTIONS[tile]:
                if direction not in self.graph.incident[vertex]:
                    raise ContradictionError(
                        f"{where((row, column))}: {tile!r} connects {DIRECTION_NAMES[direction]} "
                        "off the board or into an obstruction"
                    )
            known.append((vertex, CONNECTIONS[tile]))
        for wanted in (FORBIDDEN, CONNECTED):
            for vertex, directions in known:
                for direction, edge in self.graph.incident[vertex].items():
                    if (direction in directions) == (wanted == CONNECTED):
                        self.decide(edge, wanted, KNOWN_TRACE)

    def start(self) -> None:
        """Check every tile's counts, and schedule every tile once, replacing anything scheduled so far."""
        for vertex, cell in enumerate(self.graph.cells):
            if self.available[vertex] < 2:
                raise ContradictionError(f"{where(cell)}: fewer than two connections remain possible")
        self.worklist = deque(range(len(self.graph.cells)))
        self.enqueued = len(self.graph.cells)
        self.processed = 0

    def process(self, vertex: int) -> bool:
        """Apply rules 1 and 2 at one tile; return whether any edge was decided."""
        unknown = [edge for edge in self.graph.incident[vertex].values() if self.state[edge] == UNKNOWN]
        if not unknown:
            return False
        if self.connected[vertex] == 2:
            for edge in unknown:
                self.decide(edge, FORBIDDEN, RULE_1)
            return True
        if self.available[vertex] == 2:
            for edge in unknown:
                self.decide(edge, CONNECTED, RULE_2)
            return True
        return False

    def propagate(self) -> None:
        """Process scheduled tiles until the worklist is empty."""
        while self.worklist:
            vertex = self.worklist.popleft()
            self.processed += 1
            self.process(vertex)

    def unknown_edges(self) -> list[int]:
        return [edge for edge, state in enumerate(self.state) if state == UNKNOWN]

    def edge_states(self) -> dict[tuple[Cell, Cell], int]:
        """Every edge's state, keyed by its two tiles, upper or left first."""
        cells = self.graph.cells
        return {(cells[first], cells[second]): self.state[edge] for edge, (first, second) in enumerate(self.graph.edge_vertices)}

    def board(self, grid: Grid) -> Grid:
        """A copy of grid with every tile's shape read from its connected edges; obstructions are copied."""
        board = [list(tiles) for tiles in grid]
        for vertex, (row, column) in enumerate(self.graph.cells):
            directions = frozenset(
                direction for direction, edge in self.graph.incident[vertex].items() if self.state[edge] == CONNECTED
            )
            if directions not in SHAPE_OF:
                raise ValueError(f"{where((row, column))}: {len(directions)} connections do not make a trace shape")
            board[row][column] = SHAPE_OF[directions]
        return board

    def statistics(self, damaged: int, repaired_locally: int) -> CircuitStatistics:
        return CircuitStatistics(
            damaged,
            repaired_locally,
            len(self.graph.cells),
            len(self.graph.edge_vertices),
            self.decisions[KNOWN_TRACE],
            self.decisions[RULE_1],
            self.decisions[RULE_2],
            self.decisions[RULE_3],
            self.state.count(UNKNOWN),
            self.merges,
            self.components.finds,
            self.enqueued,
            self.processed,
            self.components.components,
        )


def other_end(ends: tuple[int, int], vertex: int) -> int:
    """The end of a path other than vertex; for a single tile, the tile itself."""
    return ends[1] if ends[0] == vertex else ends[0]


def check_single_circuit(grid: Grid) -> None:
    """Raise ValueError unless every non-obstruction tile is a trace and the traces form one closed circuit.

    Independent of the solver: checks every connection, then follows the
    circuit from the first trace and counts the tiles it passes.
    """
    rows, columns = len(grid), len(grid[0])
    traces = [(row, column) for row in range(rows) for column in range(columns) if grid[row][column] != OBSTRUCTION]
    if not traces:
        raise ValueError("the board has no traces, so it has no circuit")
    for row, column in traces:
        if grid[row][column] not in CONNECTIONS:
            raise ValueError(f"{where((row, column))}: {grid[row][column]!r} is not a trace")
    for row, column in traces:
        tile = grid[row][column]
        for direction in CONNECTIONS[tile]:
            neighbour_row, neighbour_column = row + direction[0], column + direction[1]
            name = DIRECTION_NAMES[direction]
            if not (0 <= neighbour_row < rows and 0 <= neighbour_column < columns):
                raise ValueError(f"{where((row, column))}: {tile!r} connects {name} off the board")
            neighbour = grid[neighbour_row][neighbour_column]
            if neighbour == OBSTRUCTION:
                raise ValueError(f"{where((row, column))}: {tile!r} connects {name} into an obstruction")
            if OPPOSITE[direction] not in CONNECTIONS[neighbour]:
                raise ValueError(
                    f"{where((row, column))}: {tile!r} connects {name} to {neighbour!r}, which does not connect back"
                )
    # Every trace now has two reciprocal connections, so the traces form separate closed circuits.
    start = position = traces[0]
    heading = next(direction for direction in DIRECTIONS if direction in CONNECTIONS[grid[start[0]][start[1]]])
    length = 0
    while True:
        length += 1
        position = (position[0] + heading[0], position[1] + heading[1])
        if position == start:
            break
        if length > len(traces):
            raise ValueError("following the circuit does not return to its start")
        arrived_from = OPPOSITE[heading]
        heading = next(direction for direction in CONNECTIONS[grid[position[0]][position[1]]] if direction != arrived_from)
    if length != len(traces):
        raise ValueError(f"the circuit through {where(start)} has {length} traces, but the board has {len(traces)}")


def validate_repair(original: Grid, repaired: Grid) -> None:
    """Raise ValueError unless repaired keeps every original trace and obstruction and is one closed circuit."""
    for row, (before, after) in enumerate(zip(original, repaired, strict=True)):
        for column, (old, new) in enumerate(zip(before, after, strict=True)):
            if old != "." and old != new:
                raise ValueError(f"{where((row, column))}: the original {old!r} became {new!r}")
    check_single_circuit(repaired)


def repair_circuit(grid: Grid) -> tuple[Grid, CircuitStatistics]:
    """Return the board repaired into one closed circuit, and counts from the repair; grid is not changed.

    Part 1's local repair runs first, then the three rules decide the edges.
    Raises ContradictionError when the rules show that no single circuit is
    possible, and PropagationStalled when they cannot decide every edge. The
    repaired board is checked with validate_repair before it is returned.
    """
    local, local_statistics = repair_grid(grid)
    graph = TraceGraph(local)
    if not graph.cells:
        raise ContradictionError("the board has no traces, so it has no circuit")
    solver = CircuitSolver(graph)
    solver.apply_known_traces(local)
    solver.start()
    solver.propagate()
    statistics = solver.statistics(local_statistics.damaged, local_statistics.repaired)
    unknown = solver.unknown_edges()
    if unknown:
        unresolved = [cell for vertex, cell in enumerate(graph.cells) if solver.connected[vertex] < 2]
        raise PropagationStalled(
            f"the agreed rules cannot decide {len(unknown)} of {len(graph.edge_vertices)} connections; "
            f"{len(unresolved)} tiles have fewer than two connections, the first at {where(unresolved[0])}, "
            f"and the decided connections form {solver.components.components} separate pieces. "
            "This does not show that the board has no circuit",
            solver,
            statistics,
        )
    repaired = solver.board(local)
    validate_repair(grid, repaired)
    return repaired, statistics


def solve(text: str) -> int:
    """Parse the board, repair it into one closed circuit, and return its printing time."""
    repaired, _ = repair_circuit(parse_grid(text))
    return printing_time(repaired)


def main() -> int:
    """Solve for input.txt, print the printing time, and return an exit code: 1 for an error, 2 for a stall."""
    try:
        total = solve(INPUT_PATH.read_text(encoding="utf-8"))
    except PropagationStalled as stall:
        print(f"Stalled: {stall}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
