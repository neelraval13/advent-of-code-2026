"""Advent of Code 2026, Day 1: Dusty Shed (Part 1).

Find the three most frequently occurring IDs and print their product.
"""

import sys
from itertools import groupby
from math import prod
from pathlib import Path

INPUT_PATH = Path(__file__).resolve().parent / "input-part1.txt"
TOP_COUNT = 3


def parse_ids(text: str) -> list[int]:
    """Parse one integer ID per line, skipping blank lines.

    Raises ValueError, naming the line, if a line is not an integer.
    """
    ids: list[int] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        value = line.strip()
        if not value:
            continue
        try:
            ids.append(int(value))
        except ValueError:
            raise ValueError(
                f"line {line_number}: expected an integer ID, got {value!r}"
            ) from None
    return ids


def count_frequencies(ids: list[int]) -> dict[int, int]:
    """Map each ID to its frequency by sorting, then grouping equal neighbours."""
    # groupby only merges adjacent equal elements, so it relies on this sort.
    sorted_ids = sorted(ids)
    return {id_: sum(1 for _ in group) for id_, group in groupby(sorted_ids)}


def select_top_ids(frequencies: dict[int, int]) -> list[int]:
    """Return the TOP_COUNT most frequent IDs, most frequent first.

    Raises ValueError if there are too few unique IDs, or if a tie at the
    cutoff means the selection is not uniquely determined.
    """
    if len(frequencies) < TOP_COUNT:
        raise ValueError(
            f"need at least {TOP_COUNT} unique IDs, found {len(frequencies)}"
        )

    entries = sorted(frequencies.items(), key=lambda entry: entry[1], reverse=True)

    # Ties within the top entries do not affect the product; a tie across the
    # cutoff does, because it leaves more than one valid selection.
    cutoff = entries[TOP_COUNT - 1][1]
    if len(entries) > TOP_COUNT and entries[TOP_COUNT][1] == cutoff:
        tied_ids = [id_ for id_, frequency in entries if frequency == cutoff]
        raise ValueError(
            f"ambiguous top {TOP_COUNT}: IDs {tied_ids} all occur {cutoff} time(s)"
        )

    return [id_ for id_, _ in entries[:TOP_COUNT]]


def solve(ids: list[int]) -> int:
    """Return the product of the three most frequently occurring IDs."""
    return prod(select_top_ids(count_frequencies(ids)))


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
