"""Advent of Code 2026, Day 3: Foggy Forest (Part 1).

Count the grid-aligned squares whose four corners are all trees.
"""

import sys
from itertools import combinations
from pathlib import Path

INPUT_PATH = Path(__file__).resolve().parent / "input.txt"
TREE = "#"
GROUND = "."


def parse_grid(text: str) -> list[str]:
    """Parse the forest into equally long rows of trees and ground.

    Whitespace around the grid and around each row is ignored. Raises
    ValueError if the grid is empty, has rows of different lengths, or
    contains anything other than trees and ground.
    """
    rows = [line.strip() for line in text.strip().splitlines()]
    if not rows:
        raise ValueError("the grid is empty")
    width = len(rows[0])
    for row_number, row in enumerate(rows, start=1):
        for column_number, cell in enumerate(row, start=1):
            if cell not in (TREE, GROUND):
                raise ValueError(
                    f"row {row_number}, column {column_number}: "
                    f"expected {TREE!r} or {GROUND!r}, got {cell!r}"
                )
        if len(row) != width:
            raise ValueError(
                f"row {row_number}: expected {width} cells, got {len(row)}"
            )
    return rows


def count_squares(grid: list[str]) -> int:
    """Count the squares of any size that have a tree at all four corners."""
    squares = 0
    for top, row in enumerate(grid):
        tree_columns = [column for column, cell in enumerate(row) if cell == TREE]
        # Columns are in ascending order, so left < right in every pair.
        for left, right in combinations(tree_columns, 2):
            side_length = right - left
            bottom = top + side_length
            if (
                bottom < len(grid)
                and grid[bottom][left] == TREE
                and grid[bottom][right] == TREE
            ):
                squares += 1
    return squares


def main() -> int:
    """Solve for input.txt, print the result, and return an exit code."""
    try:
        result = count_squares(parse_grid(INPUT_PATH.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
