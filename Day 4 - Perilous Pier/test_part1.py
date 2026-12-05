"""Tests for Day 4, Part 1, using only official examples and synthetic data."""

import io
import random
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from itertools import combinations, product
from pathlib import Path
from unittest.mock import patch

import part1

OFFICIAL_EXAMPLES = {
    "rgbrgbrgbr": 3,
    "?rv": 2,
    "o??v???y": 5,
    "??bg?v??": 4,
    "??b?????": 1,
    "???": 1,
}
OFFICIAL_TOTAL = 16

REVIEW_CASES = {"r?b": 3, "r?r": 1, "rrrgggbbb": 9}


def minimum_by_distances(barcode: str) -> int:
    """Reference minimum, based on distances between differing known colours.

    Two known characters fall in the same pattern slot exactly when the
    distance between them is a multiple of the pattern length, so a length is
    rejected if any two different colours are a multiple of it apart.
    """
    known = [(index, character) for index, character in enumerate(barcode) if character != "?"]
    for pattern_length in range(1, len(barcode) + 1):
        if not any(
            (second_index - first_index) % pattern_length == 0
            for (first_index, first_colour), (second_index, second_colour) in combinations(known, 2)
            if first_colour != second_colour
        ):
            return pattern_length
    raise AssertionError("the barcode length itself is always valid")


def exhaustive_barcodes() -> list[str]:
    """Return every barcode of length 1 to 6 over the reduced alphabet r, b, ?."""
    return ["".join(characters) for length in range(1, 7) for characters in product("rb?", repeat=length)]


def seeded_barcodes() -> list[str]:
    """Return reproducible barcodes using all six colours.

    Most repeat a random pattern, possibly truncated, with some characters
    hidden and a few changed. The rest are random characters.
    """
    generator = random.Random(2026)
    barcodes = []
    for _ in range(400):
        length = generator.randint(1, 40)
        if generator.random() < 0.8:
            pattern = [generator.choice(part1.COLOURS) for _ in range(generator.randint(1, 10))]
            characters = [pattern[index % len(pattern)] for index in range(length)]
        else:
            characters = [generator.choice(part1.COLOURS) for _ in range(length)]
        hidden_share, changed_share = generator.random(), generator.choice((0, 0, 0.05))
        for index in range(length):
            if generator.random() < changed_share:
                characters[index] = generator.choice(part1.COLOURS)
            if generator.random() < hidden_share:
                characters[index] = "?"
        barcodes.append("".join(characters))
    return barcodes


class ParseBarcodesTests(unittest.TestCase):
    def test_parses_one_barcode_per_line(self) -> None:
        self.assertEqual(part1.parse_barcodes("rgb\n?rv\n???\n"), ["rgb", "?rv", "???"])

    def test_ignores_surrounding_whitespace(self) -> None:
        self.assertEqual(part1.parse_barcodes("\n\n  rgb \r\n\t?rv\r\n\n"), ["rgb", "?rv"])

    def test_empty_input_is_an_error(self) -> None:
        for text in ("", " \n\t\n"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "no barcodes"):
                    part1.parse_barcodes(text)

    def test_blank_line_between_barcodes_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "^barcode 2 is empty$"):
            part1.parse_barcodes("rgb\n\n?rv\n")

    def test_invalid_character_is_reported_with_its_position(self) -> None:
        for invalid in ("x", "R", "1", "*", " ", "!"):
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(
                    ValueError, f"^barcode 2, position 3: .*got {re.escape(repr(invalid))}$"
                ):
                    part1.parse_barcodes(f"rgb\n?r{invalid}v\n")


class CollectKnownPositionsTests(unittest.TestCase):
    def test_keeps_original_indices(self) -> None:
        self.assertEqual(
            part1.collect_known_positions("o??v???y"), [(0, "o"), (3, "v"), (7, "y")]
        )

    def test_unknown_at_the_beginning_middle_and_end(self) -> None:
        self.assertEqual(part1.collect_known_positions("?r?b?"), [(1, "r"), (3, "b")])

    def test_fully_illegible_barcode_has_no_known_positions(self) -> None:
        self.assertEqual(part1.collect_known_positions("????"), [])

    def test_barcode_without_unknowns_keeps_every_character(self) -> None:
        self.assertEqual(part1.collect_known_positions("rgb"), [(0, "r"), (1, "g"), (2, "b")])


class IsValidPatternLengthTests(unittest.TestCase):
    def assert_validity(self, barcode: str, expected: dict[int, bool]) -> None:
        known_positions = part1.collect_known_positions(barcode)
        for pattern_length, valid in expected.items():
            with self.subTest(barcode=barcode, pattern_length=pattern_length):
                self.assertIs(part1.is_valid_pattern_length(known_positions, pattern_length), valid)

    def test_validity_is_not_monotonic(self) -> None:
        self.assert_validity("rbrb", {1: False, 2: True, 3: False, 4: True})

    def test_conflict_between_non_adjacent_characters(self) -> None:
        # r and b are three apart, so they share a slot when the length is 3.
        self.assert_validity("r??b", {2: True, 3: False})

    def test_same_colour_may_fill_several_slots(self) -> None:
        self.assert_validity("rrbrrb", {1: False, 2: False, 3: True})

    def test_no_known_characters_allows_every_length(self) -> None:
        self.assert_validity("????", {1: True, 2: True, 3: True, 4: True})

    def test_length_need_not_divide_the_barcode_length(self) -> None:
        self.assert_validity("robro", {3: True})


class MinimumPatternLengthTests(unittest.TestCase):
    def assert_minimums(self, expected: dict[str, int]) -> None:
        for barcode, minimum in expected.items():
            with self.subTest(barcode=barcode):
                self.assertEqual(part1.minimum_pattern_length(barcode), minimum)
                self.assertEqual(minimum_by_distances(barcode), minimum)

    def test_official_examples(self) -> None:
        self.assert_minimums(OFFICIAL_EXAMPLES)

    def test_technical_review_cases(self) -> None:
        self.assert_minimums(REVIEW_CASES)

    def test_single_characters(self) -> None:
        self.assert_minimums({"g": 1, "?": 1})

    def test_fully_illegible_barcodes(self) -> None:
        self.assert_minimums({"??": 1, "??????????": 1})

    def test_only_one_known_colour(self) -> None:
        self.assert_minimums({"?r??r?": 1, "bbbb": 1, "??v": 1})

    def test_no_shorter_pattern(self) -> None:
        self.assert_minimums({"rb": 2, "roygbv": 6, "rrrrrb": 6})

    def test_repeating_patterns_without_unknowns(self) -> None:
        self.assert_minimums({"roygroygroyg": 4, "gvgvgv": 2})

    def test_repeating_patterns_with_unknowns(self) -> None:
        self.assert_minimums({"r?y?r?y?": 4, "?bo?ob": 2, "?o?b?o?b": 4, "gy?gy?g?": 3})

    def test_pattern_length_need_not_divide_the_barcode_length(self) -> None:
        self.assert_minimums({"robro": 3, "rgbvrgbvr": 4})

    def test_same_colour_more_than_once_in_the_pattern(self) -> None:
        self.assert_minimums({"rrbrrb": 3, "rbbrbbr": 3})

    def test_unknowns_at_the_beginning_middle_and_end(self) -> None:
        self.assert_minimums({"??rb": 2, "r??b": 2, "rb??": 2})

    def test_returns_the_smallest_of_several_valid_lengths(self) -> None:
        self.assert_minimums({"rbrb": 2, "rbrbrb": 2, "r?r?r": 1})

    def test_empty_barcode_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "empty barcode"):
            part1.minimum_pattern_length("")


class TotalMinimumLengthsTests(unittest.TestCase):
    def test_official_examples_combined(self) -> None:
        self.assertEqual(part1.total_minimum_lengths(list(OFFICIAL_EXAMPLES)), OFFICIAL_TOTAL)

    def test_barcodes_are_independent(self) -> None:
        barcodes = ["rb", "r?r", "roygbv", "rb"]
        self.assertEqual(part1.total_minimum_lengths(barcodes), 2 + 1 + 6 + 2)

    def test_no_barcodes_gives_zero(self) -> None:
        self.assertEqual(part1.total_minimum_lengths([]), 0)


class ReferenceComparisonTests(unittest.TestCase):
    def assert_matches_reference(self, barcodes: list[str]) -> None:
        for barcode in barcodes:
            with self.subTest(barcode=barcode):
                self.assertEqual(
                    part1.minimum_pattern_length(barcode), minimum_by_distances(barcode)
                )

    def test_every_barcode_up_to_length_6_over_r_b_and_unknown(self) -> None:
        self.assert_matches_reference(exhaustive_barcodes())

    def test_seeded_barcodes_with_all_six_colours(self) -> None:
        self.assert_matches_reference(seeded_barcodes())

    def test_official_examples_and_review_cases(self) -> None:
        self.assert_matches_reference([*OFFICIAL_EXAMPLES, *REVIEW_CASES])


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

    def test_prints_the_total(self) -> None:
        text = "\n".join(OFFICIAL_EXAMPLES) + "\n"
        self.assertEqual(self.run_main(text), (0, f"{OFFICIAL_TOTAL}\n", ""))

    def test_reports_failures_on_stderr_with_exit_code_one(self) -> None:
        cases = {
            "missing file": None,
            "empty file": "",
            "invalid character": "rgb\nrxb\n",
            "blank line between barcodes": "rgb\n\nrgb\n",
        }
        for name, input_text in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = self.run_main(input_text)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith("Error: "))


if __name__ == "__main__":
    unittest.main()
