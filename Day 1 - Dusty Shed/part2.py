"""Advent of Code 2026, Day 1: Dusty Shed (Part 2).

Find the three least frequently occurring IDs and print their product.
Parsing, frequency counting and the input file are shared with Part 1.
"""

import sys
from math import prod

from part1 import INPUT_PATH, count_frequencies, parse_ids

BOTTOM_COUNT = 3


def select_bottom_ids(frequencies: dict[int, int]) -> list[int]:
    """Return the BOTTOM_COUNT least frequent IDs, least frequent last.

    Raises ValueError if there are too few unique IDs, or if a tie at the
    cutoff means the selection is not uniquely determined.
    """
    if len(frequencies) < BOTTOM_COUNT:
        raise ValueError(
            f"need at least {BOTTOM_COUNT} unique IDs, found {len(frequencies)}"
        )

    # Same descending order as Part 1; only the end we select from differs.
    entries = sorted(frequencies.items(), key=lambda entry: entry[1], reverse=True)

    # Ties within the bottom entries do not affect the product; a tie across the
    # cutoff does, because it leaves more than one valid selection.
    cutoff = entries[-BOTTOM_COUNT][1]
    if len(entries) > BOTTOM_COUNT and entries[-BOTTOM_COUNT - 1][1] == cutoff:
        tied_ids = [id_ for id_, frequency in entries if frequency == cutoff]
        raise ValueError(
            f"ambiguous bottom {BOTTOM_COUNT}: IDs {tied_ids} all occur {cutoff} time(s)"
        )

    return [id_ for id_, _ in entries[-BOTTOM_COUNT:]]


def solve(ids: list[int]) -> int:
    """Return the product of the three least frequently occurring IDs."""
    return prod(select_bottom_ids(count_frequencies(ids)))


def main() -> int:
    """Solve for input-part1.txt, print the result, and return an exit code."""
    try:
        result = solve(parse_ids(INPUT_PATH.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
