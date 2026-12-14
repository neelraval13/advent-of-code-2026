"""Synthetic performance benchmark for Day 12, Part 1.

Uses only the official example and generated rooms; it never reads
input.txt. Distances are checked before anything is timed, against the
known answers or another way of solving the same maze. Times are the
fastest of at least five runs (three for runs longer than a second), with
garbage collection left on. Peak memory is measured with tracemalloc in
separate runs, so tracing does not slow down the timed ones. Work that
would exceed a fixed bound is reported as skipped or stopped, never
estimated. Run from the repository root:

    python3 "Day 12 - Unfathomable Workshop/benchmark_part1.py"
"""

import random
import time
import tracemalloc
from collections import Counter, deque
from collections.abc import Callable
from unittest.mock import patch

import part1
import test_part1 as reference
from part1 import GraphLimitExceeded, Limits, Room

DISTANCES = reference.OFFICIAL_DISTANCES | reference.DERIVED_DISTANCES
MAX_BUILT_CELLS = 10_000_000  # larger mazes are not built
MAX_WALKED_EXPANSIONS = 5  # the cell-by-cell walk is skipped above this
MAX_REPEATED_GRAPHS = 500_000  # the version without memoization is skipped above this
STRESS_LIMITS = Limits(100_000, 400_000)
ABLATION_LIMITS = Limits(200_000, 800_000)
VARIANT_LIMITS = Limits(20_000, 80_000)
VARIANTS = 100
CHANGED_LETTERS = (0, 1, 2, 5, 10, 25)  # of the 100 letters in the official blueprints
WINDING_SIZES = (5, 15, 45, 135)


def best_time(run: Callable[[], object]) -> float:
    """Seconds for the fastest run."""
    seconds: list[float] = []
    while len(seconds) < 5 or (sum(seconds) < 0.5 and len(seconds) < 2_000):
        start = time.perf_counter()
        run()
        seconds.append(time.perf_counter() - start)
        if len(seconds) == 3 and min(seconds) > 1:
            break
    return min(seconds)


def peak_memory(run: Callable[[], object]) -> int:
    tracemalloc.start()
    try:
        run()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def milliseconds(seconds: float) -> str:
    return f"{seconds * 1e3:,.3f}" if seconds < 0.01 else f"{seconds * 1e3:,.1f}"


def size_text(bytes_used: int) -> str:
    return f"{bytes_used / 1e6:,.1f} MB" if bytes_used >= 1e6 else f"{bytes_used / 1e3:,.1f} kB"


def times(ratio: float) -> str:
    return f"{ratio:,.1f}×" if ratio < 100 else f"{ratio:,.0f}×"


def pair(size: tuple[int, int]) -> str:
    return f"{size[0]:,} / {size[1]:,}"


def table(title: str, header: list[str], rows) -> None:
    print(f"\n{title}\n")
    print("| " + " | ".join(header) + " |")
    print("| --- |" + " ---: |" * (len(header) - 1))
    for row in rows:
        print("| " + " | ".join(row) + " |", flush=True)


def levels_of(rooms: dict[str, Room], expansions: int, limits: Limits = Limits()) -> tuple[list[part1.Level], GraphLimitExceeded | None]:
    """Return what each depth took, and the reason if a limit stopped it early."""
    levels: list[part1.Level] = []
    try:
        part1.build_workshop_graph(rooms, expansions, limits, levels.append)
    except GraphLimitExceeded as stopped:
        return levels, stopped
    return levels, None


def official_rows(rooms: dict[str, Room]):
    for expansions in range(9):
        graph, width = part1.build_workshop_graph(rooms, expansions)
        distance = part1.shortest_crossing(graph, width)
        require(distance == DISTANCES[expansions], "official distance")
        levels, _ = levels_of(rooms, expansions)
        build = best_time(lambda: part1.build_workshop_graph(rooms, expansions))
        search = best_time(lambda: part1.shortest_crossing(graph, width))
        memory = peak_memory(lambda: part1.shortest_crossing(*part1.build_workshop_graph(rooms, expansions)))
        yield [str(expansions), f"{width:,}", f"{width**2:,}", str(sum(level.rooms for level in levels)),
               pair(part1.largest(level.before for level in levels)), pair(part1.largest(level.after for level in levels)), pair(part1.graph_size(graph)),
               f"{distance:,}", milliseconds(build), milliseconds(search), size_text(memory)]


def reduce_inside(graph: part1.Graph, width: int, degrees: tuple[int, ...]) -> tuple[int, int]:
    """Like simplify_inside, but remove only vertices with these numbers of neighbours."""

    def removable(cell: part1.Cell) -> bool:
        return len(graph[cell]) in degrees and not part1.outward_moves(cell, width)

    removed, queue = 0, deque(filter(removable, graph))
    while queue:
        cell = queue.popleft()
        if cell not in graph or not removable(cell):  # with gaps in degrees, a vertex can stop being removable
            continue
        neighbours = graph.pop(cell)
        for neighbour in neighbours:
            del graph[neighbour][cell]
        if len(neighbours) == 2:
            first, second = neighbours
            through = sum(neighbours.values())
            graph[first][second] = graph[second][first] = min(through, graph[first].get(second, through))
        removed += 1
        queue.extend(filter(removable, neighbours))
    return removed, 0


def stage_rows(rooms: dict[str, Room]):
    """Simplify step by step, checking the distances between the remaining wall cells after each one."""
    children = {name: part1.build_mundane_graph(room.floor_plan) for name, room in rooms.items()}
    width = len(rooms["T"].floor_plan)
    for depth in (0, 1):
        graphs = children if depth == 0 else {name: part1.compose_room_graph(room.blueprint, children, width) for name, room in rooms.items()}
        outer = width if depth == 0 else width * len(rooms["T"].blueprint)
        for name, graph in graphs.items():
            walls = [cell for cell in graph if part1.outward_moves(cell, outer)]
            before = {cell: reference.graph_distances(graph, cell) for cell in walls}
            graph = {cell: dict(neighbours) for cell, neighbours in graph.items()}
            sizes = [part1.graph_size(graph)]
            for step in (lambda: reduce_inside(graph, outer, (0, 1)), lambda: reduce_inside(graph, outer, (0, 1, 2)), lambda: part1.prune_components(graph, outer)):
                step()
                sizes.append(part1.graph_size(graph))
                for cell in set(walls) & set(graph):
                    after = reference.graph_distances(graph, cell)
                    require(all(after.get(other) == before[cell].get(other) for other in walls if other in graph), "distance changed")
            kept = sum(cell in graph for cell in walls)
            yield [f"`{name}`", str(depth), *map(pair, sizes), f"{kept} of {len(walls)}"]


def approach_rows(rooms: dict[str, Room]):
    """Building the whole maze, walking through it cell by cell, and the solver."""
    for expansions in range(9):
        cells = (len(rooms["T"].floor_plan) * len(rooms["T"].blueprint) ** (expansions + 1)) ** 2
        row = [str(expansions), f"{cells:,}"]

        def build() -> int | None:
            return reference.maze_crossing(reference.build_maze(rooms, "T", expansions + 1, MAX_BUILT_CELLS))

        if cells <= MAX_BUILT_CELLS:
            require(build() == DISTANCES[expansions], "built maze")
            row += [milliseconds(best_time(build)), size_text(peak_memory(build))]
        else:
            row += ["skipped"] * 2

        def walk() -> tuple[int | None, int]:
            return reference.walk_crossing(rooms, expansions)

        if expansions <= MAX_WALKED_EXPANSIONS:
            distance, visited = walk()
            require(distance == DISTANCES[expansions], "walk")
            row += [f"{visited:,}", milliseconds(best_time(walk)), size_text(peak_memory(walk))]
        else:
            row += ["skipped"] * 3

        def solve() -> int | None:
            return part1.shortest_crossing(*part1.build_workshop_graph(rooms, expansions))

        require(solve() == DISTANCES[expansions], "solver")
        yield [*row, milliseconds(best_time(solve)), size_text(peak_memory(solve))]


def build_repeatedly(rooms: dict[str, Room], name: str, depth: int, counter: Counter) -> tuple[part1.Graph, int]:
    """Build the graph of a room top-down, without remembering anything: a new graph for every room in the maze."""
    counter["graphs"] += 1
    if depth == 0:
        graph, width = part1.build_mundane_graph(rooms[name].floor_plan), len(rooms[name].floor_plan)
    else:
        blueprint = rooms[name].blueprint
        built = [build_repeatedly(rooms, child, depth - 1, counter) for names in blueprint for child in names]
        child_width = built[0][1]
        children = dict(zip("".join(blueprint), (graph for graph, _ in built)))
        graph, width = part1.compose_room_graph(blueprint, children, child_width), child_width * len(blueprint)
    part1.simplify(graph, width)
    return graph, width


def reuse_rows(rooms: dict[str, Room]):
    for expansions in range(9):
        depth, per_room = expansions + 1, len(rooms["T"].blueprint) ** 2
        instances = sum(per_room**level for level in range(depth + 1))
        levels, _ = levels_of(rooms, expansions)
        built = sum(level.rooms for level in levels)
        once = best_time(lambda: part1.build_workshop_graph(rooms, expansions))
        if instances <= MAX_REPEATED_GRAPHS:
            counter: Counter = Counter()
            graph, width = build_repeatedly(rooms, "T", depth, counter)
            require(counter["graphs"] == instances and part1.shortest_crossing(graph, width) == DISTANCES[expansions], "without memoization")
            repeated = best_time(lambda: build_repeatedly(rooms, "T", depth, Counter()))
            cells = [milliseconds(repeated), times(repeated / once)]
        else:
            cells = ["skipped"] * 2
        yield [str(expansions), f"{instances:,}", str(built), times(instances / built), milliseconds(once), *cells]


def winding_plan(size: int, generator: random.Random) -> tuple[str, ...]:
    """Return a floor plan with a random maze without loops from the left doorway to the right one.

    Every second cell is a floor, and passages between them are opened at
    random until all are connected, so most of the maze is dead ends. The
    other two doorways lead nowhere.
    """
    middle = size // 2 if size // 2 % 2 else size // 2 + 1
    blocked = {(1, middle), (size - 2, middle)}
    floor, stack = {(middle, 1)}, [(middle, 1)]
    while stack:
        row, col = stack[-1]
        around = [(row + 2 * down, col + 2 * right, row + down, col + right) for down, right in ((0, 1), (1, 0), (0, -1), (-1, 0))]
        around = [step for step in around if 0 < step[0] < size - 1 and 0 < step[1] < size - 1 and step[:2] not in floor and step[:2] not in blocked]
        if around:
            r, c, r_between, c_between = generator.choice(around)
            floor |= {(r, c), (r_between, c_between)}
            stack.append((r, c))
        else:
            stack.pop()
    floor |= {(middle, 0), (middle, size - 1), (0, middle), (size - 1, middle)}
    return tuple("".join(".#"[(row, col) not in floor] for col in range(size)) for row in range(size))


def winding_rows():
    """T is a maze that repeats itself from left to right in its first row; room x is another one, and is closed."""
    for size in WINDING_SIZES:
        generator = random.Random(size)
        plan = winding_plan(size, generator) if size > 5 else reference.pipe_plan(["WE"])
        closed = tuple("".join(cell if {0, size - 1} & {row, col} else "#" for col, cell in enumerate(cells)) for row, cells in enumerate(plan))
        rooms = {"T": Room(("TTT", "xxx", "xxx"), plan), "x": Room(("xxx",) * 3, closed)}
        part1.parse_rooms(reference.definitions(rooms))  # checks that the rooms are valid
        within = reference.maze_crossing(plan)
        for expansions in (0, 8):
            copies = 3 ** (expansions + 1)
            graph, width = part1.build_workshop_graph(rooms, expansions)
            distance = part1.shortest_crossing(graph, width)
            require(distance == copies * within + copies - 1, "winding corridor")
            levels, _ = levels_of(rooms, expansions)
            yield [f"{size} × {size}", str(expansions), f"{width**2:,}", pair(levels[0].before), pair(part1.largest(level.before for level in levels[1:])),
                   pair(part1.graph_size(graph)), f"{distance:,}", milliseconds(best_time(lambda: part1.build_workshop_graph(rooms, expansions)))]


STRESS_WORKLOADS = (  # name, side of the blueprint, floor plan, and steps from left to right within one room
    ("Parallel corridors", 3, reference.pipe_plan(["WE"]), 4),
    ("Crossroads", 3, reference.pipe_plan(["NS", "WE"]), 4),
    ("Loops with four exits", 3, ("##.##", "#...#", "..#..", "#...#", "##.##"), 6),
    ("Open floor", 2, (".",), 0),
)


def stress_rows(stops: list[str]):
    """Rooms that keep many vertices, one depth at a time, until the limit stops them."""
    for name, side, plan, within in STRESS_WORKLOADS:
        rooms = {"T": Room(("T" * side,) * side, plan)}
        levels, stopped = levels_of(rooms, 12, STRESS_LIMITS)
        stops.append(f"{name}: {stopped}")
        for level, previous in zip(levels[1:], levels):
            expansions, copies = level.depth - 1, side**level.depth
            graph, width = part1.build_workshop_graph(rooms, expansions, STRESS_LIMITS)
            distance = part1.shortest_crossing(graph, width)
            require(distance == copies * within + copies - 1, name)
            if width**2 <= reference.MAX_CELLS:
                require(distance == reference.maze_crossing(reference.build_maze(rooms, "T", level.depth)), name)
            seconds = min(levels_of(rooms, expansions, STRESS_LIMITS)[0][-1].seconds for _ in range(5))
            memory = peak_memory(lambda: part1.build_workshop_graph(rooms, expansions, STRESS_LIMITS))
            yield [name, str(level.depth), f"{width**2:,}", pair(level.before), pair(level.after), f"{level.after[0] / previous.after[0]:,.2f}×",
                   milliseconds(seconds), f"{seconds / level.before[0] * 1e6:,.2f}", size_text(memory)]


def change_letters(rooms: dict[str, Room], count: int, generator: random.Random) -> dict[str, Room]:
    """Return the rooms with this many letters of their recursive blueprints replaced by others."""
    letters = {name: list("".join(room.blueprint)) for name, room in rooms.items()}
    places = [(name, index) for name in rooms for index in range(len(letters[name]))]
    for name, index in generator.sample(places, count):
        letters[name][index] = generator.choice([other for other in rooms if other != letters[name][index]])
    side = len(rooms["T"].blueprint)
    return {name: Room(reference.grid(side, letters[name]), room.floor_plan) for name, room in rooms.items()}


def variant_rows(rooms: dict[str, Room]):
    """Solve variants of the official example, to see how much it depends on its exact blueprints."""
    for count in CHANGED_LETTERS:
        sizes, routes = [], 0
        for index in range(VARIANTS):
            variant = change_letters(rooms, count, random.Random(f"{count} {index}"))
            small = part1.shortest_crossing(*part1.build_workshop_graph(variant, 1))
            require(small == reference.maze_crossing(reference.build_maze(variant, "T", 2)), "variant")
            levels, stopped = levels_of(variant, 8, VARIANT_LIMITS)
            if not stopped:
                sizes.append(max(level.before[0] for level in levels))
                routes += part1.shortest_crossing(*part1.build_workshop_graph(variant, 8)) is not None
        sizes.sort()
        middle, largest = (f"{sizes[len(sizes) // 2]:,}", f"{sizes[-1]:,}") if sizes else ("–", "–")
        yield [str(count), str(VARIANTS), str(len(sizes)), str(routes), str(VARIANTS - len(sizes)), middle, largest]


def prune_only(graph: part1.Graph, width: int) -> tuple[int, int]:
    return 0, part1.prune_components(graph, width)


ABLATIONS = {
    "All simplifications": part1.simplify,
    "Without contracting degree two": lambda graph, width: (reduce_inside(graph, width, (0, 1))[0], part1.prune_components(graph, width)),
    "Without pruning dead ends": lambda graph, width: (reduce_inside(graph, width, (2,))[0], part1.prune_components(graph, width)),
    "Without pruning components": lambda graph, width: part1.simplify_inside(graph, width),
    "Only pruning components": prune_only,
    "No simplification": lambda graph, width: (0, 0),
}


def ablation_rows(rooms: dict[str, Room]):
    for name, simplify in ABLATIONS.items():
        with patch.object(part1, "simplify", simplify):
            levels, stopped = levels_of(rooms, 8, ABLATION_LIMITS)
            deepest = len(levels) - 2  # level 0 is mundane, and level 1 is already the maze without expansions
            for expansions in range(deepest + 1):
                require(part1.shortest_crossing(*part1.build_workshop_graph(rooms, expansions, ABLATION_LIMITS)) == DISTANCES[expansions], name)
            row = [name]
            for expansions in (1, 2, 8):
                if expansions <= deepest:
                    size = part1.largest(level.before for level in levels_of(rooms, expansions, ABLATION_LIMITS)[0])
                    row += [f"{size[0]:,}", milliseconds(best_time(lambda: part1.build_workshop_graph(rooms, expansions, ABLATION_LIMITS)))]
                else:
                    row += ["stopped"] * 2
            yield [*row, str(deepest)]


def cost_rows():
    """Split the time between the steps by timing each function; the fastest of several runs, by total time."""
    crossroads = {"T": Room(("TTT",) * 3, reference.pipe_plan(["NS", "WE"]))}
    steps = ("parse_rooms", "composed_size", "compose_room_graph", "simplify_inside", "prune_components", "shortest_crossing")
    for name, text, expansions, repeats in (
        ("Official example", reference.OFFICIAL_EXAMPLE, 8, 200),
        ("Crossroads", reference.definitions(crossroads), 4, 5),
    ):
        runs = []
        for _ in range(repeats):
            spent: Counter = Counter()

            def timed(step: str, run: Callable) -> Callable:
                def wrapper(*arguments):
                    start = time.perf_counter()
                    try:
                        return run(*arguments)
                    finally:
                        spent[step] += time.perf_counter() - start

                return wrapper

            with patch.multiple(part1, **{step: timed(step, getattr(part1, step)) for step in steps}):
                start = time.perf_counter()
                part1.solve(text, expansions)
                total = time.perf_counter() - start
            runs.append((total, spent))
        total, spent = min(runs, key=lambda run: run[0])
        rest = total - sum(spent.values())
        yield [name, str(expansions), milliseconds(total), *(f"{spent[step] / total:.0%}" for step in steps), f"{rest / total:.0%}"]


def main() -> None:
    rooms = part1.parse_rooms(reference.OFFICIAL_EXAMPLE)
    header = ["Expansions", "Width", "Cells", "Graphs built", "Largest composed", "Largest simplified", "Final graph", "Distance"]
    table("A. Official example", [*header, "Building (ms)", "Search (ms)", "Peak memory"], official_rows(rooms))
    print(f"\nParsing: {milliseconds(best_time(lambda: part1.parse_rooms(reference.OFFICIAL_EXAMPLE)))} ms")
    header = ["Room", "Depth", "Before", "Dead ends removed", "Degree two contracted", "Components pruned", "Wall cells kept"]
    table("B. Simplifying the official rooms step by step (vertices / edges)", header, stage_rows(rooms))
    header = ["Expansions", "Cells in the maze", "Built (ms)", "Built, memory", "Cells walked", "Walked (ms)", "Walked, memory"]
    table("C. Building the maze, walking through it, and the solver", [*header, "Solver (ms)", "Solver, memory"], approach_rows(rooms))
    header = ["Expansions", "Rooms in the maze", "Graphs built", "Ratio", "Built once (ms)", "Built every time (ms)", "Every time / once"]
    table("D. Building each graph once", header, reuse_rows(rooms))
    header = ["Floor plan", "Expansions", "Cells in the maze", "Mundane graph", "Largest composed", "Final graph", "Distance", "Building (ms)"]
    table("E. Winding corridors with dead ends", header, winding_rows())
    header = ["Workload", "Depth", "Cells in the maze", "Composed", "Simplified", "Growth", "This depth (ms)", "Per vertex (µs)", "Peak memory"]
    stops: list[str] = []
    table("F. Rooms that resist simplification", header, stress_rows(stops))
    print("\nStopped by the limit:", *stops, sep="\n- ")
    header = ["Letters changed", "Variants", "Finished", "With a route", "Stopped", "Largest graph, median", "Largest graph, maximum"]
    table(f"G. Variants of the official example after 8 expansions, with at most {VARIANT_LIMITS.vertices:,} vertices at once", header, variant_rows(rooms))
    header = ["Version", "Largest, 1 expansion", "ms", "Largest, 2 expansions", "ms", "Largest, 8 expansions", "ms", "Most expansions"]
    table(f"H. Leaving out one step, official example, with at most {ABLATION_LIMITS.vertices:,} vertices at once", header, ablation_rows(rooms))
    header = ["Workload", "Expansions", "Total (ms)", "Parsing", "Size check", "Composing", "Contracting", "Components", "Search", "Other"]
    table("I. Where the time goes", header, cost_rows())


if __name__ == "__main__":
    main()
