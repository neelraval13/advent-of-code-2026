"""Tests for Day 1, Part 2.

Parsing and frequency counting are shared with Part 1 and tested in test_part1.py.
"""

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import part1
import part2
from test_part1 import EXAMPLE_FREQUENCIES, interleaved_ids

EXAMPLE_RESULT = 193050


class SelectBottomIdsTests(unittest.TestCase):
    def test_returns_the_end_of_the_descending_frequency_order(self) -> None:
        self.assertEqual(part2.select_bottom_ids({1: 2, 9: 4, 5: 1, 7: 3}), [7, 1, 5])

    def test_matches_example_selection(self) -> None:
        self.assertEqual(part2.select_bottom_ids(EXAMPLE_FREQUENCIES), [78, 45, 55])

    def test_fewer_than_three_unique_ids_is_an_error(self) -> None:
        for frequencies in ({}, {1: 5}, {1: 5, 2: 3}):
            with self.subTest(frequencies=frequencies):
                with self.assertRaisesRegex(ValueError, f"found {len(frequencies)}"):
                    part2.select_bottom_ids(frequencies)

    def test_tie_at_selection_boundary_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, r"ambiguous.*\[2, 3\]"):
            part2.select_bottom_ids({1: 5, 2: 4, 3: 4, 4: 2, 5: 1})

    def test_tie_spanning_the_boundary_and_the_last_places_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, r"ambiguous.*\[2, 3, 4, 5\]"):
            part2.select_bottom_ids({1: 5, 2: 1, 3: 1, 4: 1, 5: 1})

    def test_tie_within_the_bottom_three_is_allowed(self) -> None:
        self.assertCountEqual(
            part2.select_bottom_ids({1: 4, 2: 1, 3: 1, 4: 1}), [2, 3, 4]
        )

    def test_tie_above_the_bottom_three_is_allowed(self) -> None:
        self.assertEqual(
            part2.select_bottom_ids({1: 5, 2: 5, 3: 3, 4: 2, 5: 1}), [3, 4, 5]
        )


class SolveTests(unittest.TestCase):
    def test_example(self) -> None:
        self.assertEqual(part2.solve(interleaved_ids(EXAMPLE_FREQUENCIES)), EXAMPLE_RESULT)

    def test_exactly_three_unique_ids_gives_the_same_result_as_part1(self) -> None:
        ids = [2, 3, 5, 5]
        self.assertEqual(part2.solve(ids), 30)
        self.assertEqual(part2.solve(ids), part1.solve(ids))


class MainTests(unittest.TestCase):
    def run_main(self, input_text: str | None) -> tuple[int, str, str]:
        """Run main() against a temporary input file, or a missing one if None."""
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "input-part1.txt"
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

    def test_uses_the_same_input_file_as_part1(self) -> None:
        self.assertEqual(part2.INPUT_PATH, part1.INPUT_PATH)

    def test_prints_the_result(self) -> None:
        text = "\n".join(map(str, interleaved_ids(EXAMPLE_FREQUENCIES)))
        self.assertEqual(self.run_main(text), (0, f"{EXAMPLE_RESULT}\n", ""))

    def test_reports_failures_on_stderr_with_exit_code_one(self) -> None:
        cases = {"missing file": None, "invalid line": "1\nx\n", "empty file": ""}
        for name, input_text in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = self.run_main(input_text)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith("Error: "))


if __name__ == "__main__":
    unittest.main()
