"""Deterministic benchmarks for Day 10, Part 2, on official and synthetic regions; no personal input.

Each region is solved several ways:
- timed: the best of three runs (one run if it takes over a second), without statistics or a witness;
- counted: one run with the priority queue's operations counted. A state counts as expanded if its broadcasts were tried;
- traced: one run under tracemalloc for peak memory, skipped for the slowest searches.
Pattern construction is timed inside the timed run; everything else in that run is called search. Run from the
repository root:

    python3 "Day 10 - Icy Expanse/benchmark_part2.py"
"""
import random
import tracemalloc
from math import comb, prod
from time import perf_counter
from unittest.mock import patch

import part2
from part1 import parse_regions
from test_part1 import EXAMPLE
from test_part2 import PAIRS_ONLY, join_rooms, planted_region, random_region


def attempt(grid, size, stats=None):
    try:
        return part2.shortest_broadcast(grid, size, stats=stats)
    except ValueError as error:
        if str(error) != 'No broadcast sequence reaches all shelters':
            raise
        return None


def timed(grid, size):
    """(total seconds, seconds spent building patterns) for the fastest of three runs."""
    build = part2.pattern_database
    best = None
    for _ in range(3):
        spent = 0.0

        def measured(mazes, indices):
            nonlocal spent
            start = perf_counter()
            pattern = build(mazes, indices)
            spent += perf_counter() - start
            return pattern

        with patch.object(part2, 'pattern_database', measured):
            start = perf_counter()
            attempt(grid, size)
            total = perf_counter() - start
        best = min(best or (total, spent), (total, spent))
        if total > 1:
            break
    return best


def counted(grid, size):
    """The answer with the number and bytes of pattern entries, states expanded and reached, and the largest queue."""
    build, push, pop = part2.pattern_database, part2.heappush, part2.heappop
    patterns, reached, expanded, peak = [], set(), set(), 0

    def counted_build(mazes, indices):
        patterns.append(build(mazes, indices))
        return patterns[-1]

    def counted_push(heap, entry):
        nonlocal peak
        push(heap, entry)
        reached.add(entry[2])
        peak = max(peak, len(heap))

    def counted_pop(heap):
        nonlocal peak
        peak = max(peak, len(heap))
        entry = pop(heap)
        reached.add(entry[2])
        expanded.add(entry[2])
        return entry

    stats = {}
    with patch.multiple(part2, pattern_database=counted_build, heappush=counted_push, heappop=counted_pop):
        answer = attempt(grid, size, stats)
    searched = len(expanded) - (answer is not None and len(expanded) > 0)  # the goal is taken out but not expanded
    if answer is not None and (stats['expanded'], stats['visited'], len(stats['sequence'])) != (searched, len(reached), answer):
        raise AssertionError('the counts disagree with the solver\'s own statistics')
    entries = sum(len(pattern.distances) for pattern in patterns)
    return answer, len(patterns), entries, searched, len(reached), peak


def traced(grid, size):
    tracemalloc.start()
    try:
        attempt(grid, size)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def table(title, cases):
    print(f'\n{title}\n')
    print('| Region | Robots | Joint states | Pattern size | Patterns | Pattern entries | Answer | Expanded | Reached | Peak queue | '
          'Patterns (ms) | Search (ms) | Total (ms) | Peak memory |')
    print('| --- |' + ' ---: |' * 13)
    for name, grid, sizes, expected in cases:
        mazes = part2.build_mazes(grid)
        answers = set()
        for size in sizes:
            answer, patterns, entries, expanded, reached, peak = counted(grid, size)
            answers.add(answer)
            total, building = timed(grid, size)
            memory = f'{traced(grid, size) / 1e6:,.2f} MB' if total < 1 else '-'
            full = ' (full)' if size >= len(mazes) else ''
            print(f'| {name} | {len(mazes)} | {prod(len(maze.moves) for maze in mazes):,} | {size}{full} | {patterns} | {entries:,} | '
                  f'{"none" if answer is None else answer} | {expanded:,} | {reached:,} | {peak:,} | {building * 1000:,.2f} | '
                  f'{(total - building) * 1000:,.2f} | {total * 1000:,.2f} | {memory} |', flush=True)
        if len(answers) != 1 or (expected is not ... and answers != {expected}):
            raise AssertionError(f'{name}: {answers}, not {expected}')


def open_rooms(size):
    """Two equal open rooms, each with the robot and its shelter in opposite corners: the answer is 2 * (size - 1)."""
    room = ('@' + '.' * (size - 1),) + ('.' * size,) * (size - 2) + ('.' * (size - 1) + 'S',)
    return join_rooms([room, room])


def main():
    table('1. Official examples', [(f'Example {i}', grid, (1, 2, 3), answer)
                                   for i, (grid, answer) in enumerate(zip(parse_regions(EXAMPLE), (21, 16, 34)), 1)])
    table('2. Increasing robots, all needing the same broadcasts',
          [(f'{k} corridors', ('#'.join(['@...S'] * k),), (1, 2), 4) for k in (3, 6, 12, 24)])
    table('3. Rooms of 5 x 5 tiles with crystals, where the robots need different directions',
          [(f'Planted {k}.{n}', planted_region(random.Random(f'{k} {n}'), k, 5, 5, 0.25, 40), (1, 2, 3) if k < 6 else (1, 2), ...)
           for k in (3, 4, 5, 6) for n in (1, 2)])
    impossible = random.Random(10_201)
    candidates = (random_region(impossible, 4, 4, 4, 0.3) for _ in range(400))
    searched = [grid for grid in candidates if attempt(grid, 2) is None and counted(grid, 2)[3] > 0]
    largest = max(searched, key=lambda grid: counted(grid, 2)[3])
    table('4. Regions that cannot be synchronized', [
        ('Opposite corridors', ('#'.join(['@...S', 'S...@', '@...S']),), (1, 2), None),
        ('Every pair can, all three cannot', PAIRS_ONLY, (1, 2, 3), None),
        ('Four rooms of 4 x 4 tiles', largest, (1, 2, 3), None),
    ])
    table('5. Two open rooms: the cost of filling in a whole pattern',
          [(f'{size} x {size}', open_rooms(size), (1, 2), 2 * (size - 1)) for size in (10, 20, 30)])
    print('\n6. Storage for larger patterns (calculated, at 4 bytes per entry)\n')
    print('| Robots | Tiles in each component | Pattern size 1 | 2 | 3 | All robots |\n| ---: | ---: | ---: | ---: | ---: | ---: |')
    for robots, tiles in ((4, 25), (4, 60), (6, 25), (6, 60), (2, 2500), (2, 10_000)):
        sizes = [comb(robots, size) * tiles ** size * 4 if size <= robots else None for size in (1, 2, 3, robots)]
        print(f'| {robots} | {tiles:,} | ' + ' | '.join('-' if b is None else f'{b / 1e6:,.3f} MB' if b < 1e9 else f'{b / 1e9:,.1f} GB' for b in sizes) + ' |')


if __name__ == '__main__':
    main()
