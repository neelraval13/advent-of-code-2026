"""Advent of Code 2026, Day 5: Rhythmic Factory (Part 2).

With unlimited presses and a four-digit display, find every number the display
can show, starting from 0, and print their sum. The input file, button parsing
and button semantics are shared with Part 1.
"""

import sys
from collections import deque

from part1 import INPUT_PATH, Operation, apply_operation, parse_operations

MAX_DISPLAY = 9999


def reachable_values(operations: list[Operation]) -> set[int]:
    """Return every value the display can show, using breadth-first search.

    A press whose result would not fit on the display has no effect, so it
    leads back to a value that has already been visited and is skipped.
    """
    visited = {0}
    queue = deque([0])
    while queue:
        value = queue.popleft()
        for operation in operations:
            result = apply_operation(operation, value)
            if not 0 <= result <= MAX_DISPLAY:
                continue
            if result in visited:
                continue
            visited.add(result)
            queue.append(result)
    return visited


def sum_reachable_values(operations: list[Operation]) -> int:
    """Return the sum of every distinct value the display can show."""
    return sum(reachable_values(operations))


def main() -> int:
    """Solve for input.txt, print the result, and return an exit code."""
    try:
        operations = parse_operations(INPUT_PATH.read_text(encoding="utf-8"))
        result = sum_reachable_values(operations)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
