"""Synthetic performance benchmark for Day 8, Part 1.

Times sequence generation and password extraction on generated seeds only;
it never reads input.txt. Peak memory is measured in a separate run with
tracemalloc, so that tracing does not slow down the timed runs. Every step
count and length is checked against the triangular-number formula, and the
smaller cases are also checked against the literal reference from the tests.
Run from the repository root:

    python3 "Day 8 - Word Pass/benchmark_part1.py"
"""

import random
import string
import time
import tracemalloc
from math import isqrt

import part1
import test_part1

REQUIRED_LENGTHS = (1_000, 10_000, 100_000, 1_000_000, 10_000_000)
SHAPE_SCALE = 1_000_000
REFERENCE_LIMIT = 100_000
REPEATS = 3
PASSWORD_LENGTH = 8


def expected_steps(seed_length: int, last_position: int) -> int:
    """The smallest N with S + N(N + 1)/2 >= R, from the formula rather than by simulation."""
    shortfall = last_position - seed_length
    if shortfall <= 0:
        return 0
    steps = (isqrt(8 * shortfall + 1) - 1) // 2
    return steps if steps * (steps + 1) // 2 == shortfall else steps + 1


def length_after(seed_length: int, steps: int) -> int:
    return seed_length + steps * (steps + 1) // 2


def timed_run(parameters: part1.Parameters) -> tuple[float, float, list[str], int, str]:
    """Run generation and extraction once; return both times, the sequence, the steps and the password."""
    last_position = part1.required_length(parameters.password_start, parameters.password_length)
    start = time.perf_counter()
    sequence, steps = part1.generate_sequence(parameters.seed, last_position)
    generated = time.perf_counter()
    password = part1.extract_password(sequence, parameters.password_start, parameters.password_length)
    extracted = time.perf_counter()
    return generated - start, extracted - generated, sequence, steps, password


def peak_memory(parameters: part1.Parameters) -> int:
    """Peak bytes allocated while solving, measured with tracemalloc in its own run."""
    tracemalloc.start()
    try:
        part1.find_password(parameters)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def measure(case: str, parameters: part1.Parameters) -> str:
    """Time a case (best of REPEATS), check it against the formula, and return its table row."""
    runs = [timed_run(parameters) for _ in range(REPEATS)]
    generate_seconds = min(run[0] for run in runs)
    extract_seconds = min(run[1] for run in runs)
    _, _, sequence, steps, password = runs[0]

    seed_length = len(parameters.seed)
    last_position = part1.required_length(parameters.password_start, parameters.password_length)
    if steps != expected_steps(seed_length, last_position) or len(sequence) != length_after(seed_length, steps):
        raise AssertionError(f"{case}: {steps} steps and {len(sequence):,} characters disagree with the formula")
    if last_position <= REFERENCE_LIMIT:
        expected = test_part1.reference_password(parameters.seed, parameters.password_start, parameters.password_length)
        if password != expected:
            raise AssertionError(f"{case}: the password disagrees with the reference")
    del runs, sequence

    peak = peak_memory(parameters)
    return (
        f"| {case} | {seed_length:,} | {parameters.password_start:,} | {parameters.password_length:,} "
        f"| {last_position:,} | {length_after(seed_length, steps):,} | {steps:,} | {steps * (steps + 1) // 2:,} "
        f"| {generate_seconds * 1000:.3f} | {extract_seconds * 1000:.3f} | {(generate_seconds + extract_seconds) * 1000:.3f} "
        f"| {peak / 1_000_000:.1f} |"
    )


def print_table(title: str, rows) -> None:
    print(f"\n{title}\n")
    print(
        "| Case | Seed S | Start P | Length K | Required R | Generated L | Steps N | Appended "
        "| Generate (ms) | Extract (ms) | Total (ms) | Peak memory (MB) |"
    )
    print("| --- |" + " ---: |" * 11)
    for row in rows:
        print(row, flush=True)


def main() -> None:
    generator = random.Random(2026)
    seed = "".join(generator.choice(string.ascii_lowercase) for _ in range(5))
    long_seed = "".join(generator.choice(string.ascii_lowercase) for _ in range(SHAPE_SCALE))
    boundary_steps = expected_steps(len(seed), SHAPE_SCALE)
    boundary = length_after(len(seed), boundary_steps)

    print(f"Seed for every case except the long seed: {seed}")
    print_table(
        f"1. Increasing required length (an {PASSWORD_LENGTH}-character password at the far end)",
        (
            measure(f"R = {last:,}", part1.Parameters(seed, last - PASSWORD_LENGTH + 1, PASSWORD_LENGTH))
            for last in REQUIRED_LENGTHS
        ),
    )
    shapes = [
        ("Near the beginning", part1.Parameters(seed, 1, PASSWORD_LENGTH)),
        ("Near a distant position", part1.Parameters(seed, SHAPE_SCALE - PASSWORD_LENGTH + 1, PASSWORD_LENGTH)),
        ("Large password", part1.Parameters(seed, SHAPE_SCALE // 2 + 1, SHAPE_SCALE // 2)),
        ("Inside a long seed", part1.Parameters(long_seed, SHAPE_SCALE // 2, PASSWORD_LENGTH)),
        ("Ending exactly at a boundary", part1.Parameters(seed, boundary - PASSWORD_LENGTH + 1, PASSWORD_LENGTH)),
        ("Ending one past that boundary", part1.Parameters(seed, boundary - PASSWORD_LENGTH + 2, PASSWORD_LENGTH)),
    ]
    print_table(f"2. Password shapes around {SHAPE_SCALE:,} characters", (measure(name, p) for name, p in shapes))


if __name__ == "__main__":
    main()
