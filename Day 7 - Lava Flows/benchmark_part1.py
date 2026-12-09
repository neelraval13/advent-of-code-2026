"""Synthetic performance benchmark for Day 7, Part 1.

Times parsing and dependency resolution on generated inputs only; it never
reads input.txt. Run from the repository root:

    python3 "Day 7 - Lava Flows/benchmark_part1.py"
"""

import random
import time

import part1

CHAIN_LENGTHS = (100, 1_000, 10_000, 100_000)
UNRELATED_COUNTS = (0, 10_000, 100_000, 1_000_000)
FIXED_CHAIN_LENGTH = 1_000
LADDER_RUNGS = (10, 100, 1_000, 10_000)


def location_names(count: int, start: int = 0) -> list[str]:
    """Return count distinct capital-letter names (A, ..., Z, AA, ...), never SHOVEL."""
    names = []
    index = start
    while len(names) < count:
        letters = []
        remaining = index + 1
        while remaining:
            remaining, remainder = divmod(remaining - 1, 26)
            letters.append(chr(ord("A") + remainder))
        name = "".join(reversed(letters))
        if name != "SHOVEL":
            names.append(name)
        index += 1
    return names


def chain(length: int) -> list[str]:
    """SHOVEL at the end of a chain of relative offsets from one fixed location."""
    names = location_names(length) + ["SHOVEL"]
    lines = [f"{names[0]} is at -7,3"]
    lines += [f"{name} is +1,-2 from {previous}" for previous, name in zip(names, names[1:])]
    return lines


def unrelated(count: int) -> list[str]:
    """Definitions SHOVEL never needs: fixed points, undefined references and cycles."""
    names = location_names(count, start=10_000_000)
    lines = []
    for index, name in enumerate(names):
        kind = index % 3
        if kind == 0:
            lines.append(f"{name} is at {index},{-index}")
        elif kind == 1:
            lines.append(f"{name} is +1,-1 from NOWHERE")
        else:
            lines.append(f"{name} is between {names[index - 1]} and {name}")
    return lines


def diamond_ladder(rungs: int) -> list[str]:
    """Each rung splits into two paths and joins them again, so 2**rungs paths reach the base."""
    lines = ["BASE is at 0,0"]
    previous = "BASE"
    names = location_names(3 * rungs, start=1_000_000)
    for left, right, joined in zip(names[0::3], names[1::3], names[2::3]):
        lines += [f"{left} is +1,+0 from {previous}", f"{right} is +0,+1 from {previous}"]
        lines.append(f"{joined} is between {left} and {right}")
        previous = joined
    lines.append(f"SHOVEL is +0,+0 from {previous}")
    return lines


def measure(lines: list[str], generator: random.Random) -> tuple[int, float, float, int]:
    """Shuffle and solve one input; return definitions, parse time, resolve time and evaluations."""
    generator.shuffle(lines)
    text = "\n".join(lines)

    start = time.perf_counter()
    instructions = part1.parse_instructions(text)
    parse_seconds = time.perf_counter() - start

    start = time.perf_counter()
    part1.resolve_location(instructions, "SHOVEL")
    resolve_seconds = time.perf_counter() - start

    # Count evaluations in a separate, untimed run.
    evaluations = 0
    original_evaluate = part1.evaluate

    def counting_evaluate(instruction, resolved):
        nonlocal evaluations
        evaluations += 1
        return original_evaluate(instruction, resolved)

    part1.evaluate = counting_evaluate
    try:
        part1.resolve_location(instructions, "SHOVEL")
    finally:
        part1.evaluate = original_evaluate
    return len(instructions), parse_seconds, resolve_seconds, evaluations


def print_table(title: str, rows: list[tuple]) -> None:
    print(f"\n{title}\n")
    print("| Case | Definitions N | Reachable K | Edges D | Depth L | Parse (s) | Resolve (s) | Total (s) | Evaluations |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for case, n, k, d, depth, parse_seconds, resolve_seconds, evaluations in rows:
        print(
            f"| {case} | {n:,} | {k:,} | {d:,} | {depth:,} | {parse_seconds:.3f} | {resolve_seconds:.3f} "
            f"| {parse_seconds + resolve_seconds:.3f} | {evaluations:,} |",
            flush=True,
        )


def main() -> None:
    generator = random.Random(2026)

    rows = []
    for length in CHAIN_LENGTHS:
        n, parse_seconds, resolve_seconds, evaluations = measure(chain(length), generator)
        rows.append((f"Chain of {length:,}", n, length + 1, length, length + 1, parse_seconds, resolve_seconds, evaluations))
    print_table("Deep dependency chains", rows)

    rows = []
    for count in UNRELATED_COUNTS:
        lines = chain(FIXED_CHAIN_LENGTH) + unrelated(count)
        n, parse_seconds, resolve_seconds, evaluations = measure(lines, generator)
        k = FIXED_CHAIN_LENGTH + 1
        rows.append((f"{count:,} unrelated", n, k, k - 1, k, parse_seconds, resolve_seconds, evaluations))
    print_table(f"Unrelated definitions around a fixed chain of {FIXED_CHAIN_LENGTH:,}", rows)

    rows = []
    for rungs in LADDER_RUNGS:
        n, parse_seconds, resolve_seconds, evaluations = measure(diamond_ladder(rungs), generator)
        rows.append((f"{rungs:,} rungs (2^{rungs} paths)", n, 3 * rungs + 2, 4 * rungs + 1, 2 * rungs + 2, parse_seconds, resolve_seconds, evaluations))
    print_table("Shared dependencies: diamond ladders", rows)


if __name__ == "__main__":
    main()
