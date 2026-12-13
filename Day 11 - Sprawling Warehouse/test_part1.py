"""Tests for Day 11, Part 1, using only the official example and synthetic programs.

Expected values come from the official example, hand calculations, and a
reference interpreter that reads each instruction by word position instead
of using the solver's regular expression. The solver is never used to
generate an expected result. The command-line tests replace INPUT_PATH, so
no test can read the real input.txt.
"""

import io
import itertools
import random
import tempfile
import tracemalloc
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import part1

OFFICIAL_EXAMPLE = """\
acc = acc + 48 if acc < 460
acc = 1538 - acc
acc = 2109 - acc if acc > 1055
acc = acc + 513
acc = acc + -8 if acc > 1554
acc = 3937 - acc
acc = 4773 - acc if acc > 2385
acc = acc + 1 if acc > 2380
acc = 4765 - acc if acc < 2382
acc = acc + -1 if acc < 2384
acc = 4769 - acc if acc < 2385
acc = acc + -359
"""
# Worked out by hand: the accumulator after each instruction, and whether the instruction ran.
OFFICIAL_TRACE = [
    (2026, False),
    (-488, True),
    (-488, False),
    (25, True),
    (25, False),
    (3912, True),
    (861, True),
    (861, False),
    (3904, True),
    (3904, False),
    (3904, False),
    (3545, True),
]
RANDOM_PROGRAMS = 2_000
RANDOM_SEED = 11_001


def reference_step(line: str, acc: int) -> tuple[int, bool]:
    """Return the accumulator after one valid instruction, and whether the instruction ran.

    The words are, by position:  acc = acc + X if acc < Y
                            or:  acc = X - acc if acc < Y
                                 0   1 2   3 4 5  6   7 8
    """
    words = line.split()
    if len(words) == 9:
        difference = acc - int(words[8])
        if (words[7] == "<" and difference >= 0) or (words[7] == ">" and difference <= 0):
            return acc, False
    if words[3] == "+":
        return sum((acc, int(words[4]))), True
    return -acc + int(words[2]), True


def reference_trace(lines: list[str], acc: int) -> list[int]:
    """Return the accumulator after each instruction."""
    values = []
    for line in lines:
        acc, _ = reference_step(line, acc)
        values.append(acc)
    return values


def solver_trace(lines: list[str], acc: int) -> list[int]:
    """Return the solver's result for every non-empty prefix of the program."""
    instructions = list(part1.parse_program(lines))
    return [part1.execute_program(instructions[:length], acc) for length in range(1, len(lines) + 1)]


def operation_text(subtract: bool, operand: int) -> str:
    return f"acc = {operand} - acc" if subtract else f"acc = acc + {operand}"


def random_program(generator: random.Random, initial_acc: int) -> list[str]:
    """Return 0 to 30 instructions; half of the thresholds are placed at the current accumulator or one away from it."""
    magnitude = generator.choice((3, 50, 5_000, 10**12))
    acc, lines = initial_acc, []
    for _ in range(generator.randint(0, 30)):
        operand = generator.choice((0, generator.randint(-magnitude, magnitude), generator.randint(-magnitude, magnitude)))
        line = operation_text(generator.random() < 0.5, operand)
        comparison = generator.choice(("", "<", ">"))
        if comparison:
            near = acc + generator.choice((-1, 0, 0, 1))
            threshold = generator.choice((near, near, 0, generator.randint(-magnitude, magnitude)))
            line += f" if acc {comparison} {threshold}"
        lines.append(line)
        acc, _ = reference_step(line, acc)
    return lines


def alphabet(operands: tuple[int, ...], thresholds: tuple[int, ...]) -> list[str]:
    """Return every instruction that can be written with these operands and thresholds."""
    conditions = [""] + [f" if acc {comparison} {threshold}" for comparison in "<>" for threshold in thresholds]
    return [
        operation_text(subtract, operand) + condition
        for subtract in (False, True)
        for operand in operands
        for condition in conditions
    ]


def run_main(*arguments: str, default: Path) -> tuple[int, str, str]:
    """Run main with these arguments and a stand-in for input.txt; return the exit code, stdout and stderr."""
    stdout, stderr = io.StringIO(), io.StringIO()
    with patch.object(part1, "INPUT_PATH", default), patch("sys.argv", ["part1.py", *arguments]):
        with redirect_stdout(stdout), redirect_stderr(stderr):
            exit_code = part1.main()
    return exit_code, stdout.getvalue(), stderr.getvalue()


class OfficialExampleTests(unittest.TestCase):
    def test_final_accumulator(self) -> None:
        self.assertEqual(part1.INITIAL_ACC, 2026)
        self.assertEqual(part1.solve(OFFICIAL_EXAMPLE), 3545)

    def test_every_step(self) -> None:
        """No instruction that runs here leaves acc as it was, so an unchanged value means a skipped instruction."""
        acc = 2026
        for number, (line, (expected, runs)) in enumerate(zip(OFFICIAL_EXAMPLE.splitlines(), OFFICIAL_TRACE, strict=True), 1):
            with self.subTest(number=number, line=line):
                after = part1.execute_instruction(acc, part1.parse_instruction(line))
                self.assertEqual((after, after != acc), (expected, runs))
                self.assertEqual(reference_step(line, acc), (expected, runs))
                acc = after


class ArithmeticTests(unittest.TestCase):
    def test_single_operations(self) -> None:
        cases = [
            (10, "acc = acc + 5", 15),
            (10, "acc = acc + -25", -15),
            (10, "acc = acc + 0", 10),
            (0, "acc = acc + 7", 7),
            (-4, "acc = acc + 4", 0),
            (10, "acc = 25 - acc", 15),
            (10, "acc = 3 - acc", -7),
            (10, "acc = -3 - acc", -13),
            (10, "acc = 0 - acc", -10),
            (0, "acc = 6 - acc", 6),
            (-10, "acc = -3 - acc", 7),
        ]
        for acc, line, expected in cases:
            with self.subTest(acc=acc, line=line):
                self.assertEqual(part1.solve(line, acc), expected)

    def test_integers_wider_than_a_machine_word(self) -> None:
        for bits in (31, 32, 63, 64, 200):
            power = 2**bits
            with self.subTest(bits=bits):
                self.assertEqual(part1.solve(f"acc = acc + {power}", power - 1), 2 * power - 1)
                self.assertEqual(part1.solve(f"acc = {-power} - acc", power), -2 * power)
                self.assertEqual(part1.solve(f"acc = acc + 1 if acc > {power}", power + 1), power + 2)
                self.assertEqual(part1.solve(f"acc = acc + 1 if acc > {power}", power), power)

    def test_consecutive_subtractions(self) -> None:
        self.assertEqual(part1.solve("acc = 100 - acc\nacc = 100 - acc", 37), 37)
        self.assertEqual(part1.solve("acc = 100 - acc\nacc = 30 - acc", 37), -33)  # 63, then -33
        self.assertEqual(part1.solve("acc = 100 - acc\nacc = 30 - acc\nacc = 1 - acc", 37), 34)


class ConditionTests(unittest.TestCase):
    def test_strict_comparisons_around_the_threshold(self) -> None:
        """Below, at and above each threshold, for both operations."""
        for threshold in (100, 0, -100):
            for comparison, holds in (("<", (True, False, False)), (">", (False, False, True))):
                for acc, runs in zip((threshold - 1, threshold, threshold + 1), holds):
                    with self.subTest(acc=acc, comparison=comparison, threshold=threshold):
                        condition = f" if acc {comparison} {threshold}"
                        self.assertEqual(part1.solve("acc = acc + 1000" + condition, acc), acc + 1000 if runs else acc)
                        self.assertEqual(part1.solve("acc = 1000 - acc" + condition, acc), 1000 - acc if runs else acc)

    def test_the_puzzles_repeated_instruction(self) -> None:
        line = "acc = acc + 10 if acc < 100\n"
        self.assertEqual(part1.solve(line * 2, 90), 100)
        self.assertEqual(part1.solve(line * 2, 89), 109)
        self.assertEqual(part1.solve(line * 50, 0), 100)

    def test_condition_uses_the_current_accumulator(self) -> None:
        self.assertEqual(part1.solve("acc = acc + 50\nacc = acc + 1 if acc > 40", 0), 51)
        self.assertEqual(part1.solve("acc = acc + 50\nacc = acc + 1 if acc < 40", 0), 50)

    def test_condition_is_decided_before_the_operation(self) -> None:
        self.assertEqual(part1.solve("acc = acc + 10 if acc < 5", 0), 10)  # 10 < 5 is false
        self.assertEqual(part1.solve("acc = acc + 10 if acc > 5", 0), 0)  # 10 > 5 is true
        self.assertEqual(part1.solve("acc = 3 - acc if acc > 5", 9), -6)  # -6 > 5 is false


class ProgramTests(unittest.TestCase):
    def test_empty_programs_leave_the_accumulator_unchanged(self) -> None:
        for text in ("", "\n", " \n\t\n\n"):
            with self.subTest(text=text):
                self.assertEqual(part1.solve(text), 2026)
                self.assertEqual(part1.solve(text, -5), -5)

    def test_single_instruction_from_the_default_start(self) -> None:
        self.assertEqual(part1.solve("acc = acc + 1"), 2027)

    def test_all_skipped_and_all_executed(self) -> None:
        self.assertEqual(part1.solve("acc = acc + 1 if acc < 2026\nacc = 1 - acc if acc > 2026\n" * 5), 2026)
        self.assertEqual(part1.solve("acc = acc + 2 if acc > 0\nacc = 10 - acc if acc < 10\nacc = acc + 5", 1), 12)  # 3, 7, 12

    def test_order_matters(self) -> None:
        self.assertEqual(part1.solve("acc = acc + 3\nacc = 10 - acc", 1), 6)
        self.assertEqual(part1.solve("acc = 10 - acc\nacc = acc + 3", 1), 12)

    def test_repeated_calls_are_independent(self) -> None:
        instructions = list(part1.parse_program(OFFICIAL_EXAMPLE.splitlines()))
        before = list(instructions)
        for _ in range(3):
            self.assertEqual(part1.execute_program(instructions), 3545)
            self.assertEqual(part1.execute_program(instructions[:1], 7), 55)
            self.assertEqual(part1.solve(OFFICIAL_EXAMPLE), 3545)
        self.assertEqual(instructions, before)

    def test_lists_tuples_generators_and_text_agree(self) -> None:
        lines = OFFICIAL_EXAMPLE.splitlines()
        instructions = list(part1.parse_program(lines))
        for source in (instructions, tuple(instructions), iter(instructions), part1.parse_program(line for line in lines)):
            with self.subTest(source=type(source).__name__):
                self.assertEqual(part1.execute_program(source), 3545)

    def test_streaming_takes_one_line_at_a_time(self) -> None:
        """Each line is requested only after the instruction before it has been executed."""
        events: list[str] = []

        def lines():
            for number in range(1, 4):
                events.append(f"read {number}")
                yield f"acc = acc + {number}"

        execute = part1.execute_instruction

        def recorded(acc, instruction):
            events.append(f"run {instruction.operand}")
            return execute(acc, instruction)

        with patch.object(part1, "execute_instruction", recorded):
            self.assertEqual(part1.execute_program(part1.parse_program(lines()), 0), 6)
        self.assertEqual(events, ["read 1", "run 1", "read 2", "run 2", "read 3", "run 3"])


class ParsingTests(unittest.TestCase):
    def test_all_six_forms(self) -> None:
        cases = {
            "acc = acc + 5": (False, 5, None, None),
            "acc = 5 - acc": (True, 5, None, None),
            "acc = acc + 5 if acc < 7": (False, 5, "<", 7),
            "acc = acc + 5 if acc > 7": (False, 5, ">", 7),
            "acc = 5 - acc if acc < 7": (True, 5, "<", 7),
            "acc = 5 - acc if acc > 7": (True, 5, ">", 7),
        }
        for line, expected in cases.items():
            with self.subTest(line):
                self.assertEqual(part1.parse_instruction(line), expected)

    def test_signed_integers(self) -> None:
        self.assertEqual(part1.parse_instruction("acc = acc + -12 if acc < -345"), (False, -12, "<", -345))
        self.assertEqual(part1.parse_instruction("acc = -12 - acc if acc > -345"), (True, -12, ">", -345))
        self.assertEqual(part1.parse_instruction("acc = -0 - acc if acc > 007"), (True, 0, ">", 7))

    def test_line_endings_blank_lines_and_surrounding_whitespace(self) -> None:
        for text in (
            "acc = acc + 1\nacc = 5 - acc",
            "acc = acc + 1\nacc = 5 - acc\n",
            "acc = acc + 1\r\nacc = 5 - acc\r\n",
            "\n  acc = acc + 1\t\n \n\nacc = 5 - acc  \n\n",
        ):
            with self.subTest(text=text):
                self.assertEqual(part1.solve(text, 0), 4)
                self.assertEqual(part1.execute_program(part1.parse_program(text.split("\n")), 0), 4)

    def test_invalid_instructions(self) -> None:
        cases = {
            "missing operand": ("acc = acc +", "acc = - acc", "acc = acc + if acc < 5", "acc =", "acc"),
            "invalid operation": ("acc = acc * 2", "acc = acc - 5", "acc = 5 + acc", "acc + 5", "acc += 5"),
            "invalid comparison": ("acc = acc + 1 if acc <= 5", "acc = acc + 1 if acc == 5", "acc = acc + 1 if acc 5"),
            "missing threshold": ("acc = acc + 1 if acc <", "acc = acc + 1 if acc", "acc = acc + 1 if"),
            "threshold first": ("acc = acc + 1 if 5 > acc",),
            "trailing content": ("acc = acc + 1 2", "acc = acc + 1;", "acc = 5 - acc # note", "acc = acc + 1 if acc < 5 !"),
            "leading content": ("x acc = acc + 1", "1 acc = 5 - acc"),
            "two conditions": ("acc = acc + 1 if acc < 5 if acc > 1", "acc = acc + 1 if acc < 5 and acc > 1"),
            "other register": ("b = acc + 1", "acc = b + 1", "acc = 1 - b", "acc = acc + 1 if b < 5", "ACC = ACC + 1"),
            "malformed integer": ("acc = acc + 1.5", "acc = acc + --1", "acc = acc + - 1", "acc = acc + +1", "acc = acc + 0x1F",
                                  "acc = acc + 1_000", "acc = acc + 1e3", "acc = acc + ١", "acc = acc + 1 if acc < x"),
            "expression": ("acc = acc + (1)", "acc = acc + 1 + 2", "acc = acc + acc", "acc = 5", "acc = __import__('os')"),
            "spacing": ("acc=acc+1", "acc  = acc + 1", "acc = acc +\t1", "acc = acc + 1if acc < 5"),
        }
        for reason, lines in cases.items():
            for line in lines:
                with self.subTest(reason, line=line):
                    with self.assertRaises(ValueError) as caught:
                        part1.parse_instruction(line)
                    self.assertEqual(str(caught.exception), f"invalid instruction {line!r}")

    def test_line_numbers_count_blank_lines(self) -> None:
        with self.assertRaises(ValueError) as caught:
            part1.solve("acc = acc + 1\n\n  acc = acc * 2 \nacc = oops\n")
        self.assertEqual(str(caught.exception), "line 3: invalid instruction 'acc = acc * 2'")

    def test_integer_beyond_pythons_conversion_limit(self) -> None:
        with self.assertRaisesRegex(ValueError, r"^line 2: .*limit"):
            part1.solve("acc = acc + 1\nacc = acc + " + "9" * 5_000)


class ReferenceComparisonTests(unittest.TestCase):
    def test_random_programs(self) -> None:
        generator = random.Random(RANDOM_SEED)
        instructions = executed = at_threshold = 0
        for _ in range(RANDOM_PROGRAMS):
            initial_acc = generator.choice((2026, 0, generator.randint(-10, 10), generator.randint(-(10**6), 10**6)))
            lines = random_program(generator, initial_acc)
            expected = reference_trace(lines, initial_acc)
            with self.subTest(initial_acc=initial_acc, lines=lines):
                self.assertEqual(solver_trace(lines, initial_acc), expected)
                self.assertEqual(part1.solve("\n".join(lines), initial_acc), (expected or [initial_acc])[-1])
            for line, acc in zip(lines, [initial_acc, *expected]):
                instructions += 1
                executed += reference_step(line, acc)[1]
                at_threshold += " if " in line and int(line.split()[8]) == acc
        self.assertGreater(instructions, 25_000)
        self.assertGreater(at_threshold, 4_000)
        self.assertGreater(executed, 10_000)
        self.assertGreater(instructions - executed, 10_000)

    def test_every_short_program(self) -> None:
        """Every prefix of a program here is also tested, so agreement on final values covers the intermediate ones."""
        for lines, longest, starts, expected_programs in (
            (alphabet((-1, 0, 1), (-1, 0, 1)), 2, range(-3, 4), 12_649),  # 7 starts x (1 + 42 + 42^2)
            (alphabet((-1, 1), (0,)), 4, range(-2, 3), 113_105),  # 5 starts x (1 + 12 + 12^2 + 12^3 + 12^4)
        ):
            programs = 0
            for length in range(longest + 1):
                for program in itertools.product(lines, repeat=length):
                    text = "\n".join(program)
                    for start in starts:
                        programs += 1
                        expected = reference_trace(program, start)[-1] if program else start
                        if part1.solve(text, start) != expected:
                            self.fail(f"{program} from {start}: expected {expected}, got {part1.solve(text, start)}")
            self.assertEqual(programs, expected_programs)


class MainTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.missing = self.directory / "missing.txt"

    def write(self, content: bytes, name: str = "program.txt") -> Path:
        path = self.directory / name
        path.write_bytes(content)
        return path

    def test_prints_only_the_answer(self) -> None:
        for content, answer in (
            (OFFICIAL_EXAMPLE.encode(), "3545\n"),
            (OFFICIAL_EXAMPLE.replace("\n", "\r\n").encode(), "3545\n"),
            (b"", "2026\n"),
        ):
            with self.subTest(content=content[:30]):
                path = self.write(content)
                self.assertEqual(run_main(str(path), default=self.missing), (0, answer, ""))  # explicit path
                self.assertEqual(run_main(default=path), (0, answer, ""))  # default path

    def test_text_and_files_are_split_into_lines_alike(self) -> None:
        """str.splitlines would also break a line at a form feed, for example, but reading a file does not."""
        for separator, accepted in (("\n", True), ("\r\n", True), ("\r", True), ("\f", False), ("\x85", False), ("\u2028", False)):
            with self.subTest(separator=separator):
                text = f"acc = acc + 1{separator}acc = acc + 2"
                result = run_main(str(self.write(text.encode())), default=self.missing)
                if accepted:
                    self.assertEqual((part1.solve(text), result), (2029, (0, "2029\n", "")))
                else:
                    message = f"line 1: invalid instruction {text!r}"
                    self.assertEqual(result, (1, "", f"Error: {message}\n"))
                    with self.assertRaises(ValueError) as caught:
                        part1.solve(text)
                    self.assertEqual(str(caught.exception), message)

    def test_an_explicit_path_is_used_instead_of_the_default(self) -> None:
        default, explicit = self.write(b"acc = acc + 1\n", "default.txt"), self.write(b"acc = acc + 2\n", "explicit.txt")
        self.assertEqual(run_main(str(explicit), default=default), (0, "2028\n", ""))

    def test_the_default_path_is_next_to_the_script(self) -> None:
        self.assertEqual(part1.INPUT_PATH, Path(part1.__file__).resolve().parent / "input.txt")

    def test_the_file_is_streamed(self) -> None:
        """Peak memory stays far below the size of the file, so neither its text nor its instructions are all kept."""
        path = self.write(b"acc = acc + 1 if acc > -5\n" * 20_000)
        tracemalloc.start()
        self.addCleanup(tracemalloc.stop)
        result = run_main(str(path), default=self.missing)
        _, peak = tracemalloc.get_traced_memory()
        self.assertEqual(result, (0, "22026\n", ""))
        self.assertLess(peak, path.stat().st_size / 4)

    def test_errors_go_to_stderr_with_exit_code_one(self) -> None:
        cases = {
            "invalid first line": (b"acc = oops\n", "Error: line 1: invalid instruction 'acc = oops'\n"),
            "invalid last line": (b"acc = acc + 1\r\n\r\nacc = acc + 1 if acc\r\n", "Error: line 3: invalid instruction 'acc = acc + 1 if acc'\n"),
            "not text": (b"\xff\xfe", "Error: 'utf-8' codec"),
            "answer too long to print": (b"acc = acc + " + b"9" * 4_300, "Error: Exceeds the limit"),
        }
        for name, (content, message) in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = run_main(str(self.write(content)), default=self.missing)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith(message), stderr)

    def test_missing_files(self) -> None:
        for arguments in ((str(self.missing),), ()):
            with self.subTest(arguments=arguments):
                exit_code, stdout, stderr = run_main(*arguments, default=self.missing)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith("Error: ") and "missing.txt" in stderr, stderr)

    def test_too_many_arguments(self) -> None:
        self.assertEqual(run_main("a", "b", default=self.missing), (1, "", "Usage: part1.py [input-file]\n"))


if __name__ == "__main__":
    unittest.main()
