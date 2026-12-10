"""Synthetic performance benchmark for Day 9, Part 1.

Uses only generated boards; it never reads input.txt. Every board is first
built complete and valid, then damaged, so every repair can be checked
against the planted board. The queue's counts come from repair_grid's own
statistics. Times are the best of several runs, with short operations
repeated in batches of at least 0.05 seconds. Peak memory is measured with
tracemalloc in a separate run, so tracing does not slow down the timed
runs. Run from the repository root:

    python3 "Day 9 - Peaceful Parlor/benchmark_part1.py"
"""

import random
import timeit
import tracemalloc
from collections.abc import Callable

import part1
import test_part1

KINDS = (
    "Fully repaired",
    "Mostly undamaged",
    "Highly damaged",
    "Low obstruction density",
    "High obstruction density",
    "Many small loops",
    "Mostly ambiguous",
    "Long chains",
)
SCALING_KINDS = ("Highly damaged", "Mostly ambiguous", "Long chains")
SIZES = (10, 50, 100, 250, 500, 1000)
TABLE_A_SIZE = 250
REFERENCE_SIZE = 100


def build(kind: str, size: int) -> tuple[list[str], list[str]]:
    """Return a valid complete board of size by size tiles, and the damaged board given to the solver."""
    generator = random.Random(f"{kind} {size}")
    half = size // 2
    if kind == "Long chains":
        complete = test_part1.comb_board(size, half)
        return complete, ["." * size] + complete[1:-1] + ["." * size]  # first and last rows damaged
    settings = {  # obstruction density of 2x2 cells, merge probability, damage density
        "Fully repaired": (0.1, 1.0, 0.0),
        "Mostly undamaged": (0.1, 1.0, 0.05),
        "Highly damaged": (0.1, 1.0, 0.9),
        "Low obstruction density": (0.0, 1.0, 0.5),
        "High obstruction density": (0.5, 1.0, 0.5),
        "Many small loops": (0.1, 0.0, 0.5),
        "Mostly ambiguous": (0.0, 0.0, 1.0),
    }
    obstructions, merge, density = settings[kind]
    complete = test_part1.tree_loop_board(generator, half, half, obstructions, merge)
    return complete, test_part1.damage(generator, complete, density)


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


def measure(kind: str, size: int) -> list[str]:
    """Solve one board, check the result, and return a table row of counts, times and memory."""
    complete, damaged = build(kind, size)
    text = "\n".join(damaged) + "\n"
    grid = part1.parse_grid(text)
    repaired, statistics = part1.repair_grid(grid)
    total = part1.printing_time(repaired)
    for row, tiles in enumerate(repaired):
        for column, tile in enumerate(tiles):
            if tile != "." and tile != complete[row][column]:
                raise AssertionError(f"{kind} {size}: row {row}, column {column} differs from the planted board")
    bound = statistics.damaged + 4 * statistics.repaired
    if not statistics.processed == statistics.enqueued <= bound:
        raise AssertionError(f"{kind} {size}: {statistics.enqueued} queue entries exceed the bound {bound}")
    if total != part1.solve(text):
        raise AssertionError(f"{kind} {size}: solve disagrees")
    obstructions = text.count("#")
    parse_seconds = best_time(lambda: part1.parse_grid(text))
    repair_seconds = best_time(lambda: part1.repair_grid(grid))
    printing_seconds = best_time(lambda: part1.printing_time(repaired))
    total_seconds = best_time(lambda: part1.solve(text))
    memory = peak_memory(lambda: part1.solve(text))
    unresolved = statistics.damaged - statistics.repaired
    return [
        kind, f"{size} × {size}", f"{size * size:,}", f"{obstructions:,}", f"{size * size - obstructions - statistics.damaged:,}",
        f"{statistics.damaged:,}", f"{statistics.repaired:,}", f"{unresolved:,}",
        f"{statistics.enqueued:,} / {bound:,}", f"{statistics.processed:,}", f"{statistics.evaluations:,}", f"{statistics.peak_queue:,}",
        f"{parse_seconds * 1000:,.2f}", f"{repair_seconds * 1000:,.2f}", f"{printing_seconds * 1000:,.2f}", f"{total_seconds * 1000:,.2f}",
        size_text(memory),
    ]


def compare_with_reference(kind: str, size: int) -> list[str]:
    _, damaged = build(kind, size)
    production, statistics = part1.repair_grid(part1.parse_grid("\n".join(damaged)))
    reference, sweeps, reference_evaluations = test_part1.reference_repair(damaged)
    agree = test_part1.rows_of(production) == reference
    production_seconds = best_time(lambda: part1.repair_grid(part1.parse_grid("\n".join(damaged))))
    reference_seconds = best_time(lambda: test_part1.reference_repair(damaged), repeats=3)
    return [
        kind, f"{statistics.damaged:,}", f"{statistics.repaired:,}", "yes" if agree else "NO", f"{sweeps:,}",
        f"{sweeps * size * size:,}", f"{reference_evaluations:,}", f"{statistics.evaluations:,}",
        f"{reference_seconds * 1000:,.1f}", f"{production_seconds * 1000:,.2f}",
    ]


def table(title: str, header: list[str], rows) -> None:
    print(f"\n{title}\n")
    print("| " + " | ".join(header) + " |")
    print("| --- |" + " ---: |" * (len(header) - 1))
    for row in rows:
        print("| " + " | ".join(row) + " |", flush=True)


COUNT_HEADER = [
    "Board", "Size", "Tiles", "Obstructions", "Known traces", "Damaged D", "Repaired F", "Unresolved",
    "Queue entries / D + 4F", "Processed", "Evaluations", "Peak queue",
    "Parse (ms)", "Repair (ms)", "Printing (ms)", "Total (ms)", "Peak memory",
]


def main() -> None:
    table(f"A. Board characteristics at {TABLE_A_SIZE} × {TABLE_A_SIZE}", COUNT_HEADER, (measure(kind, TABLE_A_SIZE) for kind in KINDS))
    table(
        "B. Increasing board size",
        COUNT_HEADER,
        (measure(kind, size) for kind in SCALING_KINDS for size in SIZES),
    )
    table(
        f"C. Queue against repeated full sweeps at {REFERENCE_SIZE} × {REFERENCE_SIZE}",
        ["Board", "Damaged D", "Repaired F", "Same result", "Sweeps T", "Tiles visited by sweeps (N × T)",
         "Sweep evaluations", "Queue evaluations", "Sweeps (ms)", "Queue (ms)"],
        (compare_with_reference(kind, REFERENCE_SIZE) for kind in KINDS),
    )


if __name__ == "__main__":
    main()
