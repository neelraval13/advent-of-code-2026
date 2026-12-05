"""Tests for Day 4, Part 2, using only official examples and synthetic data.

The pattern search is Part 1's and is tested in test_part1.py.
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
from test_part1 import exhaustive_barcodes, minimum_by_distances, seeded_barcodes

OFFICIAL_DOCUMENT = """\
rro??
?g
?g???
??r?????
??g?
??
yy?v?o
???v
b?g??
?y??v?or
????r?o
??
?????
?r??v?r
"""
OFFICIAL_COMBINED = "rro???g?g?????r???????g???yy?v?o???vb?g???y??v?or????r?o????????r??v?r"
OFFICIAL_MINIMUM = 16
OFFICIAL_SEQUENCE = "rrovbrgogryybvro"

SYNTHETIC_EXAMPLES = {"rg\nbrg\nb": 3, "r?\nb": 3, "??\n??": 1}


def split_into_document(barcode: str, generator: random.Random) -> str:
    """Spread a barcode over lines, with assorted line endings and blank space."""
    pieces = []
    position = 0
    while position < len(barcode):
        line_length = generator.randint(1, 8)
        line = barcode[position : position + line_length]
        position += line_length
        padding = generator.choice(("", " ", "\t", "  "))
        ending = generator.choice(("\n", "\r\n", "\n\n", "\r\n \r\n"))
        pieces.append(padding + line + padding + ending)
    return generator.choice(("", "\n", "  ")) + "".join(pieces)


class CombineBarcodeTests(unittest.TestCase):
    def test_official_example(self) -> None:
        self.assertEqual(part2.combine_barcode(OFFICIAL_DOCUMENT), OFFICIAL_COMBINED)

    def test_single_line(self) -> None:
        self.assertEqual(part2.combine_barcode("r?g\n"), "r?g")

    def test_multiple_lines(self) -> None:
        self.assertEqual(part2.combine_barcode("rg\nbrg\nb\n"), "rgbrgb")

    def test_windows_unix_and_old_mac_line_endings(self) -> None:
        for ending in ("\n", "\r\n", "\r"):
            with self.subTest(ending=ending):
                self.assertEqual(part2.combine_barcode(f"rg{ending}b?{ending}"), "rgb?")

    def test_blank_lines(self) -> None:
        self.assertEqual(part2.combine_barcode("rg\n\n\nb\n  \nv\n"), "rgbv")

    def test_leading_trailing_and_inner_whitespace(self) -> None:
        self.assertEqual(part2.combine_barcode("\n\t  r g \n\t?b  \n\n"), "rg?b")

    def test_question_marks_keep_their_places(self) -> None:
        self.assertEqual(part2.combine_barcode("?\n?r\n??\nb?"), "??r??b?")

    def test_fully_illegible_document(self) -> None:
        self.assertEqual(part2.combine_barcode("???\n??\n?\n"), "??????")

    def test_empty_or_whitespace_only_input_is_an_error(self) -> None:
        for text in ("", "\n", " \r\n\t\n"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "no barcodes"):
                    part2.combine_barcode(text)

    def test_invalid_character_is_reported_at_its_combined_position(self) -> None:
        for invalid in ("x", "R", "1", "!"):
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(ValueError, "^barcode 1, position 5: "):
                    part2.combine_barcode(f"rg\n\nb?{invalid}\nv")


class SolveTests(unittest.TestCase):
    def test_official_example(self) -> None:
        self.assertEqual(part2.solve(OFFICIAL_DOCUMENT), OFFICIAL_MINIMUM)

    def test_official_combined_barcode(self) -> None:
        self.assertEqual(part2.minimum_pattern_length(OFFICIAL_COMBINED), OFFICIAL_MINIMUM)
        self.assertEqual(minimum_by_distances(OFFICIAL_COMBINED), OFFICIAL_MINIMUM)

    def test_official_sequence_prints_the_combined_barcode(self) -> None:
        self.assertEqual(len(OFFICIAL_SEQUENCE), OFFICIAL_MINIMUM)
        for index, character in enumerate(OFFICIAL_COMBINED):
            if character != "?":
                with self.subTest(index=index):
                    self.assertEqual(OFFICIAL_SEQUENCE[index % OFFICIAL_MINIMUM], character)

    def test_synthetic_examples(self) -> None:
        for document, expected in SYNTHETIC_EXAMPLES.items():
            with self.subTest(document=document):
                self.assertEqual(part2.solve(document), expected)

    def test_single_line_matches_part1(self) -> None:
        self.assertEqual(part2.solve("rgbrgbrgbr\n"), 3)

    def test_fully_illegible_document(self) -> None:
        self.assertEqual(part2.solve("???\n??\n?\n"), 1)

    def test_pattern_continues_across_line_breaks(self) -> None:
        # Each line alone needs 2, but together they repeat "rgb".
        self.assertEqual(part2.solve("rg\nbr\ngb\n"), 3)

    def test_conflict_across_a_line_break(self) -> None:
        # Alone, "rb" needs 2 and "rr" needs 1. Together, the b at index 1 and
        # the r at index 3 share a slot when the length is 2.
        self.assertEqual(part2.solve("rb\nrr\n"), 3)

    def test_question_marks_count_as_positions_across_lines(self) -> None:
        # With the "?" removed, "rb" would need only 2.
        self.assertEqual(part2.solve("r?\nb\n"), 3)


class ConsistencyWithPart1Tests(unittest.TestCase):
    def test_reuses_part1_input_path_and_pattern_search(self) -> None:
        self.assertEqual(part2.INPUT_PATH, part1.INPUT_PATH)
        self.assertIs(part2.minimum_pattern_length, part1.minimum_pattern_length)

    def test_line_break_at_every_position(self) -> None:
        for barcode in exhaustive_barcodes():
            expected = minimum_by_distances(barcode)
            for split in range(1, len(barcode)):
                document = f"{barcode[:split]}\n{barcode[split:]}\n"
                with self.subTest(document=document):
                    self.assertEqual(part2.solve(document), expected)

    def test_seeded_documents_match_concatenated_part1_barcodes(self) -> None:
        generator = random.Random(4)
        for barcode in seeded_barcodes():
            document = split_into_document(barcode, generator)
            with self.subTest(document=document):
                result = part2.solve(document)
                self.assertEqual(result, part1.minimum_pattern_length(barcode))
                self.assertEqual(result, minimum_by_distances(barcode))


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

    def test_prints_the_result(self) -> None:
        self.assertEqual(self.run_main(OFFICIAL_DOCUMENT), (0, f"{OFFICIAL_MINIMUM}\n", ""))

    def test_reports_failures_on_stderr_with_exit_code_one(self) -> None:
        cases = {
            "missing file": None,
            "empty file": "",
            "whitespace only": " \n\n\t\n",
            "invalid character": "rgb\nrxb\n",
        }
        for name, input_text in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = self.run_main(input_text)
                self.assertEqual((exit_code, stdout), (1, ""))
                self.assertTrue(stderr.startswith("Error: "))


if __name__ == "__main__":
    unittest.main()
