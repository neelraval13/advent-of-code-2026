"""Advent of Code 2026, Day 6: Obscured Airfield (Part 1).

Rebuild the wiring between the lights as an undirected graph, then peel away
the boundary of the square grid one layer at a time until only the centre
light remains, and print its ID.
"""

import sys
from pathlib import Path

INPUT_PATH = Path(__file__).resolve().parent / "input.txt"
INTERIOR_DEGREE = 4


def parse_light_id(text: str) -> int:
    """Parse a light ID: one or more ASCII digits, without a leading zero."""
    if not (text.isascii() and text.isdigit()):
        raise ValueError(f"expected a light ID made of digits, got {text!r}")
    if len(text) > 1 and text.startswith("0"):
        raise ValueError(f"the light ID {text!r} has a leading zero")
    return int(text)


def parse_connections(text: str) -> dict[int, set[int]]:
    """Build the undirected adjacency dictionary described by the input.

    Each non-blank line has the form ID-ID,ID,... Every connection is recorded
    in both directions as it is read, and sets ignore connections that are
    declared more than once or from both ends. Raises ValueError for a
    malformed line, an invalid ID, a self-connection or input without lines.
    """
    adjacency: dict[int, set[int]] = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            light_text, separator, neighbours_text = line.partition("-")
            if not separator:
                raise ValueError("expected a light ID, '-' and its connected lights")
            light = parse_light_id(light_text)
            if not neighbours_text:
                raise ValueError(f"light {light} has no connected lights listed")
            for neighbour_text in neighbours_text.split(","):
                neighbour = parse_light_id(neighbour_text)
                if neighbour == light:
                    raise ValueError(f"light {light} is connected to itself")
                adjacency.setdefault(light, set()).add(neighbour)
                adjacency.setdefault(neighbour, set()).add(light)
        except ValueError as error:
            raise ValueError(f"line {line_number}: {error}") from None
    if not adjacency:
        raise ValueError("the input contains no connections")
    return adjacency


def calculate_degrees(adjacency: dict[int, set[int]]) -> dict[int, int]:
    """Return the number of distinct lights each light is connected to."""
    return {light: len(neighbours) for light, neighbours in adjacency.items()}


def is_connected(adjacency: dict[int, set[int]]) -> bool:
    """Return whether every light can be reached from every other light."""
    start = next(iter(adjacency))
    reached = {start}
    to_visit = [start]
    while to_visit:
        light = to_visit.pop()
        for neighbour in adjacency[light]:
            if neighbour not in reached:
                reached.add(neighbour)
                to_visit.append(neighbour)
    return len(reached) == len(adjacency)


def peel_layer(
    adjacency: dict[int, set[int]],
    layer: set[int],
    remaining_lights: set[int],
    remaining_degrees: dict[int, int],
) -> set[int]:
    """Remove one boundary layer at once and return the next layer.

    The whole layer leaves remaining_lights before any degree changes, so a
    light exposed by this round is only collected for the next round. Each
    removed light lowers the remaining degree of each surviving neighbour by
    one. Updates remaining_lights and remaining_degrees in place, but never
    changes adjacency.
    """
    remaining_lights.difference_update(layer)
    next_layer: set[int] = set()
    for light in layer:
        for neighbour in adjacency[light]:
            if neighbour in remaining_lights:
                remaining_degrees[neighbour] -= 1
                if remaining_degrees[neighbour] < INTERIOR_DEGREE:
                    next_layer.add(neighbour)
    return next_layer


def find_centre(adjacency: dict[int, set[int]]) -> int:
    """Return the ID of the light left after peeling every boundary layer.

    Raises ValueError if the graph is empty, has a light with more than four
    connections, is disconnected, runs out of boundary while several lights
    remain, or ends with no light at all, so has no unique centre.
    """
    if not adjacency:
        raise ValueError("there are no lights")
    remaining_degrees = calculate_degrees(adjacency)
    for light, degree in remaining_degrees.items():
        if degree > INTERIOR_DEGREE:
            raise ValueError(f"light {light} has {degree} connections; a grid light has at most 4")
    if not is_connected(adjacency):
        raise ValueError("the lights do not form a single connected grid")

    remaining_lights = set(adjacency)
    layer = {light for light, degree in remaining_degrees.items() if degree < INTERIOR_DEGREE}
    while len(remaining_lights) > 1:
        if not layer:
            raise ValueError(f"no boundary lights remain, but {len(remaining_lights)} lights do")
        layer = peel_layer(adjacency, layer, remaining_lights, remaining_degrees)
    if not remaining_lights:
        raise ValueError("there is no unique centre: the last layer held several lights")
    (centre,) = remaining_lights
    return centre


def main() -> int:
    """Solve for input.txt, print the centre light's ID, and return an exit code."""
    try:
        adjacency = parse_connections(INPUT_PATH.read_text(encoding="utf-8"))
        centre = find_centre(adjacency)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(centre)
    return 0


if __name__ == "__main__":
    sys.exit(main())
