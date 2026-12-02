"""Advent of Code 2026, Day 2: Fulminating Farmland (Part 2).

Find the distance travelled when the instructions are rearranged so that the
robot always makes the longest available move next. The input file, waypoints
and parsing are shared with Part 1.
"""

import sys
from collections import Counter

from part1 import INPUT_PATH, WAYPOINTS, parse_instructions

# Starting at red, the furthest colour is red itself (a full lap), and after
# finishing any colour it is the one just behind it on the path.
GREEDY_ORDER = "rvbgyo"


def steps_to_next(current_colour: str, target_colour: str) -> int:
    """Return the steps from a waypoint to the next one of the target colour."""
    steps = WAYPOINTS.index(target_colour) - WAYPOINTS.index(current_colour)
    # A difference of zero means the same colour, which is a full lap ahead.
    return steps % len(WAYPOINTS) or len(WAYPOINTS)


def greedy_distance(instructions: list[str]) -> int:
    """Return the total distance when colour groups follow GREEDY_ORDER.

    Every instruction must be a colour in WAYPOINTS, as parse_instructions
    guarantees; any other colour would be left out of the total.
    """
    counts = Counter(instructions)
    current_colour = WAYPOINTS[0]
    distance = 0
    for colour in GREEDY_ORDER:
        count = counts[colour]
        if count == 0:
            continue
        # The first move depends on the last colour visited, as absent colours
        # are skipped. Each later move in the group is a full lap.
        distance += steps_to_next(current_colour, colour)
        distance += (count - 1) * len(WAYPOINTS)
        current_colour = colour
    return distance


def main() -> int:
    """Solve for input.txt, print the result, and return an exit code."""
    try:
        instructions = parse_instructions(INPUT_PATH.read_text(encoding="utf-8"))
        result = greedy_distance(instructions)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
