"""Advent of Code 2026, Day 7: Lava Flows (Part 2).

Find the coordinates of location X, which need not have a definition of its
own. Every line is read as a linear equation between locations, and every
definition is kept, so a location can be pinned down by lines where it only
appears on the right-hand side. The equations connected to X are reduced to
row echelon form by exact sparse Gaussian elimination, and X is then
expressed through that basis. X is printed only if its connected equations
are consistent and fix its value, even if they leave other locations free.
"""

import sys
from collections.abc import Iterable, Sequence
from fractions import Fraction
from typing import NamedTuple

from part1 import (
    INPUT_PATH,
    NAME_PATTERN,
    SEPARATOR,
    Absolute,
    Instruction,
    Relative,
    parse_instruction,
    whole_number_coordinates,
)

TARGET = "X"

Vector = tuple[Fraction, Fraction]


class Equation(NamedTuple):
    """The sum of coefficient × location equals rhs, in x and in y separately.

    Only nonzero coefficients are stored. line is the source line; for a basis
    equation, it is the line whose reduction produced it.
    """

    line: int
    coefficients: dict[str, Fraction]
    rhs: Vector


# Stage 1: every line becomes its own equation


def instruction_equation(name: str, instruction: Instruction, line: int) -> Equation:
    """Write one instruction as an equation, adding up the coefficients of a repeated location.

    'NAME is at X,Y' gives NAME = (X, Y); 'NAME is DX,DY from REF' gives
    NAME - REF = (DX, DY); and 'NAME is between FIRST and SECOND' gives
    2 NAME - FIRST - SECOND = (0, 0). Coefficients that add up to zero are
    dropped, so an equation can end up with no locations at all.
    """
    if isinstance(instruction, Absolute):
        terms, rhs = [(name, 1)], (instruction.x, instruction.y)
    elif isinstance(instruction, Relative):
        terms, rhs = [(name, 1), (instruction.reference, -1)], (instruction.dx, instruction.dy)
    else:
        terms, rhs = [(name, 2), (instruction.first, -1), (instruction.second, -1)], (0, 0)
    totals: dict[str, int] = {}
    for location, coefficient in terms:
        totals[location] = totals.get(location, 0) + coefficient
    coefficients = {location: Fraction(total) for location, total in totals.items() if total != 0}
    return Equation(line, coefficients, (Fraction(rhs[0]), Fraction(rhs[1])))


def parse_equations(text: str) -> list[Equation]:
    """Turn every non-blank line into an equation, keeping repeated definitions separately.

    Lines follow Part 1's format and are checked with Part 1's instruction
    parser. Raises ValueError for a malformed line or input with no lines.
    """
    equations = []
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
        equations.append(instruction_equation(name, instruction, line_number))
    if not equations:
        raise ValueError("the input contains no location definitions")
    return equations


# Stage 2: the equations connected to the target


def build_index(equations: Sequence[Equation]) -> dict[str, list[int]]:
    """Map each location to the positions of the equations where its coefficient is nonzero."""
    index: dict[str, list[int]] = {}
    for position, equation in enumerate(equations):
        for location in equation.coefficients:
            index.setdefault(location, []).append(position)
    return index


def connected_equations(equations: Sequence[Equation], index: dict[str, list[int]], target: str) -> list[int]:
    """Return the positions, in input order, of every equation connected to target.

    Two equations are connected when they share a location. Each location
    reached is looked up once in the index, so equations outside the
    component are never examined.
    """
    if target not in index:
        return []
    reached = {target}
    found: set[int] = set()
    to_visit = [target]
    while to_visit:
        location = to_visit.pop()
        for position in index[location]:
            if position not in found:
                found.add(position)
                for other in equations[position].coefficients:
                    if other not in reached:
                        reached.add(other)
                        to_visit.append(other)
    return sorted(found)


# Stage 3: the echelon basis


def subtract_row(coefficients: dict[str, Fraction], factor: Fraction, row: Equation) -> None:
    """Subtract factor × row's coefficients, in place, removing any that become exactly zero."""
    for location, coefficient in row.coefficients.items():
        value = coefficients.get(location, 0) - factor * coefficient
        if value:
            coefficients[location] = value
        else:
            coefficients.pop(location, None)


def eliminate(equations: Iterable[Equation]) -> dict[str, Equation]:
    """Reduce equations to row echelon form and return the basis, keyed by pivot location.

    A basis equation's pivot is its lexicographically smallest location, with
    coefficient 1; all its other locations come later. Each new equation is
    copied, and while its smallest location is already a pivot, that location
    is eliminated with the pivot's equation, on both coordinates of the
    right-hand side. What remains either has a new pivot and is normalized
    into the basis, or has no locations left: with a zero right-hand side it
    was redundant, and otherwise the equations are inconsistent and
    ValueError is raised. Every equation is processed; none is changed.
    """
    basis: dict[str, Equation] = {}
    for equation in equations:
        coefficients = dict(equation.coefficients)
        x, y = equation.rhs
        while coefficients and (pivot := min(coefficients)) in basis:
            row = basis[pivot]
            factor = coefficients[pivot]
            subtract_row(coefficients, factor, row)
            x -= factor * row.rhs[0]
            y -= factor * row.rhs[1]
        if coefficients:
            scale = coefficients[pivot]
            normalized = {location: coefficient / scale for location, coefficient in coefficients.items()}
            basis[pivot] = Equation(equation.line, normalized, (x / scale, y / scale))
        elif x or y:
            raise ValueError(f"line {equation.line} contradicts the equations before it (it reduces to 0 = ({x}, {y}))")
    return basis


# Stage 4: the target's value


def reduce_target(basis: dict[str, Equation], target: str) -> Vector | None:
    """Return target's coordinates if the basis fixes them, or None if it does not.

    Invariant: target = (x, y) + the sum of expression[location] × location.
    The smallest location in the expression is removed with its pivot's
    equation. If it has none, the expression can never be cleared, because
    every combination of basis equations starts at a pivot, so target is not
    determined. A pivot location is not necessarily determined either: its
    equation may still contain free locations, which then enter the expression.
    """
    expression = {target: Fraction(1)}
    x = y = Fraction(0)
    while expression:
        leading = min(expression)
        row = basis.get(leading)
        if row is None:
            return None
        factor = expression[leading]
        subtract_row(expression, factor, row)
        # The row says its locations sum to rhs, so taking factor × them out of the expression adds factor × rhs.
        x += factor * row.rhs[0]
        y += factor * row.rhs[1]
    return x, y


def solve_location(equations: Sequence[Equation], target: str) -> Vector:
    """Return target's exact coordinates, using only the equations connected to it.

    Raises ValueError if target is in no equation, if its connected equations
    are inconsistent, or if they do not fix its value. Equations not connected
    to target are ignored, even if they are inconsistent. The equations are
    never changed.
    """
    index = build_index(equations)
    component = [equations[position] for position in connected_equations(equations, index, target)]
    if not component:
        raise ValueError(f"location {target} is not constrained by any equation, so its coordinates cannot be determined")
    try:
        basis = eliminate(component)
    except ValueError as error:
        raise ValueError(f"the equations connected to {target} are inconsistent: {error}") from None
    coordinates = reduce_target(basis, target)
    if coordinates is None:
        locations = {location for equation in component for location in equation.coefficients}
        raise ValueError(
            f"location {target} cannot be uniquely determined from its connected equations "
            f"(equations: {len(component)}, locations: {len(locations)}, rank: {len(basis)})"
        )
    return coordinates


# Command line


def main() -> int:
    """Solve for input.txt, print X's coordinates as x,y, and return an exit code."""
    try:
        equations = parse_equations(INPUT_PATH.read_text(encoding="utf-8"))
        x, y = whole_number_coordinates(TARGET, solve_location(equations, TARGET))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"{x},{y}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
