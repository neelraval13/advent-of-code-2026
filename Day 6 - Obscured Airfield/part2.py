"""Advent of Code 2026, Day 6: Obscured Airfield (Part 2).

Rebuild the square grid of lights from its wiring, then turn, mirror and shift
it so that three reference lights land on their required coordinates, and
print the coordinates of the target light. The input file, parser, degree
count and connectivity check are shared with Part 1.
"""

import sys
from math import isqrt

from part1 import INPUT_PATH, INTERIOR_DEGREE, calculate_degrees, is_connected, parse_connections

Position = tuple[int, int]

REFERENCE_COORDINATES: dict[int, Position] = {1: (47, 30), 2: (29, 59), 3: (56, 35)}
TARGET_LIGHT = 2026
ORIENTATION_COUNT = 8


def grid_size(light_count: int) -> int:
    """Return n for n x n lights, using integer square roots only."""
    size = isqrt(light_count)
    if size == 0 or size * size != light_count:
        raise ValueError(f"{light_count} lights cannot form a square grid")
    return size


def trace_boundary(
    adjacency: dict[int, set[int]], degrees: dict[int, int], corner: int, first_step: int, size: int
) -> list[int]:
    """Follow the outer boundary from a corner, through first_step, to the next corner.

    Interior lights have four connections, so the walk only moves to lights
    with fewer, and never back to the light it just left. Raises ValueError if
    the way on is not unique or the side does not hold exactly size lights.
    """
    path = [corner, first_step]
    while degrees[path[-1]] != 2:
        if len(path) >= size:
            raise ValueError(f"the side starting at corner {corner} is longer than {size} lights")
        previous, current = path[-2], path[-1]
        onward = [
            light
            for light in adjacency[current]
            if light != previous and degrees[light] < INTERIOR_DEGREE
        ]
        if len(onward) != 1:
            raise ValueError(f"the boundary cannot be followed past light {current}")
        path.append(onward[0])
    if len(path) != size:
        raise ValueError(f"the side starting at corner {corner} has {len(path)} lights, not {size}")
    return path


def common_neighbour(adjacency: dict[int, set[int]], above: int, left: int, upper_left: int) -> int:
    """Return the light connected to both above and left, other than upper_left."""
    candidates = adjacency[above] & adjacency[left]
    candidates.discard(upper_left)
    if len(candidates) != 1:
        raise ValueError(
            f"lights {above} and {left} share {len(candidates)} neighbours besides {upper_left}, not 1"
        )
    (light,) = candidates
    return light


def verify_grid(adjacency: dict[int, set[int]], grid: list[list[int]]) -> None:
    """Check that the grid holds every light exactly once, wired exactly as in adjacency."""
    placed = [light for row in grid for light in row]
    if len(placed) != len(adjacency) or set(placed) != adjacency.keys():
        raise ValueError("the reconstructed grid does not hold every light exactly once")
    size = len(grid)
    for row in range(size):
        for column in range(size):
            grid_neighbours = {
                grid[neighbour_row][neighbour_column]
                for neighbour_row, neighbour_column in (
                    (row - 1, column),
                    (row + 1, column),
                    (row, column - 1),
                    (row, column + 1),
                )
                if 0 <= neighbour_row < size and 0 <= neighbour_column < size
            }
            light = grid[row][column]
            if grid_neighbours != adjacency[light]:
                raise ValueError(f"light {light}'s connections do not match its place in the grid")


def reconstruct_grid(
    adjacency: dict[int, set[int]], corner: int | None = None, right_neighbour: int | None = None
) -> list[list[int]]:
    """Rebuild the grid as rows of light IDs, in a temporary orientation.

    The corner goes at row 0, column 0, with right_neighbour to its right and
    its other neighbour below it. Both default to an arbitrary choice. The two
    sides are traced first, then every other position is filled row by row
    with the common neighbour of the lights above and to the left. Raises
    ValueError if the graph is not a square grid.
    """
    if not adjacency:
        raise ValueError("there are no lights")
    size = grid_size(len(adjacency))
    if not is_connected(adjacency):
        raise ValueError("the lights do not form a single connected grid")
    degrees = calculate_degrees(adjacency)

    if size == 1:
        grid = [list(adjacency)]
    else:
        if corner is None:
            corner = next((light for light, degree in degrees.items() if degree == 2), None)
            if corner is None:
                raise ValueError("no light has exactly two connections, so there is no corner")
        elif degrees.get(corner) != 2:
            raise ValueError(f"light {corner} is not a corner")
        if right_neighbour is None:
            right_neighbour = next(iter(adjacency[corner]))
        elif right_neighbour not in adjacency[corner]:
            raise ValueError(f"light {right_neighbour} is not connected to corner {corner}")
        (down_neighbour,) = adjacency[corner] - {right_neighbour}

        grid = [[corner] * size for _ in range(size)]
        grid[0] = trace_boundary(adjacency, degrees, corner, right_neighbour, size)
        placed = set(grid[0])
        for row, light in enumerate(trace_boundary(adjacency, degrees, corner, down_neighbour, size)):
            if row > 0:
                if light in placed:
                    raise ValueError(f"light {light} would be placed twice")
                placed.add(light)
                grid[row][0] = light

        for row in range(1, size):
            for column in range(1, size):
                light = common_neighbour(
                    adjacency,
                    above=grid[row - 1][column],
                    left=grid[row][column - 1],
                    upper_left=grid[row - 1][column - 1],
                )
                if light in placed:
                    raise ValueError(f"light {light} would be placed twice")
                placed.add(light)
                grid[row][column] = light

    verify_grid(adjacency, grid)
    return grid


def light_positions(grid: list[list[int]]) -> dict[int, Position]:
    """Map each light ID to its (row, column) in the reconstructed grid."""
    return {light: (row, column) for row, lights in enumerate(grid) for column, light in enumerate(lights)}


def orient(position: Position, orientation: int, size: int) -> Position:
    """Move a position of an n x n grid into one of its eight orientations.

    Orientations 0 to 3 turn the grid clockwise by 0, 90, 180 and 270 degrees.
    Orientations 4 to 7 first mirror it left to right, then turn it the same
    way. Only integer swaps and subtractions from n - 1 are used.
    """
    row, column = position
    last = size - 1
    if orientation >= 4:
        column = last - column
    for _ in range(orientation % 4):
        row, column = column, last - row
    return row, column


def translate(position: Position, offset: Position) -> Position:
    """Shift a position by an offset, one component at a time."""
    return position[0] + offset[0], position[1] + offset[1]


def fit_orientation(
    positions: dict[int, Position], references: dict[int, Position], orientation: int, size: int
) -> Position | None:
    """Return the offset that places every reference light in this orientation, or None.

    The first reference light fixes the offset; every other reference light
    must then land exactly on its required coordinates.
    """
    (anchor, anchor_coordinates), *others = references.items()
    anchor_row, anchor_column = orient(positions[anchor], orientation, size)
    offset = (anchor_coordinates[0] - anchor_row, anchor_coordinates[1] - anchor_column)
    for light, required in others:
        if translate(orient(positions[light], orientation, size), offset) != required:
            return None
    return offset


def find_orientation(
    positions: dict[int, Position], references: dict[int, Position], size: int
) -> tuple[int, Position]:
    """Return the only orientation, and its offset, that fits every reference light."""
    fits = []
    for orientation in range(ORIENTATION_COUNT):
        offset = fit_orientation(positions, references, orientation, size)
        if offset is not None:
            fits.append((orientation, offset))
    if not fits:
        raise ValueError("no orientation places every reference light on its coordinates")
    if len(fits) > 1:
        raise ValueError(f"the reference lights fit {len(fits)} orientations, so the orientation is ambiguous")
    return fits[0]


def locate_light(adjacency: dict[int, set[int]], references: dict[int, Position], target: int) -> Position:
    """Return the target light's coordinates once the grid is placed by the reference lights."""
    if not references:
        raise ValueError("at least one reference light is needed")
    for light in references:
        if light not in adjacency:
            raise ValueError(f"reference light {light} is not in the grid")
    if target not in adjacency:
        raise ValueError(f"target light {target} is not in the grid")
    grid = reconstruct_grid(adjacency)
    positions = light_positions(grid)
    orientation, offset = find_orientation(positions, references, len(grid))
    return translate(orient(positions[target], orientation, len(grid)), offset)


def main() -> int:
    """Solve for input.txt, print the target's coordinates as x,y, and return an exit code."""
    try:
        adjacency = parse_connections(INPUT_PATH.read_text(encoding="utf-8"))
        x, y = locate_light(adjacency, REFERENCE_COORDINATES, TARGET_LIGHT)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"{x},{y}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
