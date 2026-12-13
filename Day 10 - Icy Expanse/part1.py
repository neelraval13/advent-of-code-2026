"""Day 10: Icy Expanse — Part 1. Standard library only."""
from collections import deque
from math import prod
from pathlib import Path
import sys

Position = tuple[int, int]
Grid = tuple[str, ...]
INPUT_PATH = Path(__file__).with_name('input.txt')
DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def parse_regions(text: str) -> list[Grid]:
    regions: list[Grid] = []
    rows: list[str] = []
    for line in text.splitlines() + ['']:
        if not line.strip():
            if rows:
                if any(len(row) != len(rows[0]) for row in rows):
                    raise ValueError('Region must be rectangular')
                if any(ch not in '.#@S' for row in rows for ch in row):
                    raise ValueError('Invalid tile in region')
                regions.append(tuple(rows))
                rows = []
        else:
            rows.append(line)
    if not regions:
        raise ValueError('No regions supplied')
    return regions


def neighbors(p: Position, grid: Grid):
    for dr, dc in DIRECTIONS:
        r, c = p[0] + dr, p[1] + dc
        if 0 <= r < len(grid) and 0 <= c < len(grid[0]) and grid[r][c] != '#':
            yield r, c


def components(grid: Grid):
    """Yield robots and shelters in each independent walkable component."""
    seen = set()
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            start = (r, c)
            if ch == '#' or start in seen:
                continue
            queue = deque([start])
            seen.add(start)
            robots, shelters = [], []
            while queue:
                p = queue.popleft()
                tile = grid[p[0]][p[1]]
                if tile == '@':
                    robots.append(p)
                elif tile == 'S':
                    shelters.append(p)
                for q in neighbors(p, grid):
                    if q not in seen:
                        seen.add(q)
                        queue.append(q)
            yield robots, shelters


def shelter_distances(grid: Grid, start: Position, shelters: list[Position]) -> list[int]:
    """One BFS finds all requested shortest-path distances."""
    remaining = set(shelters)
    distances = {start: 0}
    queue = deque([start])
    while queue and remaining:
        p = queue.popleft()
        remaining.discard(p)
        if not remaining:
            break
        for q in neighbors(p, grid):
            if q not in distances:
                distances[q] = distances[p] + 1
                queue.append(q)
    if remaining:
        raise ValueError('Unreachable shelter in component')
    return [distances[p] for p in shelters]


def minimum_assignment(cost: list[list[int]]) -> int:
    """Rectangular Hungarian algorithm: assign every row to a distinct column.

    Successive shortest augmenting paths maintain feasible dual potentials.
    p[j] is the row matched to column j; column 0 is a sentinel.
    """
    n = len(cost)
    if not n:
        return 0
    m = len(cost[0])
    if m < n or any(len(row) != m for row in cost):
        raise ValueError('Assignment requires rectangular costs and enough shelters')
    u, v, p, way = [0]*(n+1), [0]*(m+1), [0]*(m+1), [0]*(m+1)
    for i in range(1, n+1):
        p[0] = i
        j0 = 0
        minv = [None]*(m+1)
        used = [False]*(m+1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta, j1 = None, 0
            for j in range(1, m+1):
                if used[j]:
                    continue
                cur = cost[i0-1][j-1] - u[i0] - v[j]
                if minv[j] is None or cur < minv[j]:
                    minv[j], way[j] = cur, j0
                if delta is None or minv[j] < delta:
                    delta, j1 = minv[j], j
            assert delta is not None
            for j in range(m+1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                elif minv[j] is not None:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
    return sum(cost[p[j]-1][j-1] for j in range(1, m+1) if p[j])


def minimum_instructions(grid: Grid) -> int:
    total = 0
    for robots, shelters in components(grid):
        if len(robots) > len(shelters):
            raise ValueError('Not enough reachable shelters in a component')
        if not robots:
            continue
        if len(robots) == 1:
            total += min(shelter_distances(grid, robots[0], shelters))
        else:
            total += minimum_assignment([shelter_distances(grid, r, shelters) for r in robots])
    return total


def solve(text: str) -> int:
    return prod(minimum_instructions(grid) for grid in parse_regions(text))


def main() -> int:
    try:
        path = Path(sys.argv[1]) if len(sys.argv) == 2 else INPUT_PATH
        if len(sys.argv) > 2:
            raise ValueError('Usage: python part1.py [input-file]')
        print(solve(path.read_text()))
        return 0
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
