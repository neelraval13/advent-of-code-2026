"""Tests for Day 5, Part 2, using only the official example and synthetic data.

Button parsing and semantics are shared with Part 1 and tested in test_part1.py.
"""

import io
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import part1
import part2

OFFICIAL_BUTTONS = "[9] [*9] [/2] [1->9] [oct] [bksp]"
OFFICIAL_SUM = 35332647
ALL_DIGITS = "[0] [1] [2] [3] [4] [5] [6] [7] [8] [9]"


def reachable_by_fixed_point(operations: list[part1.Operation]) -> set[int]:
    """Reference: grow the reachable set until a full pass adds nothing new.

    Each pass presses every button from every value found so far. A press
    that would overflow the display leaves the value unchanged.
    """
    reachable = {0}
    while True:
        results = set()
        for value in reachable:
            for operation in operations:
                result = part1.apply_operation(operation, value)
                results.add(result if result <= 9999 else value)
        if results <= reachable:
            return reachable
        reachable |= results


def synthetic_button_sets() -> list[str]:
    """Return reproducible button sets that between them use every operation type."""
    generator = random.Random(2026)

    def random_digits(max_length: int) -> str:
        return "".join(generator.choice("0123456789") for _ in range(generator.randint(1, max_length)))

    makers = [
        lambda: str(generator.randint(0, 99)),
        lambda: f"*{generator.randint(0, 12)}",
        lambda: f"/{generator.randint(1, 12)}",
        lambda: f"{random_digits(2)}->{random_digits(2)}",
        lambda: "oct",
        lambda: "bksp",
    ]
    button_sets = []
    for _ in range(60):
        labels = [generator.choice(makers)() for _ in range(generator.randint(1, 6))]
        button_sets.append(" ".join(f"[{label}]" for label in labels))
    return button_sets


def reachable(buttons: str) -> set[int]:
    return part2.reachable_values(part2.parse_operations(buttons))


class CountingPresses:
    """Wraps apply_operation to count how many presses the search evaluates.

    A correct search presses each button at most once per display value, so
    going past 10,000 presses per button means it is not terminating.
    """

    def __init__(self, button_count: int) -> None:
        self.count = 0
        self.limit = 10_000 * button_count

    def __call__(self, operation: part1.Operation, value: int) -> int:
        self.count += 1
        if self.count > self.limit:
            raise AssertionError("more presses than the display has values times buttons")
        return part1.apply_operation(operation, value)


class OfficialExampleTests(unittest.TestCase):
    def test_sum(self) -> None:
        operations = part2.parse_operations(OFFICIAL_BUTTONS)
        self.assertEqual(part2.sum_reachable_values(operations), OFFICIAL_SUM)

    def test_includes_values_needing_more_than_three_presses(self) -> None:
        values = reachable(OFFICIAL_BUTTONS)
        part1_values = part1.reachable_values(part1.parse_operations(OFFICIAL_BUTTONS))
        # 9999 needs four presses of [9], so Part 1 cannot reach it.
        self.assertIn(9999, values)
        self.assertNotIn(9999, part1_values)
        # Here no Part 1 sequence passes through more than four digits.
        self.assertLessEqual(part1_values, values)

    def test_every_value_fits_on_the_display(self) -> None:
        self.assertTrue(all(0 <= value <= 9999 for value in reachable(OFFICIAL_BUTTONS)))


class SyntheticCaseTests(unittest.TestCase):
    def assert_reachable(self, buttons: str, expected: set[int], expected_sum: int) -> None:
        operations = part2.parse_operations(buttons)
        self.assertEqual(part2.reachable_values(operations), expected)
        self.assertEqual(part2.sum_reachable_values(operations), expected_sum)

    def test_append_only(self) -> None:
        self.assert_reachable("[9]", {0, 9, 99, 999, 9999}, 11106)

    def test_cyclic(self) -> None:
        self.assert_reachable("[9] [bksp]", {0, 9, 99, 999, 9999}, 11106)

    def test_self_loops_only(self) -> None:
        self.assert_reachable("[*1] [oct] [bksp]", {0}, 0)

    def test_complete_state_space(self) -> None:
        self.assert_reachable(ALL_DIGITS, set(range(10_000)), 49_995_000)

    def test_complete_state_space_is_discovered_by_pressing_buttons(self) -> None:
        # Every one of the 10,000 values is expanded once with all 10 buttons.
        counter = CountingPresses(10)
        with patch.object(part2, "apply_operation", counter):
            values = reachable(ALL_DIGITS)
        self.assertEqual(len(values), 10_000)
        self.assertEqual(counter.count, 10_000 * 10)


class TraversalTests(unittest.TestCase):
    def test_starting_value_is_included(self) -> None:
        self.assertIn(0, reachable("[5]"))
        self.assertEqual(reachable("[*3]"), {0})

    def test_each_value_is_expanded_exactly_once(self) -> None:
        # Global deduplication: the search presses every button once per value.
        for buttons in (OFFICIAL_BUTTONS, "[9] [bksp]", "[1] [1] [*1] [bksp]"):
            with self.subTest(buttons=buttons):
                button_count = len(part2.parse_operations(buttons))
                counter = CountingPresses(button_count)
                with patch.object(part2, "apply_operation", counter):
                    values = reachable(buttons)
                self.assertEqual(counter.count, len(values) * button_count)

    def test_duplicate_buttons_change_nothing(self) -> None:
        self.assertEqual(reachable("[9] [9] [*9] [bksp] [bksp]"), reachable("[9] [*9] [bksp]"))

    def test_several_sequences_reaching_one_value_count_once(self) -> None:
        # 5 is reached by [5] from 0, by [*1] from 5 and by [bksp] from 55,
        # but adds 5 to the sum only once.
        operations = part2.parse_operations("[5] [*1] [bksp]")
        self.assertEqual(part2.reachable_values(operations), {0, 5, 55, 555, 5555})
        self.assertEqual(part2.sum_reachable_values(operations), 0 + 5 + 55 + 555 + 5555)


class DisplayLimitTests(unittest.TestCase):
    def test_9999_is_a_valid_value(self) -> None:
        self.assertIn(9999, reachable("[9]"))
        self.assertEqual(reachable("[9999]"), {0, 9999})

    def test_10000_is_rejected(self) -> None:
        self.assertEqual(reachable("[5000] [*2]"), {0, 5000})
        self.assertEqual(reachable("[1000] [*10]"), {0, 1000})

    def test_overflow_from_append(self) -> None:
        self.assertEqual(reachable("[12345]"), {0})
        self.assertEqual(reachable("[123]"), {0, 123})

    def test_overflow_from_multiplication(self) -> None:
        # 7 * 1428 is 9996, which fits; 7 * 1429 is 10003, which does not.
        self.assertEqual(reachable("[7] [*1428]"), {0, 7, 77, 777, 7777, 9996})
        self.assertEqual(reachable("[7] [*1429]"), {0, 7, 77, 777, 7777})

    def test_overflow_from_replacement(self) -> None:
        self.assertEqual(reachable("[1234] [4->56]"), {0, 1234})

    def test_overflow_from_octal(self) -> None:
        # 4095 is 7777 in octal, 4096 is 10000, and 7777 is 17141.
        self.assertEqual(reachable("[4096] [oct]"), {0, 4096})
        self.assertEqual(reachable("[4095] [oct]"), {0, 4095, 7777})

    def test_other_buttons_still_pressed_after_an_overflow(self) -> None:
        # The overflowing buttons come first, so a search that gave up on a
        # value after its first overflow would miss 4096 and 819.
        values = reachable("[*2] [8192] [/2] [bksp]")
        self.assertIn(8192, values)
        self.assertIn(4096, values)
        self.assertIn(819, values)
        self.assertNotIn(16384, values)

    def test_overflowed_values_are_never_intermediate_steps(self) -> None:
        # 12356 / 10 would be 1235, and 99999 with a backspace would be 9999,
        # but neither overflowed value may be shown first.
        self.assertEqual(reachable("[1234] [4->56] [/10]"), {0, 1, 12, 123, 1234})
        self.assertEqual(reachable("[99999] [bksp]"), {0})
        # 9999 * 10 / 100 would be 999, which no valid sequence reaches.
        self.assertNotIn(999, reachable("[9999] [*10] [/100]"))

    def test_limit_applies_only_to_part2(self) -> None:
        part1_values = part1.reachable_values(part1.parse_operations("[99999]"))
        self.assertEqual(part1_values, {0, 99999, 9999999999, 999999999999999})


class ReferenceComparisonTests(unittest.TestCase):
    def assert_matches_reference(self, buttons: str) -> None:
        operations = part2.parse_operations(buttons)
        expected = reachable_by_fixed_point(operations)
        with self.subTest(buttons=buttons):
            self.assertEqual(part2.reachable_values(operations), expected)
            self.assertEqual(part2.sum_reachable_values(operations), sum(expected))

    def test_official_example(self) -> None:
        self.assert_matches_reference(OFFICIAL_BUTTONS)
        self.assertEqual(
            sum(reachable_by_fixed_point(part1.parse_operations(OFFICIAL_BUTTONS))), OFFICIAL_SUM
        )

    def test_synthetic_cases(self) -> None:
        for buttons in (
            "[9]",
            "[9] [bksp]",
            "[*1] [oct] [bksp]",
            ALL_DIGITS,
            "[1234] [4->56] [/10]",
            "[*2] [8192] [/2] [bksp]",
            "[4095] [oct]",
        ):
            self.assert_matches_reference(buttons)

    def test_seeded_button_sets(self) -> None:
        button_sets = synthetic_button_sets()
        used_kinds = {
            operation.kind for buttons in button_sets for operation in part2.parse_operations(buttons)
        }
        self.assertEqual(
            used_kinds,
            {part1.APPEND, part1.MULTIPLY, part1.DIVIDE, part1.REPLACE, part1.OCTAL, part1.BACKSPACE},
        )
        for buttons in button_sets:
            self.assert_matches_reference(buttons)


class SharedCodeTests(unittest.TestCase):
    def test_reuses_part1_input_path_parsing_and_semantics(self) -> None:
        self.assertEqual(part2.INPUT_PATH, part1.INPUT_PATH)
        self.assertIs(part2.parse_operations, part1.parse_operations)
        self.assertIs(part2.apply_operation, part1.apply_operation)


class MainTests(unittest.TestCase):
    def run_main(self, input_text: str | None) -> tuple[int, str, str]:
        """Run main() against a temporary input file, or a missing one if None."""
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "input.txt"
            if input_text is not None:
                input_path.write_text(input_text, encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with (
                patch.object(part2, "INPUT_PATH", input_path),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                exit_code = part2.main()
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
