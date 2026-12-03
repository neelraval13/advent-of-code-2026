"""Advent of Code 2026, Day 3: Foggy Forest (Part 2).

Count the squares of any rotation whose four corners are all trees.
The input file and grid parsing are shared with Part 1.
"""

import sys
from itertools import combinations

from part1 import INPUT_PATH, TREE, parse_grid

Point = tuple[int, int]
Square = tuple[Point, ...]


def collect_trees(grid: list[str]) -> set[Point]:
    """Return the (row, column) coordinates of every tree in the grid."""
    return {
        (row_number, column_number)
        for row_number, row in enumerate(grid)
        for column_number, cell in enumerate(row)
        if cell == TREE
    }


def squares_from_side(tree_a: Point, tree_b: Point, trees: set[Point]) -> list[Square]:
    """Return the squares with side A-B whose other two corners are also trees.

    A and B must be different trees. Each square is returned in canonical form:
    its four corners in sorted order.
    """
    row_step = tree_b[0] - tree_a[0]
    column_step = tree_b[1] - tree_a[1]
    squares: list[Square] = []
    # Turning the side A-B by 90 degrees, one way and then the other, gives
    # the adjacent side on each side of the line through A and B.
    for row_offset, column_offset in ((-column_step, row_step), (column_step, -row_step)):
        corner_c = (tree_a[0] + row_offset, tree_a[1] + column_offset)
        corner_d = (tree_b[0] + row_offset, tree_b[1] + column_offset)
        if corner_c in trees and corner_d in trees:
            squares.append(tuple(sorted((tree_a, tree_b, corner_c, corner_d))))
    return squares


def count_squares(grid: list[str]) -> int:
    """Count the squares of any rotation that have a tree at all four corners."""
    trees = collect_trees(grid)
    discovered_squares: set[Square] = set()
    for tree_a, tree_b in combinations(trees, 2):
        # Each square is found once from each of its four sides.
        discovered_squares.update(squares_from_side(tree_a, tree_b, trees))
    return len(discovered_squares)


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
