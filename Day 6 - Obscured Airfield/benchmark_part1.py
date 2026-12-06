"""Synthetic performance benchmark for Day 6, Part 1.

Times parsing and centre finding on generated square grids only; it never
reads input.txt. Run from the repository root:

    python3 "Day 6 - Obscured Airfield/benchmark_part1.py"
"""

import random
import time

import part1

GRID_SIZES = (11, 51, 101, 201, 401)


def synthetic_grid(size: int, generator: random.Random) -> tuple[str, int, int]:
    """Return input text for a grid with random IDs, its centre and its connection count.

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
    return "\n".join(lines) + "\n", layout[size // 2][size // 2], connection_count


def main() -> None:
    generator = random.Random(2026)
    print("| Grid | Lights V | Connections E | Parse (s) | Find centre (s) | of which connectivity check (s) |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    for size in GRID_SIZES:
        text, expected_centre, connection_count = synthetic_grid(size, generator)

        start = time.perf_counter()
        adjacency = part1.parse_connections(text)
        parse_seconds = time.perf_counter() - start

        start = time.perf_counter()
        centre = part1.find_centre(adjacency)
        centre_seconds = time.perf_counter() - start

        start = time.perf_counter()
        part1.is_connected(adjacency)
        connectivity_seconds = time.perf_counter() - start

        if centre != expected_centre:
            raise AssertionError(f"{size} x {size}: expected {expected_centre}, found {centre}")
        print(
            f"| {size} x {size} | {len(adjacency):,} | {connection_count:,} | {parse_seconds:.3f} "
            f"| {centre_seconds:.3f} | {connectivity_seconds:.3f} |",
            flush=True,
        )


if __name__ == "__main__":
    main()
