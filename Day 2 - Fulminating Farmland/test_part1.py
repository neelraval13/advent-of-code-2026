"""Tests for Day 2, Part 1, using only example and synthetic data."""

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import part1

EXAMPLES = {"obbvb": 16, "roygbv": 11, "vbgyor": 30, "vvvvvv": 35}


class ParseInstructionsTests(unittest.TestCase):
    def test_splits_the_program_into_single_colours(self) -> None:
        self.assertEqual(part1.parse_instructions("obbvb"), ["o", "b", "b", "v", "b"])

    def test_ignores_surrounding_whitespace(self) -> None:
        self.assertEqual(part1.parse_instructions("\n  roy \r\n\n"), ["r", "o", "y"])

    def test_empty_program_is_an_error(self) -> None:
        for text in ("", "  \n\t\n"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "no instructions"):
                    part1.parse_instructions(text)

    def test_invalid_instruction_is_reported_with_its_number(self) -> None:
        for invalid in ("x", "R", "1", "-", " ", "\n"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError) as caught:
                    part1.parse_instructions(f"\nro{invalid}y\n")
                message = str(caught.exception)
                self.assertTrue(message.startswith("instruction 3: "), message)
                self.assertTrue(message.endswith(f"got {invalid!r}"), message)


class SimulateTests(unittest.TestCase):
    def assert_distances(self, expected: dict[str, int]) -> None:
        for program, distance in expected.items():
            with self.subTest(program=program):
                self.assertEqual(part1.simulate(list(program)), distance)

    def test_examples(self) -> None:
        self.assert_distances(EXAMPLES)

    def test_single_instructions(self) -> None:
        self.assert_distances({"o": 1, "y": 2, "g": 3, "b": 4, "v": 5})

    def test_requesting_the_starting_colour_takes_a_full_lap(self) -> None:
        self.assert_distances({"r": 6, "rr": 12})

    def test_each_repeated_colour_takes_a_full_lap(self) -> None:
        self.assert_distances({"oo": 1 + 6, "ggg": 3 + 6 + 6})

    def test_wraps_around_past_the_last_waypoint(self) -> None:
        self.assert_distances({"vr": 5 + 1, "vo": 5 + 2, "bg": 4 + 5})

    def test_no_instructions_means_no_movement(self) -> None:
        self.assertEqual(part1.simulate([]), 0)

    def test_does_not_modify_the_instructions(self) -> None:
        instructions = ["o", "b"]
        part1.simulate(instructions)
        self.assertEqual(instructions, ["o", "b"])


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

    def test_prints_the_result(self) -> None:
        self.assertEqual(self.run_main("obbvb\n"), (0, "16\n", ""))

    def test_reports_failures_on_stderr_with_exit_code_one(self) -> None:
        cases = {"missing file": None, "invalid instruction": "rox\n", "empty file": ""}
        for name, input_text in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = self.run_main(input_text)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith("Error: "))


if __name__ == "__main__":
    unittest.main()
