"""Tests for Day 11, Part 2, using only the official example and synthetic programs.

Expected values come from the official example, hand calculations, program
families whose solutions are known from their construction, and an
exhaustive forward search. That search uses Part 1's reference
interpreter, which shares no code with either solver, and covers an
interval proved to contain every solution. The interval solver is also
compared with the set solver, which that search verifies. The command-line
tests replace INPUT_PATH, so no test can read the real input.txt.
"""

import io
import itertools
import random
import tempfile
import unittest
from collections.abc import Iterable
from contextlib import redirect_stderr, redirect_stdout
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

import part2
from part1 import Instruction, parse_instruction, parse_program
from test_part1 import OFFICIAL_EXAMPLE, alphabet, operation_text, reference_step

OFFICIAL_INITIAL_VALUES = {
    412, 415, 416, 421, 422, 423, 424, 429, 430, 433, 438, 441, 442, 447, 448, 449, 450, 455, 456, 459,
    460, 463, 464, 469, 470, 471, 472, 477, 478, 481, 486, 489, 490, 495, 496, 497, 498, 503, 504, 507,
}  # fmt: skip
# Worked out by hand: the candidates after undoing each of the last nine instructions, starting with the last one.
OFFICIAL_REVERSE_STEPS = [
    {2385},
    {2384, 2385},
    {2384, 2385},
    {2380, 2381, 2384, 2385},
    {2380, 2383, 2384},  # 2381 has no predecessor
    {2380, 2383, 2384, 2389, 2390, 2393},
    {1544, 1547, 1548, 1553, 1554, 1557},
    {1544, 1547, 1548, 1553, 1554, 1555, 1556, 1561, 1562, 1565},
    {1031, 1034, 1035, 1040, 1041, 1042, 1043, 1048, 1049, 1052},
]
OFFICIAL_SIZES = [1, 2, 2, 4, 3, 6, 6, 10, 10, 20, 20, 40]
RANDOM_PROGRAMS = 2_000
RANDOM_SEED = 11_002


def search_bound(lines: Iterable[str], target: int) -> int:
    """Return B such that every solution lies between -B and B.

    An instruction that runs turns x into x + X or X - x, so |x| is at most
    |result| + |X|. One that is skipped leaves x alone. Going back through
    the program therefore adds at most the sum of every |X| to |target|.
    """
    words = [line.split() for line in lines]
    return abs(target) + sum(abs(int(word[4] if word[3] == "+" else word[2])) for word in words)


def forward_result(lines: Iterable[str], acc: int, step=reference_step) -> int:
    for line in lines:
        acc, _ = step(line, acc)
    return acc


def forward_search(lines: list[str], target: int) -> set[int]:
    """Find every solution by running the reference interpreter from every integer in the proved interval."""
    bound = search_bound(lines, target)
    return {start for start in range(-bound, bound + 1) if forward_result(lines, start) == target}


def parse(lines: Iterable[str]) -> list[Instruction]:
    return list(parse_program(lines))


def reverse_sizes(lines: list[str], target: int) -> list[int]:
    """Return the number of candidates after undoing the last instruction, the last two, and so on."""
    instructions = parse(lines)
    return [len(part2.reverse_program(instructions[start:], target)) for start in reversed(range(len(instructions)))]


def linear_program(count: int, target: int) -> list[str]:
    """Return count conditional additions with count + 1 solutions: target - count to target.

    Undoing `acc = acc + 1 if acc < Y` when Y is the smallest candidate
    keeps every candidate and adds Y - 1.
    """
    return [f"acc = acc + 1 if acc < {target - index}" for index in reversed(range(count))]


def doubling_program(count: int, target: int, scale: int = 1) -> list[str]:
    """Return count conditional additions with 2**count solutions: target, target - scale, target - 2 * scale, ...

    Going backwards, the operands are scale times 1, 2, 4, ... With 2**j
    candidates, a step of scale * 2**j is just longer than their range, and
    the threshold is the smallest of them. Each one is then valid both as it
    is and one step lower, and the two groups do not overlap.
    """
    return [
        f"acc = acc + {scale * 2**index} if acc < {target - scale * (2**index - 1)}"
        for index in reversed(range(count))
    ]


def pruning_line(keep: int, size: int, target: int) -> str:
    """Return an instruction that cuts the size candidates ending at target down to keep, again ending at target.

    Its output is never between target - (size - keep) + 1 and target.
    """
    return f"acc = acc + {keep - size} if acc < {target + 1}"


def sawtooth_program(periods: int, doublings: int, target: int) -> list[str]:
    """Return a program whose candidates grow from 1 to 2**doublings and are cut back to 1, periods times."""
    return ([pruning_line(1, 2**doublings, target)] + doubling_program(doublings, target)) * periods


def single_predecessor_program(generator: random.Random, count: int, target: int) -> tuple[list[str], int]:
    """Return count conditional instructions with exactly one candidate at every step, and the only solution."""
    lines, acc = [], target
    for _ in range(count):
        subtract, operand = generator.random() < 0.5, generator.randint(-1000, 1000)
        before = operand - acc if subtract else acc - operand
        runs, comparison, gap = generator.random() < 0.5, generator.choice("<>"), generator.randint(1, 1000)
        # The condition must hold for both before and acc if the instruction runs, and for neither if not.
        threshold = max(before, acc) + gap if runs == (comparison == "<") else min(before, acc) - gap
        lines.append(f"{operation_text(subtract, operand)} if acc {comparison} {threshold}")
        acc = before if runs else acc
    return lines[::-1], acc


def consecutive_program(size: int, target: int) -> list[str]:
    """Return a program whose solutions are the size consecutive integers ending at target.

    Works like doubling_program, but the last step (the first instruction)
    is shorter if size is not a power of two.
    """
    lines, reached = [], 1
    while reached < size:
        step = min(reached, size - reached)
        lines.append(f"acc = acc + {step} if acc < {target - reached + 1}")
        reached += step
    return lines[::-1]


def sparse_program(count: int, target: int, scale: int = 2) -> list[str]:
    """Return count conditional additions with 2**count solutions, none next to another if scale is at least 2.

    Going backwards, the operands are scale times 1, 3, 9, ... The
    solutions are target minus scale times every sum of different powers of
    three. Such sums can differ by 1, so with scale 1 the solutions are pairs.
    """
    return [
        f"acc = acc + {scale * 3**index} if acc < {target - scale * (3**index - 1) // 2}"
        for index in reversed(range(count))
    ]


def mirrored_program(generator: random.Random, count: int, target: int, gap: int) -> list[str]:
    """Return count conditional reflections with 2**count solutions, each followed by an unconditional one.

    This imitates the official example, where reflections copy the
    candidates to the other side of a nearby point. Each copy lies 0 to gap
    integers away from the original.
    """
    lines, lowest, highest = [], target, target
    for _ in range(count):
        mirror = 2 * lowest - 1 - generator.randint(0, gap)
        lines.append(f"acc = {mirror} - acc if acc < {lowest}")
        lowest = mirror - highest
        turn = generator.randint(-5000, 5000)
        lines.append(f"acc = {turn} - acc")
        lowest, highest = turn - highest, turn - lowest
    return lines[::-1]


def growing_case(generator: random.Random) -> tuple[list[str], int]:
    """Return a program built backwards so that its candidates keep splitting, with conditions only up to 1,000 of them.

    Each instruction is the one of six random ones that leaves the most
    candidates, or sometimes just the first of them. The set solver follows
    the candidates, and thresholds are placed at, or next to, one of them or
    the value it would come from.
    """
    magnitude, target = generator.choice((3, 50, 10_000)), generator.randint(-3000, 3000)
    candidates, lines = {target}, []
    for _ in range(generator.randint(1, 25)):
        options = []
        for _ in range(6):
            line = operation_text(generator.random() < 0.5, generator.randint(-magnitude, magnitude))
            if len(candidates) <= 1000:
                value = generator.choice(sorted(candidates))
                (undone,) = part2.valid_predecessors(value, parse_instruction(line))
                line += f" if acc {generator.choice('<>')} {generator.choice((value, undone)) + generator.randint(-1, 1)}"
            options.append((line, part2.reverse_instruction(candidates, parse_instruction(line))))
        line, before = options[0] if generator.random() < 0.2 else max(options, key=lambda option: len(option[1]))
        if before:
            candidates = before
            lines.append(line)
    return lines[::-1], target


def expand(intervals: Iterable[part2.Interval]) -> set[int]:
    """List every integer in the intervals; only for small ones."""
    return {value for left, right in intervals for value in range(left, right + 1)}


def intervals_of(values: Iterable[int]) -> list[part2.Interval]:
    """Return the only canonical intervals for a set of integers, one value at a time."""
    result: list[part2.Interval] = []
    for value in sorted(values):
        if result and result[-1][1] == value - 1:
            result[-1] = (result[-1][0], value)
        else:
            result.append((value, value))
    return result


def random_case(generator: random.Random) -> tuple[list[str], int]:
    """Return 0 to 10 instructions with small operands, and a target.

    Most thresholds are within one of the value before or after the
    instruction on one forward run. Half of the targets are the end of that
    run, so they have a solution; the others are random.
    """
    magnitude = generator.choice((2, 8, 25))
    acc, lines = generator.randint(-2 * magnitude, 2 * magnitude), []
    for _ in range(generator.randint(0, 10)):
        line = operation_text(generator.random() < 0.5, generator.choice((0, *(generator.randint(-magnitude, magnitude) for _ in range(5)))))
        after, _ = reference_step(line, acc)
        comparison = generator.choice(("", "<", ">"))
        if comparison:
            near = generator.choice((acc, after)) + generator.choice((-1, 0, 1))
            line += f" if acc {comparison} {generator.choice((near, near, 0, generator.randint(-magnitude, magnitude)))}"
        lines.append(line)
        acc, _ = reference_step(line, acc)
    return lines, generator.choice((acc, generator.randint(-2 * magnitude, 2 * magnitude)))


def run_main(*arguments: str, default: Path) -> tuple[int, str, str]:
    """Run main with these arguments and a stand-in for input.txt; return the exit code, stdout and stderr."""
    stdout, stderr = io.StringIO(), io.StringIO()
    with patch.object(part2, "INPUT_PATH", default), patch("sys.argv", ["part2.py", *arguments]):
        with redirect_stdout(stdout), redirect_stderr(stderr):
            exit_code = part2.main()
    return exit_code, stdout.getvalue(), stderr.getvalue()


class OfficialExampleTests(unittest.TestCase):
    def test_all_forty_initial_values(self) -> None:
        self.assertEqual(part2.TARGET, 2026)
        self.assertEqual(len(OFFICIAL_INITIAL_VALUES), 40)
        self.assertEqual(part2.find_initial_values(OFFICIAL_EXAMPLE), OFFICIAL_INITIAL_VALUES)
        self.assertEqual(part2.solve(OFFICIAL_EXAMPLE), 40)

    def test_forward_search_finds_the_same_values(self) -> None:
        """Every integer from -24,847 to 24,847 is tried, so there are no others."""
        lines = OFFICIAL_EXAMPLE.splitlines()
        self.assertEqual(search_bound(lines, 2026), 24_847)
        self.assertEqual(forward_search(lines, 2026), OFFICIAL_INITIAL_VALUES)

    def test_every_reverse_step(self) -> None:
        instructions = parse(OFFICIAL_EXAMPLE.splitlines())
        candidates = {2026}
        for step, expected in enumerate(OFFICIAL_REVERSE_STEPS, start=1):
            with self.subTest(step=step):
                candidates = part2.reverse_instruction(candidates, instructions[-step])
                self.assertEqual(candidates, expected)
                self.assertEqual(part2.reverse_program(instructions[-step:]), expected)
        self.assertEqual(reverse_sizes(OFFICIAL_EXAMPLE.splitlines(), 2026), OFFICIAL_SIZES)


class PredecessorTests(unittest.TestCase):
    def check(self, line: str, output: int, expected: list[int]) -> None:
        with self.subTest(line=line, output=output):
            self.assertEqual(sorted(part2.valid_predecessors(output, parse_instruction(line))), expected)

    def test_unconditional_arithmetic_is_undone(self) -> None:
        for line, output, before in (
            ("acc = acc + 7", 10, 3),
            ("acc = acc + 7", 0, -7),
            ("acc = acc + 7", 7, 0),
            ("acc = acc + -7", 10, 17),
            ("acc = acc + -7", -10, -3),
            ("acc = acc + 0", -4, -4),
            ("acc = 7 - acc", 10, -3),
            ("acc = 7 - acc", 0, 7),
            ("acc = 7 - acc", 7, 0),
            ("acc = -7 - acc", 10, -17),
            ("acc = -7 - acc", -10, 3),
            ("acc = 8 - acc", 4, 4),
            (f"acc = acc + {2**64}", 2**63, -(2**63)),
            (f"acc = {-(2**200)} - acc", 2**200 + 1, -(2**201) - 1),
        ):
            self.check(line, output, [before])

    def test_zero_one_and_two_predecessors(self) -> None:
        """Outputs reached only by running, only by skipping, both ways, and not at all; None where no output fits."""
        for line, executed_only, skipped_only, both, neither in (
            ("acc = acc + 10 if acc < 100", (5, [-5]), (115, [115]), (105, [95, 105]), None),
            ("acc = acc + -10 if acc < 100", (5, [15]), (100, [100]), None, (95, [])),
            ("acc = acc + 10 if acc > 100", (115, [105]), (95, [95]), None, (105, [])),
            ("acc = acc + -10 if acc > 100", (115, [125]), (5, [5]), (95, [95, 105]), None),
            ("acc = 100 - acc if acc < 40", None, (50, [50]), (70, [30, 70]), (35, [])),
            ("acc = 100 - acc if acc < 60", (50, [50]), None, (70, [30, 70]), (35, [])),
            ("acc = 100 - acc if acc > 60", None, (50, [50]), (30, [30, 70]), (65, [])),
            ("acc = 100 - acc if acc > 40", (50, [50]), None, (30, [30, 70]), (65, [])),
        ):
            for case in (executed_only, skipped_only, both, neither):
                if case is not None:
                    self.check(line, *case)
        self.check("acc = 100 - acc if acc < 50", 40, [])

    def test_strict_boundaries(self) -> None:
        """Each output is chosen so that the executed predecessor or the output itself is at, or next to, the threshold."""
        for threshold in (50, 0, -50):
            for output, expected in (
                (threshold + 9, [threshold - 1, threshold + 9]),  # executed predecessor just below the threshold
                (threshold + 10, [threshold + 10]),  # executed predecessor at the threshold: it would not have run
                (threshold, [threshold - 10, threshold]),  # output at the threshold: skipping is possible
                (threshold - 1, [threshold - 11]),  # output just below the threshold: skipping is not
            ):
                self.check(f"acc = acc + 10 if acc < {threshold}", output, expected)
            for output, expected in (
                (threshold + 11, [threshold + 1]),
                (threshold + 10, []),
                (threshold, [threshold]),
                (threshold + 1, []),
            ):
                self.check(f"acc = acc + 10 if acc > {threshold}", output, expected)

    def test_operations_that_change_nothing_still_have_one_predecessor(self) -> None:
        """Both branches then propose the same value, but only one of their conditions can hold."""
        for output in (4, 5, 6):
            for comparison in "<>":
                self.check(f"acc = acc + 0 if acc {comparison} 5", output, [output])
                self.check(f"acc = {2 * output} - acc if acc {comparison} 5", output, [output])

    def test_predecessors_never_repeat(self) -> None:
        """The forward result of a value is unique, so different outputs cannot share a predecessor."""
        outputs = range(-12, 13)
        for line in alphabet((-3, -2, -1, 0, 1, 2, 3), (-2, -1, 0, 1, 2)):
            instruction = parse_instruction(line)
            found = [before for output in outputs for before in part2.valid_predecessors(output, instruction)]
            with self.subTest(line=line):
                self.assertEqual(len(found), len(set(found)))
                self.assertEqual(set(found), {before for before in range(-15, 16) if reference_step(line, before)[0] in outputs})


class ReverseInstructionTests(unittest.TestCase):
    def test_returns_a_new_set_and_leaves_the_old_one_alone(self) -> None:
        instruction = parse_instruction("acc = acc + 10 if acc < 100")
        outputs = {5, 105, 200}
        result = part2.reverse_instruction(outputs, instruction)
        self.assertEqual(result, {-5, 95, 105, 200})  # 5 is gone: it is below 100, so it would have been changed
        self.assertEqual(outputs, {5, 105, 200})
        self.assertIsNot(result, outputs)

    def test_the_empty_set_stays_empty(self) -> None:
        for line in alphabet((-1, 0, 1), (0,)):
            self.assertEqual(part2.reverse_instruction(set(), parse_instruction(line)), set())

    def test_size_limits(self) -> None:
        """Without a condition the size never changes; with one it at most doubles."""
        outputs = set(range(-20, 21, 3))
        for line in alphabet((-7, -1, 0, 1, 7), (-5, 0, 5)):
            size = len(part2.reverse_instruction(outputs, parse_instruction(line)))
            with self.subTest(line=line):
                if " if " in line:
                    self.assertLessEqual(size, 2 * len(outputs))
                else:
                    self.assertEqual(size, len(outputs))


class ProgramTests(unittest.TestCase):
    def test_empty_program(self) -> None:
        for target in (2026, 0, -7):
            self.assertEqual(part2.find_initial_values("", target), {target})
        self.assertEqual(part2.solve("\n \n"), 1)

    def test_unconditional_programs_have_one_solution(self) -> None:
        self.assertEqual(part2.find_initial_values("acc = acc + 3\nacc = 10 - acc", 6), {1})  # 1, 4, 6
        self.assertEqual(part2.find_initial_values("acc = 10 - acc\nacc = acc + 3", 6), {7})  # 7, 3, 6
        self.assertEqual(part2.find_initial_values("acc = 100 - acc\nacc = 30 - acc", -33), {37})  # 37, 63, -33
        self.assertEqual(part2.find_initial_values("acc = acc + 2000\nacc = acc + 26"), {0})
        generator = random.Random(1)
        lines = [operation_text(generator.random() < 0.5, generator.randint(-(10**30), 10**30)) for _ in range(500)]
        solutions = part2.find_initial_values("\n".join(lines))
        self.assertEqual([forward_result(lines, start) for start in solutions], [2026])

    def test_an_instruction_and_its_inverse_cancel(self) -> None:
        outputs = {-40, -3, 0, 1, 2, 2026}
        for pair in (("acc = acc + 17", "acc = acc + -17"), ("acc = 17 - acc", "acc = 17 - acc")):
            with self.subTest(pair=pair):
                first, second = map(parse_instruction, pair)
                self.assertEqual(part2.reverse_instruction(part2.reverse_instruction(outputs, second), first), outputs)

    def test_no_solution(self) -> None:
        for text in (
            "acc = 100 - acc if acc < 50",
            "acc = acc + 5\nacc = 100 - acc if acc < 50",
            "acc = 100 - acc if acc < 50\nacc = acc + 0\nacc = 0 - acc\nacc = 0 - acc",
        ):
            with self.subTest(text=text):
                self.assertEqual(part2.find_initial_values(text, 40), set())
                self.assertEqual(part2.solve(text, 40), 0)

    def test_the_search_stops_once_there_are_no_candidates(self) -> None:
        class CountedList(list):
            read = 0

            def __reversed__(self):
                for item in super().__reversed__():
                    self.read += 1
                    yield item

        instructions = CountedList(parse(["acc = acc + 1"] * 50 + [pruning_line(0, 4, 2026), *doubling_program(2, 2026)]))
        self.assertEqual(part2.reverse_program(instructions), set())
        self.assertLessEqual(instructions.read, 3)

    def test_the_puzzles_repeated_instruction(self) -> None:
        line = "acc = acc + 10 if acc < 100\n"
        self.assertEqual(part2.find_initial_values(line, 100), {90, 100})
        self.assertEqual(part2.find_initial_values(line * 2, 100), {80, 90, 100})
        self.assertEqual(part2.find_initial_values(line * 2, 99), {79})  # 79, 89, 99; starting from 89 or 99 ends at 109
        self.assertEqual(part2.find_initial_values(line * 12, 100), set(range(-20, 101, 10)))  # zero and negative values too

    def test_repeated_calls_are_independent(self) -> None:
        instructions = parse(OFFICIAL_EXAMPLE.splitlines())
        before = list(instructions)
        for _ in range(3):
            self.assertEqual(part2.reverse_program(instructions), OFFICIAL_INITIAL_VALUES)
            self.assertEqual(part2.reverse_program(instructions[-1:], 0), {359})
        self.assertEqual(instructions, before)


class GrowthTests(unittest.TestCase):
    """Families of programs whose candidates follow a known pattern, checked against the forward search."""

    def check(self, lines: list[str], target: int, sizes: list[int], solutions: set[int]) -> None:
        self.assertEqual(reverse_sizes(lines, target), sizes)
        self.assertEqual(part2.reverse_program(parse(lines), target), solutions)
        self.assertEqual(forward_search(lines, target), solutions)

    def test_constant(self) -> None:
        for seed in range(5):
            lines, solution = single_predecessor_program(random.Random(seed), 40, 2026)
            self.assertEqual(reverse_sizes(lines, 2026), [1] * 40)
            self.assertEqual(part2.reverse_program(parse(lines)), {solution})
            self.assertEqual(forward_result(lines, solution), 2026)

    def test_linear(self) -> None:
        for target in (5, 0, -5):
            self.check(linear_program(12, target), target, list(range(2, 14)), set(range(target - 12, target + 1)))

    def test_exponential(self) -> None:
        for target in (3, 0, -3):
            self.check(doubling_program(7, target), target, [2, 4, 8, 16, 32, 64, 128], set(range(target - 127, target + 1)))

    def test_growth_and_pruning(self) -> None:
        self.check(sawtooth_program(3, 4, 6), 6, [2, 4, 8, 16, 1] * 3, {6})
        self.check([pruning_line(3, 8, 6), *doubling_program(3, 6)], 6, [2, 4, 8, 3], {4, 5, 6})

    def test_exhaustion(self) -> None:
        self.check(["acc = acc + 1", pruning_line(0, 8, 4), *doubling_program(3, 4)], 4, [2, 4, 8, 0, 0], set())

    def test_every_integer_in_the_search_interval_can_be_a_solution(self) -> None:
        """The bound 2B + 1 on the number of candidates is reached, so it cannot be improved in general."""
        lines = ["acc = 0 - acc if acc > 0", *doubling_program(6, 0)]
        bound = search_bound(lines, 0)
        self.assertEqual(bound, 63)
        self.check(lines, 0, [2, 4, 8, 16, 32, 64, 127], set(range(-63, 64)))

    def test_enormous_values(self) -> None:
        """Candidates 10**100 apart, around a target of 10**120."""
        target, scale = 10**120, 10**100
        lines = doubling_program(8, target, scale)
        solutions = part2.find_initial_values("\n".join(lines), target)
        self.assertEqual(solutions, {target - scale * index for index in range(256)})
        self.assertEqual({forward_result(lines, start) for start in solutions}, {target})


class ForwardSearchTests(unittest.TestCase):
    def test_random_programs(self) -> None:
        generator = random.Random(RANDOM_SEED)
        counts = {"none": 0, "one": 0, "several": 0}
        for _ in range(RANDOM_PROGRAMS):
            lines, target = random_case(generator)
            expected = forward_search(lines, target)
            with self.subTest(lines=lines, target=target):
                self.assertEqual(part2.find_initial_values("\n".join(lines), target), expected)
            counts["several" if len(expected) > 1 else "one" if expected else "none"] += 1
        self.assertGreater(min(counts.values()), 300)

    def test_every_short_program(self) -> None:
        """Every ending of a program here is also tested, so this covers the intermediate candidates too."""
        step = lru_cache(maxsize=None)(reference_step)
        for lines, longest, targets, expected_comparisons in (
            (alphabet((-2, -1, 0, 1, 2), (-1, 0, 1)), 2, range(-4, 5), 44_739),  # 9 targets x (1 + 70 + 70^2)
            (alphabet((-1, 2), (0, 1)), 3, range(-3, 4), 58_947),  # 7 targets x (1 + 20 + 20^2 + 20^3)
        ):
            parsed = {line: parse_instruction(line) for line in lines}
            comparisons = 0
            for length in range(longest + 1):
                for program in itertools.product(lines, repeat=length):
                    bound = search_bound(program, max(targets))  # the widest interval, for every target at once
                    expected: dict[int, set[int]] = {target: set() for target in targets}
                    for start in range(-bound, bound + 1):
                        result = forward_result(program, start, step)
                        if result in expected:
                            expected[result].add(start)
                    instructions = [parsed[line] for line in program]
                    for target in targets:
                        comparisons += 1
                        if part2.reverse_program(instructions, target) != expected[target]:
                            self.fail(f"{program} to {target}: expected {expected[target]}")
            self.assertEqual(comparisons, expected_comparisons)


class MainTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.missing = self.directory / "missing.txt"

    def write(self, text: str, name: str = "program.txt") -> Path:
        path = self.directory / name
        path.write_bytes(text.encode())
        return path

    def test_prints_only_the_count(self) -> None:
        for text, answer in (
            (OFFICIAL_EXAMPLE, "40\n"),
            (OFFICIAL_EXAMPLE.replace("\n", "\r\n"), "40\n"),
            ("", "1\n"),
            ("acc = 6000 - acc if acc < 3000\n", "0\n"),
        ):
            with self.subTest(text=text[:30]):
                path = self.write(text)
                self.assertEqual(run_main(str(path), default=self.missing), (0, answer, ""))  # explicit path
                self.assertEqual(run_main(default=path), (0, answer, ""))  # default path

    def test_paths(self) -> None:
        self.assertEqual(part2.INPUT_PATH, Path(part2.__file__).resolve().parent / "input.txt")
        default, explicit = self.write("acc = acc + 1", "default.txt"), self.write("acc = acc + 1 if acc < 2026", "explicit.txt")
        self.assertEqual(run_main(default=default), (0, "1\n", ""))
        self.assertEqual(run_main(str(explicit), default=default), (0, "2\n", ""))

    def test_the_whole_program_is_validated(self) -> None:
        """The last instruction leaves no candidates, but the invalid line before it must still be reported."""
        text = "acc = acc + 1\n\nacc = oops\nacc = 6000 - acc if acc < 3000\n"
        message = "line 3: invalid instruction 'acc = oops'"
        self.assertEqual(run_main(str(self.write(text)), default=self.missing), (1, "", f"Error: {message}\n"))
        with self.assertRaises(ValueError) as caught:
            part2.solve(text)
        self.assertEqual(str(caught.exception), message)

    def test_text_and_files_are_split_into_lines_alike(self) -> None:
        for separator, accepted in (("\r", True), ("\f", False)):
            with self.subTest(separator=separator):
                text = f"acc = acc + 1{separator}acc = acc + 2 if acc < 2026"
                result = run_main(str(self.write(text)), default=self.missing)
                if accepted:
                    self.assertEqual((part2.find_initial_values(text), result), ({2023, 2025}, (0, "2\n", "")))
                else:
                    self.assertEqual(result, (1, "", f"Error: line 1: invalid instruction {text!r}\n"))
                    self.assertRaises(ValueError, part2.solve, text)

    def test_missing_files_and_extra_arguments(self) -> None:
        for arguments in ((str(self.missing),), ()):
            with self.subTest(arguments=arguments):
                exit_code, stdout, stderr = run_main(*arguments, default=self.missing)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith("Error: ") and "missing.txt" in stderr, stderr)
        self.assertEqual(run_main("a", "b", default=self.missing), (1, "", "Usage: part2.py [input-file]\n"))


class IntervalOperationTests(unittest.TestCase):
    def test_undoing_arithmetic(self) -> None:
        huge = 10**50
        for line, outputs, expected in (
            ("acc = acc + 7", [(10, 10)], [(3, 3)]),
            ("acc = acc + 7", [(-5, 5), (7, 9)], [(-12, -2), (0, 2)]),
            ("acc = acc + -7", [(-20, -10)], [(-13, -3)]),
            ("acc = 7 - acc", [(10, 10)], [(-3, -3)]),
            ("acc = 7 - acc", [(0, 2)], [(5, 7)]),
            ("acc = 7 - acc", [(-5, 5), (7, 9), (20, 20)], [(-13, -13), (-2, 0), (2, 12)]),  # order and ends reversed
            ("acc = -7 - acc", [(-20, -10)], [(3, 13)]),
            (f"acc = {huge} - acc", [(-huge, 0), (2, huge)], [(0, huge - 2), (huge, 2 * huge)]),
            ("acc = 7 - acc", [], []),
        ):
            with self.subTest(line=line, outputs=outputs):
                self.assertEqual(list(part2.undo_arithmetic(outputs, parse_instruction(line))), expected)
                self.assertEqual(part2.reverse_intervals(outputs, parse_instruction(line)), expected)

    def test_clipping(self) -> None:
        intervals = [(-9, -5), (-1, 3), (8, 8)]
        for limit, below, above in (
            (-10, [], intervals),
            (-9, [(-9, -9)], intervals),
            (-5, [(-9, -5)], [(-5, -5), (-1, 3), (8, 8)]),
            (-4, [(-9, -5)], [(-1, 3), (8, 8)]),
            (0, [(-9, -5), (-1, 0)], [(0, 3), (8, 8)]),
            (3, [(-9, -5), (-1, 3)], [(3, 3), (8, 8)]),
            (8, intervals, [(8, 8)]),
            (9, intervals, []),
        ):
            with self.subTest(limit=limit):
                self.assertEqual(list(part2.clip_below(intervals, limit)), below)
                self.assertEqual(list(part2.clip_above(intervals, limit)), above)

    def test_merging(self) -> None:
        for name, streams, expected in (
            ("nothing", ([], []), []),
            ("one empty stream", ([(1, 2)], []), [(1, 2)]),
            ("adjacent", ([(1, 2)], [(3, 4)]), [(1, 4)]),
            ("one integer missing", ([(1, 2)], [(4, 5)]), [(1, 2), (4, 5)]),
            ("overlapping", ([(1, 5)], [(3, 9)]), [(1, 9)]),
            ("equal", ([(1, 5)], [(1, 5)]), [(1, 5)]),
            ("contained", ([(1, 9)], [(3, 4), (6, 6)]), [(1, 9)]),
            ("several at once", ([(1, 1), (3, 3), (5, 5)], [(2, 2), (4, 4), (7, 7)]), [(1, 5), (7, 7)]),
            ("second stream first", ([(10, 12)], [(-4, 0), (2, 3)]), [(-4, 0), (2, 3), (10, 12)]),
            ("within one stream", ([(1, 2), (3, 4), (4, 6)],), [(1, 6)]),
        ):
            with self.subTest(name):
                self.assertEqual(part2.merge_intervals(*streams), expected)

    def test_counting(self) -> None:
        for intervals, expected in (
            ([], 0),
            ([(5, 5)], 1),
            ([(-3, 3)], 7),
            ([(-9, -5), (0, 0), (2, 3)], 8),
            ([(-(10**40), 10**40)], 2 * 10**40 + 1),
        ):
            with self.subTest(intervals=intervals):
                self.assertEqual(part2.count_intervals(intervals), expected)


class ReverseIntervalTests(unittest.TestCase):
    def test_all_four_conditional_forms(self) -> None:
        """Each case is worked out by hand: where the instruction ran, where it was skipped, and the two combined."""
        for line, output, expected in (
            # Ran: [L - 10, R - 10] up to 99. Skipped: [L, R] from 100.
            ("acc = acc + 10 if acc < 100", (0, 50), [(-10, 40)]),  # only ran
            ("acc = acc + 10 if acc < 100", (110, 120), [(110, 120)]),  # only skipped
            ("acc = acc + 10 if acc < 100", (100, 109), [(90, 109)]),  # both, adjacent
            ("acc = acc + 10 if acc < 100", (102, 105), [(92, 95), (102, 105)]),  # both, apart
            ("acc = acc + 10 if acc < 100", (95, 115), [(85, 115)]),  # both, each in part
            ("acc = acc + -10 if acc < 100", (90, 99), []),  # neither
            ("acc = acc + -10 if acc < 100", (80, 105), [(90, 105)]),
            ("acc = acc + -10 if acc < 100", (85, 95), [(95, 99)]),  # only ran, in part
            # Ran: [L - 10, R - 10] from 101. Skipped: [L, R] up to 100.
            ("acc = acc + 10 if acc > 100", (111, 120), [(101, 110)]),
            ("acc = acc + 10 if acc > 100", (50, 100), [(50, 100)]),
            ("acc = acc + 10 if acc > 100", (101, 110), []),
            ("acc = acc + 10 if acc > 100", (100, 111), [(100, 101)]),
            ("acc = acc + -10 if acc > 100", (95, 98), [(95, 98), (105, 108)]),
            # Ran: [100 - R, 100 - L] up to 39. Skipped: [L, R] from 40.
            ("acc = 100 - acc if acc < 40", (61, 70), [(30, 39), (61, 70)]),
            ("acc = 100 - acc if acc < 40", (40, 60), [(40, 60)]),
            ("acc = 100 - acc if acc < 40", (0, 39), []),
            ("acc = 100 - acc if acc < 60", (41, 59), [(41, 59)]),
            ("acc = 100 - acc if acc < 40", (30, 65), [(35, 65)]),
            # Ran: [100 - R, 100 - L] from 61. Skipped: [L, R] up to 60.
            ("acc = 100 - acc if acc > 60", (30, 39), [(30, 39), (61, 70)]),
            ("acc = 100 - acc if acc > 60", (61, 99), []),
            ("acc = 100 - acc if acc > 60", (35, 65), [(35, 65)]),
        ):
            with self.subTest(line=line, output=output):
                self.assertEqual(part2.reverse_intervals([output], parse_instruction(line)), expected)

    def test_strict_boundaries(self) -> None:
        """The last value that can run is y - 1 for <, and the first is y + 1 for >; y itself is always skipped."""
        for y in (50, 0, -50):
            for line, output, expected in (
                # The step of 1,000 keeps the values that ran far away from the skipped ones.
                (f"acc = acc + 1000 if acc < {y}", (y + 995, y + 1005), [(y - 5, y - 1), (y + 995, y + 1005)]),
                (f"acc = acc + 1000 if acc < {y}", (y - 5, y + 5), [(y - 1005, y - 995), (y, y + 5)]),
                (f"acc = acc + 1000 if acc > {y}", (y + 995, y + 1005), [(y + 1, y + 5)]),
                (f"acc = acc + 1000 if acc > {y}", (y - 5, y + 5), [(y - 5, y)]),
            ):
                with self.subTest(line=line, output=output):
                    self.assertEqual(part2.reverse_intervals([output], parse_instruction(line)), expected)

    def test_every_small_input(self) -> None:
        """Every instruction of an alphabet, applied to every set of integers from -3 to 4, against a forward run."""
        values = range(-3, 5)
        for line in alphabet((-3, -1, 0, 1, 2), (-2, 0, 1)):
            instruction = parse_instruction(line)
            results = {before: reference_step(line, before)[0] for before in range(-8, 9)}
            for choice in range(2 ** len(values)):
                outputs = {value for index, value in enumerate(values) if choice >> index & 1}
                expected = intervals_of(before for before, result in results.items() if result in outputs)
                if part2.reverse_intervals(intervals_of(outputs), instruction) != expected:
                    self.fail(f"{line} with {outputs}: expected {expected}")

    def test_the_two_branches_never_interleave(self) -> None:
        """Values that ran satisfy the condition and skipped ones do not, so the threshold lies between them."""
        generator = random.Random(3)
        for line in alphabet((-7, -2, 0, 3, 8), (-4, 0, 5)):
            instruction = parse_instruction(line)
            outputs = intervals_of(generator.sample(range(-20, 21), 20))
            undone = list(part2.undo_arithmetic(outputs, instruction))
            self.assertEqual(undone, sorted(undone))
            if instruction.comparison == "<":
                lower, upper = part2.clip_below(undone, instruction.threshold - 1), part2.clip_above(outputs, instruction.threshold)
            elif instruction.comparison == ">":
                lower, upper = part2.clip_below(outputs, instruction.threshold), part2.clip_above(undone, instruction.threshold + 1)
            else:
                continue
            lower, upper = list(lower), list(upper)
            with self.subTest(line=line):
                self.assertTrue(not lower or not upper or lower[-1][1] < upper[0][0])
                self.assertIn(len(part2.reverse_intervals(outputs, instruction)), (len(lower) + len(upper), len(lower) + len(upper) - 1))

    def test_returns_a_new_list_and_leaves_the_old_one_alone(self) -> None:
        for line in ("acc = acc + 0", "acc = 5 - acc", "acc = acc + 3 if acc < 2"):
            outputs = [(-5, -1), (4, 9)]
            result = part2.reverse_intervals(outputs, parse_instruction(line))
            self.assertEqual(outputs, [(-5, -1), (4, 9)])
            self.assertIsNot(result, outputs)
            self.assertEqual(part2.reverse_intervals([], parse_instruction(line)), [])


class IntervalProgramTests(unittest.TestCase):
    def check(self, lines: list[str], target: int) -> list[int]:
        """Compare both solvers after every instruction, and return the numbers of intervals."""
        counts: list[int] = []
        candidates, intervals = {target}, [(target, target)]
        for instruction in reversed(parse(lines)):
            candidates = part2.reverse_instruction(candidates, instruction)
            intervals = part2.reverse_intervals(intervals, instruction)
            self.assertEqual(intervals, intervals_of(candidates))  # the same integers, and canonical
            counts.append(len(intervals))
        self.assertEqual(part2.find_initial_intervals("\n".join(lines), target), intervals)
        self.assertEqual(part2.solve("\n".join(lines), target), len(candidates))
        return counts

    def test_official_example(self) -> None:
        intervals = part2.find_initial_intervals(OFFICIAL_EXAMPLE)
        self.assertEqual(expand(intervals), OFFICIAL_INITIAL_VALUES)
        self.assertEqual(intervals[:5] + intervals[-2:], [(412, 412), (415, 416), (421, 424), (429, 430), (433, 433), (503, 504), (507, 507)])
        self.assertEqual(self.check(OFFICIAL_EXAMPLE.splitlines(), 2026), [1, 1, 1, 2, 2, 4, 4, 5, 5, 10, 10, 19])

    def test_text_handling(self) -> None:
        self.assertEqual(part2.find_initial_intervals("", -7), [(-7, -7)])
        for line_end in ("\n", "\r\n", "\r"):
            with self.subTest(line_end=line_end):
                text = line_end.join(("acc = acc + 1", "", "acc = acc + 2 if acc < 2026", ""))
                self.assertEqual(part2.find_initial_intervals(text), [(2023, 2023), (2025, 2025)])

    def test_random_programs_against_the_forward_search(self) -> None:
        """The same programs as in ForwardSearchTests."""
        generator = random.Random(RANDOM_SEED)
        for _ in range(RANDOM_PROGRAMS):
            lines, target = random_case(generator)
            with self.subTest(lines=lines, target=target):
                self.assertEqual(part2.find_initial_intervals("\n".join(lines), target), intervals_of(forward_search(lines, target)))

    def test_every_short_program_against_the_set_solver(self) -> None:
        """The same programs as in ForwardSearchTests, where the set solver is compared with the forward search."""
        for lines, longest, targets in ((alphabet((-2, -1, 0, 1, 2), (-1, 0, 1)), 2, range(-4, 5)), (alphabet((-1, 2), (0, 1)), 3, range(-3, 4))):
            parsed = [parse_instruction(line) for line in lines]
            for length in range(longest + 1):
                for program in itertools.product(parsed, repeat=length):
                    for target in targets:
                        if part2.reverse_program_intervals(program, target) != intervals_of(part2.reverse_program(program, target)):
                            self.fail(f"{program} to {target}")

    def test_growing_programs_against_the_set_solver(self) -> None:
        """Longer programs with larger operands and many intervals, compared after every instruction."""
        generator = random.Random(11_003)
        largest = 0
        for _ in range(300):
            lines, target = growing_case(generator)
            with self.subTest(lines=lines, target=target):
                largest = max(largest, *self.check(lines, target), 0)
        self.assertGreater(largest, 150)

    def test_growth_families(self) -> None:
        generator = random.Random(4)
        self.assertEqual(self.check(single_predecessor_program(generator, 30, 2026)[0], 2026), [1] * 30)
        self.assertEqual(self.check(linear_program(30, 5), 5), [1] * 30)  # 31 candidates, but always one interval
        self.assertEqual(self.check(doubling_program(10, 5), 5), [1] * 10)  # 1,024 candidates, but always one interval
        self.assertEqual(self.check(doubling_program(10, 5, scale=2), 5), [2**index for index in range(1, 11)])
        self.assertEqual(self.check(sawtooth_program(3, 5, 5), 5), [1] * 18)
        self.assertEqual(self.check(["acc = acc + 1", pruning_line(0, 8, 4), *doubling_program(3, 4)], 4), [1, 1, 1, 0, 0])
        self.assertEqual(self.check(["acc = 0 - acc if acc > 0", *doubling_program(6, 0)], 0), [1] * 7)
        self.check(mirrored_program(generator, 10, 2026, 3), 2026)

    def test_sparse_growth_cannot_be_compressed(self) -> None:
        for scale, counts in ((2, [2, 4, 8, 16, 32, 64]), (1, [1, 2, 4, 8, 16, 32])):
            lines = sparse_program(6, 10, scale)
            with self.subTest(scale=scale):
                self.assertEqual(self.check(lines, 10), counts)
                sums = {sum(powers) for size in range(7) for powers in itertools.combinations((1, 3, 9, 27, 81, 243), size)}
                expected = {10 - scale * total for total in sums}
                self.assertEqual(len(expected), 64)
                self.assertEqual(expand(part2.find_initial_intervals("\n".join(lines), 10)), expected)
                self.assertEqual(forward_search(lines, 10), expected)

    def test_enormous_numbers_of_solutions(self) -> None:
        """Counted without listing them: the functions that work on single integers are replaced by ones that fail.

        Each program is first run with a limit of one interval, so that a
        fault in the merging stops the test instead of using up the memory.
        """
        refuse = AssertionError("a single integer was processed")
        with patch.object(part2, "valid_predecessors", side_effect=refuse), patch.object(part2, "reverse_instruction", side_effect=refuse):
            for size in (10**6, 10**9, 10**12, 10**100):
                for target in (2026, -(10**15)):
                    with self.subTest(size=size, target=target):
                        lines = consecutive_program(size, target)
                        first, last = target - size + 1, target
                        self.assertEqual(part2.reverse_program_intervals(parse(lines), target, max_intervals=1), [(first, last)])
                        self.assertEqual(part2.solve("\n".join(lines), target), size)
                        self.assertEqual([forward_result(lines, start) == target for start in (first - 1, first, last, last + 1)], [False, True, True, False])
                        reflected = ["acc = 7 - acc", *lines]
                        self.assertEqual(part2.reverse_program_intervals(parse(reflected), target, max_intervals=1), [(7 - last, 7 - first)])
                        self.assertEqual(forward_result(reflected, 7 - first), target)
                with self.subTest(size=size, both_sides=True):
                    # From 0, the solutions are -size + 1 to 0, and a conditional reflection adds 1 to size - 1.
                    both_sides = ["acc = 0 - acc if acc > 0", *consecutive_program(size, 0)]
                    self.assertEqual(part2.reverse_program_intervals(parse(both_sides), 0, max_intervals=1), [(1 - size, size - 1)])
                    self.assertEqual(part2.solve("\n".join(both_sides), 0), 2 * size - 1)

    def test_stops_once_there_are_no_candidates(self) -> None:
        seen: list[tuple[int, int]] = []
        instructions = parse(["acc = acc + 1"] * 50 + [pruning_line(0, 4, 2026), *doubling_program(2, 2026)])
        self.assertEqual(part2.reverse_program_intervals(instructions, observe=lambda *counts: seen.append(counts)), [])
        self.assertEqual(seen, [(1, 1), (2, 1), (3, 0)])

    def test_interval_limit(self) -> None:
        instructions = parse(OFFICIAL_EXAMPLE.splitlines())
        self.assertEqual(part2.count_intervals(part2.reverse_program_intervals(instructions, max_intervals=19)), 40)
        with self.assertRaises(part2.IntervalLimitExceeded) as caught:
            part2.reverse_program_intervals(instructions, max_intervals=9)
        self.assertEqual(str(caught.exception), "10 intervals after undoing 10 of 12 instructions, but the limit is 9")


class IntervalMainTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "program.txt"
        self.path.write_text(OFFICIAL_EXAMPLE)

    def run_main(self, *arguments: str) -> tuple[int, str, str]:
        return run_main(str(self.path), *arguments, default=self.path.with_name("missing.txt"))

    def test_the_command_line_does_not_list_the_solutions(self) -> None:
        self.path.write_text("\n".join(consecutive_program(10**12, 2026)))
        with patch.object(part2, "valid_predecessors", side_effect=AssertionError("a single integer was processed")):
            self.assertEqual(self.run_main("--max-intervals", "1"), (0, "1000000000000\n", ""))

    def test_diagnostics(self) -> None:
        exit_code, stdout, stderr = self.run_main("--diagnostics")
        self.assertEqual((exit_code, stdout), (0, "40\n"))
        self.assertRegex(stderr, r"\A12 of 12 instructions undone, 19 intervals now, 19 at most, \d+\.\d\d s\n\Z")

    def test_diagnostics_at_most_once_per_second(self) -> None:
        stderr = io.StringIO()
        with patch.object(part2.time, "perf_counter") as clock, redirect_stderr(stderr):
            clock.return_value = 100.0
            progress = part2.Progress(9)
            for undone, (now, intervals) in enumerate(((100.5, 1), (101.0, 8), (101.9, 4), (102.5, 2)), start=1):
                clock.return_value = now
                progress.observe(undone, intervals)
        self.assertEqual(stderr.getvalue().splitlines(), [
            "2 of 9 instructions undone, 8 intervals now, 8 at most, 1.00 s",
            "4 of 9 instructions undone, 2 intervals now, 8 at most, 2.50 s",
        ])

    def test_interval_limit(self) -> None:
        self.assertEqual(self.run_main("--max-intervals", "19"), (0, "40\n", ""))
        message = "Stopped without an answer: 19 intervals after undoing 12 of 12 instructions, but the limit is 18\n"
        self.assertEqual(self.run_main("--max-intervals", "18"), (2, "", message))
        exit_code, stdout, stderr = self.run_main("--max-intervals", "18", "--diagnostics")
        self.assertEqual((exit_code, stdout), (2, ""))
        self.assertIn(message, stderr)
        self.assertIn("12 of 12 instructions undone, 19 intervals now, 19 at most", stderr)

    def test_unknown_options(self) -> None:
        self.assertEqual(self.run_main("--other"), (1, "", "Usage: part2.py [input-file]\n"))


if __name__ == "__main__":
    unittest.main()
