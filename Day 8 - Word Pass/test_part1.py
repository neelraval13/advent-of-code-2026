"""Tests for Day 8, Part 1, using only the official example and synthetic inputs.

Expected values come from the official intermediate sequences, from hand
calculations in the comments, from the triangular-number formula, or from a
literal reference implementation that shares no code with part1.
"""

import io
import random
import string
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from math import isqrt
from pathlib import Path
from unittest.mock import patch

import part1

OFFICIAL_INPUT = "Seed: abcde\nPassword start: 60\nPassword length: 8\n"
OFFICIAL_PASSWORD = "dceacbed"
# OFFICIAL_SEQUENCES[n] is the official sequence after step n; index 0 is the seed.
OFFICIAL_SEQUENCES = [
    "abcde",
    "abcdea",
    "abcdeacb",
    "abcdeacbedc",
    "abcdeacbedccaed",
    "abcdeacbedccaedebcae",
    "abcdeacbedccaedebcaecdebca",
    "abcdeacbedccaedebcaecdebcaaccdebc",
    "abcdeacbedccaedebcaecdebcaaccdebcdeaccdeb",
    "abcdeacbedccaedebcaecdebcaaccdebcdeaccdebbedeaccde",
    "abcdeacbedccaedebcaecdebcaaccdebcdeaccdebbedeaccdeacbedeaccd",
    "abcdeacbedccaedebcaecdebcaaccdebcdeaccdebbedeaccdeacbedeaccdceacbedeacc",
]


def length_after(seed_length: int, steps: int) -> int:
    """L(N) = S + N(N + 1)/2: each step N appends exactly N characters."""
    return seed_length + steps * (steps + 1) // 2


def minimal_steps(seed_length: int, last_position: int) -> int:
    """The smallest N with L(N) >= R, from the triangular numbers rather than by simulation."""
    shortfall = last_position - seed_length
    if shortfall <= 0:
        return 0
    steps = (isqrt(8 * shortfall + 1) - 1) // 2  # the largest N with N(N + 1)/2 <= shortfall
    return steps if steps * (steps + 1) // 2 == shortfall else steps + 1


# Independent reference: explicit indices, a backwards loop, one character at a time.


def reference_sequence(seed: str, needed: int) -> tuple[list[str], int]:
    """Follow the original reasoning literally: read each segment backwards and append it character by character."""
    characters: list[str] = []
    for character in seed:
        characters.append(character)
    step = 1
    while len(characters) < needed:
        first_index = step - 1  # the one-based position `step`, as a zero-based index
        last_index = first_index + step - 1
        if last_index >= len(characters):
            raise ValueError("the sequence has too few characters for this step")
        index = last_index
        while index >= first_index:
            characters.append(characters[index])
            index -= 1
        step += 1
    return characters, step - 1


def reference_password(seed: str, password_start: int, password_length: int) -> str:
    characters, _ = reference_sequence(seed, password_start + password_length - 1)
    password = ""
    position = password_start
    while position <= password_start + password_length - 1:
        password += characters[position - 1]
        position += 1
    return password


def random_seed(generator: random.Random, length: int, kind: str) -> str:
    """A seed with a chosen distribution of letters."""
    if kind == "one letter":
        return generator.choice(string.ascii_lowercase) * length
    if kind == "two letters":
        pair = generator.sample(string.ascii_lowercase, 2)
        return "".join(generator.choice(pair) for _ in range(length))
    if kind == "distinct":
        return "".join(generator.sample(string.ascii_letters, length))
    if kind == "mixed case":
        return "".join(generator.choice(string.ascii_letters) for _ in range(length))
    return "".join(generator.choice(string.ascii_lowercase) for _ in range(length))


SEED_KINDS = ("one letter", "two letters", "distinct", "mixed case", "random")


def describe_difference(actual: list[str], expected: list[str]) -> str | None:
    """Return None if the sequences are equal, or a short note of their first difference.

    Used instead of assertEqual for long sequences, whose full diffs are very slow to build.
    """
    if actual == expected:
        return None
    for position, (found, wanted) in enumerate(zip(actual, expected), start=1):
        if found != wanted:
            return f"first difference at position {position}: {found!r} instead of {wanted!r}"
    return f"{len(actual)} characters instead of {len(expected)}"


def run_main(input_text: str | None) -> tuple[int, str, str]:
    """Run main() on a temporary input file (missing if None); return exit code, stdout and stderr."""
    with tempfile.TemporaryDirectory() as directory:
        input_path = Path(directory) / "input.txt"
        if input_text is not None:
            input_path.write_text(input_text, encoding="utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(part1, "INPUT_PATH", input_path), redirect_stdout(stdout), redirect_stderr(stderr):
            exit_code = part1.main()
    return exit_code, stdout.getvalue(), stderr.getvalue()


class ParseParametersTests(unittest.TestCase):
    def test_official_example(self) -> None:
        self.assertEqual(part1.parse_parameters(OFFICIAL_INPUT), part1.Parameters("abcde", 60, 8))

    def test_values_are_extracted_with_their_types(self) -> None:
        parameters = part1.parse_parameters("Seed: xyz\nPassword start: 12345678901234567890\nPassword length: 1\n")
        self.assertEqual(parameters.seed, "xyz")
        self.assertEqual(parameters.password_start, 12345678901234567890)
        self.assertEqual(parameters.password_length, 1)
        self.assertIsInstance(parameters.password_start, int)

    def test_any_order_blank_lines_and_surrounding_whitespace(self) -> None:
        cases = [
            "Password length: 8\nSeed: abcde\nPassword start: 60",
            "\n\n  Password start:60  \r\n\t Seed :   abcde\r\n\r\nPassword length :8\n\n",
            "Password length: 8\n\nPassword start: 60\n\nSeed: abcde\n",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(part1.parse_parameters(text), part1.Parameters("abcde", 60, 8))

    def test_integer_spellings_accepted(self) -> None:
        self.assertEqual(part1.parse_parameters("Seed: ab\nPassword start: +060\nPassword length: 007").password_start, 60)
        self.assertEqual(part1.parse_parameters("Seed: ab\nPassword start: +060\nPassword length: 007").password_length, 7)

    def test_seed_letter_case_is_preserved(self) -> None:
        self.assertEqual(part1.parse_parameters("Seed: AbCdE\nPassword start: 1\nPassword length: 1").seed, "AbCdE")

    def test_empty_input(self) -> None:
        for text in ("", "\n\n", "   \n\t\n"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "^the input contains no parameters$"):
                    part1.parse_parameters(text)

    def test_missing_parameters(self) -> None:
        cases = {
            "Password start: 60\nPassword length: 8": "^missing Seed$",
            "Seed: abcde\nPassword length: 8": "^missing Password start$",
            "Seed: abcde\nPassword start: 60": "^missing Password length$",
            "Password length: 8": "^missing Seed, Password start$",
        }
        for text, message in cases.items():
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, message):
                    part1.parse_parameters(text)

    def test_duplicate_parameters(self) -> None:
        cases = {
            OFFICIAL_INPUT + "Seed: abcde\n": "^line 4: Seed is already given on line 1$",
            "Seed: abcde\nPassword start: 60\n\nPassword start: 61\nPassword length: 8": "^line 4: Password start is already given on line 2$",
            "Password length: 8\nPassword length: 8": "^line 2: Password length is already given on line 1$",
        }
        for text, message in cases.items():
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, message):
                    part1.parse_parameters(text)

    def test_malformed_lines(self) -> None:
        cases = {
            "Seed abcde": "^line 1: expected 'Name: value'$",
            "Seed: abcde\nPassword start = 60": "^line 2: expected 'Name: value'$",
            "seed: abcde": "^line 1: unknown parameter 'seed'",
            "Password  start: 60": "^line 1: unknown parameter 'Password  start'",
            "Password end: 60": "^line 1: unknown parameter 'Password end'",
            ": abcde": "^line 1: unknown parameter ''",
        }
        for text, message in cases.items():
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, message):
                    part1.parse_parameters(text)

    def test_malformed_numbers(self) -> None:
        for value in ("sixty", "6.0", "6_0", "", "60 8", "0x3C", "６０", "--60", "6e1"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, f"^line 2: Password start must be a whole number, got {value!r}$"):
                    part1.parse_parameters(f"Seed: abcde\nPassword start: {value}\nPassword length: 8")

    def test_zero_and_negative_starts(self) -> None:
        for value, shown in (("0", "0"), ("-1", "-1"), ("-60", "-60"), ("-0", "0")):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, f"^line 2: Password start must be at least 1, got {shown}$"):
                    part1.parse_parameters(f"Seed: abcde\nPassword start: {value}\nPassword length: 8")

    def test_invalid_password_lengths(self) -> None:
        for value, message in (
            ("0", "Password length must be at least 1, got 0"),
            ("-8", "Password length must be at least 1, got -8"),
            ("eight", "Password length must be a whole number, got 'eight'"),
        ):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, f"^line 3: {message}$"):
                    part1.parse_parameters(f"Seed: abcde\nPassword start: 60\nPassword length: {value}")

    def test_empty_seed(self) -> None:
        for line in ("Seed:", "Seed:   "):
            with self.subTest(line=line):
                with self.assertRaisesRegex(ValueError, "^line 1: the seed is empty$"):
                    part1.parse_parameters(f"{line}\nPassword start: 1\nPassword length: 1")

    def test_invalid_seed_characters(self) -> None:
        for seed in ("abc1", "ab cd", "ab-cd", "café", "αβ", "a:b", "abc!"):
            with self.subTest(seed=seed):
                with self.assertRaisesRegex(ValueError, "^line 1: the seed must contain only the letters a to z or A to Z"):
                    part1.parse_parameters(f"Seed: {seed}\nPassword start: 1\nPassword length: 1")


class AppendStepTests(unittest.TestCase):
    def test_start_position_count_and_reversal(self) -> None:
        # Tokens name their own one-based positions, so step N must append positions 2N - 1 down to N.
        for step in range(1, 12):
            with self.subTest(step=step):
                sequence = [str(position) for position in range(1, 30)]
                part1.append_step(sequence, step)
                self.assertEqual(sequence[29:], [str(position) for position in range(2 * step - 1, step - 1, -1)])

    def test_existing_characters_are_kept(self) -> None:
        sequence = list("abcdeacb")
        original = sequence.copy()
        part1.append_step(sequence, 3)
        self.assertEqual(sequence[:8], original)
        self.assertEqual("".join(sequence), "abcdeacbedc")  # positions 3 to 5 are c, d, e

    def test_every_official_step(self) -> None:
        sequence = list(OFFICIAL_SEQUENCES[0])
        for step in range(1, 12):
            with self.subTest(step=step):
                part1.append_step(sequence, step)
                self.assertEqual("".join(sequence), OFFICIAL_SEQUENCES[step])

    def test_reading_characters_appended_by_earlier_steps(self) -> None:
        # Step 6 reads positions 6 to 11, which steps 1 to 3 appended: a, c, b, e, d, c.
        sequence = list(OFFICIAL_SEQUENCES[5])
        part1.append_step(sequence, 6)
        self.assertEqual("".join(sequence[20:]), "cdebca")

    def test_segment_ending_at_the_last_character(self) -> None:
        # With a two-letter seed, steps 2 and 3 read up to the very last character.
        sequence = list("xyx")
        part1.append_step(sequence, 2)
        self.assertEqual("".join(sequence), "xyxxy")
        part1.append_step(sequence, 3)
        self.assertEqual("".join(sequence), "xyxxyyxx")

    def test_too_few_characters(self) -> None:
        cases = {"q": (2, "^step 2 needs characters 2 to 3, but the sequence has only 1$"),
                 "qq": (2, "^step 2 needs characters 2 to 3, but the sequence has only 2$"),
                 "": (1, "^step 1 needs characters 1 to 1, but the sequence has only 0$")}
        for text, (step, message) in cases.items():
            with self.subTest(text=text):
                sequence = list(text)
                with self.assertRaisesRegex(ValueError, message):
                    part1.append_step(sequence, step)
                self.assertEqual(sequence, list(text))


class GenerateSequenceTests(unittest.TestCase):
    def test_seed_only(self) -> None:
        for needed in (-3, 0, 1, 4, 5):
            with self.subTest(needed=needed):
                self.assertEqual(part1.generate_sequence("abcde", needed), (list("abcde"), 0))

    def test_every_official_sequence(self) -> None:
        for steps, expected in enumerate(OFFICIAL_SEQUENCES):
            with self.subTest(steps=steps):
                self.assertEqual(len(expected), length_after(5, steps))
                self.assertEqual(part1.generate_sequence("abcde", len(expected)), (list(expected), steps))

    def test_stops_at_the_first_sufficient_length(self) -> None:
        for needed in range(-2, 200):
            with self.subTest(needed=needed):
                sequence, steps = part1.generate_sequence("abcde", needed)
                self.assertEqual(steps, minimal_steps(5, needed))
                self.assertEqual(len(sequence), length_after(5, steps))
                self.assertGreaterEqual(len(sequence), needed)
                if steps:
                    self.assertLess(length_after(5, steps - 1), needed)

    def test_steps_are_numbered_from_one_and_each_performed_once(self) -> None:
        for needed, expected_steps in ((5, []), (6, [1]), (8, [1, 2]), (67, list(range(1, 12)))):
            with self.subTest(needed=needed):
                with patch.object(part1, "append_step", wraps=part1.append_step) as append_step:
                    part1.generate_sequence("abcde", needed)
                self.assertEqual([call.args[1] for call in append_step.call_args_list], expected_steps)

    def test_official_example_needs_eleven_steps(self) -> None:
        sequence, steps = part1.generate_sequence("abcde", part1.required_length(60, 8))
        self.assertEqual((part1.required_length(60, 8), steps, len(sequence)), (67, 11, 71))

    def test_single_letter_seed(self) -> None:
        self.assertEqual(part1.generate_sequence("q", 1), (["q"], 0))
        self.assertEqual(part1.generate_sequence("q", 2), (["q", "q"], 1))
        # After step 1 there are 2 characters, but step 2 needs positions 2 and 3.
        for needed in (3, 4, 100):
            with self.subTest(needed=needed):
                with self.assertRaisesRegex(ValueError, "^step 2 needs characters 2 to 3, but the sequence has only 2$"):
                    part1.generate_sequence("q", needed)

    def test_two_letter_seeds(self) -> None:
        # By hand: xy -> xyx -> xyx+xy -> xyxxy+yxx -> xyxxyyxx+xyyx.
        self.assertEqual("".join(part1.generate_sequence("xy", 12)[0]), "xyxxyyxxxyyx")
        self.assertEqual("".join(part1.generate_sequence("ab", 12)[0]), "abaabbaaabba")
        self.assertEqual(part1.generate_sequence("ab", 10_000)[1], minimal_steps(2, 10_000))

    def test_repeated_and_distinct_letters(self) -> None:
        self.assertEqual(part1.generate_sequence("zz", 50)[0], ["z"] * length_after(2, minimal_steps(2, 50)))
        sequence, _ = part1.generate_sequence("abcdefghij", 300)
        self.assertEqual(set(sequence), set("abcdefghij"))
        # Step 1 copies a, step 2 copies c then b, step 3 copies e, d, c.
        self.assertEqual("".join(sequence[10:16]), "acbedc")

    def test_independent_calls(self) -> None:
        first, _ = part1.generate_sequence("abcde", 67)
        first.append("!")
        first[0] = "?"
        second, steps = part1.generate_sequence("abcde", 67)
        self.assertEqual((second, steps), (list(OFFICIAL_SEQUENCES[11]), 11))
        self.assertIsNot(first, second)


class ExtractPasswordTests(unittest.TestCase):
    SEQUENCE = OFFICIAL_SEQUENCES[11]

    def password(self, start: int, length: int) -> tuple[str, int, int]:
        """Solve through the production path; return the password, the steps taken and the final length."""
        sequence, steps = part1.generate_sequence("abcde", part1.required_length(start, length))
        return part1.extract_password(sequence, start, length), steps, len(sequence)

    def test_official_example(self) -> None:
        self.assertEqual(self.password(60, 8), (OFFICIAL_PASSWORD, 11, 71))
        self.assertEqual(part1.find_password(part1.Parameters("abcde", 60, 8)), OFFICIAL_PASSWORD)

    def test_boundary_cases(self) -> None:
        # Segment boundaries (official sequence lengths): 5, 6, 8, 11, 15, 20, 26, 33, 41, 50, 60, 71.
        cases = {
            "inside the seed": ((2, 3), ("bcd", 0, 5)),
            "the whole seed": ((1, 5), ("abcde", 0, 5)),
            "from the first character": ((1, 8), ("abcdeacb", 2, 8)),
            "single character": ((60, 1), ("d", 10, 60)),
            "ending exactly at a boundary": ((9, 3), ("edc", 3, 11)),
            "crossing a boundary": ((10, 4), ("dcca", 4, 15)),
            "starting a new segment": ((12, 2), ("ca", 4, 15)),
            "ending just before a boundary": ((8, 3), ("bed", 3, 11)),
            "ending just after a boundary": ((10, 3), ("dcc", 4, 15)),
            "inside one appended segment": ((17, 3), ("bca", 5, 20)),
            "spanning several segments": ((7, 20), ("cbedccaedebcaecdebca", 6, 26)),
            "final length beyond the end": ((60, 8), (OFFICIAL_PASSWORD, 11, 71)),
        }
        for name, ((start, length), expected) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.password(start, length), expected)
                self.assertEqual(expected[0], self.SEQUENCE[start - 1 : start - 1 + length])

    def test_every_position_and_length_of_the_official_sequence(self) -> None:
        for start in range(1, 72):
            for length in range(1, 73 - start):
                with self.subTest(start=start, length=length):
                    self.assertEqual(part1.extract_password(self.SEQUENCE, start, length), self.SEQUENCE[start - 1 : start - 1 + length])

    def test_invalid_requests(self) -> None:
        cases = {
            (0, 3): "^the password start and length must both be at least 1$",
            (5, 0): "^the password start and length must both be at least 1$",
            (70, 3): "^the password ends at position 72, but the sequence has only 71 characters$",
        }
        for (start, length), message in cases.items():
            with self.subTest(start=start, length=length):
                with self.assertRaisesRegex(ValueError, message):
                    part1.extract_password(list(self.SEQUENCE), start, length)

    def test_sequence_is_not_changed(self) -> None:
        sequence = list(self.SEQUENCE)
        part1.extract_password(sequence, 60, 8)
        self.assertEqual(sequence, list(self.SEQUENCE))


class InvariantTests(unittest.TestCase):
    def test_each_step(self) -> None:
        """For many seeds, check every step against L(N) and the definition of a step."""
        generator = random.Random(808)
        for case in range(60):
            kind = SEED_KINDS[case % len(SEED_KINDS)]
            seed = random_seed(generator, generator.randint(2, 20), kind)
            sequence = list(seed)
            for step in range(1, generator.randint(1, 80)):
                with self.subTest(seed=seed, step=step):
                    before = sequence.copy()
                    self.assertGreaterEqual(len(before), 2 * step - 1)  # the source segment exists
                    part1.append_step(sequence, step)
                    self.assertIsNone(describe_difference(sequence[: len(before)], before))
                    self.assertEqual(len(sequence) - len(before), step)
                    self.assertEqual(len(sequence), length_after(len(seed), step))
                    source = [before[position - 1] for position in range(step, 2 * step)]
                    self.assertIsNone(describe_difference(sequence[len(before) :], source[::-1]))
            self.assertLessEqual(set(sequence), set(seed))

    def test_generated_lengths_and_step_counts(self) -> None:
        generator = random.Random(809)
        for _ in range(200):
            seed = random_seed(generator, generator.randint(2, 50), generator.choice(SEED_KINDS))
            needed = generator.randint(1, 5_000)
            with self.subTest(seed=seed, needed=needed):
                sequence, steps = part1.generate_sequence(seed, needed)
                self.assertEqual(steps, minimal_steps(len(seed), needed))
                self.assertEqual(len(sequence), length_after(len(seed), steps))
                self.assertLess(len(sequence) - max(needed, len(seed)), max(steps, 1))
                self.assertEqual(sequence[: len(seed)], list(seed))

    def test_every_character_comes_from_the_seed(self) -> None:
        # Tokens stand for seed positions; every appended token must be one of them.
        seed_tokens = [f"s{index}" for index in range(7)]
        sequence = seed_tokens.copy()
        for step in range(1, 60):
            part1.append_step(sequence, step)
        self.assertEqual(len(sequence), length_after(7, 59))
        self.assertLessEqual(set(sequence), set(seed_tokens))


class ReferenceComparisonTests(unittest.TestCase):
    def test_reference_on_the_official_example(self) -> None:
        for steps, expected in enumerate(OFFICIAL_SEQUENCES):
            self.assertEqual(reference_sequence("abcde", len(expected)), (list(expected), steps))
        self.assertEqual(reference_password("abcde", 60, 8), OFFICIAL_PASSWORD)

    def test_random_requests(self) -> None:
        generator = random.Random(2026)
        shapes = {"boundary": 0, "several segments": 0, "inside the seed": 0}
        for case in range(400):
            seed = random_seed(generator, generator.choice((2, 3, 4, 5, 8, 13, 26, 40)), SEED_KINDS[case % 5])
            if case % 4 == 0:
                last = length_after(len(seed), generator.randint(0, 70))  # ends exactly at a boundary
            elif case % 8 == 1:
                last = generator.randint(1, len(seed))  # inside the seed
            else:
                last = generator.randint(1, 3_000)
            length = generator.randint(1, min(last, 600 if case % 3 == 0 else 20))
            start = last - length + 1
            with self.subTest(seed=seed, start=start, length=length):
                expected = reference_password(seed, start, length)
                self.assertEqual(part1.find_password(part1.Parameters(seed, start, length)), expected)
                sequence, steps = part1.generate_sequence(seed, last)
                reference, reference_steps = reference_sequence(seed, last)
                self.assertEqual(steps, reference_steps)
                self.assertIsNone(describe_difference(sequence, reference))
                steps = minimal_steps(len(seed), last)
                shapes["boundary"] += last == length_after(len(seed), steps) and steps > 0
                shapes["several segments"] += start <= length_after(len(seed), steps - 2) if steps >= 2 else 0
                shapes["inside the seed"] += last <= len(seed)
        self.assertTrue(all(count >= 10 for count in shapes.values()), shapes)

    def test_single_letter_seeds(self) -> None:
        for seed in "aZ":
            for last in range(1, 8):
                with self.subTest(seed=seed, last=last):
                    if last <= 2:
                        self.assertEqual(part1.generate_sequence(seed, last), reference_sequence(seed, last))
                    else:
                        with self.assertRaises(ValueError):
                            reference_sequence(seed, last)
                        with self.assertRaises(ValueError):
                            part1.generate_sequence(seed, last)


class MainTests(unittest.TestCase):
    def test_prints_only_the_password(self) -> None:
        self.assertEqual(run_main(OFFICIAL_INPUT), (0, f"{OFFICIAL_PASSWORD}\n", ""))

    def test_synthetic_inputs(self) -> None:
        cases = {
            "Password length: 3\nSeed: xy\nPassword start: 10\n": "yyx",  # x y x x y y x x x y y x: positions 10 to 12
            "Seed: AbCdE\nPassword start: 2\nPassword length: 3\n": "bCd",
            "Seed: q\nPassword start: 1\nPassword length: 2\n": "qq",
        }
        for text, password in cases.items():
            with self.subTest(text=text):
                self.assertEqual(run_main(text), (0, f"{password}\n", ""))

    def test_errors_go_to_stderr_with_exit_code_one(self) -> None:
        cases = {
            "missing file": (None, "Error: "),
            "empty file": ("", "Error: the input contains no parameters\n"),
            "malformed line": ("Seed abcde\n", "Error: line 1: expected 'Name: value'\n"),
            "missing parameter": ("Seed: abcde\nPassword start: 60\n", "Error: missing Password length\n"),
            "invalid start": ("Seed: abcde\nPassword start: 0\nPassword length: 8\n", "Error: line 2: Password start must be at least 1, got 0\n"),
            "one-letter seed": (
                "Seed: q\nPassword start: 2\nPassword length: 2\n",
                "Error: step 2 needs characters 2 to 3, but the sequence has only 2\n",
            ),
        }
        for name, (text, message) in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = run_main(text)
                self.assertEqual((exit_code, stdout), (1, ""))
                if name == "missing file":
                    self.assertTrue(stderr.startswith(message), stderr)
                else:
                    self.assertEqual(stderr, message)

    def test_input_path_is_next_to_the_script(self) -> None:
        self.assertEqual(part1.INPUT_PATH, Path(part1.__file__).resolve().parent / "input.txt")


if __name__ == "__main__":
    unittest.main()
