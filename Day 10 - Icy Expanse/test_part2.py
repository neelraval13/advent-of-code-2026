"""Independent forward BFS and replay tests for broadcast movement."""
from collections import deque
from itertools import combinations, product
import random
import unittest

import part2
from part1 import components, parse_regions
from part2 import shortest_broadcast, solve, build_mazes, pattern_database
from test_part1 import EXAMPLE, board_of, run_main


def step(grid,state,command):
    dr,dc = {'U':(-1,0),'D':(1,0),'L':(0,-1),'R':(0,1)}[command]
    return tuple((r+dr,c+dc) if 0<=r+dr<len(grid) and 0<=c+dc<len(grid[0]) and grid[r+dr][c+dc]!='#' else (r,c) for r,c in state)


def positions(grid, symbol):
    return tuple((r,c) for r,row in enumerate(grid) for c,ch in enumerate(row) if ch==symbol)


def reference(grid):
    start = positions(grid,'@'); goals=set(positions(grid,'S'))
    q=deque([(start,0)]); seen={start}
    while q:
        state,d=q.popleft()
        if set(state)<=goals: return d
        for cmd in 'UDLR':
            nxt=step(grid,state,cmd)
            if nxt not in seen:
                seen.add(nxt);q.append((nxt,d+1))
    return None


def replay(grid, sequence):
    state=positions(grid,'@')
    for cmd in sequence: state=step(grid,state,cmd)
    return set(state)<=set(positions(grid,'S'))


class Tests(unittest.TestCase):
    def test_examples(self):
        self.assertEqual([shortest_broadcast(g) for g in parse_regions(EXAMPLE)],[21,16,34])
    def test_product(self):
        self.assertEqual(solve(EXAMPLE),11424)
    def test_reference_examples(self):
        self.assertEqual([reference(g) for g in parse_regions(EXAMPLE)],[21,16,34])
    def test_single(self): self.assertEqual(solve('@..S'),3)
    def test_simultaneous(self): self.assertEqual(solve('@.S#@.S'),2)
    def test_conflicting_directions(self):
        # Identical corridors, opposite goals: every command preserves ordering.
        self.assertIsNone(reference(('@.S#S.@',)))
        with self.assertRaises(ValueError): solve('@.S#S.@')
    def test_blocked_and_waiting(self): self.assertEqual(solve('@S#@...S'),4)
    def test_no_robots(self): self.assertEqual(solve('...'),0)
    def test_shared_component_unsupported(self):
        with self.assertRaises(ValueError): solve('@@SS')
    def test_unreachable(self):
        with self.assertRaises(ValueError): solve('@#S')
    def test_unsynchronizable(self):
        with self.assertRaises(ValueError): solve('@.#@S\n.S#..')
    def test_shelter_is_not_absorbing(self):
        grid=parse_regions(EXAMPLE)[0]
        state=positions(grid,'@'); goals=set(positions(grid,'S'))
        left_shelter=False
        for cmd in 'RRRRDLLLLDDDDRRUURRDD':
            nxt=step(grid,state,cmd)
            left_shelter |= any(p in goals and q not in goals for p,q in zip(state,nxt))
            state=nxt
        self.assertTrue(left_shelter)
        self.assertTrue(set(state)<=goals)
        self.assertEqual(shortest_broadcast(grid),21)
    def test_patterns_agree(self):
        for g in parse_regions(EXAMPLE):
            self.assertEqual(shortest_broadcast(g,1),shortest_broadcast(g,2))
    def test_witness(self):
        for g in parse_regions(EXAMPLE):
            stats={}; n=shortest_broadcast(g,stats=stats)
            self.assertEqual(len(stats['sequence']),n)
            self.assertTrue(replay(g,stats['sequence']))
    def test_random(self):
        rng=random.Random(10)
        for _ in range(200):
            k=rng.randrange(1,4); blocks=[]
            for i in range(k):
                tiles=['.']*6; a,b=rng.sample(range(6),2);tiles[a]='@';tiles[b]='S'
                blocks.append([''.join(tiles[:3]),''.join(tiles[3:])])
            grid=tuple('#'.join(b[r] for b in blocks) for r in range(2))
            expected=reference(grid)
            if expected is None:
                with self.assertRaises(ValueError): shortest_broadcast(grid)
            else:
                self.assertEqual(shortest_broadcast(grid),expected)
    def test_predecessors(self):
        for m in build_mazes(parse_regions('@..\n.#S')[0]):
            for d in range(4):
                for j,prev in enumerate(m.predecessors[d]):
                    self.assertEqual(set(prev),{i for i,row in enumerate(m.moves) if row[d]==j})


# Added during the independent review. Everything below works on coordinates, through step() above,
# and uses production's numbered positions only where those numbers are themselves being checked.

# Every pair of these three robots can be synchronized (in 6, 4 and 3 broadcasts), but not all three together.
PAIRS_ONLY = ('..S#.####S#', '@###S.@#..@')
# The second robot has to enter its shelter, leave it and come back: LLR.
MUST_LEAVE_SHELTER = ('@S#.S@.',)
# With individual patterns, the search first reaches some state by a longer route and must accept the improvement.
IMPROVED_COST = ('.#.@#@S.#', '#S..##.##')
# The same with pairwise patterns.
IMPROVED_COST_PAIRS = ('..#.#..S.#.S..', '.@.S##.#@####@')


def random_room(generator, height, width, walls):
    """A room with crystals, one robot and one shelter that the robot can reach."""
    while True:
        tiles = ['#' if generator.random() < walls else '.' for _ in range(height * width)]
        free = [i for i, tile in enumerate(tiles) if tile == '.']
        if len(free) < 2:
            continue
        robot, shelter = generator.sample(free, 2)
        tiles[robot], tiles[shelter] = '@', 'S'
        room = board_of(tiles, width)
        if reference(room) is not None:
            return room


def join_rooms(rooms):
    return tuple('#'.join(room[r] for room in rooms) for r in range(len(rooms[0])))


def random_region(generator, robots, height, width, walls):
    return join_rooms([random_room(generator, height, width, walls) for _ in range(robots)])


def planted_region(generator, robots, height, width, walls, length):
    """A region that can be solved for certain: the shelters are put where random broadcasts leave the robots.

    Each robot starts in a connected area of at least half its room. The answer is at most length.
    """
    while True:
        starts = []
        while len(starts) < robots:
            room = board_of(['#' if generator.random() < walls else '.' for _ in range(height * width)], width)
            robot = generator.randrange(height), generator.randrange(width)
            if room[robot[0]][robot[1]] == '.' and 2 * len(reachable_tiles(room, robot)) >= height * width:
                starts.append((room, robot))
        commands, finished = [generator.choice('UDLR') for _ in range(length)], []
        for room, robot in starts:
            end = (robot,)
            for command in commands:
                end = step(room, end, command)
            rows = [list(row) for row in room]
            rows[robot[0]][robot[1]], rows[end[0][0]][end[0][1]] = '@', 'S'
            finished.append([''.join(row) for row in rows])
        if all('@' in ''.join(room) for room in finished):  # no robot may end where it started
            return join_rooms(finished)


def attempt(grid, pattern_size=2, stats=None):
    """The answer, or None if the robots cannot be synchronized."""
    try:
        return shortest_broadcast(grid, pattern_size, stats=stats)
    except ValueError as error:
        if str(error) != 'No broadcast sequence reaches all shelters':
            raise
        return None


def coordinates(grid, maze, robot):
    """The tile of each numbered position, found by following the maze's moves and the grid side by side."""
    tiles = {maze.start: robot}
    pending = [maze.start]
    for i in pending:
        for command, j in zip('UDLR', maze.moves[i]):
            tile, = step(grid, (tiles[i],), command)
            if j not in tiles:
                tiles[j] = tile
                pending.append(j)
            elif tiles[j] != tile:
                raise AssertionError(f'position {j} is both {tiles[j]} and {tile}')
    return tiles


def reachable_tiles(grid, robot):
    tiles = [robot]
    for tile in tiles:
        tiles += [following for command in 'UDLR' for following in step(grid, (tile,), command) if following not in tiles]
    return tiles


def exact_distances(grid, robots):
    """Fewest broadcasts that put all the given robots in shelters, from every combination of positions.

    Only forward moves are used: the state graph is built one broadcast at a time, then searched backwards
    from the goal as an ordinary graph. Combinations that cannot reach the goal are left out.
    """
    shelters = set(positions(grid, 'S'))
    reached_from, distance, queue = {}, {}, deque()
    for state in product(*(reachable_tiles(grid, robot) for robot in robots)):
        for command in 'UDLR':
            reached_from.setdefault(step(grid, state, command), []).append(state)
        if set(state) <= shelters:
            distance[state] = 0
            queue.append(state)
    while queue:
        state = queue.popleft()
        for earlier in reached_from.get(state, ()):
            if earlier not in distance:
                distance[earlier] = distance[state] + 1
                queue.append(earlier)
    return distance


def robots_in_maze_order(grid):
    return [robots[0] for robots, _ in components(grid) if robots]


class MazeTests(unittest.TestCase):
    def test_moves_against_coordinates(self):
        """The numbered positions are the robot's tiles, one number each, and every move agrees with the grid."""
        generator = random.Random(10_101)
        blocked = 0
        for _ in range(100):
            grid = random_region(generator, 3, generator.randint(2, 4), generator.randint(2, 4), 0.3)
            mazes = build_mazes(grid)
            self.assertEqual(len(mazes), 3)
            for maze, robot in zip(mazes, robots_in_maze_order(grid)):
                tiles = coordinates(grid, maze, robot)
                self.assertEqual(sorted(tiles), list(range(len(maze.moves))))
                self.assertEqual(sorted(tiles.values()), sorted(reachable_tiles(grid, robot)))
                self.assertEqual(grid[tiles[maze.goal][0]][tiles[maze.goal][1]], 'S')
                blocked += sum(j == i for i, row in enumerate(maze.moves) for j in row)
        self.assertGreater(blocked, 500)

    def test_predecessors_are_the_exact_inverse(self):
        """Under each command every position has one successor, so it appears in exactly one predecessor list."""
        generator = random.Random(10_102)
        for _ in range(50):
            for maze in build_mazes(random_region(generator, 2, 3, 4, 0.3)):
                for d in range(4):
                    listed = [(i, j) for j, earlier in enumerate(maze.predecessors[d]) for i in earlier]
                    self.assertEqual(sorted(listed), [(i, row[d]) for i, row in enumerate(maze.moves)])

    def test_blocked_moves_have_two_predecessors_or_none(self):
        """In the corridor @.S, moving right ends on S both from its neighbour and, blocked by the wall, from S itself;
        nothing ends on @. So stepping back in the opposite direction is not the inverse of a broadcast."""
        grid, right = ('@.S',), 3
        maze, = build_mazes(grid)
        tiles = coordinates(grid, maze, (0, 0))
        earlier = {tiles[j][1]: sorted(tiles[i][1] for i in group) for j, group in enumerate(maze.predecessors[right])}
        self.assertEqual(earlier, {0: [], 1: [0], 2: [1, 2]})

    def test_components_without_robots_are_ignored(self):
        self.assertEqual(len(build_mazes(('@S#S#...#S@',))), 2)

    def test_unsupported_components(self):
        for rows in (('@@SS',), ('@S.S',), ('@..',), ('@S@',), ('@S#@@S',), ('@S', '##', '@.')):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, '^Part 2 requires one robot and one shelter'):
                shortest_broadcast(rows)


class PatternTests(unittest.TestCase):
    def test_every_pattern_distance_is_exact(self):
        """For every subset of robots and every combination of positions, against the independent graph search."""
        generator = random.Random(10_103)
        unreachable = reachable = 0
        for _ in range(12):
            grid = random_region(generator, 3, 2, generator.randint(3, 4), 0.25)
            mazes, robots = build_mazes(grid), robots_in_maze_order(grid)
            tiles = [coordinates(grid, maze, robot) for maze, robot in zip(mazes, robots)]
            for size in (1, 2, 3):
                for chosen in combinations(range(3), size):
                    pattern = pattern_database(mazes, chosen)
                    exact = exact_distances(grid, [robots[i] for i in chosen])
                    for state in product(*(range(len(maze.moves)) for maze in mazes)):
                        expected = exact.get(tuple(tiles[i][state[i]] for i in chosen), -1)
                        if pattern.distance(state) != expected:
                            self.fail(f'{grid} {chosen} {state}: {pattern.distance(state)}, not {expected}')
                        unreachable += expected < 0
                        reachable += expected >= 0
        self.assertGreater(min(unreachable, reachable), 1000)

    def test_storage(self):
        """One entry of four bytes for each combination of positions, whatever the rooms' sizes."""
        mazes = build_mazes(('@.S#@S#...@.S',))
        self.assertEqual([len(maze.moves) for maze in mazes], [3, 2, 6])
        for chosen, entries in (((0,), 3), ((1, 2), 12), ((2, 0), 18), ((0, 1, 2), 36)):
            distances = pattern_database(mazes, chosen).distances
            self.assertEqual((len(distances), distances.itemsize), (entries, 4))

    def test_heuristic_is_admissible_and_consistent(self):
        """For every joint state and broadcast: zero at the goal, never above the exact distance, and never falling
        by more than one. If a projection cannot reach its goal, neither can the state, nor any state after it."""
        generator = random.Random(10_104)
        strict = infinite = 0
        for _ in range(12):
            grid = random_region(generator, 3, 2, 4, 0.25)
            mazes, robots = build_mazes(grid), robots_in_maze_order(grid)
            tiles = [coordinates(grid, maze, robot) for maze, robot in zip(mazes, robots)]
            exact = exact_distances(grid, robots)
            previous = None
            for size in (1, 2):
                patterns = [pattern_database(mazes, chosen) for chosen in combinations(range(3), size)]
                estimate = {}
                for state in product(*(range(len(maze.moves)) for maze in mazes)):
                    distances = [pattern.distance(state) for pattern in patterns]
                    estimate[state] = float('inf') if min(distances) < 0 else max(distances)
                for state, value in estimate.items():
                    actual = exact.get(tuple(tiles[i][j] for i, j in enumerate(state)), float('inf'))
                    self.assertLessEqual(value, actual)
                    for d in range(4):
                        self.assertLessEqual(value, 1 + estimate[tuple(maze.moves[j][d] for maze, j in zip(mazes, state))])
                    strict += value < actual < float('inf')
                    infinite += value == float('inf')
                self.assertEqual(estimate[tuple(maze.goal for maze in mazes)], 0)
                if previous is not None:
                    self.assertTrue(all(estimate[state] >= previous[state] for state in estimate))  # pairs are stronger
                previous = estimate
        self.assertGreater(min(strict, infinite), 100)


class SearchTests(unittest.TestCase):
    def check_witness(self, grid, answer, stats):
        """The witness reaches the shelters in exactly the stated number of broadcasts, and never repeats a state."""
        self.assertEqual(len(stats['sequence']), answer)
        states = [positions(grid, '@')]
        for command in stats['sequence']:
            states.append(step(grid, states[-1], command))
        self.assertTrue(set(states[-1]) <= set(positions(grid, 'S')))
        self.assertEqual(len(set(states)), len(states))

    def test_random_mazes_with_crystals(self):
        """Three and four robots in rooms with inner walls, with every pattern size, so that the A* search really runs."""
        generator = random.Random(10_105)
        seen = {'solved': 0, 'rejected by a pair': 0, 'rejected by the search': 0, 'states beyond the path': 0}
        for case in range(160):
            robots = 4 if case % 8 == 0 else 3
            height, width = generator.choice(((2, 3), (3, 3)) if robots == 4 else ((2, 4), (3, 3), (3, 4)))
            rooms = [random_room(generator, height, width, 0.3) for _ in range(robots)]
            grid = join_rooms(rooms)
            expected = reference(grid)
            for size in range(1, robots + 2):
                stats = {}
                with self.subTest(grid=grid, size=size):
                    self.assertEqual(attempt(grid, size, stats), expected)
                    if expected is not None:
                        self.check_witness(grid, expected, stats)
                        if size == 2:
                            seen['states beyond the path'] += stats['expanded'] > expected
            if expected is not None:
                seen['solved'] += 1
            elif any(reference(join_rooms(pair)) is None for pair in combinations(rooms, 2)):
                seen['rejected by a pair'] += 1
            else:
                seen['rejected by the search'] += 1
        self.assertTrue(seen['solved'] >= 60 and all(count >= 5 for count in seen.values()), seen)

    def test_planted_regions_beyond_the_reference(self):
        """Five and six robots in 5 x 5 rooms: too many joint states for the forward search, but known to be solvable.
        Different patterns must agree, and every witness must work."""
        generator = random.Random(10_106)
        for robots, sizes in ((5, (1, 2)), (5, (1, 2)), (5, (1, 2)), (5, (1, 2, 3)), (6, (2, 3))):
            grid = planted_region(generator, robots, 5, 5, 0.25, 40)
            answers, expanded = [], []
            for size in sizes:
                stats = {}
                answers.append(shortest_broadcast(grid, size, stats=stats))
                self.check_witness(grid, answers[-1], stats)
                expanded.append(stats['expanded'])
            self.assertEqual(len(set(answers)), 1)
            self.assertLessEqual(answers[0], 40)
            self.assertEqual(expanded, sorted(expanded, reverse=True))  # larger patterns never needed more states here

    def test_every_tiny_corridor(self):
        """All 16,384 boards of one row and seven tiles: the right answer, or the right reason for having none."""
        for tiles in product('.#@S', repeat=7):
            grid = (''.join(tiles),)
            occupied = [part for part in grid[0].split('#') if '@' in part]
            try:
                actual = shortest_broadcast(grid)
            except ValueError as error:
                actual = str(error)
            if any((part.count('@'), part.count('S')) != (1, 1) for part in occupied):
                expected = 'Part 2 requires one robot and one shelter per occupied component'
            else:
                expected = reference(grid)
                if expected is None:
                    expected = 'No broadcast sequence reaches all shelters'
            if actual != expected:
                self.fail(f'{grid}: {actual}, not {expected}')

    def test_pairs_can_synchronize_but_not_all_three(self):
        robots = positions(PAIRS_ONLY, '@')
        self.assertEqual(sorted(exact_distances(PAIRS_ONLY, pair)[pair] for pair in combinations(robots, 2)), [3, 4, 6])
        self.assertIsNone(reference(PAIRS_ONLY))
        for size in (1, 2, 3):
            self.assertIsNone(attempt(PAIRS_ONLY, size))

    def test_a_robot_may_have_to_leave_its_shelter(self):
        stats = {}
        self.assertEqual(shortest_broadcast(MUST_LEAVE_SHELTER, stats=stats), 3)
        self.assertEqual(stats['sequence'], 'LLR')
        shelters = set(positions(MUST_LEAVE_SHELTER, 'S'))

        def fewest(following):
            """Breadth-first search with another movement rule, where following(state, moved) may return None."""
            queue, seen = deque([(positions(MUST_LEAVE_SHELTER, '@'), 0)]), set()
            while queue:
                state, depth = queue.popleft()
                if set(state) <= shelters:
                    return depth
                for command in 'UDLR':
                    moved = following(state, step(MUST_LEAVE_SHELTER, state, command))
                    if moved is not None and moved not in seen:
                        seen.add(moved)
                        queue.append((moved, depth + 1))
            return None

        def leaves(state, moved):
            return any(p in shelters and p != q for p, q in zip(state, moved))

        self.assertIsNone(fewest(lambda state, moved: None if leaves(state, moved) else moved))
        # If shelters held their robots, two broadcasts would be enough: a different puzzle, with a different answer.
        self.assertEqual(fewest(lambda state, moved: tuple(p if p in shelters else q for p, q in zip(state, moved))), 2)

    def test_opposite_directions_can_still_be_reconciled_by_walls(self):
        """The robots need to go opposite ways. In equal corridors they never can; a wall lets one wait for the other."""
        self.assertIsNone(attempt(('@.S#S.@',)))
        self.assertEqual(attempt(('@S..#.S@.',)), 3)

    def test_improved_costs_are_accepted(self):
        for grid, size, expected in ((IMPROVED_COST, 1, 5), (IMPROVED_COST_PAIRS, 2, 9)):
            with self.subTest(grid=grid):
                stats = {}
                self.assertEqual(reference(grid), expected)
                self.assertEqual(shortest_broadcast(grid, size, stats=stats), expected)
                self.check_witness(grid, expected, stats)

    def test_one_broadcast_costs_one_however_many_robots_move(self):
        for robots in (1, 2, 3, 6):
            self.assertEqual(solve('#'.join(['@...S'] * robots)), 4)

    def test_full_pattern_needs_no_search(self):
        """One pattern for every choice of robots; once a single pattern holds them all, its distance is the answer."""
        grid = join_rooms([('@.S',)] * 4)
        for size, patterns in ((1, 4), (2, 6), (3, 4), (4, 1), (5, 1), (50, 1)):
            with self.subTest(size=size):
                stats = {}
                self.assertEqual(shortest_broadcast(grid, size, stats=stats), 2)
                self.assertEqual((stats['patterns'], stats['expanded'] == 0), (patterns, size >= 4))

    def test_invalid_pattern_sizes(self):
        for size in (0, -1):
            with self.subTest(size=size), self.assertRaisesRegex(ValueError, '^pattern_size must be positive$'):
                shortest_broadcast(('@S',), size)

    def test_statistics_are_complete_for_every_kind_of_region(self):
        """A reused dictionary must not keep an earlier region's witness (found during the review)."""
        stats = {}
        for rows, answer in ((('@..S#@..S#@..S',), 3), (('@.S',), 2), (('...',), 0)):
            with self.subTest(rows=rows):
                self.assertEqual(shortest_broadcast(rows, stats=stats), answer)
                self.assertEqual(set(stats), {'expanded', 'patterns', 'visited', 'sequence'})
                self.assertEqual(len(stats['sequence']), answer)
                if len(positions(rows, '@')) < 3:
                    self.assertEqual((stats['expanded'], stats['visited']), (0, 0))

    def test_repeated_calls_are_independent(self):
        grid = parse_regions(EXAMPLE)[2]
        results = []
        for size in (2, 1, 2, 1):
            stats = {}
            results.append((shortest_broadcast(grid, size, stats=stats), stats))
            attempt(PAIRS_ONLY)
        self.assertEqual(results[0], results[2])
        self.assertEqual(results[1], results[3])
        self.assertEqual({answer for answer, _ in results}, {34})


class MainTests(unittest.TestCase):
    def test_output(self):
        self.assertEqual(run_main(part2, EXAMPLE), (0, '11424\n', ''))
        self.assertEqual(run_main(part2, EXAMPLE, ['{}']), (0, '11424\n', ''))

    def test_errors(self):
        cases = [
            (None, None, 'synthetic.txt'), ('', None, '^No regions supplied\n$'), ('@XS', None, '^Invalid tile in region\n$'),
            ('@S', ['{}', 'extra'], '^Usage: '), ('@@SS', None, '^Part 2 requires one robot and one shelter per occupied component\n$'),
            ('@.S#S.@', None, '^No broadcast sequence reaches all shelters\n$'),
            ('\n'.join(PAIRS_ONLY), None, '^No broadcast sequence reaches all shelters\n$'),
        ]
        for text, arguments, message in cases:
            with self.subTest(text=text, arguments=arguments):
                status, stdout, stderr = run_main(part2, text, arguments)
                self.assertEqual((status, stdout), (1, ''))
                self.assertRegex(stderr, message)


if __name__=='__main__': unittest.main()
