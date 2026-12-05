"""Synthetic performance benchmark for Day 5, Part 2.

Times part2.reachable_values on generated button sets only; it never reads
input.txt. Run from the repository root:

    python3 "Day 5 - Rhythmic Factory/benchmark_part2.py"
"""

import random
import time

import part2

OFFICIAL_BUTTONS = "[9] [*9] [/2] [1->9] [oct] [bksp]"
ALL_DIGITS = " ".join(f"[{digit}]" for digit in range(10))
RANDOM_BUTTON_COUNTS = (10, 50, 100, 500, 1_000)


def cyclic_buttons(copies: int) -> str:
    """Every digit plus buttons that loop back, each repeated several times."""
    labels = [str(digit) for digit in range(10)] + ["bksp", "*1", "/1", "oct", "0->0"]
    return " ".join(f"[{label}]" for label in labels * copies)


def random_buttons(count: int, generator: random.Random) -> str:
    """A reproducible mix of all six operation types."""
    makers = [
        lambda: str(generator.randint(0, 99)),
        lambda: f"*{generator.randint(0, 12)}",
        lambda: f"/{generator.randint(1, 12)}",
        lambda: f"{generator.randint(0, 9)}->{generator.randint(0, 99)}",
        lambda: "oct",
        lambda: "bksp",
    ]
    return " ".join(f"[{generator.choice(makers)()}]" for _ in range(count))


def main() -> None:
    generator = random.Random(2026)
    workloads = {
        "Official example": OFFICIAL_BUTTONS,
        "Every digit (complete state space)": ALL_DIGITS,
        "Cycles and duplicates (15 buttons x 10)": cyclic_buttons(10),
    }
    for count in RANDOM_BUTTON_COUNTS:
        workloads[f"Random mix of {count:,} buttons"] = random_buttons(count, generator)

    print("| Workload | Buttons B | Reachable V | Presses V x B | Seconds |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for name, buttons in workloads.items():
        operations = part2.parse_operations(buttons)
        start = time.perf_counter()
        values = part2.reachable_values(operations)
        elapsed = time.perf_counter() - start
        presses = len(values) * len(operations)
        print(
            f"| {name} | {len(operations):,} | {len(values):,} | {presses:,} | {elapsed:.3f} |",
            flush=True,
        )


if __name__ == "__main__":
    main()
