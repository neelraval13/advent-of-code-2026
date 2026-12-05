"""Synthetic performance benchmark for Day 4, Part 2.

Times part2.solve on generated documents only; it never reads input.txt.
Optional arguments set the combined barcode lengths, for example:

    python3 "Day 4 - Perilous Pier/benchmark_part2.py" 1000 2000
"""

import random
import sys
import time

import part2
from part1 import COLOURS, UNKNOWN

DEFAULT_LENGTHS = (2_000, 4_000, 8_000, 16_000)
WILDCARD_SHARES = (0.0, 0.5, 0.9)
LINE_WIDTH = 60


def repeating_barcode(
    length: int, pattern_length: int, wildcard_share: float, generator: random.Random
) -> str:
    """Repeat a random pattern, hiding about wildcard_share of the characters."""
    pattern = [generator.choice(COLOURS) for _ in range(pattern_length)]
    return "".join(
        UNKNOWN if generator.random() < wildcard_share else pattern[index % pattern_length]
        for index in range(length)
    )


def worst_case_barcode(length: int, wildcard_share: float, generator: random.Random) -> str:
    """Return red everywhere except a final blue, with some characters hidden.

    Every shorter length is rejected only at the final blue, after all the
    other known characters have been checked.
    """
    reds = "".join(
        UNKNOWN if generator.random() < wildcard_share else "r" for _ in range(length - 1)
    )
    return reds + "b"


def as_document(barcode: str) -> str:
    """Split a barcode into lines, as an input file would be."""
    lines = [barcode[start : start + LINE_WIDTH] for start in range(0, len(barcode), LINE_WIDTH)]
    return "\n".join(lines) + "\n"


def main() -> None:
    lengths = [int(argument) for argument in sys.argv[1:]] or DEFAULT_LENGTHS
    generator = random.Random(2026)
    print("| Length N | Wildcards | Workload | Known M | Minimum | Seconds |")
    print("| ---: | ---: | --- | ---: | ---: | ---: |")
    for length in lengths:
        for wildcard_share in WILDCARD_SHARES:
            workloads = {
                "pattern of 16": repeating_barcode(length, 16, wildcard_share, generator),
                "pattern of N/10": repeating_barcode(length, length // 10, wildcard_share, generator),
                "pattern of N/2": repeating_barcode(length, length // 2, wildcard_share, generator),
                "worst case": worst_case_barcode(length, wildcard_share, generator),
            }
            for name, barcode in workloads.items():
                document = as_document(barcode)
                start = time.perf_counter()
                minimum = part2.solve(document)
                elapsed = time.perf_counter() - start
                known = len(barcode) - barcode.count(UNKNOWN)
                print(
                    f"| {length:,} | {wildcard_share:.0%} | {name} | {known:,} "
                    f"| {minimum:,} | {elapsed:.3f} |",
                    flush=True,
                )


if __name__ == "__main__":
    main()
