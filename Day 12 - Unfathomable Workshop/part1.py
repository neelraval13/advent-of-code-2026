"""Advent of Code 2026, Day 12: Unfathomable Workshop (Part 1).

The workshop is a maze of rooms inside rooms. It is far too large to build,
so this never does. Instead, it keeps one small weighted graph for each type
of room: which doorways are connected, and in how many steps. The graph of a
room at one depth is put together from the graphs of its rooms at the depth
below, and then simplified without changing any distance that matters. The
answer is the shortest way across the final graph.

Depth 0 is a room's mundane floor plan, and each further depth replaces its
blueprint's letters with rooms of the depth below. The puzzle starts with T
already deployed once, so after its eight expansions T has depth 9.
"""

import argparse
import io
import re
import sys
import time
from collections import deque
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from heapq import heapify, heappop, heappush
from itertools import groupby
from math import inf
from pathlib import Path
from typing import NamedTuple

INPUT_PATH = Path(__file__).resolve().parent / "input.txt"
ROOT = "T"
EXPANSIONS = 8

HEADER_PATTERN = re.compile(r'Room "(\S)":')

Cell = tuple[int, int]  # row and column, counted from the room's top left corner
Graph = dict[Cell, dict[Cell, int]]  # each cell's neighbours, with the number of steps to each


class Room(NamedTuple):
    blueprint: tuple[str, ...]  # the recursive grid: which room to deploy where
    floor_plan: tuple[str, ...]  # the mundane grid: walls (#) and floors (.)


class Limits(NamedTuple):
    """The most that all graphs held at once may have together, which also limits each single graph.

    These are the finished graphs of one depth and of the depth below, and
    the graph that is put together next, counted before it is simplified.
    """

    vertices: int = 1_000_000
    edges: int = 2_000_000


class GraphLimitExceeded(RuntimeError):
    """The search was stopped because it needed larger graphs than allowed; there is no answer."""


class Level(NamedTuple):
    """What it took to find the graphs of one depth. Sizes are numbers of vertices and edges."""

    depth: int
    rooms: int
    child: tuple[int, int]  # the largest graph of the depth below; zeros at depth 0
    before: tuple[int, int]  # the largest graph of this depth before simplification
    after: tuple[int, int]  # the largest graph of this depth after simplification
    held: tuple[int, int]  # the most held at once, which is what the limits apply to
    contracted: int  # vertices replaced by an edge, in all graphs of this depth
    pruned: int  # vertices removed as dead ends or with their component, in all graphs of this depth
    seconds: float


def parse_rooms(text: str) -> dict[str, Room]:
    """Parse the room definitions, checking that every room can be deployed inside any other.

    Raises ValueError for a malformed definition, grids that are not square
    or not all of one size, a wall without exactly one doorway, an undefined
    room, or a missing room T.
    """
    lines = ((number, line.strip()) for number, line in enumerate(io.StringIO(text, newline=None), start=1))
    blocks = [list(block) for filled, block in groupby(lines, key=lambda line: bool(line[1])) if filled]
    rooms: dict[str, Room] = {}
    for start in range(0, len(blocks), 3):
        (number, line), *rest = blocks[start]
        header = HEADER_PATTERN.fullmatch(line)
        if header is None:
            raise ValueError(f"line {number}: expected a header such as 'Room \"T\":', not {line!r}")
        if rest:
            raise ValueError(f"line {rest[0][0]}: expected a blank line after the header")
        name = header[1]
        if name in rooms:
            raise ValueError(f"line {number}: room {name!r} is defined twice")
        grids = []
        for index, kind in enumerate(("recursive", "mundane"), start=start + 1):
            if index == len(blocks) or HEADER_PATTERN.fullmatch(blocks[index][0][1]):
                raise ValueError(f"line {number}: room {name!r} has no {kind} blueprint")
            grid = blocks[index]
            for row_number, row in grid:
                if len(row) != len(grid):
                    raise ValueError(f"line {row_number}: the {kind} blueprint of room {name!r} is not square")
            grids.append(tuple(row for _, row in grid))
        rooms[name] = Room(*grids)
    if ROOT not in rooms:
        raise ValueError(f"room {ROOT!r} is not defined")
    for name, room in rooms.items():
        check_room(name, room, rooms)
    return rooms


def check_room(name: str, room: Room, rooms: Mapping[str, Room]) -> None:
    """Raise ValueError unless the room fits together with all the others."""
    root = rooms[ROOT]
    if len(room.blueprint) != len(root.blueprint) or len(room.floor_plan) != len(root.floor_plan):
        raise ValueError(f"the blueprints of room {name!r} do not have the same size as those of room {ROOT!r}")
    for other in "".join(room.blueprint):
        if other not in rooms:
            raise ValueError(f"room {name!r} refers to room {other!r}, which is not defined")
    for cell in "".join(room.floor_plan):
        if cell not in "#.":
            raise ValueError(f"room {name!r} has {cell!r} in its mundane blueprint")
    columns = ["".join(column) for column in zip(*room.floor_plan)]
    walls = {"top": room.floor_plan[0], "bottom": room.floor_plan[-1], "left": columns[0], "right": columns[-1]}
    for side, wall in walls.items():
        if wall.count(".") != 1:
            raise ValueError(f"room {name!r} has {wall.count('.')} doorways in its {side} wall instead of one")


def build_mundane_graph(floor_plan: Sequence[str]) -> Graph:
    """Return the graph of every walkable cell, one step from each walkable cell next to it."""
    floor = [(row, col) for row, cells in enumerate(floor_plan) for col, cell in enumerate(cells) if cell == "."]
    graph: Graph = {cell: {} for cell in floor}
    for row, col in floor:
        for neighbour in ((row - 1, col), (row, col - 1), (row, col + 1), (row + 1, col)):
            if neighbour in graph:
                graph[row, col][neighbour] = 1
    return graph


def outward_moves(cell: Cell, width: int) -> int:
    """Return in how many directions one step leaves the room: none inside it, one at a wall, two at a corner."""
    row, col = cell
    last = width - 1
    return (row == 0) + (row == last) + (col == 0) + (col == last)


def simplify_inside(graph: Graph, width: int) -> tuple[int, int]:
    """Remove every vertex inside the room that has fewer than three neighbours.

    A dead end is dropped, and a vertex between two others is replaced by
    an edge as long as the way through it. The distances between the
    remaining vertices stay the same. Returns how many were replaced and
    how many were dropped. Cells at the outer walls are kept, because other
    rooms may be connected to them.
    """

    def removable(cell: Cell) -> bool:
        return len(graph[cell]) <= 2 and not outward_moves(cell, width)

    contracted = dropped = 0
    queue = deque(filter(removable, graph))
    while queue:
        cell = queue.popleft()
        if cell not in graph:  # queued more than once
            continue
        neighbours = graph.pop(cell)
        for neighbour in neighbours:
            del graph[neighbour][cell]
        if len(neighbours) == 2:
            first, second = neighbours
            through = sum(neighbours.values())
            graph[first][second] = graph[second][first] = min(through, graph[first].get(second, through))
            contracted += 1
        else:
            dropped += 1
        queue.extend(filter(removable, neighbours))  # removing a vertex can only lower the degree of its neighbours
    return contracted, dropped


def prune_components(graph: Graph, width: int) -> int:
    """Remove every connected component that a shortest route can never pass through; return how many vertices went.

    Passing through takes one step into the component and another one out.
    If only one step connects it to the outside, the route would return to
    where it came from. A single corner cell allows two, so it is kept.
    """
    removed = 0
    unseen = set(graph)
    while unseen:
        component = [unseen.pop()]
        for cell in component:  # grows while it is read
            found = unseen.intersection(graph[cell])
            unseen -= found
            component.extend(found)
        if sum(outward_moves(cell, width) for cell in component) <= 1:
            for cell in component:
                del graph[cell]
            removed += len(component)
    return removed


def simplify(graph: Graph, width: int) -> tuple[int, int]:
    """Simplify the graph of a whole room in place; return how many vertices were contracted and how many pruned."""
    contracted, dropped = simplify_inside(graph, width)
    return contracted, dropped + prune_components(graph, width)


def facing_doorways(blueprint: Sequence[str], children: Mapping[str, Graph], child_width: int) -> Iterator[tuple[Cell, Cell]]:
    """Yield every pair of cells that are next to each other but belong to different rooms of the blueprint."""
    last = child_width - 1
    used = {name: children[name] for name in set().union(*blueprint)}
    right = {name: {row for row, col in graph if col == last} for name, graph in used.items()}
    left = {name: {row for row, col in graph if col == 0} for name, graph in used.items()}
    bottom = {name: {col for row, col in graph if row == last} for name, graph in used.items()}
    top = {name: {col for row, col in graph if row == 0} for name, graph in used.items()}
    for i, names in enumerate(blueprint):
        for j, name in enumerate(names):
            first_row, first_col = i * child_width, j * child_width
            if j + 1 < len(names):
                for row in right[name] & left[names[j + 1]]:
                    yield (first_row + row, first_col + last), (first_row + row, first_col + child_width)
            if i + 1 < len(blueprint):
                for col in bottom[name] & top[blueprint[i + 1][j]]:
                    yield (first_row + last, first_col + col), (first_row + child_width, first_col + col)


def graph_size(graph: Graph) -> tuple[int, int]:
    """Return the numbers of vertices and edges."""
    return len(graph), sum(map(len, graph.values())) // 2


def largest(sizes: Iterable[tuple[int, int]]) -> tuple[int, int]:
    """Return the most vertices and the most edges among these sizes, or zeros if there are none."""
    vertices, edges = zip((0, 0), *sizes)
    return max(vertices), max(edges)


def composed_size(blueprint: Sequence[str], children: Mapping[str, Graph], child_width: int) -> tuple[int, int]:
    """Return the exact size of the graph that compose_room_graph would build, without building it."""
    sizes = {name: graph_size(children[name]) for name in set().union(*blueprint)}
    placed = [sizes[name] for names in blueprint for name in names]
    joined = sum(1 for _ in facing_doorways(blueprint, children, child_width))
    return sum(vertices for vertices, _ in placed), sum(edges for _, edges in placed) + joined


def compose_room_graph(blueprint: Sequence[str], children: Mapping[str, Graph], child_width: int) -> Graph:
    """Copy each child's graph to its place in the blueprint, and join facing doorways with edges of one step."""
    graph: Graph = {}
    for i, names in enumerate(blueprint):
        for j, name in enumerate(names):
            first_row, first_col = i * child_width, j * child_width
            moved = {(row, col): (first_row + row, first_col + col) for row, col in children[name]}
            for cell, neighbours in children[name].items():
                graph[moved[cell]] = {moved[neighbour]: steps for neighbour, steps in neighbours.items()}
    for one, other in facing_doorways(blueprint, children, child_width):
        graph[one][other] = graph[other][one] = 1
    return graph


def build_room_graph(
    rooms: Mapping[str, Room],
    name: str,
    depth: int,
    limits: Limits = Limits(),
    observe: Callable[[Level], None] | None = None,
) -> tuple[Graph, int]:
    """Return the simplified graph of a room at the given depth, and the room's width in cells.

    Works from depth 0 upwards, and finds each graph that is needed once
    per depth. Raises GraphLimitExceeded before building a graph that would
    exceed the limits. After each depth, observe is told what it took.
    """
    needed = [{name}]  # the rooms needed at the final depth, at the one below it, and so on
    for _ in range(depth):
        needed.append({child for parent in needed[-1] for names in rooms[parent].blueprint for child in names})
    graphs: dict[str, Graph] = {}
    width = len(rooms[name].floor_plan)
    for level, names in enumerate(reversed(needed)):
        started = time.perf_counter()
        children, child_width, graphs = graphs, width, {}
        if level > 0:
            width = child_width * len(rooms[name].blueprint)
        finished = [graph_size(child) for child in children.values()]  # everything held before the next graph
        sizes, totals, contracted, pruned = [], [], 0, 0
        for current in sorted(names):
            if level == 0:
                graph = build_mundane_graph(rooms[current].floor_plan)
                size = graph_size(graph)
            else:
                size = composed_size(rooms[current].blueprint, children, child_width)
            vertices, edges = map(sum, zip(size, *finished))
            if vertices > limits.vertices or edges > limits.edges:
                raise GraphLimitExceeded(
                    f"depth {level} needs {vertices:,} vertices and {edges:,} edges at once, "
                    f"but the limits are {limits.vertices:,} and {limits.edges:,}"
                )
            if level > 0:
                graph = compose_room_graph(rooms[current].blueprint, children, child_width)
            replaced, dropped = simplify(graph, width)
            contracted, pruned = contracted + replaced, pruned + dropped
            graphs[current] = graph
            sizes.append(size)
            totals.append((vertices, edges))
            finished.append(graph_size(graph))
        if observe is not None:
            child, after = largest(map(graph_size, children.values())), largest(map(graph_size, graphs.values()))
            seconds = time.perf_counter() - started
            observe(Level(level, len(names), child, largest(sizes), after, largest(totals), contracted, pruned, seconds))
    return graphs[name], width


def build_workshop_graph(
    rooms: Mapping[str, Room],
    expansions: int = EXPANSIONS,
    limits: Limits = Limits(),
    observe: Callable[[Level], None] | None = None,
) -> tuple[Graph, int]:
    """Return the graph and the width of the workshop after the given number of expansions.

    Even without any expansion, T has already been deployed once, so its
    depth is one more than the number of expansions.
    """
    if expansions < 0:
        raise ValueError("the number of expansions cannot be negative")
    return build_room_graph(rooms, ROOT, expansions + 1, limits, observe)


def shortest_crossing(graph: Graph, width: int) -> int | None:
    """Return the fewest steps from any cell in the first column to any in the last, or None without a route."""
    distances = {cell: 0 for cell in graph if cell[1] == 0}
    queue = [(0, cell) for cell in distances]
    heapify(queue)
    while queue:
        distance, cell = heappop(queue)
        if distance > distances[cell]:  # a shorter way to this cell was found after it was queued
            continue
        if cell[1] == width - 1:
            return distance
        for neighbour, steps in graph[cell].items():
            if distance + steps < distances.get(neighbour, inf):
                distances[neighbour] = distance + steps
                heappush(queue, (distance + steps, neighbour))
    return None


def solve(text: str, expansions: int = EXPANSIONS) -> int | None:
    """Return the fewest steps across the workshop from left to right, or None if there is no route."""
    return shortest_crossing(*build_workshop_graph(parse_rooms(text), expansions))


def report(level: Level) -> None:
    """Print what one depth took on stderr: only totals and sizes, never room names or distances."""
    print(
        f"depth {level.depth}: {level.rooms:,} room types in {level.seconds:.3f} s, "
        f"{level.contracted:,} vertices contracted, {level.pruned:,} pruned; vertices/edges of the largest "
        f"child {level.child[0]:,}/{level.child[1]:,}, composed {level.before[0]:,}/{level.before[1]:,}, "
        f"simplified {level.after[0]:,}/{level.after[1]:,}, all at once {level.held[0]:,}/{level.held[1]:,}",
        file=sys.stderr,
    )


def main() -> int:
    """Solve input.txt, or the file named on the command line, print the answer, and return an exit code."""
    parser = argparse.ArgumentParser(prog="part1.py", description="Find the shortest way across the workshop.", exit_on_error=False)
    parser.add_argument("input", nargs="?", type=Path, default=INPUT_PATH, help="room definitions (default: input.txt next to this script)")
    parser.add_argument("--diagnostics", action="store_true", help="report the graph sizes at each depth on stderr")
    for option, default in (("--max-vertices", Limits().vertices), ("--max-edges", Limits().edges)):
        parser.add_argument(option, type=int, metavar="N", default=default, help="stop without an answer if more are needed at once (default: %(default)s)")
    try:
        options, unknown = parser.parse_known_args()
        if unknown:
            raise ValueError(f"unexpected argument {unknown[0]!r}")
        rooms = parse_rooms(options.input.read_text(encoding="utf-8"))
        limits = Limits(options.max_vertices, options.max_edges)
        answer = shortest_crossing(*build_workshop_graph(rooms, EXPANSIONS, limits, report if options.diagnostics else None))
    except (argparse.ArgumentError, OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except GraphLimitExceeded as limit:
        print(f"Stopped without an answer: {limit}", file=sys.stderr)
        return 2
    if answer is None:
        print("Error: there is no route from the left edge to the right edge", file=sys.stderr)
        return 1
    print(answer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
