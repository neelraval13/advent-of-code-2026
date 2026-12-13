"""Advent of Code 2026, Day 11: Sprawling Warehouse (Part 1).

The warehouse software is a list of instructions for one register, acc.
Each instruction either adds an integer to acc or subtracts acc from an
integer, and may have one condition on the current value of acc. The
program runs once from top to bottom, and the final value is the answer.
"""

import io
import re
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import NamedTuple

INPUT_PATH = Path(__file__).resolve().parent / "input.txt"
INITIAL_ACC = 2026

INTEGER = "(-?[0-9]+)"
INSTRUCTION_PATTERN = re.compile(rf"acc = (?:acc \+ {INTEGER}|{INTEGER} - acc)(?: if acc ([<>]) {INTEGER})?")


class Instruction(NamedTuple):
    """acc + operand, or operand - acc if subtract is set, under an optional condition."""

    subtract: bool
    operand: int
    comparison: str | None = None  # "<", ">", or None if the instruction is unconditional
    threshold: int | None = None  # None exactly when comparison is None


def parse_instruction(line: str) -> Instruction:
    """Parse one instruction, ignoring whitespace around it.

    Raises ValueError unless the rest of the line is exactly one of the six
    valid forms, with single spaces between its parts.
    """
    match = INSTRUCTION_PATTERN.fullmatch(line.strip())
    if match is None:
        raise ValueError(f"invalid instruction {line.strip()!r}")
    addend, minuend, comparison, threshold = match.groups()
    return Instruction(
        subtract=addend is None,
        operand=int(minuend if addend is None else addend),
        comparison=comparison,
        threshold=None if threshold is None else int(threshold),
    )


def parse_program(lines: Iterable[str]) -> Iterator[Instruction]:
    """Yield the instructions one at a time, so that a file can be run without storing it.

    Blank lines are skipped, but they still count towards the line number
    given in the ValueError for an invalid instruction.
    """
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            instruction = parse_instruction(line)
        except ValueError as error:
            raise ValueError(f"line {line_number}: {error}") from None
        yield instruction


def execute_instruction(acc: int, instruction: Instruction) -> int:
    """Return the accumulator after one instruction; a false condition leaves it unchanged."""
    subtract, operand, comparison, threshold = instruction
    if comparison == "<" and not acc < threshold:
        return acc
    if comparison == ">" and not acc > threshold:
        return acc
    return operand - acc if subtract else acc + operand


def execute_program(instructions: Iterable[Instruction], initial_acc: int = INITIAL_ACC) -> int:
    """Process every instruction once, in order, and return the final accumulator."""
    acc = initial_acc
    for instruction in instructions:
        acc = execute_instruction(acc, instruction)
    return acc


def solve(text: str, initial_acc: int = INITIAL_ACC) -> int:
    """Run a program given as text, split into lines by the same rules as a file opened in text mode."""
    return execute_program(parse_program(io.StringIO(text, newline=None)), initial_acc)


def main() -> int:
    """Run input.txt, or the file named on the command line, print the final accumulator, and return an exit code."""
    arguments = sys.argv[1:]
    if len(arguments) > 1:
        print("Usage: part1.py [input-file]", file=sys.stderr)
        return 1
    path = Path(arguments[0]) if arguments else INPUT_PATH
    try:
        with path.open(encoding="utf-8") as file:
            print(execute_program(parse_program(file)))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
