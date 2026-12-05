"""Tests for Day 5, Part 1, using only the official example and synthetic data."""

import io
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from itertools import product
from pathlib import Path
from unittest.mock import patch

import part1

OFFICIAL_BUTTONS = "[9] [*9] [/2] [1->9] [oct] [bksp]"
OFFICIAL_REACHABLE = {
    0, 1, 2, 4, 5, 8, 9, 11, 13, 36, 40,
    49, 81, 89, 99, 119, 121, 143, 729, 819,
    891, 999,
}
OFFICIAL_COUNT = 22
OFFICIAL_SUM = 4268


def press(buttons: str, value: int) -> int:
    """Press the single button written in buttons, starting from value."""
    (operation,) = part1.parse_operations(buttons)
    return part1.apply_operation(operation, value)


def run_sequence(operations: tuple[part1.Operation, ...]) -> int:
    """Press the buttons in order, starting from 0."""
    value = 0
    for operation in operations:
        value = part1.apply_operation(operation, value)
    return value


def reachable_by_enumeration(operations: list[part1.Operation], max_presses: int = 3) -> set[int]:
    """Reference: run every ordered sequence of 0 to max_presses buttons."""
    return {
        run_sequence(sequence)
        for length in range(max_presses + 1)
        for sequence in product(operations, repeat=length)
    }


def synthetic_button_sets() -> list[str]:
    """Return reproducible button sets that between them use every operation type."""
    generator = random.Random(2026)

    def random_digits(max_length: int) -> str:
        return "".join(generator.choice("0123456789") for _ in range(generator.randint(1, max_length)))

    makers = [
        lambda: str(generator.randint(0, 999)),
        lambda: f"*{generator.randint(0, 30)}",
        lambda: f"/{generator.randint(1, 30)}",
        lambda: f"{random_digits(2)}->{random_digits(3)}",
        lambda: "oct",
        lambda: "bksp",
    ]
    button_sets = []
    for _ in range(200):
        labels = [generator.choice(makers)() for _ in range(generator.randint(1, 8))]
        button_sets.append(" ".join(f"[{label}]" for label in labels))
    return button_sets


class ExtractButtonLabelsTests(unittest.TestCase):
    def test_official_example(self) -> None:
        self.assertEqual(
            part1.extract_button_labels(OFFICIAL_BUTTONS),
            ["9", "*9", "/2", "1->9", "oct", "bksp"],
        )

    def test_any_whitespace_or_none_between_buttons(self) -> None:
        self.assertEqual(part1.extract_button_labels("\n [9]\t[*9][oct]\r\n"), ["9", "*9", "oct"])

    def test_malformed_input_is_an_error(self) -> None:
        cases = {
            "": "no buttons",
            " \n\t": "no buttons",
            "[9] *9]": "position 5: unexpected '\\*'",
            "[9] ]": "position 5: '\\]' has no matching",
            "[9] [*9": "never closed",
            "[9 [*9]": "position 4: '\\[' inside another bracket",
            "[9] []": "position 6: empty brackets",
            "buttons: [9]": "position 1: unexpected 'b'",
        }
        for text, message in cases.items():
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, message):
                    part1.extract_button_labels(text)


class ParseOperationsTests(unittest.TestCase):
    def test_every_operation_type(self) -> None:
        self.assertEqual(
            part1.parse_operations("[12] [*11] [/7] [01->50] [oct] [bksp]"),
            [
                part1.Operation(part1.APPEND, number=12),
                part1.Operation(part1.MULTIPLY, number=11),
                part1.Operation(part1.DIVIDE, number=7),
                part1.Operation(part1.REPLACE, pattern="01", replacement="50"),
                part1.Operation(part1.OCTAL),
                part1.Operation(part1.BACKSPACE),
            ],
        )

    def test_zero_operands_where_allowed(self) -> None:
        self.assertEqual(
            part1.parse_operations("[0] [*0] [0->0]"),
            [
                part1.Operation(part1.APPEND, number=0),
                part1.Operation(part1.MULTIPLY, number=0),
                part1.Operation(part1.REPLACE, pattern="0", replacement="0"),
            ],
        )

    def test_division_by_zero_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, r"^button 2 \[/0\]: division by zero$"):
            part1.parse_operations("[9] [/0]")

    def test_invalid_operations_are_errors(self) -> None:
        cases = {
            "x": "unsupported operation",
            "OCT": "unsupported operation",
            "-3": "unsupported operation",
            "+3": "unsupported operation",
            "1.5": "unsupported operation",
            " 9": "unsupported operation",
            "٣": "unsupported operation",
            "05": "leading zero",
            "*": "whole number",
            "*x": "whole number",
            "*-2": "whole number",
            "*07": "leading zero",
            "/": "whole number",
            "/2.5": "whole number",
            "1->": "digits on both sides",
            "->2": "digits on both sides",
            "1->2->3": "digits on both sides",
            "a->b": "digits on both sides",
        }
        for label, message in cases.items():
            with self.subTest(label=label):
                with self.assertRaisesRegex(ValueError, f"^button 1 .*{message}"):
                    part1.parse_operations(f"[{label}]")


class ApplyOperationTests(unittest.TestCase):
    def assert_presses(self, button: str, expected: dict[int, int]) -> None:
        for value, result in expected.items():
            with self.subTest(button=button, value=value):
                self.assertEqual(press(button, value), result)

    def test_append(self) -> None:
        self.assert_presses("[3]", {0: 3, 3: 33})
        self.assert_presses("[9]", {12: 129})

    def test_append_multi_digit_and_zero_operands(self) -> None:
        self.assert_presses("[345]", {0: 345, 12: 12345})
        self.assert_presses("[0]", {0: 0, 5: 50, 10: 100})

    def test_multiply(self) -> None:
        self.assert_presses("[*11]", {123: 1353, 0: 0})
        self.assert_presses("[*0]", {0: 0, 57: 0})
        self.assert_presses("[*1]", {0: 0, 57: 57})

    def test_floor_division(self) -> None:
        self.assert_presses("[/7]", {118: 16, 7: 1, 6: 0, 0: 0})
        self.assert_presses("[/2]", {9: 4, 1: 0})

    def test_floor_division_is_exact_for_large_values(self) -> None:
        large = 10**30 + 7
        self.assertEqual(press("[/3]", large), 333333333333333333333333333335)

    def test_replace(self) -> None:
        self.assert_presses("[1->8]", {101: 808, 1111: 8888})
        self.assert_presses("[0->8]", {0: 8, 100: 188})

    def test_replace_without_a_match_leaves_the_value(self) -> None:
        self.assert_presses("[9->1]", {123: 123, 0: 0})

    def test_replace_drops_leading_zeros(self) -> None:
        self.assert_presses("[1->0]", {102: 2, 10: 0, 111: 0})
        self.assert_presses("[1->05]", {1: 5, 21: 205})

    def test_replace_with_multi_digit_operands(self) -> None:
        # Matches are found left to right and do not overlap.
        self.assert_presses("[11->2]", {1111: 22, 111: 21})
        self.assert_presses("[1->34]", {121: 34234})
        self.assert_presses("[01->5]", {101: 15, 1001: 105})

    def test_octal(self) -> None:
        self.assert_presses("[oct]", {123: 173, 173: 255, 0: 0, 7: 7, 8: 10, 9: 11})

    def test_repeated_octal(self) -> None:
        value = 8
        for expected in (10, 12, 14, 16):
            value = press("[oct]", value)
            self.assertEqual(value, expected)

    def test_backspace(self) -> None:
        self.assert_presses("[bksp]", {26: 2, 2: 0, 0: 0, 1234: 123, 10: 1})


class ReachableValuesTests(unittest.TestCase):
    def reachable(self, buttons: str, max_presses: int = 3) -> set[int]:
        return part1.reachable_values(part1.parse_operations(buttons), max_presses)

    def test_official_reachable_set(self) -> None:
        self.assertEqual(self.reachable(OFFICIAL_BUTTONS), OFFICIAL_REACHABLE)

    def test_official_count(self) -> None:
        self.assertEqual(len(self.reachable(OFFICIAL_BUTTONS)), OFFICIAL_COUNT)

    def test_official_sum(self) -> None:
        operations = part1.parse_operations(OFFICIAL_BUTTONS)
        self.assertEqual(part1.sum_reachable_values(operations), OFFICIAL_SUM)

    def test_zero_presses(self) -> None:
        self.assertEqual(self.reachable(OFFICIAL_BUTTONS, 0), {0})

    def test_single_presses(self) -> None:
        self.assertEqual(self.reachable(OFFICIAL_BUTTONS, 1), {0, 9})
        self.assertEqual(self.reachable("[4] [7]", 1), {0, 4, 7})

    def test_ordered_pairs_and_triples(self) -> None:
        self.assertEqual(self.reachable("[4] [7]", 2), {0, 4, 7, 44, 47, 74, 77})
        self.assertEqual(len(self.reachable("[4] [7]", 3)), 1 + 2 + 4 + 8)

    def test_repeated_presses_of_one_button(self) -> None:
        self.assertEqual(self.reachable("[3]"), {0, 3, 33, 333})

    def test_values_reachable_only_at_an_earlier_depth_are_kept(self) -> None:
        # 3 and 33 are reached only after one and two presses.
        self.assertIn(3, self.reachable("[3]"))
        self.assertIn(33, self.reachable("[3]"))

    def test_different_orders_give_different_results(self) -> None:
        append_two, multiply_three = part1.parse_operations("[2] [*3]")
        self.assertEqual(run_sequence((append_two, multiply_three)), 6)
        self.assertEqual(run_sequence((multiply_three, append_two)), 2)
        self.assertEqual(self.reachable("[2] [*3]", 2), {0, 2, 6, 22})

    def test_several_sequences_reaching_one_value_count_once(self) -> None:
        # 259 sequences produce only 22 distinct values.
        operations = part1.parse_operations(OFFICIAL_BUTTONS)
        sequence_count = sum(len(operations) ** length for length in range(4))
        self.assertEqual(sequence_count, 259)
        self.assertEqual(len(part1.reachable_values(operations)), OFFICIAL_COUNT)

    def test_sum_counts_each_value_once(self) -> None:
        # 0 and 5 are reached by several sequences but add to the sum once.
        operations = part1.parse_operations("[5] [bksp]")
        self.assertEqual(part1.sum_reachable_values(operations), 0 + 5 + 55 + 555)

    def test_self_loops_and_revisited_states(self) -> None:
        self.assertEqual(self.reachable("[*1] [oct] [bksp]"), {0})
        self.assertEqual(self.reachable("[5] [bksp]"), {0, 5, 55, 555})

    def test_three_press_limit(self) -> None:
        self.assertEqual(max(self.reachable("[1]")), 111)
        self.assertEqual(self.reachable("[1]", 4), {0, 1, 11, 111, 1111})

    def test_duplicate_buttons_change_nothing(self) -> None:
        self.assertEqual(
            self.reachable("[9] [9] [*9] [*9] [oct]"), self.reachable("[9] [*9] [oct]")
        )


class ReferenceComparisonTests(unittest.TestCase):
    def assert_matches_reference(self, buttons: str) -> None:
        operations = part1.parse_operations(buttons)
        expected = reachable_by_enumeration(operations)
        with self.subTest(buttons=buttons):
            self.assertEqual(part1.reachable_values(operations), expected)
            self.assertEqual(part1.sum_reachable_values(operations), sum(expected))

    def test_official_example(self) -> None:
        self.assert_matches_reference(OFFICIAL_BUTTONS)
        operations = part1.parse_operations(OFFICIAL_BUTTONS)
        self.assertEqual(reachable_by_enumeration(operations), OFFICIAL_REACHABLE)

    def test_every_depth_limit_on_the_official_example(self) -> None:
        operations = part1.parse_operations(OFFICIAL_BUTTONS)
        for max_presses in range(5):
            with self.subTest(max_presses=max_presses):
                self.assertEqual(
                    part1.reachable_values(operations, max_presses),
                    reachable_by_enumeration(operations, max_presses),
                )

    def test_seeded_button_sets(self) -> None:
        button_sets = synthetic_button_sets()
        used_kinds = {
            operation.kind for buttons in button_sets for operation in part1.parse_operations(buttons)
        }
        self.assertEqual(
            used_kinds,
            {part1.APPEND, part1.MULTIPLY, part1.DIVIDE, part1.REPLACE, part1.OCTAL, part1.BACKSPACE},
        )
        for buttons in button_sets:
            self.assert_matches_reference(buttons)


class MainTests(unittest.TestCase):
    def run_main(self, input_text: str | None) -> tuple[int, str, str]:
        """Run main() against a temporary input file, or a missing one if None."""
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "input.txt"
            if input_text is not None:
                input_path.write_text(input_text, encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with (
                patch.object(part1, "INPUT_PATH", input_path),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                exit_code = part1.main()
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def test_prints_the_sum(self) -> None:
        self.assertEqual(self.run_main(OFFICIAL_BUTTONS + "\n"), (0, f"{OFFICIAL_SUM}\n", ""))

    def test_reports_failures_on_stderr_with_exit_code_one(self) -> None:
        cases = {
            "missing file": None,
            "empty file": "",
            "unclosed bracket": "[9] [*9\n",
            "unsupported operation": "[9] [sqrt]\n",
            "division by zero": "[/0]\n",
        }
        for name, input_text in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = self.run_main(input_text)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith("Error: "))


if __name__ == "__main__":
    unittest.main()
