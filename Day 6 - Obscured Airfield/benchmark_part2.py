"""Synthetic performance benchmark for Day 6, Part 2.

Times each stage of locating a light on generated square grids only; it never
reads input.txt. Run from the repository root:

    python3 "Day 6 - Obscured Airfield/benchmark_part2.py"
"""

import random
import time

import part2

GRID_SIZES = (11, 51, 101, 201, 401)


def synthetic_grid(size: int, generator: random.Random) -> tuple[str, list[list[int]], int]:
    """Return input text for a grid with random IDs, its layout and its connection count.

    Each connection is declared once, from a random end, and the lines are
    shuffled.
    """
    ids = generator.sample(range(10 * size * size), size * size)
    layout = [ids[row * size : (row + 1) * size] for row in range(size)]
    declared: dict[int, list[int]] = {}
    connection_count = 0
    for row in range(size):
        for column in range(size):
            for other_row, other_column in ((row, column + 1), (row + 1, column)):
                if other_row < size and other_column < size:
                    ends = [layout[row][column], layout[other_row][other_column]]
                    generator.shuffle(ends)
                    declared.setdefault(ends[0], []).append(ends[1])
                    connection_count += 1
    lines = [f"{light}-{','.join(map(str, neighbours))}" for light, neighbours in declared.items()]
    generator.shuffle(lines)
    return "\n".join(lines) + "\n", layout, connection_count


def required_coordinates(layout: list[list[int]], light: int, offset: tuple[int, int]) -> tuple[int, int]:
    """Coordinates after mirroring the layout in its main diagonal and shifting it."""
    for row, lights in enumerate(layout):
        if light in lights:
            column = lights.index(light)
            return column + offset[0], row + offset[1]
    raise KeyError(light)


def timed(function, *arguments):
    start = time.perf_counter()
    result = function(*arguments)
    return result, time.perf_counter() - start


def main() -> None:
    generator = random.Random(2026)
    print(
        "| Grid | Lights V | Connections E | Parse (s) | Reconstruct (s) | of which final check (s) "
        "| Positions (s) | Orient and translate (ms) | Total (s) |"
    )
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for size in GRID_SIZES:
        text, layout, connection_count = synthetic_grid(size, generator)
        offset = (generator.randint(-1000, 1000), generator.randint(-1000, 1000))
        last = size - 1
        reference_lights = (layout[0][0], layout[0][last], layout[last // 2][1])
        references = {light: required_coordinates(layout, light, offset) for light in reference_lights}
        target = layout[generator.randrange(size)][generator.randrange(size)]

        adjacency, parse_seconds = timed(part2.parse_connections, text)
        grid, reconstruct_seconds = timed(part2.reconstruct_grid, adjacency)
        _, check_seconds = timed(part2.verify_grid, adjacency, grid)
        positions, positions_seconds = timed(part2.light_positions, grid)

        start = time.perf_counter()
        orientation, shift = part2.find_orientation(positions, references, size)
        answer = part2.translate(part2.orient(positions[target], orientation, size), shift)
        orient_seconds = time.perf_counter() - start

        start = time.perf_counter()
        end_to_end = part2.locate_light(part2.parse_connections(text), references, target)
        total_seconds = time.perf_counter() - start

        expected = required_coordinates(layout, target, offset)
        if answer != expected or end_to_end != expected:
            raise AssertionError(f"{size} x {size}: expected {expected}, found {answer} and {end_to_end}")
        print(
            f"| {size} x {size} | {len(adjacency):,} | {connection_count:,} | {parse_seconds:.3f} "
            f"| {reconstruct_seconds:.3f} | {check_seconds:.3f} | {positions_seconds:.3f} "
            f"| {orient_seconds * 1000:.3f} | {total_seconds:.3f} |",
            flush=True,
        )


if __name__ == "__main__":
    main()
