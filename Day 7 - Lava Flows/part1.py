"""Advent of Code 2026, Day 7: Lava Flows (Part 1).

Each line places one named location: at fixed coordinates, at an offset from
another location, or halfway between two others. A location may be defined
more than once. Starting from SHOVEL, resolve only the locations it depends
on, with an explicit stack, and print SHOVEL's coordinates as x,y.
"""

import re
import sys
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple

INPUT_PATH = Path(__file__).resolve().parent / "input.txt"
TARGET = "SHOVEL"
SEPARATOR = " is "

NAME = r"[A-Z]+"
NUMBER = r"[+-]?[0-9]+"
NAME_PATTERN = re.compile(NAME)
ABSOLUTE_PATTERN = re.compile(rf"at ({NUMBER}),({NUMBER})")
RELATIVE_PATTERN = re.compile(rf"({NUMBER}),({NUMBER}) from ({NAME})")
MIDPOINT_PATTERN = re.compile(rf"between ({NAME}) and ({NAME})")

Point = tuple[Fraction, Fraction]


class Absolute(NamedTuple):
    """`at X,Y`: the location's coordinates are given directly."""

    x: int
    y: int


class Relative(NamedTuple):
    """`DX,DY from REFERENCE`: the location is offset from another one."""

    dx: int
    dy: int
    reference: str


class Midpoint(NamedTuple):
    """`between FIRST and SECOND`: the location is halfway between two others."""

    first: str
    second: str


Instruction = Absolute | Relative | Midpoint


class Conflict(NamedTuple):
    """A location defined in two or more ways that mean different things.

    Each option is one distinct instruction, as first written, with every line
    number that gives it. Options are in order of first appearance.
    """

    options: tuple[tuple[Instruction, tuple[int, ...]], ...]


Definition = Instruction | Conflict


# Parsing


def parse_instruction(text: str) -> Instruction:
    """Convert the part of a line after ' is ' into an instruction."""
    if match := ABSOLUTE_PATTERN.fullmatch(text):
        return Absolute(int(match[1]), int(match[2]))
    if match := RELATIVE_PATTERN.fullmatch(text):
        return Relative(int(match[1]), int(match[2]), match[3])
    if match := MIDPOINT_PATTERN.fullmatch(text):
        return Midpoint(match[1], match[2])
    raise ValueError(f"unrecognised instruction {text!r}")


def standard_form(instruction: Instruction) -> Instruction:
    """Return a form shared by every instruction that always gives the same coordinates.

    Numbers are already compared by value, so +0, -0 and 0 are equal. A
    midpoint does not depend on the order of its two locations, and the
    midpoint of a location with itself is that location with no offset.
    """
    if isinstance(instruction, Midpoint):
        first, second = sorted(instruction)
        return Relative(0, 0, first) if first == second else Midpoint(first, second)
    return instruction


def merge_definitions(definitions: list[tuple[Instruction, int]]) -> Definition:
    """Combine every (instruction, line number) definition of one location, in line order.

    Definitions with the same meaning count once. If they all mean the same,
    return the first instruction; otherwise return a Conflict listing every
    distinct meaning. No definition is ever chosen over another.
    """
    options: dict[Instruction, tuple[Instruction, list[int]]] = {}
    for instruction, line_number in definitions:
        options.setdefault(standard_form(instruction), (instruction, []))[1].append(line_number)
    if len(options) == 1:
        return definitions[0][0]
    return Conflict(tuple((instruction, tuple(lines)) for instruction, lines in options.values()))


def parse_instructions(text: str) -> dict[str, Definition]:
    """Index every definition by its location name.

    Each non-blank line is split at the first ' is ' into a name of capital
    letters and an instruction. References to other locations are not checked
    here, since unrelated instructions may mention undefined locations. A
    location defined more than once is stored as one instruction if every
    definition means the same, or as a Conflict otherwise; a conflict is only
    an error if resolution needs that location. Raises ValueError for a
    malformed line or input with no definitions.
    """
    instructions: dict[str, Definition] = {}
    first_line: dict[str, int] = {}
    repeated: dict[str, list[tuple[Instruction, int]]] = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            name, separator, instruction_text = line.partition(SEPARATOR)
            if not separator:
                raise ValueError("expected 'NAME is INSTRUCTION'")
            if not NAME_PATTERN.fullmatch(name):
                raise ValueError(f"location names must be capital letters, got {name!r}")
            instruction = parse_instruction(instruction_text)
        except ValueError as error:
            raise ValueError(f"line {line_number}: {error}") from None
        if name in instructions:
            repeated.setdefault(name, []).append((instruction, line_number))
        else:
            instructions[name] = instruction
            first_line[name] = line_number
    if not instructions:
        raise ValueError("the input contains no location definitions")
    for name, later in repeated.items():
        instructions[name] = merge_definitions([(instructions[name], first_line[name]), *later])
    return instructions


# Arithmetic


def offset_point(point: Point, dx: int, dy: int) -> Point:
    """Return the point moved by dx along x and dy along y."""
    return point[0] + dx, point[1] + dy


def midpoint(first: Point, second: Point) -> Point:
    """Return the exact point halfway between two points."""
    return (first[0] + second[0]) / 2, (first[1] + second[1]) / 2


def whole_number_coordinates(name: str, point: Point) -> tuple[int, int]:
    """Return the point as integers, or raise ValueError if it is not on whole numbers."""
    x, y = point
    if x.denominator != 1 or y.denominator != 1:
        raise ValueError(
            f"{name} is at ({x}, {y}), which is not a pair of whole numbers as the answer format expects"
        )
    return int(x), int(y)


# Dependency resolution


def dependencies(instruction: Instruction) -> tuple[str, ...]:
    """Return the locations an instruction needs, in the order they are resolved."""
    if isinstance(instruction, Relative):
        return (instruction.reference,)
    if isinstance(instruction, Midpoint):
        return (instruction.first, instruction.second)
    return ()


def evaluate(instruction: Instruction, resolved: dict[str, Point]) -> Point:
    """Calculate a location's coordinates once all its dependencies are resolved."""
    if isinstance(instruction, Absolute):
        return Fraction(instruction.x), Fraction(instruction.y)
    if isinstance(instruction, Relative):
        return offset_point(resolved[instruction.reference], instruction.dx, instruction.dy)
    return midpoint(resolved[instruction.first], resolved[instruction.second])


def describe(instruction: Instruction) -> str:
    """Write an instruction the way the input does, with signed offsets."""
    if isinstance(instruction, Absolute):
        return f"at {instruction.x},{instruction.y}"
    if isinstance(instruction, Relative):
        return f"{instruction.dx:+d},{instruction.dy:+d} from {instruction.reference}"
    return f"between {instruction.first} and {instruction.second}"


def describe_lines(lines: tuple[int, ...]) -> str:
    """Return 'line 4', 'lines 4 and 9', or 'lines 4, 9 and 12'."""
    if len(lines) == 1:
        return f"line {lines[0]}"
    return f"lines {', '.join(map(str, lines[:-1]))} and {lines[-1]}"


def conflict_message(name: str, conflict: Conflict, path: list[str]) -> str:
    """Explain a conflict: every distinct definition with its lines, and why the location is needed."""
    options = "; ".join(f"'{describe(instruction)}' on {describe_lines(lines)}" for instruction, lines in conflict.options)
    message = f"location {name} has conflicting definitions: {options}"
    if len(path) > 1:
        message += f" (required via {' -> '.join(path)})"
    return message


def resolve_location(instructions: dict[str, Definition], target: str) -> Point:
    """Return the exact coordinates of target, resolving only what it depends on.

    The location on top of the stack is resolved once none of its dependencies
    is missing; otherwise its first missing dependency is pushed. The active
    set holds exactly the locations on the stack, so meeting one of them again
    means a cycle, while a dependency that is already resolved is simply
    reused. Raises ValueError for an undefined target or required location, a
    required location with conflicting definitions, or a circular dependency.
    Conflicts in locations that are never reached are ignored. The
    instructions are never modified.
    """
    if target not in instructions:
        raise ValueError(f"location {target} is not defined")
    resolved: dict[str, Point] = {}
    stack = [target]
    active = {target}
    while stack:
        name = stack[-1]
        instruction = instructions[name]
        if isinstance(instruction, Conflict):
            raise ValueError(conflict_message(name, instruction, stack))
        unresolved = [location for location in dependencies(instruction) if location not in resolved]
        if not unresolved:
            resolved[name] = evaluate(instruction, resolved)
            stack.pop()
            active.remove(name)
            continue
        dependency = unresolved[0]
        if dependency not in instructions:
            raise ValueError(f"location {name} depends on {dependency}, which is not defined")
        if dependency in active:
            cycle = stack[stack.index(dependency) :] + [dependency]
            raise ValueError(f"circular dependency: {' -> '.join(cycle)}")
        stack.append(dependency)
        active.add(dependency)
    return resolved[target]


# Command line


def main() -> int:
    """Solve for input.txt, print SHOVEL's coordinates as x,y, and return an exit code."""
    try:
        instructions = parse_instructions(INPUT_PATH.read_text(encoding="utf-8"))
        x, y = whole_number_coordinates(TARGET, resolve_location(instructions, TARGET))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"{x},{y}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
