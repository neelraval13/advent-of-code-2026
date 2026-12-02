"""Tests for Day 1, Part 1."""

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import part1

EXAMPLE_FREQUENCIES = {57: 6, 43: 5, 76: 4, 78: 3, 45: 2, 55: 1}
EXAMPLE_RESULT = 186276


def interleaved_ids(frequencies: dict[int, int]) -> list[int]:
    """Expand frequencies into a list in which equal IDs are not all adjacent."""
    rounds = range(max(frequencies.values()))
    return [id_ for n in rounds for id_, count in frequencies.items() if n < count]


class ParseIdsTests(unittest.TestCase):
    def test_parses_one_id_per_line(self) -> None:
        self.assertEqual(part1.parse_ids("57\n43\n57\n"), [57, 43, 57])

    def test_ignores_blank_lines_and_surrounding_whitespace(self) -> None:
        self.assertEqual(part1.parse_ids("\n 57 \n\n   \n43\r\n\n"), [57, 43])

    def test_empty_text_gives_no_ids(self) -> None:
        self.assertEqual(part1.parse_ids(""), [])

    def test_invalid_line_is_reported_with_its_line_number(self) -> None:
        for bad_value in ("abc", "4.5", "12 34"):
            with self.subTest(bad_value=bad_value):
                with self.assertRaisesRegex(ValueError, f"line 3: .*'{bad_value}'"):
                    part1.parse_ids(f"57\n\n{bad_value}\n")


class CountFrequenciesTests(unittest.TestCase):
    def test_counts_ids_that_are_not_adjacent_in_the_input(self) -> None:
        self.assertEqual(part1.count_frequencies([3, 1, 3, 2, 1, 3]), {1: 2, 2: 1, 3: 3})

    def test_matches_example_frequencies(self) -> None:
        ids = interleaved_ids(EXAMPLE_FREQUENCIES)
        self.assertEqual(part1.count_frequencies(ids), EXAMPLE_FREQUENCIES)

    def test_does_not_modify_the_input_list(self) -> None:
        ids = [3, 1, 2]
        part1.count_frequencies(ids)
        self.assertEqual(ids, [3, 1, 2])


class SelectTopIdsTests(unittest.TestCase):
    def test_orders_by_frequency_rather_than_by_id(self) -> None:
        self.assertEqual(part1.select_top_ids({99: 1, 5: 4, 7: 2, 6: 3}), [5, 6, 7])

    def test_fewer_than_three_unique_ids_is_an_error(self) -> None:
        for frequencies in ({}, {1: 5}, {1: 5, 2: 3}):
            with self.subTest(frequencies=frequencies):
                with self.assertRaisesRegex(ValueError, f"found {len(frequencies)}"):
                    part1.select_top_ids(frequencies)

    def test_tie_at_third_place_boundary_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, r"ambiguous.*\[3, 4\]"):
            part1.select_top_ids({1: 5, 2: 4, 3: 2, 4: 2, 5: 1})

    def test_tie_spanning_second_to_fourth_place_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, r"ambiguous.*\[2, 3, 4\]"):
            part1.select_top_ids({1: 5, 2: 2, 3: 2, 4: 2})

    def test_tie_within_the_top_three_is_allowed(self) -> None:
        self.assertCountEqual(part1.select_top_ids({1: 4, 2: 4, 3: 4, 4: 1}), [1, 2, 3])

    def test_tie_below_the_top_three_is_allowed(self) -> None:
        self.assertEqual(part1.select_top_ids({1: 5, 2: 4, 3: 3, 4: 1, 5: 1}), [1, 2, 3])


class SolveTests(unittest.TestCase):
    def test_example(self) -> None:
        self.assertEqual(part1.solve(interleaved_ids(EXAMPLE_FREQUENCIES)), EXAMPLE_RESULT)

    def test_exactly_three_unique_ids(self) -> None:
        self.assertEqual(part1.solve([2, 3, 5]), 30)


class MainTests(unittest.TestCase):
    def run_main(self, input_text: str | None) -> tuple[int, str, str]:
        """Run main() against a temporary input file, or a missing one if None."""
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "input-part1.txt"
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
