"""Tests for Day 8, Part 2, using only the official example and synthetic inputs.

Expected values come from the official example, from hand calculations in
the comments, from Part 1's forward simulation and its literal reference
(small positions only), from an independent binary-search reference, or from
positions constructed forwards from a known source. The production lookup is
never used to generate an expected result.
"""

import io
import random
import tempfile
import tracemalloc
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import part1
import part2
import test_part1

OFFICIAL_INPUT = test_part1.OFFICIAL_INPUT
OFFICIAL_SEQUENCE = test_part1.OFFICIAL_SEQUENCES[11]
OFFICIAL_PART1_PASSWORD = "dceacbed"
OFFICIAL_PART2_PASSWORD = "edebcaac"
# The trace of the first Part 2 password character, as verified in our discussion.
OFFICIAL_TRACE = [100_000_000_000_060, 26_534_397, 12_148, 259, 45, 14, 5]
SMALL_POSITION_MAPPINGS = 5  # the most mappings any position below 18 needs, for any seed of 2 or more letters


def length_after(seed_length: int, steps: int) -> int:
    """L(n) = S + n(n + 1)/2."""
    return seed_length + steps * (steps + 1) // 2


def first_appended(seed_length: int, step: int) -> int:
    return seed_length + step * (step - 1) // 2 + 1


def last_appended(seed_length: int, step: int) -> int:
    return seed_length + step * (step + 1) // 2


def mapping_bound(position: int) -> int:
    """An upper bound on the backward mappings for a position of at least 18, for seeds of 2 or more letters.

    One mapping takes p below 3 * sqrt(p), so q = p / 9 falls below sqrt(q)
    and log2(q) at least halves. Since log2(q) < bit_length(p) - 3, after
    ceil(log2(bit_length(p) - 3)) mappings the position is below 18, and at
    most SMALL_POSITION_MAPPINGS more are needed from there.
    """
    return SMALL_POSITION_MAPPINGS + (position.bit_length() - 4).bit_length()


# Reference B: binary search over triangular boundaries, and the source as n + (L(n) - p).


def reference_step(position: int, seed_length: int) -> int:
    """The smallest n with L(n) >= position, by doubling an upper bound and then bisecting."""
    high = 1
    while length_after(seed_length, high) < position:
        high *= 2
    low = 1
    while low < high:
        middle = (low + high) // 2
        if length_after(seed_length, middle) >= position:
            high = middle
        else:
            low = middle + 1
    return low


def reference_trace(position: int, seed_length: int) -> list[int]:
    trace = [position]
    while position > seed_length:
        step = reference_step(position, seed_length)
        position = step + (length_after(seed_length, step) - position)
        trace.append(position)
    return trace


def reference_password(seed: str, password_start: int, password_length: int) -> str:
    return "".join(
        seed[reference_trace(position, len(seed))[-1] - 1]
        for position in range(password_start, password_start + password_length)
    )


def constructed_chain(generator: random.Random, seed_length: int, start: int, hops: int, choice: str) -> list[int]:
    """Build a chain of positions forwards from a seed position, each one copied to a later one.

    At each hop, a step n is chosen whose source segment n to 2n - 1 contains
    the current position q, and the chain moves to where step n puts that
    character: L(n - 1) + (2n - q). With choice "last" the step is n = q, so
    the destination is exactly the triangular boundary L(n); with "first" it
    is the first position appended by step n where possible. Returns the
    positions in forward order, so the backward trace is the reverse.
    """
    chain = [start]
    position = start
    for _ in range(hops):
        lowest, highest = (position + 2) // 2, position  # n <= q <= 2n - 1
        if choice == "last":
            step = highest
        elif choice == "first":
            step = lowest
        else:
            step = generator.randint(lowest, highest)
        position = first_appended(seed_length, step) - 1 + (2 * step - position)
        chain.append(position)
    return chain


def run_main(module, input_text: str | None) -> tuple[int, str, str]:
    """Run module.main() on a temporary input file (missing if None); both parts' paths are redirected."""
    with tempfile.TemporaryDirectory() as directory:
        input_path = Path(directory) / "input.txt"
        if input_text is not None:
            input_path.write_text(input_text, encoding="utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(part1, "INPUT_PATH", input_path),
            patch.object(part2, "INPUT_PATH", input_path),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            exit_code = module.main()
    return exit_code, stdout.getvalue(), stderr.getvalue()


class CreationStepTests(unittest.TestCase):
    def test_first_extension_step(self) -> None:
        self.assertEqual(part2.find_creation_step(6, 5), 1)
        for seed_length in (1, 2, 3, 26, 1_000, 10**12):
            with self.subTest(seed_length=seed_length):
                self.assertEqual(part2.find_creation_step(seed_length + 1, seed_length), 1)

    def test_official_boundaries(self) -> None:
        # Official lengths after each step: 6, 8, 11, 15, 20, 26, 33, 41, 50, 60, 71.
        expected = {6: 1, 7: 2, 8: 2, 9: 3, 11: 3, 12: 4, 15: 4, 16: 5, 59: 10, 60: 10, 61: 11, 67: 11, 71: 11, 72: 12}
        for position, step in expected.items():
            with self.subTest(position=position):
                self.assertEqual(part2.find_creation_step(position, 5), step)

    def test_first_and_last_positions_of_each_segment(self) -> None:
        for seed_length in (1, 2, 3, 5, 26, 1_000):
            for step in range(1, 300):
                with self.subTest(seed_length=seed_length, step=step):
                    first, last = first_appended(seed_length, step), last_appended(seed_length, step)
                    self.assertEqual(part2.find_creation_step(first, seed_length), step)
                    self.assertEqual(part2.find_creation_step(last, seed_length), step)
                    self.assertEqual(part2.find_creation_step(last + 1, seed_length), step + 1)
                    if step > 1:
                        self.assertEqual(part2.find_creation_step(first - 1, seed_length), step - 1)

    def test_every_position_up_to_ten_thousand(self) -> None:
        expected_step, position = 1, 6
        while position <= 10_000:
            if position > last_appended(5, expected_step):
                expected_step += 1
            self.assertEqual(part2.find_creation_step(position, 5), expected_step, position)
            position += 1

    def test_random_huge_boundaries(self) -> None:
        """Steps of 1 to 400 bits: the positions reach about 800 bits, far beyond float precision."""
        generator = random.Random(8_002)
        for _ in range(500):
            step = generator.getrandbits(generator.randint(1, 400)) + 1
            seed_length = generator.choice((2, 5, 26, generator.randint(2, 10**6)))
            first, last = first_appended(seed_length, step), last_appended(seed_length, step)
            with self.subTest(step=step, seed_length=seed_length):
                self.assertEqual(part2.find_creation_step(first, seed_length), step)
                self.assertEqual(part2.find_creation_step(last, seed_length), step)
                self.assertEqual(part2.find_creation_step(last + 1, seed_length), step + 1)
                self.assertEqual(part2.find_creation_step(generator.randint(first, last), seed_length), step)

    def test_boundaries_beyond_float_precision(self) -> None:
        steps = (2**27 + 1, 2**40 - 1, 10**15 + 7, 10**30 + 3, 10**50 + 1)
        lasts = [last_appended(5, step) for step in steps]
        # Beyond 2**53, floats no longer represent every integer; most of these are not representable at all.
        self.assertTrue(all(last > 2**53 for last in lasts))
        self.assertGreaterEqual(sum(int(float(last)) != last for last in lasts), 4)
        for step, last in zip(steps, lasts):
            with self.subTest(step=step):
                self.assertEqual(part2.find_creation_step(last, 5), step)
                self.assertEqual(part2.find_creation_step(last + 1, 5), step + 1)

    def test_positions_far_beyond_the_offset(self) -> None:
        for position in (10**15, 10**30, 10**100, 10**300 + 12_345):
            with self.subTest(digits=len(str(position))):
                step = part2.find_creation_step(position, 5)
                self.assertLess(length_after(5, step - 1), position)
                self.assertLessEqual(position, length_after(5, step))
                self.assertEqual(step, reference_step(position, 5))


class SourcePositionTests(unittest.TestCase):
    def test_against_one_actual_step(self) -> None:
        """Number every position of a sequence, perform one real step with Part 1, and read where each copy came from."""
        for seed_length in (2, 3, 5, 40):
            for step in range(1, 120):
                with self.subTest(seed_length=seed_length, step=step):
                    previous_length = first_appended(seed_length, step) - 1
                    numbered = [str(position) for position in range(1, previous_length + 1)]
                    part1.append_step(numbered, step)
                    for position in range(previous_length + 1, previous_length + step + 1):
                        self.assertEqual(part2.source_position(position, seed_length), int(numbered[position - 1]))

    def test_first_last_and_intermediate_offsets(self) -> None:
        # Step 7 of the official example appends positions 27 to 33, copied from positions 13 down to 7.
        self.assertEqual([part2.source_position(position, 5) for position in range(27, 34)], [13, 12, 11, 10, 9, 8, 7])
        for seed_length, step in ((2, 1), (2, 50), (26, 9), (5, 10**40 + 9)):
            with self.subTest(seed_length=seed_length, step=step):
                first, last = first_appended(seed_length, step), last_appended(seed_length, step)
                self.assertEqual(part2.source_position(first, seed_length), 2 * step - 1)
                self.assertEqual(part2.source_position(last, seed_length), step)

    def test_mapped_positions_exist_before_their_step(self) -> None:
        generator = random.Random(8_003)
        for _ in range(2_000):
            seed_length = generator.randint(2, 60)
            position = seed_length + generator.getrandbits(generator.randint(1, 300)) + 1
            with self.subTest(seed_length=seed_length, position=position):
                step = part2.find_creation_step(position, seed_length)
                source = part2.source_position(position, seed_length)
                self.assertTrue(step <= source <= 2 * step - 1)
                self.assertLessEqual(source, first_appended(seed_length, step) - 1)  # it existed before step n
                self.assertLess(source, position)

    def test_huge_constructed_copies(self) -> None:
        """Pick a huge step and a source in its segment, then place the copy: the mapping must return the source."""
        generator = random.Random(8_004)
        for _ in range(300):
            step = generator.getrandbits(generator.randint(60, 600)) + 1
            seed_length = generator.randint(2, 100)
            source = generator.choice((step, 2 * step - 1, generator.randint(step, 2 * step - 1)))
            destination = first_appended(seed_length, step) - 1 + (2 * step - source)
            with self.subTest(step=step, source=source):
                self.assertEqual(part2.find_creation_step(destination, seed_length), step)
                self.assertEqual(part2.source_position(destination, seed_length), source)


class CharacterTests(unittest.TestCase):
    def test_every_seed_character(self) -> None:
        for seed in ("abcde", "Q", "xy", "LoNgErSeEdWiThMiXeDcAsE"):
            for position, character in enumerate(seed, start=1):
                with self.subTest(seed=seed, position=position):
                    self.assertEqual(part2.character_at(seed, position), character)
                    self.assertEqual(part2.trace_to_seed(position, len(seed)), [position])

    def test_every_official_character(self) -> None:
        for position in range(1, len(OFFICIAL_SEQUENCE) + 1):
            with self.subTest(position=position):
                self.assertEqual(part2.character_at("abcde", position), OFFICIAL_SEQUENCE[position - 1])

    def test_traces_by_hand(self) -> None:
        cases = {
            6: [6, 1],  # step 1 copies position 1
            8: [8, 2],  # step 2 appends c, b: position 8 is a copy of position 2
            26: [26, 6, 1],  # step 6 appends positions 21 to 26 from 11 down to 6
            21: [21, 11, 3],  # position 11 is step 3's last copy, of position 3
        }
        for position, trace in cases.items():
            with self.subTest(position=position):
                self.assertEqual(part2.trace_to_seed(position, 5), trace)

    def test_official_large_trace(self) -> None:
        self.assertEqual(part2.trace_to_seed(OFFICIAL_TRACE[0], 5), OFFICIAL_TRACE)
        self.assertEqual(len(OFFICIAL_TRACE) - 1, 6)
        self.assertEqual(part2.character_at("abcde", OFFICIAL_TRACE[0]), "e")

    def test_seed_kinds(self) -> None:
        cases = {"zzzz": 5_000, "abcdefghijklmnopqrstuvwxyz": 5_000, "AbCdEfG": 5_000, "xy": 5_000}
        for seed, needed in cases.items():
            sequence, _ = part1.generate_sequence(seed, needed)
            with self.subTest(seed=seed):
                self.assertEqual(
                    [position for position in range(1, len(sequence) + 1) if part2.character_at(seed, position) != sequence[position - 1]],
                    [],
                )
        self.assertEqual("".join(part2.character_at("xy", position) for position in range(1, 13)), "xyxxyyxxxyyx")  # by hand
        self.assertEqual({part2.character_at("zzzz", 10**k + 3) for k in range(5, 60)}, {"z"})

    def test_one_letter_seed(self) -> None:
        self.assertEqual([part2.character_at("q", 1), part2.character_at("q", 2)], ["q", "q"])
        for position in (3, 4, 100, 10**14):
            with self.subTest(position=position):
                with self.assertRaisesRegex(ValueError, f"^position {position} is never created: with a one-character seed, step 2 needs characters 2 to 3, but the sequence has only 2$"):
                    part2.character_at("q", position)

    def test_invalid_positions(self) -> None:
        for seed, position, message in (
            ("abcde", 0, "^positions start at 1, got 0$"),
            ("abcde", -5, "^positions start at 1, got -5$"),
            ("", 1, "^the seed is empty$"),
        ):
            with self.subTest(seed=seed, position=position):
                with self.assertRaisesRegex(ValueError, message):
                    part2.character_at(seed, position)
                with self.assertRaisesRegex(ValueError, message):
                    part2.trace_to_seed(position, len(seed))
                with self.assertRaisesRegex(ValueError, message):
                    part2.seed_position(position, len(seed))

    def test_repeated_calls(self) -> None:
        first = [part2.trace_to_seed(10**k + 7, 5) for k in range(1, 40)]
        second = [part2.trace_to_seed(10**k + 7, 5) for k in range(1, 40)]
        self.assertEqual(first, second)


class PasswordTests(unittest.TestCase):
    def test_official_examples(self) -> None:
        self.assertEqual(part2.retrieve_password("abcde", 60, 8), OFFICIAL_PART1_PASSWORD)
        self.assertEqual(part2.find_offset_password(part1.Parameters("abcde", 60, 8)), OFFICIAL_PART2_PASSWORD)
        self.assertEqual(part2.retrieve_password("abcde", 60 + part2.PASSWORD_START_OFFSET, 8), OFFICIAL_PART2_PASSWORD)

    def test_positions_around_boundaries(self) -> None:
        # The same requests as Part 1's boundary tests, with Part 1's expected passwords.
        cases = {
            (2, 3): "bcd",  # inside the seed
            (60, 1): "d",  # a single character
            (9, 3): "edc",  # ending exactly at a boundary
            (10, 4): "dcca",  # crossing a boundary
            (7, 20): "cbedccaedebcaecdebca",  # crossing several boundaries
            (1, 71): OFFICIAL_SEQUENCE,  # the whole official sequence
        }
        for (start, length), expected in cases.items():
            with self.subTest(start=start, length=length):
                self.assertEqual(part2.retrieve_password("abcde", start, length), expected)

    def test_large_starts_and_lengths(self) -> None:
        generator = random.Random(8_005)
        for start, length in ((10**14, 8), (10**30 + 1, 50), (10**100, 20), (2**200, 3_000), (10**18 + 5, 1)):
            seed = test_part1.random_seed(generator, generator.randint(2, 30), "random")
            with self.subTest(start=start, length=length):
                password = part2.retrieve_password(seed, start, length)
                self.assertEqual(len(password), length)
                self.assertEqual(password, reference_password(seed, start, length))

    def test_order_matches_individual_lookups(self) -> None:
        start = 10**20 + 17
        password = part2.retrieve_password("Word", start, 40)
        self.assertEqual(list(password), [part2.character_at("Word", start + index) for index in range(40)])

    def test_offset_is_applied_exactly_once(self) -> None:
        self.assertEqual(part2.PASSWORD_START_OFFSET, 100_000_000_000_000)
        with patch.object(part2, "retrieve_password", wraps=part2.retrieve_password) as retrieve:
            part2.find_offset_password(part1.Parameters("abcde", 60, 8))
        retrieve.assert_called_once_with("abcde", 100_000_000_000_060, 8)

    def test_invalid_requests(self) -> None:
        for start, length in ((0, 8), (-1, 8), (60, 0), (60, -2)):
            with self.subTest(start=start, length=length):
                with self.assertRaisesRegex(ValueError, "^the password start and length must both be at least 1$"):
                    part2.retrieve_password("abcde", start, length)
        with self.assertRaisesRegex(ValueError, "^position 3 is never created"):
            part2.retrieve_password("q", 1, 3)
        self.assertEqual(part2.retrieve_password("q", 1, 2), "qq")


class StructuralTests(unittest.TestCase):
    def test_part1_generation_is_never_called(self) -> None:
        forbidden = AssertionError("Part 2 must not generate the sequence")
        with (
            patch.object(part1, "generate_sequence", side_effect=forbidden),
            patch.object(part1, "append_step", side_effect=forbidden),
            patch.object(part1, "find_password", side_effect=forbidden),
            patch.object(part1, "extract_password", side_effect=forbidden),
        ):
            self.assertEqual(part2.find_offset_password(part1.Parameters("abcde", 60, 8)), OFFICIAL_PART2_PASSWORD)
            self.assertEqual(run_main(part2, OFFICIAL_INPUT), (0, f"{OFFICIAL_PART2_PASSWORD}\n", ""))
        for name in ("generate_sequence", "append_step", "find_password", "extract_password"):
            self.assertFalse(hasattr(part2, name), name)

    def test_a_lookup_allocates_almost_nothing(self) -> None:
        """Materializing even a millionth of 10**14 characters would need nearly 900 MB; a lookup stays under 16 KB."""
        for position in (10**14, OFFICIAL_TRACE[0], 10**100, 10**300):
            part2.character_at("abcde", position)
            tracemalloc.start()
            try:
                part2.character_at("abcde", position)
                peak = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
            with self.subTest(digits=len(str(position))):
                self.assertLess(peak, 16_000)

    def test_every_mapping_moves_strictly_back_and_ends_in_the_seed(self) -> None:
        generator = random.Random(8_006)
        for _ in range(3_000):
            seed_length = generator.randint(2, 50)
            position = generator.getrandbits(generator.randint(1, 1_000)) + 1
            trace = part2.trace_to_seed(position, seed_length)
            with self.subTest(seed_length=seed_length, position=position):
                self.assertTrue(all(later < earlier for earlier, later in zip(trace, trace[1:])))
                self.assertTrue(all(step_position > seed_length for step_position in trace[:-1]))
                self.assertTrue(1 <= trace[-1] <= seed_length)
                self.assertEqual(part2.seed_position(position, seed_length), trace[-1])

    def test_mappings_stay_within_the_double_logarithmic_bound(self) -> None:
        self.assertEqual(
            max(len(part2.trace_to_seed(position, seed_length)) - 1 for seed_length in range(2, 18) for position in range(1, 18)),
            SMALL_POSITION_MAPPINGS,
        )
        for seed_length in (2, 3, 5, 26, 1_000):
            for digits in range(2, 301):
                for position in (10**digits, 10**digits + 7_777, 3 * 10**digits - 1):
                    with self.subTest(seed_length=seed_length, digits=digits):
                        self.assertLessEqual(len(part2.trace_to_seed(position, seed_length)) - 1, mapping_bound(position))
        self.assertLessEqual(len(part2.trace_to_seed(10**300, 5)) - 1, 15)

    def test_no_state_is_kept_between_calls(self) -> None:
        before = dict(vars(part2))
        for position in (10**14, 10**50, 61, 3):
            part2.character_at("abcde", position)
        part2.find_offset_password(part1.Parameters("xyz", 5, 30))
        after = dict(vars(part2))
        self.assertEqual(before.keys(), after.keys())
        self.assertTrue(all(before[name] is after[name] for name in before))


class ReferenceComparisonTests(unittest.TestCase):
    def test_forward_generation(self) -> None:
        """Reference A: Part 1's simulation and its literal reference, for positions up to 20,000."""
        generator = random.Random(8_007)
        checked = {"boundary": 0, "several segments": 0, "inside the seed": 0}
        for case in range(300):
            seed = test_part1.random_seed(generator, generator.choice((2, 3, 5, 8, 13, 26, 40)), test_part1.SEED_KINDS[case % 5])
            if case % 3 == 0:
                last = length_after(len(seed), generator.randint(1, 190))  # ends exactly at a boundary
            elif case % 7 == 1:
                last = generator.randint(1, len(seed))
            else:
                last = generator.randint(1, 20_000)
            length = generator.randint(1, min(last, 400 if case % 4 == 0 else 12))
            start = last - length + 1
            with self.subTest(seed=seed, start=start, length=length):
                password = part2.retrieve_password(seed, start, length)
                self.assertEqual(password, part1.find_password(part1.Parameters(seed, start, length)))
                self.assertEqual(password, test_part1.reference_password(seed, start, length))
            steps = test_part1.minimal_steps(len(seed), last)
            checked["boundary"] += last == length_after(len(seed), steps) and steps > 0
            checked["several segments"] += steps >= 2 and start <= length_after(len(seed), steps - 2)
            checked["inside the seed"] += last <= len(seed)
        self.assertTrue(all(count >= 20 for count in checked.values()), checked)

    def test_every_character_of_generated_sequences(self) -> None:
        generator = random.Random(8_008)
        for case in range(25):
            seed = test_part1.random_seed(generator, generator.randint(2, 12), test_part1.SEED_KINDS[case % 5])
            sequence, _ = part1.generate_sequence(seed, 8_000)
            with self.subTest(seed=seed):
                mismatches = [p for p in range(1, len(sequence) + 1) if part2.character_at(seed, p) != sequence[p - 1]]
                self.assertEqual(mismatches[:5], [])

    def test_binary_search_reference_on_huge_positions(self) -> None:
        """Reference B: complete traces for positions of up to 1,000 bits."""
        generator = random.Random(8_009)
        for _ in range(1_500):
            seed_length = generator.randint(2, 60)
            position = generator.getrandbits(generator.randint(1, 1_000)) + 1
            with self.subTest(seed_length=seed_length, position=position):
                self.assertEqual(part2.trace_to_seed(position, seed_length), reference_trace(position, seed_length))
        self.assertEqual(reference_trace(OFFICIAL_TRACE[0], 5), OFFICIAL_TRACE)
        self.assertEqual(reference_password("abcde", 60 + 100_000_000_000_000, 8), OFFICIAL_PART2_PASSWORD)

    def test_binary_search_reference_on_huge_passwords(self) -> None:
        generator = random.Random(8_010)
        for _ in range(40):
            seed = test_part1.random_seed(generator, generator.randint(2, 30), generator.choice(test_part1.SEED_KINDS))
            start = generator.getrandbits(generator.randint(40, 700)) + 1
            length = generator.randint(1, 60)
            with self.subTest(seed=seed, start=start, length=length):
                self.assertEqual(part2.retrieve_password(seed, start, length), reference_password(seed, start, length))

    def test_chains_constructed_forwards(self) -> None:
        """Positions built by copying a known seed position forwards, hop by hop; the trace must retrace the chain exactly."""
        generator = random.Random(8_011)
        for case in range(400):
            seed = test_part1.random_seed(generator, generator.randint(2, 40), test_part1.SEED_KINDS[case % 5])
            start = generator.randint(1, len(seed))
            choice = ("random", "last", "first")[case % 3]
            chain = constructed_chain(generator, len(seed), start, generator.randint(1, 11), choice)
            with self.subTest(seed=seed, chain=chain):
                self.assertEqual(part2.trace_to_seed(chain[-1], len(seed)), chain[::-1])
                self.assertEqual(part2.character_at(seed, chain[-1]), seed[start - 1])
        longest = constructed_chain(random.Random(1), 5, 5, 11, "last")
        self.assertGreater(longest[-1], 10**100)  # boundaries L(n) themselves, far beyond float precision


class MainTests(unittest.TestCase):
    def test_official_output(self) -> None:
        self.assertEqual(run_main(part2, OFFICIAL_INPUT), (0, f"{OFFICIAL_PART2_PASSWORD}\n", ""))
        self.assertEqual(run_main(part1, OFFICIAL_INPUT), (0, f"{OFFICIAL_PART1_PASSWORD}\n", ""))

    def test_offset_is_applied_to_the_start_only(self) -> None:
        text = "Password length: 12\nSeed: WordPass\nPassword start: 3\n"
        expected = reference_password("WordPass", 3 + 100_000_000_000_000, 12)
        self.assertEqual(run_main(part2, text), (0, f"{expected}\n", ""))
        self.assertNotEqual(expected, reference_password("WordPass", 3, 12))

    def test_errors_go_to_stderr_with_exit_code_one(self) -> None:
        cases = {
            "missing file": (None, "Error: "),
            "empty file": ("", "Error: the input contains no parameters\n"),
            "malformed line": ("Seed abcde\n", "Error: line 1: expected 'Name: value'\n"),
            "missing parameter": ("Seed: abcde\nPassword start: 60\n", "Error: missing Password length\n"),
            "zero length": ("Seed: abcde\nPassword start: 60\nPassword length: 0\n", "Error: line 3: Password length must be at least 1, got 0\n"),
            "one-letter seed": (
                "Seed: q\nPassword start: 1\nPassword length: 1\n",
                "Error: position 100000000000001 is never created: with a one-character seed, "
                "step 2 needs characters 2 to 3, but the sequence has only 2\n",
            ),
        }
        for name, (text, message) in cases.items():
            with self.subTest(name):
                exit_code, stdout, stderr = run_main(part2, text)
                self.assertEqual((exit_code, stdout), (1, ""))
                if name == "missing file":
                    self.assertTrue(stderr.startswith(message), stderr)
                else:
                    self.assertEqual(stderr, message)

    def test_parsing_errors_match_part1(self) -> None:
        for text in ("", "Seed abcde\n", "Seed: abcde\nPassword start: 60\n", "Seed: ab1\nPassword start: 1\nPassword length: 1\n"):
            with self.subTest(text=text):
                self.assertEqual(run_main(part2, text), run_main(part1, text))

    def test_part1_input_conventions_are_reused(self) -> None:
        self.assertIs(part2.INPUT_PATH, part1.INPUT_PATH)
        self.assertIs(part2.parse_parameters, part1.parse_parameters)
        self.assertIs(part2.Parameters, part1.Parameters)


if __name__ == "__main__":
    unittest.main()
