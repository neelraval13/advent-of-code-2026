"""Day 10 Part 2: exact broadcast search for isolated single-robot mazes."""
from array import array
from collections import deque
from dataclasses import dataclass
from heapq import heappush, heappop
from itertools import combinations, product
from math import prod
from pathlib import Path
import sys
from part1 import Grid, INPUT_PATH, DIRECTIONS, parse_regions, components, neighbors

@dataclass
class Maze:
    moves: list[tuple[int, ...]]
    predecessors: list[list[list[int]]]
    start: int
    goal: int


def build_mazes(grid: Grid) -> list[Maze]:
    result = []
    for robots, shelters in components(grid):
        if not robots:
            continue
        if len(robots) != 1 or len(shelters) != 1:
            raise ValueError('Part 2 requires one robot and one shelter per occupied component')
        cells = [robots[0]]
        ids = {cells[0]: 0}
        for p in cells:
            for q in neighbors(p, grid):
                if q not in ids:
                    ids[q] = len(cells)
                    cells.append(q)
        moves = [tuple(ids.get((r+dr,c+dc), i) for dr,dc in DIRECTIONS)
                 for i,(r,c) in enumerate(cells)]
        pred = [[[] for _ in cells] for _ in DIRECTIONS]
        for i, row in enumerate(moves):
            for d,j in enumerate(row):
                pred[d][j].append(i)
        result.append(Maze(moves,pred,0,ids[shelters[0]]))
    return result

@dataclass
class Pattern:
    indices: tuple[int, ...]
    sizes: tuple[int, ...]
    distances: array

    def distance(self, state):
        index = 0
        for i, size in zip(self.indices, self.sizes):
            index = index * size + state[i]
        return self.distances[index]


def pattern_database(mazes: list[Maze], indices: tuple[int, ...]) -> Pattern:
    """Reverse BFS over a projected joint state graph, including blocked moves."""
    group = [mazes[i] for i in indices]
    sizes = tuple(len(m.moves) for m in group)
    dist = array('i', [-1]) * prod(sizes)
    goal = tuple(m.goal for m in group)
    def encode(state):
        x = 0
        for n,p in zip(sizes,state):
            x = x*n+p
        return x
    dist[encode(goal)] = 0
    queue = deque([goal])
    if len(group) == 2:
        a,b = group; width = sizes[1]
        ap,bp = a.predecessors,b.predecessors
        while queue:
            x,y = queue.popleft()
            nd = dist[x*width+y]+1
            for d in range(4):
                for px in ap[d][x]:
                    base = px*width
                    for py in bp[d][y]:
                        k = base+py
                        if dist[k] < 0:
                            dist[k] = nd; queue.append((px,py))
    else:
        while queue:
            state = queue.popleft()
            nd = dist[encode(state)]+1
            for d in range(4):
                for prev in product(*(m.predecessors[d][p] for m,p in zip(group,state))):
                    k = encode(prev)
                    if dist[k] < 0:
                        dist[k] = nd; queue.append(prev)
    return Pattern(indices,sizes,dist)


def shortest_broadcast(grid: Grid, pattern_size: int = 2, *, stats: dict | None = None) -> int:
    if pattern_size < 1:
        raise ValueError("pattern_size must be positive")
    mazes = build_mazes(grid)
    if not mazes:
        if stats is not None:
            stats.update(expanded=0, patterns=0, visited=0, sequence="")
        return 0
    start = tuple(m.start for m in mazes)
    goal = tuple(m.goal for m in mazes)
    k = min(pattern_size, len(mazes))
    patterns = [pattern_database(mazes, ids) for ids in combinations(range(len(mazes)), k)]
    if k == len(mazes):
        answer = patterns[0].distance(start)
        if answer < 0: raise ValueError('No broadcast sequence reaches all shelters')
        if stats is not None:
            state = start
            commands = []
            while state != goal:
                for d in range(4):
                    nxt = tuple(m.moves[p][d] for m,p in zip(mazes,state))
                    if patterns[0].distance(nxt) == patterns[0].distance(state)-1:
                        commands.append("UDLR"[d]); state = nxt; break
                else:
                    raise AssertionError("Pattern has no descending transition")
            stats.update(expanded=0, patterns=len(patterns), visited=0, sequence="".join(commands))
        return answer
    patterns.sort(key=lambda p:p.distance(start), reverse=True)
    def heuristic(state):
        best = 0
        for pattern in patterns:
            d = pattern.distance(state)
            if d < 0: return -1
            best = max(best,d)
        return best
    h = heuristic(start)
    if h < 0: raise ValueError('No broadcast sequence reaches all shelters')
    heap = [(h,0,start)]
    costs = {start:0}
    parents = {} if stats is not None else None
    moves = [m.moves for m in mazes]
    expanded = 0
    while heap:
        _, negative_g,state = heappop(heap)
        g = -negative_g
        if costs[state] != g: continue
        if state == goal:
            if stats is not None:
                commands = []
                current = state
                while current != start:
                    current,d = parents[current]
                    commands.append("UDLR"[d])
                stats.update(expanded=expanded, patterns=len(patterns), visited=len(costs), sequence="".join(reversed(commands)))
            return g
        expanded += 1
        for d in range(4):
            nxt = tuple(m[p][d] for m,p in zip(moves,state))
            ng = g+1
            if ng >= costs.get(nxt,sys.maxsize): continue
            h = heuristic(nxt)
            if h < 0: continue
            costs[nxt] = ng
            if parents is not None: parents[nxt] = (state,d)
            heappush(heap,(ng+h,-ng,nxt))
    raise ValueError('No broadcast sequence reaches all shelters')


def solve(text: str) -> int:
    return prod(shortest_broadcast(grid) for grid in parse_regions(text))


def main() -> int:
    try:
        if len(sys.argv)>2: raise ValueError('Usage: python part2.py [input-file]')
        path = Path(sys.argv[1]) if len(sys.argv)==2 else INPUT_PATH
        print(solve(path.read_text()))
        return 0
    except (ValueError,OSError) as exc:
        print(exc,file=sys.stderr)
        return 1

if __name__ == '__main__': raise SystemExit(main())
