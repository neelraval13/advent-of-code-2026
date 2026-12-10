"""Tests for Day 9, Part 1, using only the official examples and synthetic boards.

Expected values come from the official examples, hand calculations in the
comments, boards built complete and then damaged, an independent
repeated-sweep reference solver with its own truth table and printing-time
calculation, and an exhaustive enumeration of every valid completion of
tiny boards. The production code is never used to generate an expected
result.
"""

import io
import itertools
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import part1

OFFICIAL_EXAMPLES = [
    (
        "...#..\n......\nF...F.\nL..7..\n......\n...#..\n",
        ["F-7#F7", "L.....", "F..JF.", "L..7..", "F.....", "L-J#LJ"],
        290521,
    ),
    ("F-7\n|#|\nL-J\n", ["F-7", "|#|", "L-J"], 50104),
    (
        "..........\n.|.F..|...\n..|....-..\n...L.F-..J\nL...#...-.\n"
        ".....-...|\n..7#L..|..\n|.........\n..||..-.-.\n..........\n",
        [
            "F7F-.....7",
            "|||F..|L..",
            "..||FJL-..",
            "...LJF-..J",
            "L..7#L..-7",
            "F..JF-.F7|",
            "|F7#L..|||",
            "|||F...JLJ",
            "||||..---7",
            "LJLJL----J",
        ],
        1853455,
    ),
]

# A board whose tile at row 3, column 2 is the same in every valid completion,
# but which the agreed local rule leaves damaged (see the README).
LIMITATION_BOARD = ["....", "L...", "..##", "..##", "....", ".-.."]
LIMITATION_FIXED_POINT = ["F..7", "L..J", "F.##", "..##", "..-7", "L--J"]

# The independent reference's truth table: which sides each shape connects, in the order up, right, down, left.
REFERENCE_SHAPES = {
    "|": (True, False, True, False),
    "-": (False, True, False, True),
    "F": (False, True, True, False),
    "7": (False, False, True, True),
    "L": (True, True, False, False),
    "J": (True, False, False, True),
}
REFERENCE_TIMES = {"|": 2, "-": 3, "F": 5, "7": 7, "L": 11, "J": 13}
NO_SIDES = (False, False, False, False)


class ReferenceContradiction(Exception):
    pass


def rows_of(grid: part1.Grid) -> list[str]:
    return ["".join(row) for row in grid]


def first_difference(actual: list[str], expected: list[str]) -> str | None:
    """Describe the first differing tile of two boards, without building a long diff."""
    if len(actual) != len(expected):
        return f"{len(actual)} rows instead of {len(expected)}"
    for row, (got, wanted) in enumerate(zip(actual, expected)):
        if got != wanted:
            column = next((c for c, (a, b) in enumerate(zip(got, wanted)) if a != b), min(len(got), len(wanted)))
            return f"row {row}, column {column}: {got[column:column + 1]!r} instead of {wanted[column:column + 1]!r}"
    return None


def repair_rows(rows: list[str]) -> tuple[list[str], part1.RepairStatistics]:
    grid, statistics = part1.repair_grid(part1.parse_grid("\n".join(rows)))
    return rows_of(grid), statistics


# Reference solver: repeated full sweeps, with every repair of a sweep applied together afterwards.


def reference_side_tile(board: list[list[str]], row: int, column: int, side: int) -> str | None:
    """The tile on one side (0 up, 1 right, 2 down, 3 left), or None off the board."""
    if side == 0:
        row -= 1
    elif side == 1:
        column += 1
    elif side == 2:
        row += 1
    else:
        column -= 1
    if row < 0 or column < 0 or row >= len(board) or column >= len(board[0]):
        return None
    return board[row][column]


def reference_options(board: list[list[str]], row: int, column: int) -> list[str]:
    states = []
    for side in range(4):
        tile = reference_side_tile(board, row, column, side)
        if tile is None or tile == "#":
            states.append("never")
        elif tile == ".":
            states.append("maybe")
        elif REFERENCE_SHAPES[tile][(side + 2) % 4]:
            states.append("must")
        else:
            states.append("never")
    options = []
    for shape, sides in REFERENCE_SHAPES.items():
        if all(not (state == "must" and not sides[side]) and not (state == "never" and sides[side]) for side, state in enumerate(states)):
            options.append(shape)
    return options


def reference_check(board: list[list[str]]) -> None:
    for row in range(len(board)):
        for column in range(len(board[0])):
            tile = board[row][column]
            if tile in ("#", "."):
                continue
            for side in range(4):
                if not REFERENCE_SHAPES[tile][side]:
                    continue
                other = reference_side_tile(board, row, column, side)
                if other is None or other == "#" or (other != "." and not REFERENCE_SHAPES[other][(side + 2) % 4]):
                    raise ReferenceContradiction((row, column, side))


def reference_repair(rows: list[str]) -> tuple[list[str], int, int]:
    """Repair by full sweeps until a sweep finds nothing; return the board, the sweeps and the evaluations."""
    board = [list(row) for row in rows]
    reference_check(board)
    sweeps = evaluations = 0
    while True:
        sweeps += 1
        repairs = []
        for row in range(len(board)):
            for column in range(len(board[0])):
                if board[row][column] != ".":
                    continue
                evaluations += 1
                options = reference_options(board, row, column)
                if not options:
                    raise ReferenceContradiction((row, column))
                if len(options) == 1:
                    repairs.append((row, column, options[0]))
        if not repairs:
            return ["".join(row) for row in board], sweeps, evaluations
        for row, column, shape in repairs:
            board[row][column] = shape
        reference_check(board)


def reference_printing_time(rows: list[str]) -> int:
    total = 0
    for column in range(len(rows[0])):
        for row in range(len(rows)):
            tile = rows[row][column]
            if tile in REFERENCE_TIMES:
                total += REFERENCE_TIMES[tile] * (row + 1 + column * 1000)
    return total


def random_order_repair(rows: list[str], generator: random.Random) -> list[str]:
    """Local propagation that always takes a random pending tile, using the reference's candidates."""
    board = [list(row) for row in rows]
    reference_check(board)
    pending = [(r, c) for r in range(len(board)) for c in range(len(board[0])) if board[r][c] == "."]
    while pending:
        row, column = pending.pop(generator.randrange(len(pending)))
        if board[row][column] != ".":
            continue
        options = reference_options(board, row, column)
        if not options:
            raise ReferenceContradiction((row, column))
        if len(options) == 1:
            board[row][column] = options[0]
            for d_row, d_column in ((-1, 0), (0, 1), (1, 0), (0, -1)):
                r, c = row + d_row, column + d_column
                if 0 <= r < len(board) and 0 <= c < len(board[0]) and board[r][c] == ".":
                    pending.append((r, c))
    return ["".join(row) for row in board]


# Planted boards: valid complete boards, built first and damaged afterwards.


def shape_from_sides(sides: list[bool]) -> str:
    return next(shape for shape, shape_sides in REFERENCE_SHAPES.items() if list(shape_sides) == sides)


def tree_loop_board(
    generator: random.Random,
    macro_rows: int,
    macro_columns: int,
    obstruction_density: float = 0.0,
    merge_probability: float = 1.0,
    closed_cells: frozenset[tuple[int, int]] = frozenset(),
) -> list[str]:
    """A valid complete board of 2 * macro_rows by 2 * macro_columns tiles.

    Each 2x2 macro cell is either four obstructions (chosen at random, or
    listed in closed_cells) or, to begin with, a small loop F7/LJ.
    Neighbouring loops are then merged along a random forest: each merge
    replaces the two parallel links on the shared side by two links across
    it, which joins two loops into one. With merge_probability 1 every group
    of touching cells becomes one large winding loop; with 0 the board is a
    tiling of small loops.
    """
    open_cells = {
        (i, j)
        for i in range(macro_rows)
        for j in range(macro_columns)
        if generator.random() >= obstruction_density and (i, j) not in closed_cells
    }
    sides: dict[tuple[int, int], list[bool]] = {}
    for i, j in open_cells:
        sides[(2 * i, 2 * j)] = list(REFERENCE_SHAPES["F"])
        sides[(2 * i, 2 * j + 1)] = list(REFERENCE_SHAPES["7"])
        sides[(2 * i + 1, 2 * j)] = list(REFERENCE_SHAPES["L"])
        sides[(2 * i + 1, 2 * j + 1)] = list(REFERENCE_SHAPES["J"])
    parent = {cell: cell for cell in open_cells}

    def root(cell: tuple[int, int]) -> tuple[int, int]:
        while parent[cell] != cell:
            parent[cell] = parent[parent[cell]]
            cell = parent[cell]
        return cell

    edges = sorted(((i, j), (i, j + 1)) for i, j in open_cells if (i, j + 1) in open_cells)
    edges += sorted(((i, j), (i + 1, j)) for i, j in open_cells if (i + 1, j) in open_cells)
    generator.shuffle(edges)
    for first, second in edges:
        if root(first) == root(second) or generator.random() >= merge_probability:
            continue
        parent[root(first)] = root(second)
        (i, j), (k, _) = first, second
        if k == i:  # side by side: unlink the two vertical links at the shared side, link across it
            a, b, c, d = (2 * i, 2 * j + 1), (2 * i + 1, 2 * j + 1), (2 * i, 2 * j + 2), (2 * i + 1, 2 * j + 2)
            sides[a][2] = sides[b][0] = sides[c][2] = sides[d][0] = False
            sides[a][1] = sides[c][3] = sides[b][1] = sides[d][3] = True
        else:  # one above the other: unlink the two horizontal links at the shared side, link across it
            a, b, c, d = (2 * i + 1, 2 * j), (2 * i + 1, 2 * j + 1), (2 * k, 2 * j), (2 * k, 2 * j + 1)
            sides[a][1] = sides[b][3] = sides[c][1] = sides[d][3] = False
            sides[a][2] = sides[c][0] = sides[b][2] = sides[d][0] = True
    return [
        "".join(shape_from_sides(sides[(r, c)]) if (r, c) in sides else "#" for c in range(2 * macro_columns))
        for r in range(2 * macro_rows)
    ]


def ring_board(height: int, width: int, filled_rings: frozenset[int] = frozenset()) -> list[str]:
    """Concentric rectangular loops; rings in filled_rings, and a core too thin for a loop, are obstructions."""
    board = [["#"] * width for _ in range(height)]
    ring = 0
    while height - 2 * ring >= 2 and width - 2 * ring >= 2:
        top, bottom, left, right = ring, height - 1 - ring, ring, width - 1 - ring
        if ring not in filled_rings:
            for column in range(left + 1, right):
                board[top][column] = board[bottom][column] = "-"
            for row in range(top + 1, bottom):
                board[row][left] = board[row][right] = "|"
            board[top][left], board[top][right], board[bottom][left], board[bottom][right] = "F", "7", "L", "J"
        ring += 1
    return ["".join(row) for row in board]


def comb_board(height: int, pairs: int) -> list[str]:
    """Side-by-side tall thin loops: F7 on top, LJ at the bottom, || between."""
    return ["F7" * pairs] + ["||" * pairs] * (height - 2) + ["LJ" * pairs]


def pad(rows: list[str], top: int = 0, bottom: int = 0, left: int = 0, right: int = 0) -> list[str]:
    """Surround a board with rows and columns of obstructions."""
    width = len(rows[0]) + left + right
    return ["#" * width] * top + ["#" * left + row + "#" * right for row in rows] + ["#" * width] * bottom


def damage(generator: random.Random, rows: list[str], density: float) -> list[str]:
    """Replace each trace by '.' with the given probability; obstructions are never touched."""
    return ["".join("." if tile != "#" and generator.random() < density else tile for tile in row) for row in rows]


def is_valid_complete(rows: list[str]) -> bool:
    """Whether every tile is known and every connection is reciprocal and stays on the board."""
    board = [list(row) for row in rows]
    if any("." in row for row in rows):
        return False
    try:
        reference_check(board)
    except ReferenceContradiction:
        return False
    return True


def planted_board(generator: random.Random, kind: str, size: int) -> list[str]:
    """A valid complete board of roughly size by size tiles, of the given kind."""
    if kind == "winding loops":
        return tree_loop_board(generator, size // 2, size // 2 + 1, generator.choice((0.0, 0.1, 0.3)), 1.0)
    if kind == "small loops":
        return tree_loop_board(generator, size // 2, size // 2, generator.choice((0.0, 0.2)), 0.0)
    if kind == "mixed loops":
        return tree_loop_board(generator, size // 2 + 1, size // 2, generator.uniform(0.0, 0.5), generator.random())
    if kind == "rings":
        height, width = size + generator.randint(0, 3), size + generator.randint(0, 3)
        filled = frozenset(ring for ring in range(size) if generator.random() < 0.3)
        return ring_board(height, width, filled)
    if kind == "comb":
        return comb_board(size, size // 2)
    if kind == "padded":
        inner = tree_loop_board(generator, size // 2, size // 2, 0.2, generator.random())
        return pad(inner, generator.randint(0, 2), generator.randint(0, 2), generator.randint(0, 2), generator.randint(0, 2))
    raise ValueError(kind)


PLANTED_KINDS = ("winding loops", "small loops", "mixed loops", "rings", "comb", "padded")


def completion_shapes(rows: list[str]) -> tuple[int, dict[tuple[int, int], set[str]]]:
    """Enumerate every valid completion of a tiny board by backtracking.

    Returns the number of completions and, for each damaged tile, the set of
    shapes it takes across them. Test-only: production never searches.
    """
    height, width = len(rows), len(rows[0])
    cells = [(r, c) for r in range(height) for c in range(width)]
    chosen: dict[tuple[int, int], str] = {}
    shapes: dict[tuple[int, int], set[str]] = {cell: set() for cell in cells if rows[cell[0]][cell[1]] == "."}
    count = 0

    def sides_of(tile: str) -> tuple[bool, bool, bool, bool]:
        return NO_SIDES if tile == "#" else REFERENCE_SHAPES[tile]

    def place(index: int) -> None:
        nonlocal count
        if index == len(cells):
            count += 1
            for cell in shapes:
                shapes[cell].add(chosen[cell])
            return
        row, column = cells[index]
        original = rows[row][column]
        for option in REFERENCE_SHAPES if original == "." else (original,):
            up, right, down, left = sides_of(option)
            if (row == 0 and up) or (column == 0 and left) or (row == height - 1 and down) or (column == width - 1 and right):
                continue
            if row > 0 and up != sides_of(chosen[(row - 1, column)])[2]:
                continue
            if column > 0 and left != sides_of(chosen[(row, column - 1)])[1]:
                continue
            chosen[(row, column)] = option
            place(index + 1)
            del chosen[(row, column)]

    place(0)
    return count, shapes


def run_main(input_text: str | None) -> tuple[int, str, str]:
    """Run main() on a temporary input file, or on a missing one if input_text is None."""
    with tempfile.TemporaryDirectory() as directory:
        input_path = Path(directory) / "input.txt"
        if input_text is not None:
            input_path.write_text(input_text, encoding="utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(part1, "INPUT_PATH", input_path), redirect_stdout(stdout), redirect_stderr(stderr):
            exit_code = part1.main()
    return exit_code, stdout.getvalue(), stderr.getvalue()


def local_shapes(neighbours: dict[str, str]) -> list[str]:
    """Possible shapes for the centre of a 3x3 board whose four side neighbours are given (default damaged)."""
    board = [
        ["#", neighbours.get("up", "."), "#"],
        [neighbours.get("left", "."), ".", neighbours.get("right", ".")],
        ["#", neighbours.get("down", "."), "#"],
    ]
    return part1.possible_shapes(*part1.connection_constraints(board, 1, 1))


class ParseGridTests(unittest.TestCase):
    def test_official_examples(self) -> None:
        for text, _, _ in OFFICIAL_EXAMPLES:
            grid = part1.parse_grid(text)
            with self.subTest(text=text[:12]):
                self.assertEqual(rows_of(grid), text.split())
                self.assertTrue(all(isinstance(row, list) and len(row) == len(grid[0]) for row in grid))

    def test_rectangular_and_square_boards(self) -> None:
        self.assertEqual(rows_of(part1.parse_grid("F---7\nL---J")), ["F---7", "L---J"])
        self.assertEqual(rows_of(part1.parse_grid("F7\n||\n||\nLJ")), ["F7", "||", "||", "LJ"])
        self.assertEqual(rows_of(part1.parse_grid("F7\nLJ")), ["F7", "LJ"])

    def test_every_symbol_is_accepted(self) -> None:
        self.assertEqual(rows_of(part1.parse_grid("|-F7LJ#.")), ["|-F7LJ#."])

    def test_invalid_symbols(self) -> None:
        cases = {
            "F-7\n|S|\nL-J": "^row 2, column 2: unknown tile 'S'$",
            "F+7": "^row 1, column 2: unknown tile '\\+'$",
            "F-7\nL J": "^row 2, column 2: unknown tile ' '$",
            " F7\n LJ": "^row 1, column 1: unknown tile ' '$",
            "F\t7": "^row 1, column 2: unknown tile '\\\\t'$",
            "f-7": "^row 1, column 1: unknown tile 'f'$",
            "F─7": "^row 1, column 2: unknown tile '─'$",
        }
        for text, message in cases.items():
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, message):
                    part1.parse_grid(text)

    def test_empty_input(self) -> None:
        for text in ("", "\n", "\n\n", "  \n\t\n"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "^the board is empty$"):
                    part1.parse_grid(text)

    def test_empty_rows(self) -> None:
        with self.assertRaisesRegex(ValueError, "^row 2 is empty$"):
            part1.parse_grid("F7\n\nLJ")
        with self.assertRaisesRegex(ValueError, "^row 1 is empty$"):
            part1.parse_grid("\nF7\nLJ")

    def test_inconsistent_row_lengths(self) -> None:
        with self.assertRaisesRegex(ValueError, "^row 2 has 2 tiles, but row 1 has 3$"):
            part1.parse_grid("F-7\nLJ")
        with self.assertRaisesRegex(ValueError, "^row 3 has 4 tiles, but row 1 has 3$"):
            part1.parse_grid("F-7\n|#|\nL--J")

    def test_line_endings_and_trailing_whitespace(self) -> None:
        expected = ["F-7", "|#|", "L-J"]
        for text in ("F-7\n|#|\nL-J", "F-7\n|#|\nL-J\n", "F-7\n|#|\nL-J\n\n\n", "F-7\r\n|#|\r\nL-J\r\n", "F-7  \n|#|\t\nL-J \n"):
            with self.subTest(text=text):
                self.assertEqual(rows_of(part1.parse_grid(text)), expected)

    def test_degenerate_dimensions_parse(self) -> None:
        self.assertEqual(rows_of(part1.parse_grid("#")), ["#"])
        self.assertEqual(rows_of(part1.parse_grid(".")), ["."])
        self.assertEqual(rows_of(part1.parse_grid("#.#")), ["#.#"])
        self.assertEqual(rows_of(part1.parse_grid("#\n.\n#")), ["#", ".", "#"])


class ShapeTests(unittest.TestCase):
    def test_direction_vectors(self) -> None:
        self.assertEqual((part1.UP, part1.RIGHT, part1.DOWN, part1.LEFT), ((-1, 0), (0, 1), (1, 0), (0, -1)))

    def test_shape_directions(self) -> None:
        up, right, down, left = part1.UP, part1.RIGHT, part1.DOWN, part1.LEFT
        expected = {"|": {up, down}, "-": {left, right}, "F": {down, right}, "7": {down, left}, "L": {up, right}, "J": {up, left}}
        self.assertEqual({shape: set(directions) for shape, directions in part1.CONNECTIONS.items()}, expected)

    def test_shapes_against_their_drawings(self) -> None:
        """Each corner, as drawn, has its open ends towards the tiles it joins."""
        drawings = {  # a 3x3 picture of the shape: '*' marks where its strokes reach the tile's edge
            "F": ("...", ".**", ".*."),
            "7": ("...", "**.", ".*."),
            "L": (".*.", ".**", "..."),
            "J": (".*.", "**.", "..."),
            "|": (".*.", ".*.", ".*."),
            "-": ("...", "***", "..."),
        }
        for shape, picture in drawings.items():
            reaches = {
                direction
                for direction, (row, column) in zip(part1.DIRECTIONS, ((0, 1), (1, 2), (2, 1), (1, 0)))
                if picture[row][column] == "*"
            }
            with self.subTest(shape=shape):
                self.assertEqual(part1.CONNECTIONS[shape], reaches)

    def test_every_pair_of_directions_is_exactly_one_shape(self) -> None:
        pairs = {frozenset(pair) for pair in itertools.combinations(part1.DIRECTIONS, 2)}
        self.assertEqual(len(part1.CONNECTIONS), 6)
        self.assertEqual(set(part1.CONNECTIONS.values()), pairs)

    def test_opposite_directions(self) -> None:
        self.assertEqual(part1.OPPOSITE, {part1.UP: part1.DOWN, part1.DOWN: part1.UP, part1.LEFT: part1.RIGHT, part1.RIGHT: part1.LEFT})
        for direction in part1.DIRECTIONS:
            with self.subTest(direction=direction):
                self.assertEqual(part1.OPPOSITE[direction], (-direction[0], -direction[1]))
                self.assertEqual(part1.OPPOSITE[part1.OPPOSITE[direction]], direction)

    def test_base_printing_times(self) -> None:
        self.assertEqual(part1.BASE_PRINT_TIMES, {"|": 2, "-": 3, "F": 5, "7": 7, "L": 11, "J": 13, "#": 0, ".": 0})


class CandidateTests(unittest.TestCase):
    up, right, down, left = part1.UP, part1.RIGHT, part1.DOWN, part1.LEFT

    def shapes(self, required: set, forbidden: set) -> set[str]:
        return set(part1.possible_shapes(frozenset(required), frozenset(forbidden)))

    def test_nothing_known(self) -> None:
        self.assertEqual(self.shapes(set(), set()), {"|", "-", "F", "7", "L", "J"})

    def test_one_forbidden_direction(self) -> None:
        self.assertEqual(self.shapes(set(), {self.up}), {"-", "F", "7"})
        self.assertEqual(self.shapes(set(), {self.left}), {"|", "F", "L"})

    def test_two_forbidden_directions(self) -> None:
        self.assertEqual(self.shapes(set(), {self.up, self.left}), {"F"})
        self.assertEqual(self.shapes(set(), {self.down, self.right}), {"J"})
        self.assertEqual(self.shapes(set(), {self.up, self.down}), {"-"})
        self.assertEqual(self.shapes(set(), {self.left, self.right}), {"|"})

    def test_one_required_direction(self) -> None:
        self.assertEqual(self.shapes({self.left}, set()), {"-", "7", "J"})
        self.assertEqual(self.shapes({self.down}, set()), {"|", "F", "7"})

    def test_two_required_directions(self) -> None:
        self.assertEqual(self.shapes({self.up, self.right}, set()), {"L"})
        self.assertEqual(self.shapes({self.left, self.right}, set()), {"-"})

    def test_required_and_forbidden_together(self) -> None:
        self.assertEqual(self.shapes({self.left}, {self.up}), {"-", "7"})
        self.assertEqual(self.shapes({self.up}, {self.down, self.right}), {"J"})

    def test_contradictions(self) -> None:
        self.assertEqual(self.shapes({self.up}, {self.up}), set())  # required and forbidden at once
        self.assertEqual(self.shapes({self.up, self.left, self.right}, set()), set())  # three required
        self.assertEqual(self.shapes(set(), {self.up, self.left, self.right}), set())  # one direction left
        self.assertEqual(self.shapes(set(), set(part1.DIRECTIONS)), set())

    def test_all_81_combinations_against_a_truth_table(self) -> None:
        names = ("up", "right", "down", "left")
        for states in itertools.product(("required", "forbidden", "open"), repeat=4):
            required = {d for d, s in zip(part1.DIRECTIONS, states) if s == "required"}
            forbidden = {d for d, s in zip(part1.DIRECTIONS, states) if s == "forbidden"}
            expected = {
                shape
                for shape, sides in REFERENCE_SHAPES.items()
                if all((s != "required" or sides[i]) and (s != "forbidden" or not sides[i]) for i, s in enumerate(states))
            }
            with self.subTest(**dict(zip(names, states))):
                self.assertEqual(self.shapes(required, forbidden), expected)

    def test_constraints_from_each_kind_of_neighbour(self) -> None:
        board = [list("#|#"), list("F.."), list("#-#")]
        required, forbidden = part1.connection_constraints(board, 1, 1)
        self.assertEqual(required, {self.up, self.left})  # '|' above connects down, 'F' on the left connects right
        self.assertEqual(forbidden, {self.down})  # '-' below does not connect up; the damaged right is undetermined
        corner = part1.connection_constraints([list(".-"), list("..")], 0, 0)  # two edges, '-' connecting back, damaged below
        self.assertEqual(corner, (frozenset({self.right}), frozenset({self.up, self.left})))

    def test_all_4096_neighbourhoods_against_the_reference(self) -> None:
        kinds = (".", "#", "|", "-", "F", "7", "L", "J")
        for up, right, down, left in itertools.product(kinds, repeat=4):
            board = [["#", up, "#"], [left, ".", right], ["#", down, "#"]]
            with self.subTest(up=up, right=right, down=down, left=left):
                self.assertEqual(part1.possible_shapes(*part1.connection_constraints(board, 1, 1)), reference_options(board, 1, 1))

    def test_a_neighbour_that_does_not_connect_back_forbids_the_direction(self) -> None:
        self.assertEqual(local_shapes({"left": "|"}), ["|", "F", "L"])
        self.assertEqual(local_shapes({"left": "7"}), ["|", "F", "L"])
        self.assertEqual(local_shapes({"left": "-"}), ["-", "7", "J"])

    def test_damaged_neighbours_do_not_decide_anything(self) -> None:
        self.assertEqual(local_shapes({}), ["|", "-", "F", "7", "L", "J"])


class KnownTraceTests(unittest.TestCase):
    def check(self, text: str) -> None:
        part1.check_known_traces(part1.parse_grid(text))

    def test_valid_boards_pass(self) -> None:
        for text, _, _ in OFFICIAL_EXAMPLES:
            self.check(text)
        self.check("F-.\n|#.\nL-J")  # connecting towards damaged tiles is allowed

    def test_connections_off_each_edge(self) -> None:
        cases = {
            "|.\n..": "^row 1, column 1: '\\|' connects up off the board$",
            "..\n.-": "^row 2, column 2: '-' connects right off the board$",
            "..\n7.": "^row 2, column 1: '7' connects down off the board$",
            "J.\n..": "^row 1, column 1: 'J' connects up off the board$",
            ".L\n..": "^row 1, column 2: 'L' connects up off the board$",
            "..\n..\nF.": "^row 3, column 1: 'F' connects down off the board$",
            "7.\n..": "^row 1, column 1: '7' connects left off the board$",  # down is checked first, and is fine
        }
        for text, message in cases.items():
            with self.subTest(text=text):
                with self.assertRaisesRegex(part1.ContradictionError, message):
                    self.check(text)

    def test_connection_into_an_obstruction(self) -> None:
        with self.assertRaisesRegex(part1.ContradictionError, "^row 1, column 2: '-' connects right into an obstruction$"):
            self.check(".-#\n...")

    def test_connection_not_returned(self) -> None:
        with self.assertRaisesRegex(
            part1.ContradictionError, "^row 1, column 2: '-' connects right to '\\|' at row 1, column 3, which does not connect back$"
        ):
            self.check(".-|\n...\n...")
        with self.assertRaisesRegex(
            part1.ContradictionError, "^row 2, column 3: 'J' connects left to '\\|' at row 2, column 2, which does not connect back$"
        ):
            self.check("....\n.|J.\n....")

    def test_single_row_and_column_boards(self) -> None:
        with self.assertRaisesRegex(part1.ContradictionError, "^row 1, column 1: '-' connects right off the board$"):
            self.check("-")
        with self.assertRaisesRegex(part1.ContradictionError, "connects up off the board"):
            self.check("|\n|")
        self.check("#")
        self.check("...")


class RepairTests(unittest.TestCase):
    def test_official_examples(self) -> None:
        for text, expected, _ in OFFICIAL_EXAMPLES:
            repaired, statistics = part1.repair_grid(part1.parse_grid(text))
            with self.subTest(text=text[:12]):
                self.assertEqual(rows_of(repaired), expected)
                self.assertEqual(statistics.damaged, text.count("."))
                self.assertEqual(statistics.repaired, text.count(".") - sum(row.count(".") for row in expected))

    def test_the_input_grid_is_not_changed(self) -> None:
        grid = part1.parse_grid(OFFICIAL_EXAMPLES[0][0])
        before = [row[:] for row in grid]
        repaired, _ = part1.repair_grid(grid)
        self.assertEqual(grid, before)
        self.assertIsNot(repaired, grid)
        self.assertTrue(all(new is not old for new, old in zip(repaired, grid)))
        repaired[0][1] = "#"  # changing the result does not affect a second call
        self.assertEqual(rows_of(part1.repair_grid(grid)[0]), OFFICIAL_EXAMPLES[0][1])

    def test_board_corners(self) -> None:
        corners = {(0, 0): "F", (0, 5): "7", (3, 0): "L", (3, 5): "J"}
        repaired, _ = repair_rows(["......", "......", "......", "......"])
        for (row, column), shape in corners.items():
            with self.subTest(row=row, column=column):
                self.assertEqual(repaired[row][column], shape)

    def test_original_boundary_obstruction_rules(self) -> None:
        """Damaged tiles beside a boundary obstruction, with the other neighbours damaged (my original rules)."""
        board = ["..#..", ".....", "#...#", ".....", "..#.."]
        grid = part1.parse_grid("\n".join(board))
        cases = {
            "first row, left of the obstruction": ((0, 1), ["7"]),
            "first row, right of the obstruction": ((0, 3), ["F"]),
            "last row, left of the obstruction": ((4, 1), ["J"]),
            "last row, right of the obstruction": ((4, 3), ["L"]),
            "first column, above the obstruction": ((1, 0), ["L"]),
            "first column, below the obstruction": ((3, 0), ["F"]),
            "last column, above the obstruction": ((1, 4), ["J"]),
            "last column, below the obstruction": ((3, 4), ["7"]),
        }
        for name, ((row, column), shapes) in cases.items():
            with self.subTest(name):
                self.assertEqual(part1.possible_shapes(*part1.connection_constraints(grid, row, column)), shapes)

    def test_internal_obstructions(self) -> None:
        self.assertEqual(local_shapes({"up": "#"}), ["-", "F", "7"])  # one obstruction alone decides nothing
        self.assertEqual(local_shapes({"up": "#", "left": "#"}), ["F"])
        self.assertEqual(local_shapes({"up": "#", "down": "#"}), ["-"])

    def test_pipes_forced_by_opposite_neighbours(self) -> None:
        self.assertEqual(local_shapes({"left": "F", "right": "J"}), ["-"])
        self.assertEqual(local_shapes({"up": "7", "down": "L"}), ["|"])

    def test_corners_forced_by_perpendicular_neighbours(self) -> None:
        self.assertEqual(local_shapes({"up": "|", "right": "-"}), ["L"])
        self.assertEqual(local_shapes({"down": "J", "left": "L"}), ["7"])
        self.assertEqual(local_shapes({"up": "|", "left": "-"}), ["J"])
        self.assertEqual(local_shapes({"down": "|", "right": "7"}), ["F"])

    def test_opposite_corners_do_not_imply_a_straight_pipe(self) -> None:
        """F...7 above damaged tiles: both F---7/L---J and F7F-7/LJL-J are valid, so the top row stays damaged."""
        board = ["F...7", "....."]
        repaired, _ = repair_rows(board)
        self.assertEqual(repaired, ["F...7", "L...J"])
        count, shapes = completion_shapes(board)
        self.assertGreaterEqual(count, 2)
        self.assertEqual(shapes[(0, 1)], {"-", "7"})
        for completion in (["F---7", "L---J"], ["F7F-7", "LJL-J"]):
            self.assertTrue(is_valid_complete(completion))

    def test_ring_around_obstructions_is_recovered(self) -> None:
        repaired, _ = repair_rows([".....", ".###.", ".###.", "....."])
        self.assertEqual(repaired, ["F---7", "|###|", "|###|", "L---J"])

    def test_obstructions_on_each_boundary_end_to_end(self) -> None:
        """A planted 8x8 board with an obstruction block in the middle of each edge, every trace damaged."""
        closed = frozenset({(0, 1), (1, 3), (3, 2), (2, 0)})
        expected_beside_obstructions = {
            (0, 1): "7", (0, 4): "F",  # first row: left and right of the obstruction
            (7, 3): "J", (7, 6): "L",  # last row
            (3, 0): "L", (6, 0): "F",  # first column: above and below
            (1, 7): "J", (4, 7): "7",  # last column
        }
        for seed in range(20):
            complete = tree_loop_board(random.Random(seed), 4, 4, closed_cells=closed)
            self.assertTrue(is_valid_complete(complete))
            damaged = ["".join("#" if tile == "#" else "." for tile in row) for row in complete]
            repaired, _ = repair_rows(damaged)
            with self.subTest(seed=seed):
                for (row, column), shape in expected_beside_obstructions.items():
                    self.assertEqual(repaired[row][column], shape)
                for row, column in itertools.product(range(8), range(8)):
                    if repaired[row][column] != ".":
                        self.assertEqual(repaired[row][column], complete[row][column])

    def test_already_repaired_and_obstruction_boards(self) -> None:
        for rows in (["F-7", "|#|", "L-J"], ["###", "###"], ["#"], ring_board(6, 9)):
            repaired, statistics = repair_rows(rows)
            with self.subTest(rows=rows):
                self.assertEqual(repaired, rows)
                self.assertEqual(statistics, part1.RepairStatistics(0, 0, 0, 0, 0, 0))

    def test_fully_damaged_open_board_is_mostly_ambiguous(self) -> None:
        repaired, statistics = repair_rows(["." * 8] * 6)
        self.assertEqual(statistics.repaired, 4)  # only the four corners are forced
        self.assertEqual(repaired[0], "F......7")
        self.assertEqual(repaired[-1], "L......J")

    def test_multiple_independent_loops_and_disconnected_regions(self) -> None:
        complete = ["F7#F-7", "LJ#L-J", "######", "F--7##", "L--J##"]
        self.assertTrue(is_valid_complete(complete))
        damaged = ["F7#..7", ".J#L..", "######", "...7##", "L.-.##"]
        repaired, _ = repair_rows(damaged)
        self.assertEqual(repaired, complete)

    def test_contradictions_while_repairing(self) -> None:
        cases = {
            "#.#": "^row 1, column 2: no trace shape fits this damaged tile \\(required: none; forbidden: up, right, down, left\\)$",
            ".": "forbidden: up, right, down, left",
            "F-7\n|.|\nL-J": "^row 2, column 2: no trace shape fits this damaged tile \\(required: none; forbidden: up, right, down, left\\)$",
            # Both damaged tiles here have no possible shape; which is reported first depends on the processing order.
            "F-7\n.#|\n#.J": (
                "^row (2, column 1: no trace shape fits this damaged tile \\(required: up; forbidden: right, down, left\\)"
                "|3, column 2: no trace shape fits this damaged tile \\(required: right; forbidden: up, down, left\\))$"
            ),
            "...\n.#.\n.#.": "no trace shape fits",
        }
        for text, message in cases.items():
            with self.subTest(text=text):
                with self.assertRaisesRegex(part1.ContradictionError, message):
                    part1.repair_grid(part1.parse_grid(text))

    def test_single_row_and_column_boards(self) -> None:
        for text in (".", "..", "...", ".\n.", "#.#.#"):
            with self.subTest(text=text):
                with self.assertRaises(part1.ContradictionError):
                    part1.repair_grid(part1.parse_grid(text))
        self.assertEqual(repair_rows(["###"])[0], ["###"])


class PropagationTests(unittest.TestCase):
    def test_repairs_enable_later_repairs(self) -> None:
        """In the first official example, (0, 1) has three candidates until the corners beside it are repaired."""
        grid = part1.parse_grid(OFFICIAL_EXAMPLES[0][0])
        self.assertEqual(part1.possible_shapes(*part1.connection_constraints(grid, 0, 1)), ["-", "F", "7"])
        repaired, _ = part1.repair_grid(grid)
        self.assertEqual(repaired[0][1], "-")

    def test_long_chain_of_deductions(self) -> None:
        """A comb whose top and bottom rows are damaged: each row is solved inwards from both ends, one tile at a time."""
        complete = comb_board(5, 20)
        damaged = ["." * 40] + complete[1:-1] + ["." * 40]
        repaired, statistics = repair_rows(damaged)
        self.assertEqual(repaired, complete)
        _, sweeps, _ = reference_repair(damaged)
        self.assertEqual(sweeps, 21)  # 20 sweeps that each repair the next tile from both ends, then one that finds nothing
        self.assertEqual(statistics.repaired, 80)

    def test_every_original_tile_is_preserved(self) -> None:
        generator = random.Random(9_001)
        for _ in range(100):
            complete = planted_board(generator, generator.choice(PLANTED_KINDS), generator.randint(2, 14))
            damaged = damage(generator, complete, generator.random())
            repaired, _ = repair_rows(damaged)
            for before, after in zip(damaged, repaired):
                self.assertTrue(all(old == new for old, new in zip(before, after) if old != "."))

    def test_queue_counts_respect_the_bound(self) -> None:
        generator = random.Random(9_002)
        for _ in range(200):
            complete = planted_board(generator, generator.choice(PLANTED_KINDS), generator.randint(2, 16))
            damaged = damage(generator, complete, generator.random())
            _, statistics = repair_rows(damaged)
            with self.subTest(damaged=damaged):
                damaged_count = sum(row.count(".") for row in damaged)
                self.assertEqual(statistics.damaged, damaged_count)
                self.assertLessEqual(statistics.enqueued, statistics.damaged + 4 * statistics.repaired)
                self.assertEqual(statistics.processed, statistics.enqueued)
                self.assertLessEqual(statistics.evaluations, statistics.processed)
                self.assertGreaterEqual(statistics.evaluations, statistics.damaged)
                self.assertLessEqual(statistics.peak_queue, statistics.damaged + 4 * statistics.repaired)

    def test_unchanged_tiles_are_not_reconsidered(self) -> None:
        """When no tile can be repaired, each damaged tile is examined exactly once."""
        for rows in (["F......7", "........", "........", "L......J"], ["F...7", "|...|", "L...J"]):
            repaired, statistics = repair_rows(rows)
            damaged = sum(row.count(".") for row in rows)
            with self.subTest(rows=rows):
                self.assertEqual(repaired, rows)
                self.assertEqual(statistics, part1.RepairStatistics(damaged, 0, damaged, damaged, damaged, damaged))

    def test_fixed_point_is_reached_and_idempotent(self) -> None:
        generator = random.Random(9_003)
        for _ in range(150):
            complete = planted_board(generator, generator.choice(PLANTED_KINDS), generator.randint(2, 14))
            damaged = damage(generator, complete, generator.random())
            repaired, _ = repair_rows(damaged)
            board = [list(row) for row in repaired]
            with self.subTest(damaged=damaged):
                remaining = [(r, c) for r, row in enumerate(repaired) for c, tile in enumerate(row) if tile == "."]
                self.assertTrue(all(len(reference_options(board, r, c)) >= 2 for r, c in remaining))
                again, statistics = repair_rows(repaired)
                self.assertEqual(again, repaired)
                self.assertEqual((statistics.repaired, statistics.evaluations), (0, len(remaining)))

    def test_processing_order_does_not_change_the_result(self) -> None:
        generator = random.Random(9_004)
        for _ in range(150):
            complete = planted_board(generator, generator.choice(PLANTED_KINDS), generator.randint(2, 14))
            damaged = damage(generator, complete, generator.random())
            expected, _ = repair_rows(damaged)
            with self.subTest(damaged=damaged):
                for _ in range(3):
                    self.assertIsNone(first_difference(random_order_repair(damaged, generator), expected))

    def test_repeated_calls_are_independent(self) -> None:
        text = OFFICIAL_EXAMPLES[2][0]
        results = [part1.repair_grid(part1.parse_grid(text)) for _ in range(3)]
        self.assertTrue(all(result == results[0] for result in results))


class PrintingTimeTests(unittest.TestCase):
    def test_every_base_time_at_the_top_left(self) -> None:
        for tile, time in {"|": 2, "-": 3, "F": 5, "7": 7, "L": 11, "J": 13, "#": 0, ".": 0}.items():
            with self.subTest(tile=tile):
                self.assertEqual(part1.printing_time([[tile]]), time)

    def test_position_factor(self) -> None:
        def single(row: int, column: int, tile: str = "|") -> int:
            grid = [["#"] * (column + 1) for _ in range(row + 1)]
            grid[row][column] = tile
            return part1.printing_time(grid)

        self.assertEqual(single(0, 0), 2 * 1)
        self.assertEqual(single(1, 0), 2 * 2)  # one row down adds 1
        self.assertEqual(single(0, 1), 2 * 1001)  # one column right adds 1000
        self.assertEqual(single(3, 7), 2 * (1 + 3 + 7000))
        self.assertEqual(single(999, 999), 2 * 1_000_000)
        self.assertEqual(single(25, 2, "J"), 26338)  # the official example: factor 2026

    def test_rectangular_board_by_hand(self) -> None:
        # F-7 / L-J: F 5*1, - 3*1001, 7 7*2001, L 11*2, - 3*1002, J 13*2002.
        self.assertEqual(part1.printing_time(part1.parse_grid("F-7\nL-J")), 5 + 3003 + 14007 + 22 + 3006 + 26026)

    def test_obstructions_and_damaged_tiles_cost_nothing(self) -> None:
        self.assertEqual(part1.printing_time(part1.parse_grid("#.#\n.#.")), 0)
        self.assertEqual(part1.printing_time(part1.parse_grid("F.7\nL.J")), 5 + 7 * 2001 + 11 * 2 + 13 * 2002)

    def test_original_and_repaired_traces_both_count(self) -> None:
        damaged = OFFICIAL_EXAMPLES[0][0]
        repaired, _ = part1.repair_grid(part1.parse_grid(damaged))
        original_only = part1.printing_time(part1.parse_grid(damaged))
        self.assertEqual(original_only, 5 * 3 + 11 * 4 + 5 * 4003 + 7 * 3004)  # F, L, F, 7 as given
        self.assertEqual(part1.printing_time(repaired), 290521)
        self.assertGreater(part1.printing_time(repaired), original_only)

    def test_official_totals_and_reference(self) -> None:
        for text, expected, total in OFFICIAL_EXAMPLES:
            with self.subTest(total=total):
                self.assertEqual(part1.solve(text), total)
                self.assertEqual(reference_printing_time(expected), total)
                self.assertIs(type(part1.solve(text)), int)

    def test_against_the_reference_on_random_boards(self) -> None:
        generator = random.Random(9_005)
        for _ in range(100):
            rows = ["".join(generator.choice("|-F7LJ#.") for _ in range(generator.randint(1, 40))) for _ in range(1)]
            width = len(rows[0])
            rows += ["".join(generator.choice("|-F7LJ#.") for _ in range(width)) for _ in range(generator.randint(0, 30))]
            self.assertEqual(part1.printing_time(part1.parse_grid("\n".join(rows))), reference_printing_time(rows))


class ReferenceComparisonTests(unittest.TestCase):
    def test_reference_reproduces_the_official_examples(self) -> None:
        for text, expected, total in OFFICIAL_EXAMPLES:
            reference, _, _ = reference_repair(text.split())
            with self.subTest(total=total):
                self.assertEqual(reference, expected)
                self.assertEqual(reference_printing_time(reference), total)

    def test_planted_boards(self) -> None:
        """Valid complete boards, damaged at random: production and the sweep reference must agree,
        and every repaired tile must match the planted board."""
        generator = random.Random(9_006)
        seen = {"repaired": 0, "unresolved": 0, "boards with unresolved tiles": 0, "fully repaired boards": 0}
        for case in range(300):
            kind = PLANTED_KINDS[case % len(PLANTED_KINDS)]
            complete = planted_board(generator, kind, generator.randint(2, 20))
            self.assertTrue(is_valid_complete(complete), kind)
            damaged = damage(generator, complete, (0.05, 0.3, 0.6, 0.9, 1.0)[case % 5])
            repaired, statistics = repair_rows(damaged)
            reference, _, _ = reference_repair(damaged)
            unresolved = sum(row.count(".") for row in repaired)
            with self.subTest(kind=kind, damaged=damaged):
                self.assertIsNone(first_difference(repaired, reference))
                self.assertEqual(unresolved, sum(row.count(".") for row in reference))
                self.assertEqual(statistics.repaired, sum(row.count(".") for row in damaged) - unresolved)
                self.assertEqual(part1.printing_time(part1.parse_grid("\n".join(repaired))), reference_printing_time(reference))
                mismatches = [
                    (r, c) for r, row in enumerate(repaired) for c, tile in enumerate(row) if tile != "." and tile != complete[r][c]
                ]
                self.assertEqual(mismatches[:5], [])
            seen["repaired"] += statistics.repaired
            seen["unresolved"] += unresolved
            seen["boards with unresolved tiles"] += unresolved > 0
            seen["fully repaired boards"] += unresolved == 0 and statistics.repaired > 0
        self.assertTrue(all(count >= 30 for count in seen.values()), seen)

    def test_perturbed_boards_either_both_fail_or_both_agree(self) -> None:
        """Planted boards with one tile changed at random may have no valid completion; both solvers must then report it."""
        generator = random.Random(9_007)
        outcomes = {"both reject": 0, "both agree": 0}
        for _ in range(300):
            complete = planted_board(generator, generator.choice(PLANTED_KINDS), generator.randint(2, 10))
            rows = [list(row) for row in damage(generator, complete, generator.uniform(0.3, 0.9))]
            r, c = generator.randrange(len(rows)), generator.randrange(len(rows[0]))
            rows[r][c] = generator.choice("|-F7LJ#.")
            board = ["".join(row) for row in rows]
            try:
                production = repair_rows(board)[0]
            except part1.ContradictionError:
                production = None
            try:
                reference = reference_repair(board)[0]
            except ReferenceContradiction:
                reference = None
            with self.subTest(board=board):
                self.assertEqual(production is None, reference is None)
                if production is not None:
                    self.assertIsNone(first_difference(production, reference))
            outcomes["both reject" if production is None else "both agree"] += 1
        self.assertTrue(all(count >= 50 for count in outcomes.values()), outcomes)

    def test_every_repair_holds_in_every_completion_of_tiny_boards(self) -> None:
        """Soundness: on tiny planted boards, each repaired tile has that shape in every valid completion."""
        generator = random.Random(9_008)
        totals = {"repaired": 0, "ambiguous": 0, "forced but unresolved": 0}
        for _ in range(400):
            macro = generator.choice(((1, 2), (2, 2), (1, 3), (2, 3)))
            complete = tree_loop_board(generator, *macro, generator.choice((0.0, 0.25)), generator.random())
            if generator.random() < 0.3:
                complete = pad(complete, generator.randint(0, 1), 0, 0, generator.randint(0, 1))
            damaged = damage(generator, complete, generator.choice((0.5, 0.8, 1.0)))
            repaired, _ = repair_rows(damaged)
            count, shapes = completion_shapes(damaged)
            self.assertGreaterEqual(count, 1)
            for (row, column), options in shapes.items():
                with self.subTest(damaged=damaged, row=row, column=column):
                    if repaired[row][column] != ".":
                        self.assertEqual(options, {repaired[row][column]})
                        totals["repaired"] += 1
                    else:
                        self.assertIn(complete[row][column], options)
                        totals["ambiguous" if len(options) > 1 else "forced but unresolved"] += 1
        self.assertGreater(totals["repaired"], 1000)
        self.assertGreater(totals["ambiguous"], 1000)

    def test_an_empty_queue_does_not_prove_a_completion_exists(self) -> None:
        """Every loop on a grid has even length, so 15 trace tiles cannot all lie on loops; no single tile shows it."""
        board = ["....."] * 3
        repaired, _ = repair_rows(board)
        self.assertEqual(repaired, ["F...7", "|...|", "L...J"])
        self.assertEqual(completion_shapes(board)[0], 0)

    def test_documented_limitation(self) -> None:
        """A tile that every completion agrees on, but that no single-tile deduction can reach."""
        repaired, _ = repair_rows(LIMITATION_BOARD)
        self.assertEqual(repaired, LIMITATION_FIXED_POINT)
        count, shapes = completion_shapes(LIMITATION_BOARD)
        self.assertEqual(shapes[(2, 1)], {"7"})
        self.assertEqual(part1.possible_shapes(*part1.connection_constraints(part1.parse_grid("\n".join(repaired)), 2, 1)), ["7", "J"])
        self.assertGreaterEqual(count, 2)


class MainTests(unittest.TestCase):
    def test_official_outputs(self) -> None:
        for text, _, total in OFFICIAL_EXAMPLES:
            with self.subTest(total=total):
                self.assertEqual(run_main(text), (0, f"{total}\n", ""))

    def test_errors_go_to_stderr_with_exit_code_one(self) -> None:
        cases = {
            "missing file": (None, "Error: "),
            "empty file": ("", "Error: the board is empty\n"),
            "unknown tile": ("F-7\n|x|\nL-J\n", "Error: row 2, column 2: unknown tile 'x'\n"),
            "uneven rows": ("F-7\nL-\n", "Error: row 2 has 2 tiles, but row 1 has 3\n"),
            "known trace off the board": ("|..\n...\n", "Error: row 1, column 1: '|' connects up off the board\n"),
            "no shape fits": (
                "#.#\n",
                "Error: row 1, column 2: no trace shape fits this damaged tile (required: none; forbidden: up, right, down, left)\n",
            ),
        }
        for name, (text, message) in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = run_main(text)
                self.assertEqual((exit_code, stdout), (1, ""))
                if text is None:
                    self.assertTrue(stderr.startswith(message) and "input.txt" in stderr, stderr)
                else:
                    self.assertEqual(stderr, message)

    def test_input_path_is_next_to_the_script(self) -> None:
        self.assertEqual(part1.INPUT_PATH, Path(part1.__file__).resolve().parent / "input.txt")


if __name__ == "__main__":
    unittest.main()
