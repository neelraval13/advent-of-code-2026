"""Advent of Code 2026, Day 4: Perilous Pier (Part 2).

Treat the whole input as one barcode split by unnecessary whitespace, and
print the length of the shortest pattern that could have printed it. The
input file, validation and pattern search are all shared with Part 1.
"""

import sys

from part1 import INPUT_PATH, minimum_pattern_length, parse_barcodes


def combine_barcode(text: str) -> str:
    """Remove all whitespace from the document and return the single barcode.

    Question marks keep their places in the combined barcode. Raises
    ValueError, through Part 1's validation, if nothing remains or if any
    character is not a colour or a question mark. Error positions count from
    the start of the combined barcode.
    """
    combined = "".join(text.split())
    return parse_barcodes(combined)[0]


def solve(text: str) -> int:
    """Return the minimum pattern length for the document as one barcode."""
    return minimum_pattern_length(combine_barcode(text))


def main() -> int:
    """Solve for input.txt, print the result, and return an exit code."""
    try:
        result = solve(INPUT_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
