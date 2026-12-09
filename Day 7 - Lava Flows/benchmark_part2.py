"""Synthetic performance benchmark for Day 7, Part 2.

Times parsing, component discovery, elimination and target reduction on
generated systems only; it never reads input.txt. Row operations and row
sizes are counted in a separate, untimed run. Run from the repository root:

    python3 "Day 7 - Lava Flows/benchmark_part2.py"
"""

import random
import time

import part2

CHAIN_SIZES = (1_000, 10_000, 100_000)
HIDDEN_PAIRS = (100, 1_000, 10_000)
RING_SIZES = (100, 1_000, 10_000)
UNRELATED_COUNTS = (0, 10_000, 100_000, 300_000)
FIXED_PAIRS = 100
GRID_SIDES = (5, 10, 20, 30, 40)

HEADER = (
    "| Case | Variables | Equations | Component V / E | Rank R | Free V − R | Nonzeros S | Basis nonzeros "
    "| Largest row | Row operations | Parse (s) | Component (s) | Eliminate (s) | Reduce (s) | Total (s) |"
)


def location_names(count: int, start: int = 0) -> list[str]:
    """Return count distinct capital-letter names (A, ..., Z, AA, ...), never X or SHOVEL."""
    names = []
    index = start
    while len(names) < count:
        letters = []
        remaining = index + 1
        while remaining:
            remaining, remainder = divmod(remaining - 1, 26)
            letters.append(chr(ord("A") + remainder))
        name = "".join(reversed(letters))
        if name not in ("X", "SHOVEL"):
            names.append(name)
        index += 1
    return names


def ordered_name(index: int, width: int = 4) -> str:
    """A fixed-width name, so alphabetical order is the same as numeric order (AAAA, AAAB, ...)."""
    letters = []
    for _ in range(width):
        index, remainder = divmod(index, 26)
        letters.append(chr(ord("A") + remainder))
    return "".join(reversed(letters))


def chain(size: int, generator: random.Random) -> list[str]:
    """A fully determined sparse chain: each link is written in a random direction; X hangs off the end."""
    names = location_names(size)
    lines = [f"{names[0]} is at 0,0"]
    for previous, name in zip(names, names[1:]):
        if generator.random() < 0.5:
            lines.append(f"{name} is +1,+2 from {previous}")
        else:
            lines.append(f"{previous} is -1,-2 from {name}")
    lines.append(f"{names[-1]} is +3,+4 from X")
    return lines


def hidden_pairs(pairs: int, start: int = 0) -> list[str]:
    """One free location per pair, yet X is fixed: in each pair, A and D both lie halfway between B and C."""
    names = iter(location_names(5 * pairs, start))
    lines = []
    current = ""
    for pair in range(pairs):
        a, b, c, d = (next(names) for _ in range(4))
        lines += [f"{a} is at {2 * pair},{-2 * pair}", f"{a} is between {b} and {c}", f"{d} is between {c} and {b}"]
        if pair == 0:
            current = d
        else:
            joined = next(names)
            lines.append(f"{joined} is between {current} and {d}")
            current = joined
    lines.append(f"{current} is +1,+1 from X")
    return lines


def ring(size: int) -> list[str]:
    """Each ring location is halfway between its neighbours, so all are equal; one anchor fixes them.

    Every midpoint has two unknowns once the anchor is known, so single-unknown
    propagation stalls immediately, but elimination fixes X.
    """
    names = [ordered_name(index) for index in range(size)]
    lines = [f"{name} is between {names[index - 1]} and {names[(index + 1) % size]}" for index, name in enumerate(names)]
    lines += [f"{names[0]} is at 7,-7", f"{names[size // 2]} is +3,+4 from X"]
    return lines


def unrelated(count: int) -> list[str]:
    """Lines X never connects to: conflicting pairs, undefined references and loose midpoints."""
    names = location_names(3 * count, start=10_000_000)
    lines = []
    for index in range(count):
        a, b, c = names[3 * index : 3 * index + 3]
        kind = index % 3
        if kind == 0:
            lines += [f"{a} is at 1,1", f"{a} is at 2,2"]
        elif kind == 1:
            lines.append(f"{a} is +1,-1 from {b}")
        else:
            lines.append(f"{a} is between {b} and {c}")
    return lines


def grid(side: int) -> list[str]:
    """A side × side grid where every interior point is the midpoint of its row and column neighbours.

    Names follow row-major order, so elimination fills in the band between
    neighbouring rows. The corners fix a linear surface; X hangs off the centre.
    """
    def name(row: int, column: int) -> str:
        return ordered_name(row * side + column)

    lines = []
    for row in range(side):
        for column in range(1, side - 1):
            lines.append(f"{name(row, column)} is between {name(row, column - 1)} and {name(row, column + 1)}")
            lines.append(f"{name(column, row)} is between {name(column - 1, row)} and {name(column + 1, row)}")
    last = side - 1
    for row, column in ((0, 0), (0, last), (last, 0), (last, last)):
        lines.append(f"{name(row, column)} is at {2 * row + column},{row - 3 * column}")
    lines.append(f"{name(side // 2, side // 2)} is +1,+1 from X")
    return lines


def count_elimination(component: list[part2.Equation]) -> tuple[int, int]:
    """Untimed: eliminate again, counting row operations and the largest row seen after any of them."""
    operations = 0
    largest = max(len(equation.coefficients) for equation in component)
    original = part2.subtract_row

    def counting_subtract_row(coefficients, factor, row):
        nonlocal operations, largest
        original(coefficients, factor, row)
        operations += 1
        largest = max(largest, len(coefficients))

    part2.subtract_row = counting_subtract_row
    try:
        part2.eliminate(component)
    finally:
        part2.subtract_row = original
    return operations, largest


def measure(case: str, lines: list[str], generator: random.Random) -> str:
    """Shuffle and solve one system for X; return its table row."""
    generator.shuffle(lines)
    text = "\n".join(lines)

    start = time.perf_counter()
    equations = part2.parse_equations(text)
    parsed = time.perf_counter()
    index = part2.build_index(equations)
    component = [equations[position] for position in part2.connected_equations(equations, index, "X")]
    found = time.perf_counter()
    basis = part2.eliminate(component)
    eliminated = time.perf_counter()
    coordinates = part2.reduce_target(basis, "X")
    reduced = time.perf_counter()
    if coordinates is None:
        raise AssertionError(f"{case}: X should be determined")

    operations, largest = count_elimination(component)
    variables = len({location for equation in component for location in equation.coefficients})
    initial = sum(len(equation.coefficients) for equation in component)
    stored = sum(len(row.coefficients) for row in basis.values())
    times = (parsed - start, found - parsed, eliminated - found, reduced - eliminated, reduced - start)
    return (
        f"| {case} | {len(index):,} | {len(equations):,} | {variables:,} / {len(component):,} | {len(basis):,} "
        f"| {variables - len(basis):,} | {initial:,} | {stored:,} | {largest:,} | {operations:,} | "
        + " | ".join(f"{seconds:.3f}" for seconds in times)
        + " |"
    )


def print_table(title: str, rows) -> None:
    print(f"\n{title}\n")
    print(HEADER)
    print("| --- |" + " ---: |" * 14)
    for row in rows:
        print(row, flush=True)


def main() -> None:
    generator = random.Random(2026)
    print_table("1. Sparse chains", (measure(f"Chain of {size:,}", chain(size, generator), generator) for size in CHAIN_SIZES))
    print_table(
        "2. Underdetermined, with X fixed (hidden pairs)",
        (measure(f"{pairs:,} pairs", hidden_pairs(pairs), generator) for pairs in HIDDEN_PAIRS),
    )
    print_table(
        "3. Beyond single-unknown propagation (midpoint rings)",
        (measure(f"Ring of {size:,}", ring(size), generator) for size in RING_SIZES),
    )
    print_table(
        f"4. Unrelated equations around {FIXED_PAIRS} hidden pairs",
        (
            measure(f"{count:,} unrelated", hidden_pairs(FIXED_PAIRS) + unrelated(count), generator)
            for count in UNRELATED_COUNTS
        ),
    )
    print_table("5. Fill-in (midpoint grids)", (measure(f"{side} × {side} grid", grid(side), generator) for side in GRID_SIDES))


if __name__ == "__main__":
    main()
