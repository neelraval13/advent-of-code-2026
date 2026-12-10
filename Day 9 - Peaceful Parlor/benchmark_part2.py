"""Synthetic performance benchmark for Day 9, Part 2.

Uses only the official examples and generated boards; it never reads
input.txt. Every generated board is first built as one complete circuit,
checked independently, and only then damaged, so every decided edge can be
checked against the planted circuit. Counts come from repair_circuit's own
statistics, where each edge is counted once, when it is first decided;
repeating a decision is not counted. Times are the best of several runs, with
short operations repeated in batches of at least 0.05 seconds. Peak memory is
measured with tracemalloc in a separate run. Run from the repository root:

    python3 "Day 9 - Peaceful Parlor/benchmark_part2.py"
"""

import random
import timeit
import tracemalloc
from collections import deque
from collections.abc import Callable

import part1
import part2
import test_part2

KINDS = (
    "Already complete",
    "Mostly undamaged",
    "Lightly damaged",
    "Moderately damaged",
    "Highly damaged",
    "With many obstructions",
    "Long winding path",
    "Fully damaged (stalls)",
)
SCALING_KINDS = ("Mostly undamaged", "Lightly damaged", "Fully damaged (stalls)")
SIZES = ((10, 10), (24, 40), (50, 50), (100, 100), (250, 250), (500, 500))
TABLE_B_SIZE = (100, 100)
REFERENCE_SIZES = ((10, 10), (20, 20), (40, 40))
REFERENCE_KINDS = ("Lightly damaged", "Moderately damaged", "With many obstructions", "Long winding path", "Fully damaged (stalls)")
ABLATION_SIZE = (50, 50)


def build(kind: str, height: int, width: int) -> tuple[list[str], list[str]]:
    """Return one complete circuit of about height by width tiles, and the damaged board given to the solver."""
    generator = random.Random(f"{kind} {height} {width}")
    if kind == "Long winding path":
        complete = test_part2.serpentine_board(height - height % 2, width)
        density = 0.2
    else:
        settings = {  # fraction of 2x2 cells left open, damage density
            "Already complete": (0.9, 0.0),
            "Mostly undamaged": (0.9, 0.1),
            "Lightly damaged": (0.9, 0.2),
            "Moderately damaged": (0.9, 0.3),
            "Highly damaged": (0.9, 0.6),
            "With many obstructions": (0.6, 0.2),
            "Fully damaged (stalls)": (0.9, 1.0),
        }
        fraction, density = settings[kind]
        complete = test_part2.circuit_board(generator, height // 2, width // 2, fraction)
    if not test_part2.reference_single_circuit(complete):
        raise AssertionError(f"{kind}: the planted board is not one circuit")
    return complete, test_part2.damage(generator, complete, density)


def best_time(function: Callable[[], object], repeats: int = 5) -> float:
    """Seconds per call: the best of several runs of a batch of calls lasting at least 0.05 seconds."""
    timer = timeit.Timer(function)
    number = 1
    while (elapsed := timer.timeit(number)) < 0.05:
        number *= 4
    if elapsed > 2.0:
        return elapsed / number  # a single run this long is far above the timer's resolution
    return min([elapsed, *timer.repeat(repeat=repeats - 1 if elapsed < 0.5 else 2, number=number)]) / number


def peak_memory(function: Callable[[], object]) -> int:
    tracemalloc.start()
    try:
        function()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def size_text(bytes_used: int) -> str:
    return f"{bytes_used / 1e6:,.1f} MB" if bytes_used >= 1e6 else f"{bytes_used / 1e3:,.0f} kB"


def table(title: str, header: list[str], rows) -> None:
    print(f"\n{title}\n")
    print("| " + " | ".join(header) + " |")
    print("| --- |" + " ---: |" * (len(header) - 1))
    for row in rows:
        print("| " + " | ".join(row) + " |", flush=True)


def attempt(text: str) -> tuple[str, part2.CircuitStatistics, part2.Grid | None, part2.CircuitSolver | None]:
    """Run the full Part 2 repair; return its status, counts, repaired board (if solved) and solver (if stalled)."""
    try:
        repaired, statistics = part2.repair_circuit(part1.parse_grid(text))
        return "solved", statistics, repaired, None
    except part2.PropagationStalled as stall:
        return "stalled", stall.statistics, None, stall.solver


def quietly(text: str) -> None:
    try:
        part2.repair_circuit(part1.parse_grid(text))
    except part2.PropagationStalled:
        pass


def check_against_planted(kind: str, complete: list[str], status: str, repaired, solver) -> None:
    if status == "solved":
        if test_part2.rows_of(repaired) != complete:
            raise AssertionError(f"{kind}: the repaired board differs from the planted circuit")
        return
    planted = test_part2.board_edges(complete)
    for pair, state in solver.edge_states().items():
        if state != part2.UNKNOWN and planted[pair] != part2.STATE_NAMES[state]:
            raise AssertionError(f"{kind}: a decided edge differs from the planted circuit")


def official_row(index: int) -> list[str]:
    text, _, _, total = test_part2.OFFICIAL_EXAMPLES[index]
    repaired, s = part2.repair_circuit(part1.parse_grid(text))
    if part1.printing_time(repaired) != total:
        raise AssertionError("official example total differs")
    seconds = best_time(lambda: part2.solve(text))
    return [
        f"{index + 1}", f"{s.vertices:,}", f"{s.edges:,}", f"{s.known_edges:,}", f"{s.edges - s.known_edges:,}",
        f"{s.rule_1 + s.rule_2:,} ({s.rule_1:,} + {s.rule_2:,})", f"{s.rule_3:,}", f"{s.merges:,}", f"{s.components:,}",
        f"{seconds * 1000:,.3f}", f"{total:,}",
    ]


def measure(kind: str, height: int, width: int) -> list[str]:
    """Solve one board, check every decision against the planted circuit, and return a table row."""
    complete, damaged = build(kind, height, width)
    text = "\n".join(damaged) + "\n"
    status, s, repaired, solver = attempt(text)
    check_against_planted(kind, complete, status, repaired, solver)
    if s.processed != s.enqueued or s.enqueued > s.vertices + 2 * (s.edges - s.known_edges):
        raise AssertionError(f"{kind}: worklist counts out of bounds")
    if s.edges != s.known_edges + s.rule_1 + s.rule_2 + s.rule_3 + s.unknown_edges:
        raise AssertionError(f"{kind}: edge counts do not add up")
    seconds = best_time(lambda: quietly(text), repeats=3)
    memory = peak_memory(lambda: quietly(text))
    rows, columns = len(complete), len(complete[0])
    decided = s.rule_1 + s.rule_2 + s.rule_3
    return [
        kind, f"{rows} × {columns}", f"{s.vertices:,}", f"{s.edges:,}", f"{s.damaged:,}", f"{s.repaired_locally:,}",
        f"{s.damaged - s.repaired_locally:,}", f"{decided:,}", f"{s.rule_1 + s.rule_2:,}", f"{s.rule_3:,}",
        f"{s.merges:,} / {s.finds:,}", f"{s.enqueued:,}", f"{s.unknown_edges:,}", status,
        f"{seconds * 1000:,.1f}", size_text(memory),
    ]


def compare_with_reference(kind: str, height: int, width: int) -> list[str]:
    complete, damaged = build(kind, height, width)
    text = "\n".join(damaged)
    status, s, repaired, solver = attempt(text)
    states = (
        {pair: part2.STATE_NAMES[state] for pair, state in solver.edge_states().items()}
        if solver is not None
        else test_part2.board_edges(test_part2.rows_of(repaired))
    )
    reference = test_part2.reference_circuit(damaged)
    same_result = reference.outcome == status and (status != "solved" or reference.board == test_part2.rows_of(repaired))
    production_seconds = best_time(lambda: quietly(text), repeats=3)
    reference_seconds = best_time(lambda: test_part2.reference_circuit(damaged), repeats=3)
    production_memory = peak_memory(lambda: quietly(text))
    reference_memory = peak_memory(lambda: test_part2.reference_circuit(damaged))
    return [
        kind, f"{len(complete)} × {len(complete[0])}", status, "yes" if same_result else "NO",
        "yes" if reference.states == states else "NO", f"{reference.sweeps:,}", f"{reference.recomputations:,}",
        f"{reference.cycle_checks:,}", f"{reference.visits:,}", f"{s.processed:,}", f"{s.merges:,} / {s.finds:,}",
        f"{reference_seconds * 1000:,.1f}", f"{production_seconds * 1000:,.2f}",
        size_text(reference_memory), size_text(production_memory),
    ]


class WithoutRule3(part2.CircuitSolver):
    """EXPERIMENTAL ABLATION, not a Part 2 solver: rules 1 and 2 only, with no components and no rule 3.
    It can complete a board as several separate circuits, which Part 2 does not allow."""

    def join(self, edge: int) -> None:
        pass


def run_rules(damaged: list[str], solver_class: type[part2.CircuitSolver]) -> part2.CircuitSolver:
    """Part 1's repair, then the agreed propagation with the given solver class, stopping at its fixed point."""
    local, _ = part1.repair_grid(part1.parse_grid("\n".join(damaged)))
    solver = solver_class(part2.TraceGraph(local))
    solver.apply_known_traces(local)
    solver.start()
    solver.propagate()
    return solver


def separate_circuits(solver: part2.CircuitSolver) -> int:
    """Components of connected edges, found by breadth-first search."""
    graph, seen, count = solver.graph, set(), 0
    for start in range(len(graph.cells)):
        if start in seen:
            continue
        count += 1
        seen.add(start)
        queue = deque([start])
        while queue:
            vertex = queue.popleft()
            for edge in graph.incident[vertex].values():
                other = sum(graph.edge_vertices[edge]) - vertex
                if solver.state[edge] == part2.CONNECTED and other not in seen:
                    seen.add(other)
                    queue.append(other)
    return count


def ablation_row(name: str, damaged: list[str]) -> list[str]:
    partial = run_rules(damaged, WithoutRule3)
    try:
        full = run_rules(damaged, part2.CircuitSolver)
    except part2.ContradictionError:
        circuits = separate_circuits(partial)
        ablated = f"all edges decided: {circuits} circuits" if not partial.state.count(part2.UNKNOWN) else "stalled"
        undecided = len(partial.state) - partial.decisions[part2.KNOWN_TRACE]
        return [name, f"{len(partial.graph.cells):,}", f"{undecided:,}", f"{undecided - partial.state.count(part2.UNKNOWN):,}",
                "-", "-", "-", f"{sum(count == 2 for count in partial.connected):,}", "-", "contradiction", ablated]
    known = full.decisions[part2.KNOWN_TRACE]
    if partial.decisions[part2.KNOWN_TRACE] != known:
        raise AssertionError("the two runs start from different known edges")
    undecided = len(full.state) - known
    with_rule = undecided - full.state.count(part2.UNKNOWN)
    without_rule = undecided - partial.state.count(part2.UNKNOWN)
    tiles_with = sum(count == 2 for count in full.connected)
    tiles_without = sum(count == 2 for count in partial.connected)
    if partial.state.count(part2.UNKNOWN):
        ablated = "stalled"
    else:
        circuits = separate_circuits(partial)
        ablated = f"all edges decided: {circuits} circuit{'s' if circuits != 1 else ''}"
    return [
        name, f"{len(full.graph.cells):,}", f"{undecided:,}", f"{without_rule:,}", f"{with_rule:,}",
        f"{with_rule - without_rule:,}", f"{full.decisions[part2.RULE_3]:,}", f"{tiles_without:,}", f"{tiles_with:,}",
        "solved" if not full.state.count(part2.UNKNOWN) else "stalled", ablated,
    ]


def ablation_cases():
    yield ablation_row("Part 1's F...7 example", ["F...7", "....."])
    yield ablation_row("Two regions separated by obstructions", ["..#..", "..#.."])
    for index, (text, _, _, _) in enumerate(test_part2.OFFICIAL_EXAMPLES[:2]):
        yield ablation_row(f"Official example {index + 1}", text.split())
    height, width = ABLATION_SIZE
    for kind in ("Mostly undamaged", "Lightly damaged", "Moderately damaged", "Highly damaged", "With many obstructions", "Long winding path"):
        yield ablation_row(f"{kind}, {height} × {width}", build(kind, height, width)[1])


def main() -> None:
    table(
        "A. Official examples",
        ["Example", "Vertices V", "Edges E", "Known edges", "Unknown after known traces", "Degree deductions (rule 1 + rule 2)",
         "Rule 3 deductions", "Merges", "Final components", "Time (ms)", "Printing time"],
        (official_row(index) for index in range(len(test_part2.OFFICIAL_EXAMPLES))),
    )
    header = [
        "Board", "Size", "Vertices V", "Edges E", "Damaged", "Repaired by Part 1", "Damaged entering Part 2",
        "Edge decisions", "Degree deductions", "Rule 3 deductions", "Merges / finds", "Worklist entries",
        "Unknown at end", "Status", "Time (ms)", "Peak memory",
    ]
    rows, columns = TABLE_B_SIZE
    table(f"B1. Board characteristics at about {rows} × {columns}", header, (measure(kind, rows, columns) for kind in KINDS))
    table("B2. Increasing board size", header, (measure(kind, *size) for kind in SCALING_KINDS for size in SIZES))
    table(
        "C. Production against the repeated-sweep reference",
        ["Board", "Size", "Status", "Same result", "Same edge states", "Sweeps", "Component recomputations",
         "Candidate cycle checks", "Sweep tile visits", "Worklist entries processed", "Merges / finds",
         "Reference (ms)", "Production (ms)", "Reference memory", "Production memory"],
        (compare_with_reference(kind, *size) for size in REFERENCE_SIZES for kind in REFERENCE_KINDS),
    )
    table(
        "D. Contribution of rule 3 (EXPERIMENTAL ABLATION: rules 1 and 2 alone are not a valid Part 2 solver)",
        ["Board", "Vertices V", "Edges unknown after known traces", "Decided without rule 3", "Decided with rule 3",
         "Extra edges decided", "Rule 3 deductions", "Tiles determined without", "Tiles determined with",
         "Outcome with rule 3", "Outcome without rule 3"],
        ablation_cases(),
    )


if __name__ == "__main__":
    main()
