"""Deterministic synthetic benchmarks for Day 10, Part 1; no personal input.

Times are the best of three runs. Peak memory is measured with tracemalloc in a separate run. The distance search
and the assignment are timed separately on the same components. Run from the repository root:

    python3 "Day 10 - Icy Expanse/benchmark_part1.py"
"""
import random
import tracemalloc
from time import perf_counter

from part1 import components, minimum_assignment, minimum_instructions, shelter_distances, solve
from test_part1 import EXAMPLE, board_of, greedy_assignment


def best_time(function, runs=3):
    """Seconds for the fastest of several runs, and the last result."""
    times = []
    for _ in range(runs):
        start = perf_counter()
        result = function()
        times.append(perf_counter() - start)
    return min(times), result


def peak_memory(function):
    tracemalloc.start()
    try:
        function()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def open_board(k):
    """k robots and k shelters at opposite ends of an open board: the answer is k * (2k + 1)."""
    return ('@' + '.' * (2 * k) + 'S',) * k


def corridors(k, separator):
    """k rows with one robot and one shelter, with a row of the separator tile between them."""
    rows = []
    for _ in range(k):
        rows += ['@' + '.' * 40 + 'S', separator * 42]
    return tuple(rows[:-1])


def scattered_board(robots, shelters, size, walls):
    """Robots and shelters at random in the largest component of a size x size board with random crystals."""
    generator = random.Random(f'{robots} {shelters} {size} {walls}')
    tiles = ['#' if generator.random() < walls else '.' for _ in range(size * size)]
    largest, seen = [], set()
    for start, tile in enumerate(tiles):
        if tile == '#' or start in seen:
            continue
        group = [start]
        seen.add(start)
        for i in group:
            r, c = divmod(i, size)
            for r2, c2 in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                j = r2 * size + c2
                if 0 <= r2 < size and 0 <= c2 < size and tiles[j] != '#' and j not in seen:
                    seen.add(j)
                    group.append(j)
        largest = max(largest, group, key=len)
    chosen = generator.sample(largest, robots + shelters)
    for n, i in enumerate(chosen):
        tiles[i] = '@' if n < robots else 'S'
    return board_of(tiles, size)


def measure(name, grid, expected=None):
    """One table row: the phases, the whole calculation, its memory, and what greedy assignment would have cost."""
    def matrices():
        return [[shelter_distances(grid, robot, shelters) for robot in robots] for robots, shelters in components(grid) if robots]

    search, costs = best_time(matrices)
    assignment, total = best_time(lambda: sum(minimum_assignment(cost) for cost in costs))
    whole, answer = best_time(lambda: minimum_instructions(grid))
    greedy = sum(greedy_assignment(cost) for cost in costs)
    if answer != total or greedy < answer or (expected is not None and answer != expected):
        raise AssertionError(f'{name}: {answer}, {total}, {greedy}, {expected}')
    robots, shelters = (sum(row.count(symbol) for row in grid) for symbol in '@S')
    memory = peak_memory(lambda: minimum_instructions(grid))
    print(f'| {name} | {len(grid) * len(grid[0]):,} | {robots} | {shelters} | {len(costs)} | {search * 1000:.2f} | {assignment * 1000:.2f} | '
          f'{whole * 1000:.2f} | {memory / 1000:,.0f} kB | {answer:,} | {greedy - answer:,} |', flush=True)


def table(title):
    print(f'\n{title}\n')
    print('| Board | Tiles | Robots | Shelters | Occupied components | Components and BFS (ms) | Assignment (ms) | Total (ms) | '
          'Peak memory | Instructions | Extra with greedy |')
    print('| --- |' + ' ---: |' * 10)


def main():
    seconds, answer = best_time(lambda: solve(EXAMPLE))
    assert answer == 48384
    print(f'Official examples, all three regions: {seconds * 1000:.2f} ms')
    table('1. Increasing robots on an open board')
    for k in (5, 10, 20, 40):
        measure(f'Open, {k} rows', open_board(k), k * (2 * k + 1))
    table('2. Isolated against shared components')
    for k in (10, 30):
        measure(f'{k} corridors, separated', corridors(k, '#'), 41 * k)
        measure(f'{k} corridors, joined', corridors(k, '.'), 41 * k)
    table('3. Increasing shelters, 15 robots on 30 x 30 open tiles')
    for shelters in (15, 60, 240):
        measure(f'{shelters} shelters', scattered_board(15, shelters, 30, 0.0))
    table('4. Obstacle density, 20 robots and 30 shelters on 40 x 40 tiles')
    for walls in (0.0, 0.2, 0.35):
        measure(f'{walls:.0%} crystals', scattered_board(20, 30, 40, walls))


if __name__ == '__main__':
    main()
