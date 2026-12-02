"""Advent of Code 2026, Day 2: Fulminating Farmland (Part 1).

Simulate a robot following colour instructions and print the distance travelled.
"""

import sys
from pathlib import Path

INPUT_PATH = Path(__file__).resolve().parent / "input.txt"
WAYPOINTS = "roygbv"


def parse_instructions(text: str) -> list[str]:
    """Split a program into single-colour instructions.

    Surrounding whitespace is ignored. Raises ValueError if the program is
    empty or contains anything other than a waypoint colour.
    """
    instructions = list(text.strip())
    if not instructions:
        raise ValueError("the program contains no instructions")
    for number, colour in enumerate(instructions, start=1):
        if colour not in WAYPOINTS:
            raise ValueError(
                f"instruction {number}: expected one of {WAYPOINTS!r}, got {colour!r}"
            )
    return instructions


def simulate(instructions: list[str]) -> int:
    """Return the total distance travelled, starting from the first waypoint.

    Every instruction must be a colour in WAYPOINTS, as parse_instructions
    guarantees; the search for any other colour would never end.
    """
    position = 0
    distance = 0
    for target_colour in instructions:
        # Move before checking, so that a repeated colour costs a full lap.
        while True:
            position = (position + 1) % len(WAYPOINTS)
            distance += 1
            if WAYPOINTS[position] == target_colour:
                break
    return distance


def main() -> int:
    """Solve for input.txt, print the result, and return an exit code."""
    try:
        result = simulate(parse_instructions(INPUT_PATH.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
