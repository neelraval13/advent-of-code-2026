"""Synthetic performance benchmark for Day 8, Part 2.

Uses only the official example and generated seeds; it never reads
input.txt. Each operation is timed as the best of 5 repeats of a batch of
calls lasting at least 0.05 seconds, divided by the batch size, so even
microsecond operations are well above the timer's resolution. Peak memory is measured in separate runs with
tracemalloc, so tracing does not slow down the timed runs. Results are
checked against the binary-search reference from the tests, and against
Part 1 where Part 1 can reach. Run from the repository root:

    python3 "Day 8 - Word Pass/benchmark_part2.py"
"""

import math
import random
import string
import timeit
import tracemalloc

import part1
import part2
import test_part2

POSITION_EXPONENTS = (3, 6, 9, 12, 14, 18, 30, 100)
PASSWORD_LENGTHS = (1, 8, 16, 100, 1_000, 10_000, 100_000)
REFERENCE_LENGTH_LIMIT = 10_000
FORWARD_LENGTHS = (1_000, 10_000, 100_000, 1_000_000, 10_000_000)
BOUNDARY_STEPS = (10**8 + 7, 10**15 + 3, 10**16 + 1, 10**30 + 9, 10**50 + 1, 10**100 + 3)
SHORT_PASSWORD = 8
PART1_BYTES_PER_CHARACTER = 88.5e6 / 10_001_633  # measured by benchmark_part1.py at R = 10,000,000


def best_time(function) -> float:
    """Seconds per call: the best of 5 repeats of a batch of calls lasting at least 0.05 seconds."""
    timer = timeit.Timer(function)
    number = 1
    while timer.timeit(number) < 0.05:
        number *= 4
    return min(timer.repeat(repeat=5, number=number)) / number


def peak_memory(function) -> int:
    """Peak bytes traced while running function once, after one untraced warm-up call."""
    function()
    tracemalloc.start()
    try:
        function()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def size(bytes_used: int) -> str:
    if bytes_used < 10_000:
        return f"{bytes_used:,} B"
    if bytes_used < 10_000_000:
        return f"{bytes_used / 1e3:,.0f} kB"
    return f"{bytes_used / 1e6:,.1f} MB"


def mapping_counts(seed_length: int, start: int, length: int) -> tuple[int, float, int]:
    """Maximum, mean and total backward mappings over the password's characters (untimed)."""
    counts = [len(part2.trace_to_seed(position, seed_length)) - 1 for position in range(start, start + length)]
    return max(counts), sum(counts) / len(counts), sum(counts)


def magnitude(number: int) -> str:
    """Write a number just above a power of ten as 10^k + c."""
    exponent = len(str(number)) - 1
    rest = number - 10**exponent
    return (f"10^{exponent}" + (f" + {rest}" if rest else "")) if rest < 1_000 else f"{number:,}"


def error(difference: int) -> str:
    if difference == 0:
        return "correct"
    return f"wrong by {difference:+,}" if abs(difference) < 10**6 else f"wrong by about {difference:+.1e}"


def table(title: str, header: list[str], rows) -> None:
    print(f"\n{title}\n")
    print("| " + " | ".join(header) + " |")
    print("| --- |" + " ---: |" * (len(header) - 1))
    for row in rows:
        print("| " + " | ".join(row) + " |", flush=True)


def increasing_positions(seed: str):
    for exponent in POSITION_EXPONENTS:
        start = 10**exponent
        password = part2.retrieve_password(seed, start, SHORT_PASSWORD)
        if password != test_part2.reference_password(seed, start, SHORT_PASSWORD):
            raise AssertionError(f"10^{exponent}: disagrees with the binary-search reference")
        most, mean, total = mapping_counts(len(seed), start, SHORT_PASSWORD)
        seconds = best_time(lambda: part2.retrieve_password(seed, start, SHORT_PASSWORD))
        memory = peak_memory(lambda: part2.retrieve_password(seed, start, SHORT_PASSWORD))
        yield [f"10^{exponent}", str(len(seed)), str(SHORT_PASSWORD), str(most), f"{mean:.2f}", str(total),
               f"{seconds * 1e6:,.1f}", size(memory)]


def increasing_lengths(seed: str, start: int):
    for length in PASSWORD_LENGTHS:
        password = part2.retrieve_password(seed, start, length)
        checked = "yes" if length <= REFERENCE_LENGTH_LIMIT else "no (too slow for the reference)"
        if length <= REFERENCE_LENGTH_LIMIT and password != test_part2.reference_password(seed, start, length):
            raise AssertionError(f"length {length}: disagrees with the binary-search reference")
        if len(password) != length:
            raise AssertionError(f"length {length}: got {len(password)} characters")
        _, mean, total = mapping_counts(len(seed), start, length)
        seconds = best_time(lambda: part2.retrieve_password(seed, start, length))
        memory = peak_memory(lambda: part2.retrieve_password(seed, start, length))
        yield [f"{length:,}", f"{mean:.2f}", f"{total:,}", f"{seconds * 1000:,.3f}", f"{seconds / length * 1e6:.2f}",
               size(memory), checked]


def forward_versus_backward(seed: str):
    for last in FORWARD_LENGTHS:
        start = last - SHORT_PASSWORD + 1
        parameters = part1.Parameters(seed, start, SHORT_PASSWORD)
        forward = part1.find_password(parameters)
        backward = part2.retrieve_password(seed, start, SHORT_PASSWORD)
        most, mean, _ = mapping_counts(len(seed), start, SHORT_PASSWORD)
        forward_seconds = best_time(lambda: part1.find_password(parameters))
        backward_seconds = best_time(lambda: part2.retrieve_password(seed, start, SHORT_PASSWORD))
        forward_memory = peak_memory(lambda: part1.find_password(parameters))
        backward_memory = peak_memory(lambda: part2.retrieve_password(seed, start, SHORT_PASSWORD))
        yield [f"{last:,}", "yes" if forward == backward else "NO", f"{most} / {mean:.2f}",
               f"{forward_seconds * 1000:,.3f}", f"{backward_seconds * 1000:,.4f}", f"{forward_seconds / backward_seconds:,.0f}",
               size(forward_memory), size(backward_memory)]


def exact_boundaries(seed_length: int):
    """Positions on and next to the triangular boundaries of huge steps, compared with exact and float methods."""
    for step in BOUNDARY_STEPS:
        last = seed_length + step * (step + 1) // 2
        for label, position, expected in (("first of step n", last - step + 1, step), ("last of step n", last, step),
                                          ("first of step n + 1", last + 1, step + 1)):
            exact = part2.find_creation_step(position, seed_length)
            if exact != expected or test_part2.reference_step(position, seed_length) != expected:
                raise AssertionError(f"step {step}, {label}: exact method gave {exact}")
            # For comparison only: the same formula evaluated with floating point, which production never does.
            floating = math.ceil((math.sqrt(1 + 8 * (position - seed_length)) - 1) / 2)
            seconds = best_time(lambda: part2.trace_to_seed(position, seed_length))
            yield [magnitude(step), label, str(len(str(position))), "yes" if int(float(position)) == position else "no",
                   error(exact - expected), error(floating - expected),
                   str(len(part2.trace_to_seed(position, seed_length)) - 1), f"{seconds * 1e6:,.1f}"]


def main() -> None:
    generator = random.Random(2026)
    seed = "".join(generator.choice(string.ascii_lowercase) for _ in range(5))
    print(f"Synthetic seed: {seed}")
    print(
        f"Direct simulation to 10^14 characters (estimate, not attempted): about "
        f"{10**14 * PART1_BYTES_PER_CHARACTER / 1e12:,.0f} TB at Part 1's measured "
        f"{PART1_BYTES_PER_CHARACTER:.2f} bytes per character"
    )

    official = part2.find_offset_password(part1.Parameters("abcde", 60, 8))
    print(f"Official example: {official}, first character traced through {part2.trace_to_seed(100_000_000_000_060, 5)}")

    table("A. Increasing start positions (8-character password)",
          ["Start P", "Seed S", "Length K", "Most mappings", "Mean mappings", "Total mappings", "Time (µs)", "Peak memory"],
          increasing_positions(seed))
    table("B. Increasing password length at P = 10^14",
          ["Length K", "Mean mappings", "Total mappings", "Time (ms)", "Per character (µs)", "Peak memory", "Checked by reference"],
          increasing_lengths(seed, 10**14))
    table("C. Forward simulation (Part 1) versus backward tracing (Part 2), no offset, 8 characters ending at R",
          ["Required R", "Same password", "Mappings (most / mean)", "Forward (ms)", "Backward (ms)", "Speedup",
           "Forward peak", "Backward peak"],
          forward_versus_backward(seed))
    table("D. Exact triangular boundaries of huge steps",
          ["Step n", "Position", "Digits", "Exact as float", "Integer method", "Float method (comparison only)", "Mappings", "Trace time (µs)"],
          exact_boundaries(len(seed)))


if __name__ == "__main__":
    main()
