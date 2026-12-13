"""Synthetic performance benchmark for Day 11, Part 1.

Compares four ways of going through the same program: deleting the first
element of a list, iterating over the list, taking instructions from the
left of a deque, and streaming one instruction at a time from a file.

Uses only generated programs, written to a temporary directory where a
file is needed; it never reads input.txt. Every approach must give the
reference interpreter's answer before it is timed. Times are the fastest
of at least five runs (three for runs longer than a second), with garbage
collection left on. Peak memory is measured with tracemalloc in separate
runs, so tracing does not slow down the timed ones. Run from the
repository root:

    python3 "Day 11 - Sprawling Warehouse/benchmark_part1.py"
"""

import random
import tempfile
import time
import tracemalloc
from collections import deque
from collections.abc import Callable
from pathlib import Path

import part1
import test_part1

SIZES = (100, 1_000, 10_000, 100_000, 1_000_000)
DOUBLING_SIZES = (25_000, 50_000, 100_000, 200_000)
DELETION_LIMIT = 200_000  # front deletion is skipped above this size
WORKLOAD_SIZE = 100_000
WORKLOADS = ("Additions only", "Additions and subtractions", "Mixed conditions", "Mostly skipped")
SCALING_WORKLOAD = "Mixed conditions"
MAGNITUDE = 1_000  # operands lie between -MAGNITUDE and MAGNITUDE
DIGITS = (3, 30, 300, 3_000)
DIGITS_SIZE = 2_000


def build(workload: str, size: int) -> tuple[list[str], int, int, int]:
    """Return a program, its expected answer, how many instructions run, and the largest |acc| reached."""
    generator = random.Random(f"{workload} {size}")
    acc = largest = part1.INITIAL_ACC
    lines, executed = [], 0
    for _ in range(size):
        subtract = workload != "Additions only" and generator.random() < 0.5
        line = test_part1.operation_text(subtract, generator.randint(-MAGNITUDE, MAGNITUDE))
        if workload == "Mixed conditions":
            comparison = generator.choice(("", "<", ">"))
            if comparison:
                line += f" if acc {comparison} {acc + generator.randint(-MAGNITUDE, MAGNITUDE)}"
        elif workload == "Mostly skipped" and generator.random() < 0.95:
            comparison, side = generator.choice((("<", -1), (">", 1)))
            line += f" if acc {comparison} {acc + side * generator.randint(0, MAGNITUDE)}"
        lines.append(line)
        acc, runs = test_part1.reference_step(line, acc)
        executed += runs
        largest = max(largest, abs(acc))
    return lines, acc, executed, largest


def delete_first(instructions: list[part1.Instruction]) -> int:
    """My original approach: execute the first instruction, remove it, and repeat until none are left."""
    acc = part1.INITIAL_ACC
    while instructions:
        acc = part1.execute_instruction(acc, instructions.pop(0))
    return acc


def take_left(instructions: deque[part1.Instruction]) -> int:
    acc = part1.INITIAL_ACC
    while instructions:
        acc = part1.execute_instruction(acc, instructions.popleft())
    return acc


def from_file(path: Path, container: Callable, execute: Callable) -> Callable[[], int]:
    """Return a function that reads, parses and executes the file, storing the instructions in container."""

    def run() -> int:
        with path.open(encoding="utf-8") as file:
            return execute(container(part1.parse_program(file)))

    return run


def best_time(run: Callable, prepare: Callable | None = None) -> float:
    """Seconds for the fastest run; prepare builds each run's argument, outside the timing."""
    times: list[float] = []
    while len(times) < 5 or (sum(times) < 0.5 and len(times) < 2_000):
        arguments = () if prepare is None else (prepare(),)
        start = time.perf_counter()
        run(*arguments)
        times.append(time.perf_counter() - start)
        if len(times) == 3 and min(times) > 1:
            break
    return min(times)


def peak_memory(run: Callable[[], object]) -> int:
    tracemalloc.start()
    try:
        run()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def require(expected: int, *answers: int) -> None:
    if any(answer != expected for answer in answers):
        raise AssertionError(f"expected {expected}, got {answers}")


def milliseconds(seconds: float) -> str:
    return f"{seconds * 1e3:,.3f}" if seconds < 0.01 else f"{seconds * 1e3:,.1f}"


def per_instruction(seconds: float, size: int) -> str:
    return f"{seconds / size * 1e9:,.0f}"


def size_text(bytes_used: int) -> str:
    return f"{bytes_used / 1e6:,.1f} MB" if bytes_used >= 1e6 else f"{bytes_used / 1e3:,.1f} kB"


def table(title: str, header: list[str], rows) -> None:
    print(f"\n{title}\n")
    print("| " + " | ".join(header) + " |")
    print("| --- |" + " ---: |" * (len(header) - 1))
    for row in rows:
        print("| " + " | ".join(row) + " |", flush=True)


def execution_row(size: int) -> list[str]:
    lines, expected, _, _ = build(SCALING_WORKLOAD, size)
    instructions = list(part1.parse_program(lines))
    require(expected, part1.execute_program(instructions), take_left(deque(instructions)))
    direct = best_time(part1.execute_program, lambda: instructions)
    queue = best_time(take_left, lambda: deque(instructions))
    if size <= DELETION_LIMIT:
        require(expected, delete_first(list(instructions)))
        deletion = best_time(delete_first, lambda: list(instructions))
        cells = [milliseconds(deletion), per_instruction(deletion, size), f"{deletion / direct:,.2f}×"]
    else:
        cells = ["skipped"] * 3
    return [f"{size:,}", *cells, milliseconds(direct), per_instruction(direct, size),
            milliseconds(queue), per_instruction(queue, size), f"{queue / direct:,.2f}×"]


def doubling_rows():
    previous = None
    for size in DOUBLING_SIZES:
        instructions = list(part1.parse_program(build(SCALING_WORKLOAD, size)[0]))
        times = (best_time(delete_first, lambda: list(instructions)), best_time(part1.execute_program, lambda: instructions))
        growth = [f"{now / before:,.2f}×" for now, before in zip(times, previous)] if previous else ["", ""]
        yield [f"{size:,}", milliseconds(times[0]), growth[0], milliseconds(times[1]), growth[1]]
        previous = times


def end_to_end_rows(directory: Path, measure: Callable, show: Callable[[float], str], text_column: bool):
    """Apply measure to every approach, each starting from a file on disk."""
    for size in SIZES:
        lines, expected, _, _ = build(SCALING_WORKLOAD, size)
        path = directory / f"{size}.txt"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        runs = [
            from_file(path, list, delete_first) if size <= DELETION_LIMIT else None,
            from_file(path, list, part1.execute_program),
            from_file(path, deque, take_left),
            from_file(path, lambda instructions: instructions, part1.execute_program),
        ]
        if text_column:
            runs.append(lambda: part1.solve(path.read_text(encoding="utf-8")))
        require(expected, *(run() for run in runs if run))
        yield [f"{size:,}", size_text(path.stat().st_size), *(show(measure(run)) if run else "skipped" for run in runs)]


def workload_row(workload: str) -> list[str]:
    lines, expected, executed, largest = build(workload, WORKLOAD_SIZE)
    instructions = list(part1.parse_program(lines))
    require(expected, part1.execute_program(instructions), delete_first(list(instructions)), take_left(deque(instructions)))
    parse = best_time(lambda: deque(part1.parse_program(lines), maxlen=0))  # parse and discard
    direct = best_time(part1.execute_program, lambda: instructions)
    both = best_time(lambda: part1.execute_program(part1.parse_program(lines)))
    return [workload, f"{executed / WORKLOAD_SIZE:.0%}", f"{largest:,}", milliseconds(parse), milliseconds(direct),
            milliseconds(best_time(take_left, lambda: deque(instructions))),
            milliseconds(best_time(delete_first, lambda: list(instructions))), milliseconds(both), f"{parse / (parse + direct):.0%}"]


def digits_row(digits: int) -> list[str]:
    generator = random.Random(f"digits {digits}")
    lines = [
        test_part1.operation_text(generator.random() < 0.5, generator.choice((-1, 1)) * generator.randrange(10 ** (digits - 1), 10**digits))
        for _ in range(DIGITS_SIZE)
    ]
    instructions = list(part1.parse_program(lines))
    require(test_part1.reference_trace(lines, part1.INITIAL_ACC)[-1], part1.execute_program(instructions))
    parse = best_time(lambda: deque(part1.parse_program(lines), maxlen=0))
    execute = best_time(part1.execute_program, lambda: instructions)
    return [f"{digits:,}", milliseconds(parse), per_instruction(parse, DIGITS_SIZE), milliseconds(execute), per_instruction(execute, DIGITS_SIZE)]


def main() -> None:
    table(
        f"A. Execution only, instructions already parsed ({SCALING_WORKLOAD.lower()})",
        ["Instructions", "Front deletion (ms)", "ns each", "vs direct", "Direct iteration (ms)", "ns each", "Deque (ms)", "ns each", "vs direct"],
        map(execution_row, SIZES),
    )
    table(
        "B. Doubling the program length, execution only",
        ["Instructions", "Front deletion (ms)", "Growth", "Direct iteration (ms)", "Growth"],
        doubling_rows(),
    )
    approaches = ["Instructions", "File size", "List, front deletion", "List, direct iteration", "Deque", "Streaming"]
    with tempfile.TemporaryDirectory() as directory:
        table("C. Reading, parsing and executing a file (ms)", approaches,
              end_to_end_rows(Path(directory), best_time, milliseconds, text_column=False))
        table("D. Peak traced memory for the same work", [*approaches, "solve(text)"],
              end_to_end_rows(Path(directory), peak_memory, size_text, text_column=True))
    table(
        f"E. Workloads, {WORKLOAD_SIZE:,} instructions",
        ["Workload", "Executed", "Largest size of acc", "Parse (ms)", "Direct iteration (ms)", "Deque (ms)", "Front deletion (ms)", "Parse and execute (ms)", "Parsing share"],
        map(workload_row, WORKLOADS),
    )
    table(
        f"F. Larger integers, {DIGITS_SIZE:,} unconditional instructions",
        ["Digits per operand", "Parse (ms)", "ns each", "Execute (ms)", "ns each"],
        map(digits_row, DIGITS),
    )


if __name__ == "__main__":
    main()
