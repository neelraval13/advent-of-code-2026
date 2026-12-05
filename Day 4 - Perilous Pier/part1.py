"""Advent of Code 2026, Day 4: Perilous Pier (Part 1).

For each damaged barcode, find the shortest repeating instruction sequence that
could have printed it, and print the sum of those lengths.
"""

import sys
from pathlib import Path

INPUT_PATH = Path(__file__).resolve().parent / "input.txt"
COLOURS = "roygbv"
UNKNOWN = "?"

KnownPosition = tuple[int, str]


def parse_barcodes(text: str) -> list[str]:
    """Parse one barcode per line.

    Whitespace around the input and around each line is ignored. Raises
    ValueError if there are no barcodes, if a blank line separates barcodes,
    or if a barcode contains anything other than a colour or UNKNOWN.
    """
    barcodes = [line.strip() for line in text.strip().splitlines()]
    if not barcodes:
        raise ValueError("the input contains no barcodes")
    for barcode_number, barcode in enumerate(barcodes, start=1):
        if not barcode:
            raise ValueError(f"barcode {barcode_number} is empty")
        for position, character in enumerate(barcode, start=1):
            if character not in COLOURS and character != UNKNOWN:
                raise ValueError(
                    f"barcode {barcode_number}, position {position}: expected one "
                    f"of {COLOURS!r} or {UNKNOWN!r}, got {character!r}"
                )
    return barcodes


def collect_known_positions(barcode: str) -> list[KnownPosition]:
    """Return each known colour with its index in the original barcode."""
    return [
        (index, character)
        for index, character in enumerate(barcode)
        if character != UNKNOWN
    ]


def is_valid_pattern_length(
    known_positions: list[KnownPosition], pattern_length: int
) -> bool:
    """Return whether no pattern slot would need two different colours."""
    slot_colours: dict[int, str] = {}
    for index, colour in known_positions:
        slot = index % pattern_length
        assigned_colour = slot_colours.get(slot)
        if assigned_colour is None:
            slot_colours[slot] = colour
        elif assigned_colour != colour:
            return False
    return True


def minimum_pattern_length(barcode: str) -> int:
    """Return the length of the shortest pattern that could print the barcode.

    Raises ValueError for an empty barcode, which no pattern can print.
    """
    barcode_length = len(barcode)
    known_positions = collect_known_positions(barcode)
    for pattern_length in range(1, barcode_length + 1):
        if is_valid_pattern_length(known_positions, pattern_length):
            return pattern_length
    raise ValueError("an empty barcode has no pattern")


def total_minimum_lengths(barcodes: list[str]) -> int:
    """Return the sum of the minimum pattern lengths of all the barcodes."""
    total = 0
    for barcode in barcodes:
        total += minimum_pattern_length(barcode)
    return total


def main() -> int:
    """Solve for input.txt, print the result, and return an exit code."""
    try:
        barcodes = parse_barcodes(INPUT_PATH.read_text(encoding="utf-8"))
        result = total_minimum_lengths(barcodes)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
