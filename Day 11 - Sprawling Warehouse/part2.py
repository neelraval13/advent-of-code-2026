"""Advent of Code 2026, Day 11: Sprawling Warehouse (Part 2).

The warehouse program turns a location ID into an item number. This counts
every integer that it turns into 2026, by working backwards from 2026 one
instruction at a time and keeping all accumulators that could have come
before. The answer is the number of values left at the start.

The accumulators are kept as intervals of consecutive integers, so that a
long run of them takes no more space than one. The first version of this
solver, which keeps every integer in a set, is still here as a reference
for small programs: reverse_program and the functions it uses.
"""

import argparse
import io
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from heapq import merge
from pathlib import Path

from part1 import INPUT_PATH, Instruction, parse_program

TARGET = 2026

Interval = tuple[int, int]  # every integer from the first to the second, both included


class IntervalLimitExceeded(RuntimeError):
    """The search was stopped because it needed more intervals than allowed; there is no answer."""


def condition_holds(acc: int, instruction: Instruction) -> bool:
    """Return whether the instruction runs when the accumulator is acc; it always does without a condition."""
    if instruction.comparison is None:
        return True
    if instruction.comparison == "<":
        return acc < instruction.threshold
    return acc > instruction.threshold


def valid_predecessors(output: int, instruction: Instruction) -> list[int]:
    """Return every accumulator that the instruction turns into output: none, one or two different values.

    The instruction either ran, and its arithmetic is undone, or was
    skipped, and the accumulator was already output. Each possibility counts
    only if the condition, checked against that earlier value, agrees.
    """
    executed = instruction.operand - output if instruction.subtract else output - instruction.operand
    predecessors = []
    if condition_holds(executed, instruction):
        predecessors.append(executed)
    if not condition_holds(output, instruction):
        predecessors.append(output)
    return predecessors


def reverse_instruction(outputs: set[int], instruction: Instruction) -> set[int]:
    """Return every accumulator that the instruction turns into one of outputs, as a new set."""
    return {predecessor for output in outputs for predecessor in valid_predecessors(output, instruction)}


def reverse_program(instructions: Sequence[Instruction], target: int = TARGET) -> set[int]:
    """Return every initial accumulator for which the program ends at target."""
    candidates = {target}
    for instruction in reversed(instructions):
        candidates = reverse_instruction(candidates, instruction)
        if not candidates:
            break
    return candidates


def find_initial_values(text: str, target: int = TARGET) -> set[int]:
    """Parse the whole program, so that any invalid line is reported, and then run it backwards from target."""
    return reverse_program(list(parse_program(io.StringIO(text, newline=None))), target)


def undo_arithmetic(intervals: Sequence[Interval], instruction: Instruction) -> Iterator[Interval]:
    """Yield, in ascending order, the intervals that the instruction's arithmetic moves onto the given ones.

    Undoing X - acc swaps the ends of every interval, and the order of the
    intervals as well, so they are read from the last to the first.
    """
    operand = instruction.operand
    if instruction.subtract:
        return ((operand - right, operand - left) for left, right in reversed(intervals))
    return ((left - operand, right - operand) for left, right in intervals)


def clip_below(intervals: Iterable[Interval], highest: int) -> Iterator[Interval]:
    """Yield the parts of the intervals that are at most highest."""
    return ((left, min(right, highest)) for left, right in intervals if left <= highest)


def clip_above(intervals: Iterable[Interval], lowest: int) -> Iterator[Interval]:
    """Yield the parts of the intervals that are at least lowest."""
    return ((max(left, lowest), right) for left, right in intervals if right >= lowest)


def merge_intervals(*streams: Iterable[Interval]) -> list[Interval]:
    """Merge streams of intervals, each in ascending order, in one pass.

    The result is in ascending order, and intervals that overlap or have no
    integer between them are combined.
    """
    merged: list[Interval] = []
    for left, right in merge(*streams):
        if merged and left <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], right))
        else:
            merged.append((left, right))
    return merged


def reverse_intervals(intervals: Sequence[Interval], instruction: Instruction) -> list[Interval]:
    """Return every accumulator that the instruction turns into one in intervals, as a new list of intervals.

    The given intervals must be in ascending order with at least one
    integer missing between them, and so are the returned ones.
    """
    undone, threshold = undo_arithmetic(intervals, instruction), instruction.threshold
    if instruction.comparison is None:
        return list(undone)
    if instruction.comparison == "<":
        return merge_intervals(clip_below(undone, threshold - 1), clip_above(intervals, threshold))
    return merge_intervals(clip_above(undone, threshold + 1), clip_below(intervals, threshold))


def reverse_program_intervals(
    instructions: Sequence[Instruction],
    target: int = TARGET,
    max_intervals: int | None = None,
    observe: Callable[[int, int], None] | None = None,
) -> list[Interval]:
    """Return every initial accumulator for which the program ends at target, as intervals.

    Raises IntervalLimitExceeded if an instruction leaves more than
    max_intervals intervals. After each instruction, observe is told how
    many have been undone and how many intervals there are.
    """
    intervals = [(target, target)]
    for undone, instruction in enumerate(reversed(instructions), start=1):
        intervals = reverse_intervals(intervals, instruction)
        if observe is not None:
            observe(undone, len(intervals))
        if max_intervals is not None and len(intervals) > max_intervals:
            raise IntervalLimitExceeded(
                f"{len(intervals):,} intervals after undoing {undone:,} of {len(instructions):,} instructions, "
                f"but the limit is {max_intervals:,}"
            )
        if not intervals:
            break
    return intervals


def find_initial_intervals(text: str, target: int = TARGET) -> list[Interval]:
    """Parse the whole program, so that any invalid line is reported, and then run it backwards from target."""
    return reverse_program_intervals(list(parse_program(io.StringIO(text, newline=None))), target)


def count_intervals(intervals: Iterable[Interval]) -> int:
    """Return how many integers the intervals contain, without listing them."""
    return sum(right - left + 1 for left, right in intervals)


def solve(text: str, target: int = TARGET) -> int:
    """Return how many initial accumulators make the program end at target."""
    return count_intervals(find_initial_intervals(text, target))


class Progress:
    """Report how the search is going on stderr, at most once per second and at the end; no accumulators are shown."""

    def __init__(self, total: int) -> None:
        self.total, self.undone, self.current, self.largest = total, 0, 1, 1
        self.started = self.reported = time.perf_counter()

    def observe(self, undone: int, intervals: int) -> None:
        self.undone, self.current, self.largest = undone, intervals, max(self.largest, intervals)
        if time.perf_counter() - self.reported >= 1:
            self.report()

    def report(self) -> None:
        self.reported = time.perf_counter()
        print(
            f"{self.undone:,} of {self.total:,} instructions undone, {self.current:,} intervals now, "
            f"{self.largest:,} at most, {self.reported - self.started:.2f} s",
            file=sys.stderr,
        )


def main() -> int:
    """Run input.txt, or the file named on the command line, backwards, print the count, and return an exit code."""
    parser = argparse.ArgumentParser(prog="part2.py", description="Count the starting values that end at 2026.")
    parser.add_argument("input", nargs="?", type=Path, default=INPUT_PATH, help="program to run (default: input.txt next to this script)")
    parser.add_argument("--diagnostics", action="store_true", help="report progress on stderr")
    parser.add_argument("--max-intervals", type=int, metavar="N", help="stop without an answer if more than N intervals are needed")
    options, unknown = parser.parse_known_args()
    if unknown:
        print("Usage: part2.py [input-file]", file=sys.stderr)
        return 1
    try:
        with options.input.open(encoding="utf-8") as file:
            instructions = list(parse_program(file))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    progress = Progress(len(instructions)) if options.diagnostics else None
    try:
        answer = count_intervals(
            reverse_program_intervals(instructions, TARGET, options.max_intervals, progress.observe if progress else None)
        )
    except IntervalLimitExceeded as limit:
        print(f"Stopped without an answer: {limit}", file=sys.stderr)
        return 2
    finally:
        if progress:
            progress.report()
    print(answer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
