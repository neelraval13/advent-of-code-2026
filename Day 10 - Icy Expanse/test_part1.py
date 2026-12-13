import io
import itertools
import random
import tempfile
import unittest
from collections import deque
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import part1
from part1 import components, parse_regions, minimum_assignment, minimum_instructions, shelter_distances, solve

EXAMPLE = '''###################
#@#...#@....#@....#
#.#.#.#.###.#.#####
#...#.#.#.#.#.#...#
#.#####.#.#.#.#.#.#
#....S#...#S#...#S#
###################

#########################
#@..#.#@....#@..#.#@....#
#.###.#.#####.#.#.#####.#
#.....#.#...#.#.#.#.#...#
#####.#.#.###.###.#.#.###
#....S#....S#....S#....S#
#########################

#########################
#@..#...#@....#.#@......#
#.#.#.#.#.#####.#.#.#####
#.#...#.#.#.....#.#.....#
#.#######.#.###.#.#####.#
#...#...#.#...#.#.#...#.#
#.#.#.###.###.#.#.###.#.#
#.#....S#.....#S#...#..S#
#########################'''


def configuration_bfs(grid):
    """Independent oracle: search actual legal robot-occupancy states."""
    walkable = {(r,c) for r,row in enumerate(grid) for c,ch in enumerate(row) if ch != '#'}
    starts = frozenset((r,c) for r,row in enumerate(grid) for c,ch in enumerate(row) if ch == '@')
    goals = {(r,c) for r,row in enumerate(grid) for c,ch in enumerate(row) if ch == 'S'}
    queue = deque([(starts, 0)])
    seen = {starts}
    while queue:
        state, depth = queue.popleft()
        if state <= goals:
            return depth
        for r,c in state:
            for dest in ((r-1,c),(r+1,c),(r,c-1),(r,c+1)):
                if dest in walkable and dest not in state:
                    nxt = (state - {(r,c)}) | {dest}
                    if nxt not in seen:
                        seen.add(nxt)
                        queue.append((nxt,depth+1))
    return None


class Tests(unittest.TestCase):
    def test_official_regions(self):
        self.assertEqual([minimum_instructions(g) for g in parse_regions(EXAMPLE)], [28,36,48])
    def test_official_product(self):
        self.assertEqual(solve(EXAMPLE), 48384)
    def test_greedy_counterexample(self):
        self.assertEqual(solve('S..@S.@'), 5)
    def test_extra_shelter(self):
        self.assertEqual(solve('S..@S'), 1)
    def test_obstacle_detour(self):
        self.assertEqual(solve('@#S\n...'), 4)
    def test_disconnected(self):
        self.assertEqual(solve('@.S#@S'), 3)
    def test_unreachable(self):
        with self.assertRaises(ValueError):
            solve('@#S')
    def test_insufficient_shelters(self):
        with self.assertRaises(ValueError):
            solve('@@S')
    def test_no_robots(self):
        self.assertEqual(solve('...'), 0)
    def test_invalid_symbol(self):
        with self.assertRaises(ValueError):
            solve('@XS')
    def test_ragged(self):
        with self.assertRaises(ValueError):
            solve('@S\n.')
    def test_empty(self):
        with self.assertRaises(ValueError):
            solve('\n')
    def test_crlf(self):
        self.assertEqual(solve('@S\r\n\r\n@.S\r\n'), 2)
    def test_hungarian_exhaustive_reference(self):
        rng = random.Random(10)
        for _ in range(300):
            n = rng.randint(1,5)
            m = rng.randint(n,6)
            costs = [[rng.randrange(50) for _ in range(m)] for _ in range(n)]
            expected = min(sum(costs[i][j] for i,j in enumerate(p)) for p in itertools.permutations(range(m),n))
            self.assertEqual(minimum_assignment(costs), expected)
    def test_random_mazes_against_legal_moves(self):
        rng = random.Random(100)
        for _ in range(500):
            cells = list(range(12))
            rng.shuffle(cells)
            k = rng.randint(1,3)
            s = rng.randint(k,4)
            tiles = ['.']*12
            for i in cells[:k]: tiles[i] = '@'
            for i in cells[k:k+s]: tiles[i] = 'S'
            for i in cells[k+s:]:
                if rng.random() < .3: tiles[i] = '#'
            grid = tuple(''.join(tiles[i:i+4]) for i in range(0,12,4))
            expected = configuration_bfs(grid)
            with self.subTest(grid=grid):
                if expected is None:
                    with self.assertRaises(ValueError): minimum_instructions(grid)
                else:
                    self.assertEqual(minimum_instructions(grid), expected)


# Added during the independent review. The references below share no code with part1.py.

def board_of(tiles, width):
    return tuple(''.join(tiles[i:i + width]) for i in range(0, len(tiles), width))


def random_board(generator, height, width, robots, shelters, walls):
    """A board with the given numbers of robots and shelters; every other tile is a crystal with probability walls."""
    tiles = ['@'] * robots + ['S'] * shelters
    tiles += ['#' if generator.random() < walls else '.' for _ in range(height * width - len(tiles))]
    generator.shuffle(tiles)
    return board_of(tiles, width)


def relaxed_distances(grid, start):
    """Shortest distances by relaxing every edge until nothing changes (Bellman-Ford, with no queue)."""
    walkable = {(r, c) for r, row in enumerate(grid) for c, tile in enumerate(row) if tile != '#'}
    distance = {start: 0}
    changed = True
    while changed:
        changed = False
        for r, c in walkable:
            for p in ((r + 1, c), (r, c + 1), (r - 1, c), (r, c - 1)):
                if p in distance and distance[p] + 1 < distance.get((r, c), len(walkable) + 1):
                    distance[r, c] = distance[p] + 1
                    changed = True
    return distance


def best_assignment(costs):
    """Minimum assignment by dynamic programming over sets of used columns: (total, column chosen for each row)."""
    best = {0: (0, ())}
    for row in costs:
        following = {}
        for used, (total, columns) in best.items():
            for j, cost in enumerate(row):
                if not used >> j & 1:
                    candidate = (total + cost, columns + (j,))
                    key = used | 1 << j
                    if key not in following or candidate < following[key]:
                        following[key] = candidate
        best = following
    return min(best.values())


def greedy_assignment(costs):
    """The first idea: repeatedly take the cheapest remaining robot and shelter."""
    rows, columns, total = set(range(len(costs))), set(range(len(costs[0]))), 0
    while rows:
        cost, i, j = min((costs[i][j], i, j) for i in rows for j in columns)
        total, rows, columns = total + cost, rows - {i}, columns - {j}
    return total


def identity_bfs(grid, targets):
    """Fewest legal moves that bring robot i to targets[i], for robots numbered in reading order (None if impossible)."""
    start = tuple((r, c) for r, row in enumerate(grid) for c, tile in enumerate(row) if tile == '@')
    queue, seen = deque([(start, 0)]), {start}
    while queue:
        state, depth = queue.popleft()
        if state == tuple(targets):
            return depth
        for i, (r, c) in enumerate(state):
            for dest in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                inside = 0 <= dest[0] < len(grid) and 0 <= dest[1] < len(grid[0])
                if inside and grid[dest[0]][dest[1]] != '#' and dest not in state:
                    following = state[:i] + (dest,) + state[i + 1:]
                    if following not in seen:
                        seen.add(following)
                        queue.append((following, depth + 1))
    return None


def schedule_from_flow(grid, choose):
    """Carry out the README's collision argument: turn an assignment into a schedule of single moves.

    choose(costs) returns the column of the shelter for each robot. The result is the moves, the assignment's
    cost and the number of units of flow cancelled, or None if the assignment uses an unreachable shelter.

    One unit of flow follows a shortest path for each assigned pair, and opposite or cyclic flow is cancelled.
    Then, until no flow is left, a robot whose tile sends flow to an empty tile moves there, using up one unit.
    """
    robots = [(r, c) for r, row in enumerate(grid) for c, tile in enumerate(row) if tile == '@']
    shelters = [(r, c) for r, row in enumerate(grid) for c, tile in enumerate(row) if tile == 'S']
    far = 10**6
    tables = [relaxed_distances(grid, shelter) for shelter in shelters]
    costs = [[table.get(robot, far) for table in tables] for robot in robots]
    chosen = choose(costs)
    total = sum(row[j] for row, j in zip(costs, chosen))
    if total >= far:
        return None
    flow = {}
    for robot, j in zip(robots, chosen):
        here = robot
        while here != shelters[j]:
            r, c = here
            there = next(p for p in ((r, c - 1), (r, c + 1), (r - 1, c), (r + 1, c)) if tables[j].get(p) == tables[j][here] - 1)
            flow[here, there] = flow.get((here, there), 0) + 1
            here = there
    cancelled = 0
    while (cycle := find_cycle(flow)) is not None:
        for edge in cycle:
            flow[edge] -= 1
            cancelled += 1
            if not flow[edge]:
                del flow[edge]
    occupied, moves = set(robots), []
    while flow:
        source, target = next((a, b) for a, b in flow if a in occupied and b not in occupied)
        occupied = occupied - {source} | {target}
        moves.append((source, target))
        flow[source, target] -= 1
        if not flow[source, target]:
            del flow[source, target]
    return moves, total, cancelled


def find_cycle(flow):
    """Some directed cycle of edges carrying flow, or None."""
    following = {}
    for a, b in flow:
        following.setdefault(a, []).append(b)
    finished = set()
    for start in following:
        path, stack = [start], [iter(following[start])]
        while stack and start not in finished:
            step = next(stack[-1], None)
            if step is None:
                finished.add(path.pop())
                stack.pop()
            elif step in path:
                loop = path[path.index(step):] + [step]
                return list(zip(loop, loop[1:]))
            elif step not in finished:
                path.append(step)
                stack.append(iter(following.get(step, ())))
    return None


def run_main(module, text, arguments=None):
    """Run a solver's main() on a temporary input file (a missing file if text is None).

    With arguments None, the file takes the place of the default input; otherwise '{}' in the arguments is its path.
    """
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'synthetic.txt'
        if text is not None:
            path.write_text(text)
        argv = ['solver'] + [argument.replace('{}', str(path)) for argument in arguments or ()]
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(module, 'INPUT_PATH', path), patch('sys.argv', argv), redirect_stdout(stdout), redirect_stderr(stderr):
            status = module.main()
    return status, stdout.getvalue(), stderr.getvalue()


class ParsingTests(unittest.TestCase):
    def test_separators_between_regions(self):
        expected = [('@S',), ('..', '@S')]
        for text in ('@S\n\n..\n@S', '\n\n@S\n\n\n..\n@S\n\n', '@S\n  \t\n..\n@S\n', '@S\r\n\r\n..\r\n@S'):
            with self.subTest(text=text):
                self.assertEqual(parse_regions(text), expected)

    def test_errors_in_any_region(self):
        for text in ('@S\n\n@S\n.', '@S\n\n@s', '@S\n\n@ S', ' @S', '@S ', '', ' \n\t\n'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_regions(text)


class ComponentTests(unittest.TestCase):
    def test_components_against_relaxed_distances(self):
        """Two tiles share a component exactly when one can reach the other; every robot and shelter appears once."""
        generator = random.Random(10_001)
        for _ in range(150):
            grid = random_board(generator, generator.randint(1, 6), generator.randint(4, 7), 2, 2, generator.uniform(0.2, 0.7))
            found = list(components(grid))
            for symbol, index in (('@', 0), ('S', 1)):
                listed = sorted(p for group in found for p in group[index])
                self.assertEqual(listed, [(r, c) for r, row in enumerate(grid) for c, tile in enumerate(row) if tile == symbol])
            for robots, shelters in found:
                for robot in robots:
                    reachable = relaxed_distances(grid, robot)
                    self.assertEqual({p for p in reachable if grid[p[0]][p[1]] == '@'}, set(robots))
                    self.assertEqual({p for p in reachable if grid[p[0]][p[1]] == 'S'}, set(shelters))

    def test_bfs_against_relaxed_distances(self):
        generator = random.Random(10_002)
        longer_than_direct = 0
        for _ in range(150):
            grid = random_board(generator, 6, 7, 1, 5, generator.uniform(0.2, 0.5))
            for robots, shelters in components(grid):
                for robot in robots:
                    expected = relaxed_distances(grid, robot)
                    self.assertEqual(shelter_distances(grid, robot, shelters), [expected[p] for p in shelters])
                    longer_than_direct += sum(expected[p] > abs(p[0] - robot[0]) + abs(p[1] - robot[1]) for p in shelters)
        self.assertGreater(longer_than_direct, 50)  # detours around crystals really occur

    def test_components_do_not_lend_each_other_shelters(self):
        self.assertEqual(solve('@S#SS'), 1)
        with self.assertRaises(ValueError):
            solve('@@S#SS')


class AssignmentTests(unittest.TestCase):
    def test_wide_matrices_against_dynamic_programming(self):
        generator = random.Random(10_003)
        greedy_is_worse = 0
        for _ in range(250):
            n = generator.randint(1, 6)
            m = generator.randint(n, n + 5)
            largest = generator.choice((1, 3, 10, 1000))  # small ranges give many zeros and ties
            costs = [[generator.randint(0, largest) for _ in range(m)] for _ in range(n)]
            expected, _ = best_assignment(costs)
            self.assertEqual(minimum_assignment(costs), expected)
            greedy_is_worse += greedy_assignment(costs) > expected
        self.assertGreater(greedy_is_worse, 25)

    def test_fixed_cases(self):
        cases = [
            ([], 0),
            ([[7]], 7),
            ([[0, 0, 0], [0, 0, 0]], 0),
            ([[4] * 5] * 5, 20),
            ([[9, 8, 1, 7]], 1),
            ([[1, 2, 50], [1, 50, 50], [50, 1, 3]], 6),  # each robot's nearest shelter would be shared
            ([[1, 2], [2, 100]], 4),  # greedy takes 1 first and pays 101
        ]
        for costs, expected in cases:
            with self.subTest(costs=costs):
                self.assertEqual(minimum_assignment(costs), expected)
        self.assertEqual(greedy_assignment([[1, 2], [2, 100]]), 101)

    def test_large_integers_are_exact(self):
        big = 10**30
        self.assertEqual(minimum_assignment([[big + 1, big + 2], [big + 2, big + 4]]), 2 * big + 4)

    def test_changes_with_a_known_effect(self):
        """Reordering rows or columns changes nothing; adding a constant to one row adds it once."""
        generator = random.Random(10_004)
        for _ in range(50):
            costs = [[generator.randint(0, 20) for _ in range(6)] for _ in range(4)]
            total, copy = minimum_assignment(costs), [row[:] for row in costs]
            order = generator.sample(range(6), 6)
            self.assertEqual(minimum_assignment([[row[j] for j in order] for row in costs[::-1]]), total)
            self.assertEqual(minimum_assignment([[c + 17 for c in costs[0]]] + costs[1:]), total + 17)
            self.assertEqual(costs, copy)

    def test_invalid_matrices(self):
        for costs in ([[1], [2]], [[], []], [[1, 2], [3]]):
            with self.subTest(costs=costs), self.assertRaises(ValueError):
                minimum_assignment(costs)


class CollisionTests(unittest.TestCase):
    def test_every_tiny_board(self):
        """All 8,192 boards of 1 x 6 and 2 x 3 tiles, against search over legal robot positions."""
        for width in (6, 3):
            for tiles in itertools.product('.#@S', repeat=6):
                grid = board_of(tiles, width)
                try:
                    actual = minimum_instructions(grid)
                except ValueError:
                    actual = None
                if actual != configuration_bfs(grid):
                    self.fail(f'{grid}: {actual}')

    def test_an_optimal_assignment_may_need_its_robots_exchanged(self):
        """In the corridor @@SS both assignments cost 4, but only one can be carried out: robots cannot pass each other.
        The cost is still right, because robots are interchangeable."""
        grid = ('@@SS',)
        self.assertEqual(minimum_instructions(grid), 4)
        self.assertEqual(configuration_bfs(grid), 4)
        self.assertEqual(identity_bfs(grid, [(0, 2), (0, 3)]), 4)
        self.assertIsNone(identity_bfs(grid, [(0, 3), (0, 2)]))

    def check_schedule(self, grid, moves):
        """Replay single moves: each goes to an empty neighbouring tile, and every robot ends on a shelter."""
        occupied = {(r, c) for r, row in enumerate(grid) for c, tile in enumerate(row) if tile == '@'}
        robots = len(occupied)
        for source, target in moves:
            self.assertIn(source, occupied)
            self.assertNotIn(target, occupied)
            self.assertNotEqual(grid[target[0]][target[1]], '#')
            self.assertEqual(abs(source[0] - target[0]) + abs(source[1] - target[1]), 1)
            occupied = occupied - {source} | {target}
        self.assertEqual(len(occupied), robots)
        self.assertTrue(all(grid[r][c] == 'S' for r, c in occupied))

    def test_schedules_built_by_the_flow_argument(self):
        """The README's proof, carried out. From an optimal assignment, the schedule is legal and uses exactly the
        minimum number of moves, with no flow to cancel. From any other, it never uses more than that assignment's cost."""
        generator = random.Random(10_005)
        checked = left_a_shelter = cancelled_flow = shorter = 0
        for _ in range(200):
            robots = generator.randint(2, 6)
            grid = random_board(generator, 5, 7, robots, robots + generator.randint(0, 2), generator.uniform(0, 0.35))
            optimal = schedule_from_flow(grid, lambda costs: best_assignment(costs)[1])
            if optimal is None:
                continue
            moves, total, cancelled = optimal
            self.check_schedule(grid, moves)
            self.assertEqual((len(moves), total, cancelled), (minimum_instructions(grid), len(moves), 0))
            checked += 1
            left_a_shelter += any(grid[r][c] == 'S' for (r, c), _ in moves)
            arbitrary = schedule_from_flow(grid, lambda costs: generator.sample(range(len(costs[0])), len(costs)))
            if arbitrary is not None:
                moves, total, cancelled = arbitrary
                self.check_schedule(grid, moves)
                self.assertEqual(len(moves), total - cancelled)
                self.assertGreaterEqual(len(moves), minimum_instructions(grid))
                cancelled_flow += cancelled > 0
                shorter += len(moves) < total
        self.assertGreater(min(checked, left_a_shelter, cancelled_flow, shorter), 20)

    def test_cancelling_opposite_flow(self):
        """In S@@S, sending each robot to the far shelter costs 4; cancelling the two opposite units leaves 2 moves."""
        moves, total, cancelled = schedule_from_flow(('S@@S',), lambda costs: (1, 0))
        self.check_schedule(('S@@S',), moves)
        self.assertEqual((len(moves), total, cancelled), (2, 4, 2))


class SolveTests(unittest.TestCase):
    def test_regions_multiply_and_components_add(self):
        self.assertEqual(solve('@.S#@S\n\n@...S'), 3 * 4)
        self.assertEqual(solve('@.S\n\n...\n\n@S'), 0)  # a region without robots needs no instructions

    def test_repeated_calls(self):
        self.assertEqual([solve(EXAMPLE) for _ in range(3)], [48384] * 3)


class MainTests(unittest.TestCase):
    def test_output(self):
        self.assertEqual(run_main(part1, EXAMPLE), (0, '48384\n', ''))
        self.assertEqual(run_main(part1, EXAMPLE, ['{}']), (0, '48384\n', ''))

    def test_errors(self):
        cases = [
            (None, None, 'synthetic.txt'), ('', None, '^No regions supplied\n$'), ('@S\n.', None, '^Region must be rectangular\n$'),
            ('@XS', None, '^Invalid tile in region\n$'), ('@S', ['{}', 'extra'], '^Usage: '),
            ('@#S', None, '^Not enough reachable shelters in a component\n$'),
            ('@@S', None, '^Not enough reachable shelters in a component\n$'),
        ]
        for text, arguments, message in cases:
            with self.subTest(text=text, arguments=arguments):
                status, stdout, stderr = run_main(part1, text, arguments)
                self.assertEqual((status, stdout), (1, ''))
                self.assertRegex(stderr, message)


if __name__ == '__main__': unittest.main()
