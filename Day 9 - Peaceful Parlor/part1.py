"""Advent of Code 2026, Day 9: Peaceful Parlor (Part 1).

A rectangular mainboard holds obstructions, known traces and damaged
traces. Every trace connects in exactly two directions, every connection is
reciprocal, and no trace connects off the board or into an obstruction. A
damaged trace is repaired only when its four neighbours leave exactly one
possible shape, and every repair is passed on to its damaged neighbours
through a queue. The answer is the printing time of every known trace.
"""

import sys
from collections import deque
from pathlib import Path
from typing import NamedTuple

INPUT_PATH = Path(__file__).resolve().parent / "input.txt"

Direction = tuple[int, int]
Grid = list[list[str]]

UP: Direction = (-1, 0)
RIGHT: Direction = (0, 1)
DOWN: Direction = (1, 0)
LEFT: Direction = (0, -1)
DIRECTIONS = (UP, RIGHT, DOWN, LEFT)
OPPOSITE = {UP: DOWN, DOWN: UP, LEFT: RIGHT, RIGHT: LEFT}
DIRECTION_NAMES = {UP: "up", RIGHT: "right", DOWN: "down", LEFT: "left"}

OBSTRUCTION = "#"
DAMAGED = "."
CONNECTIONS: dict[str, frozenset[Direction]] = {
    "|": frozenset((UP, DOWN)),
    "-": frozenset((LEFT, RIGHT)),
    "F": frozenset((DOWN, RIGHT)),
    "7": frozenset((DOWN, LEFT)),
    "L": frozenset((UP, RIGHT)),
    "J": frozenset((UP, LEFT)),
}
BASE_PRINT_TIMES = {"|": 2, "-": 3, "F": 5, "7": 7, "L": 11, "J": 13, OBSTRUCTION: 0, DAMAGED: 0}
TILES = frozenset(BASE_PRINT_TIMES)


class ContradictionError(ValueError):
    """The board's edges, obstructions and known traces rule out every shape somewhere."""


class RepairStatistics(NamedTuple):
    """Counts from one run of the repair queue."""

    damaged: int  # D: damaged tiles before repair
    repaired: int  # F: damaged tiles given a shape
    enqueued: int  # queue entries ever added, including the initial D
    processed: int  # queue entries removed
    evaluations: int  # candidate evaluations: processed entries whose tile was still damaged
    peak_queue: int  # largest queue length


def parse_grid(text: str) -> Grid:
    """Parse the board into rows of tile characters.

    Trailing whitespace on each row and blank lines at the end are ignored,
    so a final newline and Windows line endings are accepted. Raises
    ValueError for an empty board, an empty row, an unknown tile (including
    a space inside a row) or rows of different lengths.
    """
    rows = [line.rstrip() for line in text.split("\n")]
    while rows and not rows[-1]:
        rows.pop()
    if not rows:
        raise ValueError("the board is empty")
    width = len(rows[0])
    grid = []
    for row_number, row in enumerate(rows, start=1):
        if not row:
            raise ValueError(f"row {row_number} is empty")
        for column_number, tile in enumerate(row, start=1):
            if tile not in TILES:
                raise ValueError(f"row {row_number}, column {column_number}: unknown tile {tile!r}")
        if len(row) != width:
            raise ValueError(f"row {row_number} has {len(row)} tiles, but row 1 has {width}")
        grid.append(list(row))
    return grid


def format_grid(grid: Grid) -> str:
    """Return the board as text, one row per line."""
    return "\n".join("".join(row) for row in grid)


def describe(directions: frozenset[Direction]) -> str:
    return ", ".join(DIRECTION_NAMES[direction] for direction in DIRECTIONS if direction in directions) or "none"


def connection_constraints(grid: Grid, row: int, column: int) -> tuple[frozenset[Direction], frozenset[Direction]]:
    """Return the directions a trace at (row, column) must connect in, and the directions it must not.

    A direction is required when the neighbour there is a known trace that
    connects back. It is forbidden when it leads off the board, into an
    obstruction, or to a known trace that does not connect back. It is
    undetermined, in neither set, when the neighbour is damaged.
    """
    rows, columns = len(grid), len(grid[0])
    required, forbidden = set(), set()
    for direction in DIRECTIONS:
        neighbour_row, neighbour_column = row + direction[0], column + direction[1]
        if not (0 <= neighbour_row < rows and 0 <= neighbour_column < columns):
            forbidden.add(direction)
            continue
        neighbour = grid[neighbour_row][neighbour_column]
        if neighbour == DAMAGED:
            continue
        if neighbour != OBSTRUCTION and OPPOSITE[direction] in CONNECTIONS[neighbour]:
            required.add(direction)
        else:
            forbidden.add(direction)
    return frozenset(required), frozenset(forbidden)


def possible_shapes(required: frozenset[Direction], forbidden: frozenset[Direction]) -> list[str]:
    """Return the shapes that connect in every required direction and in no forbidden one."""
    return [
        shape
        for shape, directions in CONNECTIONS.items()
        if required <= directions and directions.isdisjoint(forbidden)
    ]


def check_known_traces(grid: Grid) -> None:
    """Raise ContradictionError if a known trace connects off the board, into an obstruction,
    or to a known trace that does not connect back.

    A known trace may connect towards a damaged neighbour. This checks only
    the board as given; it does not show that a valid completion exists.
    """
    rows, columns = len(grid), len(grid[0])
    for row, tiles in enumerate(grid):
        for column, tile in enumerate(tiles):
            if tile not in CONNECTIONS:
                continue
            for direction in DIRECTIONS:
                if direction not in CONNECTIONS[tile]:
                    continue
                where = f"row {row + 1}, column {column + 1}: {tile!r} connects {DIRECTION_NAMES[direction]}"
                neighbour_row, neighbour_column = row + direction[0], column + direction[1]
                if not (0 <= neighbour_row < rows and 0 <= neighbour_column < columns):
                    raise ContradictionError(f"{where} off the board")
                neighbour = grid[neighbour_row][neighbour_column]
                if neighbour == OBSTRUCTION:
                    raise ContradictionError(f"{where} into an obstruction")
                if neighbour != DAMAGED and OPPOSITE[direction] not in CONNECTIONS[neighbour]:
                    raise ContradictionError(
                        f"{where} to {neighbour!r} at row {neighbour_row + 1}, column {neighbour_column + 1}, "
                        "which does not connect back"
                    )


def repair_grid(grid: Grid) -> tuple[Grid, RepairStatistics]:
    """Return a repaired copy of grid, and counts from the queue; grid itself is not changed.

    Every damaged tile is queued once at the start. A tile taken from the
    queue is skipped if it has already been repaired; otherwise its possible
    shapes are worked out from its four neighbours. A single possible shape
    is written into the copy, and the tile's damaged neighbours are queued
    again, because that repair is new information for them. Several possible
    shapes leave the tile damaged, and none raises ContradictionError. Known
    traces are checked first, with check_known_traces.
    """
    check_known_traces(grid)
    board = [list(tiles) for tiles in grid]
    rows, columns = len(board), len(board[0])
    queue = deque((row, column) for row in range(rows) for column in range(columns) if board[row][column] == DAMAGED)
    damaged = enqueued = peak_queue = len(queue)
    repaired = processed = evaluations = 0
    while queue:
        row, column = queue.popleft()
        processed += 1
        if board[row][column] != DAMAGED:
            continue
        evaluations += 1
        required, forbidden = connection_constraints(board, row, column)
        shapes = possible_shapes(required, forbidden)
        if not shapes:
            raise ContradictionError(
                f"row {row + 1}, column {column + 1}: no trace shape fits this damaged tile "
                f"(required: {describe(required)}; forbidden: {describe(forbidden)})"
            )
        if len(shapes) > 1:
            continue
        board[row][column] = shapes[0]
        repaired += 1
        for direction in DIRECTIONS:
            neighbour_row, neighbour_column = row + direction[0], column + direction[1]
            if 0 <= neighbour_row < rows and 0 <= neighbour_column < columns and board[neighbour_row][neighbour_column] == DAMAGED:
                queue.append((neighbour_row, neighbour_column))
                enqueued += 1
        peak_queue = max(peak_queue, len(queue))
    return board, RepairStatistics(damaged, repaired, enqueued, processed, evaluations, peak_queue)


def printing_time(grid: Grid) -> int:
    """Return the total printing time in microseconds: each tile's base time times 1 + row + 1000 * column, counted from 0."""
    return sum(
        BASE_PRINT_TIMES[tile] * (1 + row + 1000 * column)
        for row, tiles in enumerate(grid)
        for column, tile in enumerate(tiles)
    )


def solve(text: str) -> int:
    """Parse the board, repair what can be deduced locally, and return the printing time."""
    repaired, _ = repair_grid(parse_grid(text))
    return printing_time(repaired)


def main() -> int:
    """Solve for input.txt, print the printing time, and return an exit code."""
    try:
        total = solve(INPUT_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
