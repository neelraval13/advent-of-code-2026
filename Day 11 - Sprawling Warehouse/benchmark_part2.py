"""Synthetic performance benchmark for Day 11, Part 2.

Uses only the official example and generated programs; it never reads
input.txt. Every answer is checked before it is timed, against the known
solutions of the program's family, a forward run, or an exhaustive forward
search. Times are the fastest of at least five runs (three for runs longer
than a second), and peak memory is traced in separate runs; both use Part
1's benchmark helpers. Candidate counts come from a separate untimed pass,
because the solver itself records nothing. Tables A to F measure the
set-based solver, and tables G to I compare it with the interval solver.
Sets are skipped where they would have to hold too many values. Run from
the repository root:

    python3 "Day 11 - Sprawling Warehouse/benchmark_part2.py"
"""

import random

import part1
import part2
import test_part2 as families
from benchmark_part1 import best_time, milliseconds, peak_memory, per_instruction, size_text, table
from part1 import Instruction

UNCONDITIONAL_SIZES = (100, 1_000, 10_000, 100_000, 1_000_000)
PROFILE_STEPS = 12
DOUBLINGS = (4, 8, 10, 12, 14, 16, 18)
CALCULATED_DOUBLINGS = (24, 30, 40)
DIGITS = (10, 100, 1_000, 4_000)
SET_VISIT_LIMIT = 5_000_000  # the set solver is skipped above this number of candidate visits


def profile(instructions: list[Instruction], target: int) -> list[int]:
    """Return the number of candidates at the start and after each undone instruction, until none are left."""
    candidates = {target}
    sizes = [1]
    for instruction in reversed(instructions):
        candidates = part2.reverse_instruction(candidates, instruction)
        sizes.append(len(candidates))
        if not candidates:
            break
    return sizes


def reverse_with_lists(instructions: list[Instruction], target: int) -> list[int]:
    """The same search without sets. No value can appear twice, so no duplicates need to be removed."""
    candidates = [target]
    for instruction in reversed(instructions):
        candidates = [before for output in candidates for before in part2.valid_predecessors(output, instruction)]
    return candidates


def unconditional_program(size: int) -> list[str]:
    generator = random.Random(size)
    return [families.operation_text(generator.random() < 0.5, generator.randint(-1000, 1000)) for _ in range(size)]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def official_example() -> None:
    lines, target = families.OFFICIAL_EXAMPLE.splitlines(), part2.TARGET
    instructions = families.parse(lines)
    require(part2.reverse_program(instructions) == families.OFFICIAL_INITIAL_VALUES, "official example")
    sizes = profile(instructions, target)
    require(sizes[1:] == families.OFFICIAL_SIZES, "official sizes")
    table("A. Official example, from the last instruction to the first", ["Undone instruction", "Candidates before", "Candidates after"],
          ([f"`{line}`", str(before), str(after)] for line, before, after in zip(reversed(lines), sizes, sizes[1:])))
    print(f"\nFinal {sizes[-1]}, largest {max(sizes)}, candidate visits {sum(sizes[:-1])}, "
          f"parsing {milliseconds(best_time(lambda: families.parse(lines)))} ms, "
          f"reverse execution {milliseconds(best_time(lambda: part2.reverse_program(instructions)))} ms, "
          f"peak memory {size_text(peak_memory(lambda: part2.reverse_program(instructions)))}")


def unconditional_row(size: int) -> list[str]:
    lines = unconditional_program(size)
    instructions = families.parse(lines)
    (solution,) = part2.reverse_program(instructions)
    require(families.forward_result(lines, solution) == part2.TARGET, "unconditional program")
    parse, reverse = best_time(lambda: families.parse(lines)), best_time(lambda: part2.reverse_program(instructions))
    return [f"{size:,}", milliseconds(parse), milliseconds(reverse), per_instruction(reverse, size),
            size_text(peak_memory(lambda: families.parse(lines))), size_text(peak_memory(lambda: part2.reverse_program(instructions)))]


def workloads():
    """Yield each workload's name, program, and number of solutions, all for the target 2026."""
    for size in (1_000, 10_000, 100_000):
        yield "One predecessor", families.single_predecessor_program(random.Random(size), size, part2.TARGET)[0], 1
    for size in (100, 1_000, 3_000):
        yield "Linear growth", families.linear_program(size, part2.TARGET), size + 1
    for size in (5, 10, 15):
        yield "Exponential growth", families.doubling_program(size, part2.TARGET), 2**size
    for periods in (10, 100, 1_000):
        yield "Growth and pruning", families.sawtooth_program(periods, 10, part2.TARGET), 1
    for size in (1_000, 100_000):
        ending = [families.pruning_line(0, 2**10, part2.TARGET), *families.doubling_program(10, part2.TARGET)]
        yield "Early exhaustion", unconditional_program(size - len(ending)) + ending, 0


def workload_row(name: str, lines: list[str], solutions: int) -> list[str]:
    instructions = families.parse(lines)
    found = part2.reverse_program(instructions)
    require(len(found) == solutions, name)
    for start in random.Random(0).sample(sorted(found), min(10, len(found))):
        require(families.forward_result(lines, start) == part2.TARGET, name)
    sizes = profile(instructions, part2.TARGET)
    visits = sum(sizes[:-1])
    seconds = best_time(lambda: part2.reverse_program(instructions))
    return [name, f"{len(lines):,}", f"{sum(' if ' in line for line in lines):,}", f"{len(sizes) - 1:,}", f"{solutions:,}",
            f"{max(sizes):,}", f"{visits:,}", milliseconds(seconds), per_instruction(seconds, visits),
            size_text(peak_memory(lambda: part2.reverse_program(instructions)))]


def profile_rows():
    target = part2.TARGET
    for name, lines in (
        ("One predecessor", families.single_predecessor_program(random.Random(1), PROFILE_STEPS, target)[0]),
        ("Linear growth", families.linear_program(PROFILE_STEPS, target)),
        ("Exponential growth", families.doubling_program(PROFILE_STEPS, target)),
        ("Growth and pruning", families.sawtooth_program(3, 4, target)[-PROFILE_STEPS:]),
        ("Early exhaustion", unconditional_program(8) + [families.pruning_line(0, 8, target), *families.doubling_program(3, target)]),
    ):
        sizes = [f"{size:,}" for size in profile(families.parse(lines), target)]
        yield [name, *sizes, *["stopped"] * (PROFILE_STEPS + 1 - len(sizes))]


def comparison_row(name: str, lines: list[str], target: int) -> list[str]:
    """Time the reverse search against trying every start, with the reference and with Part 1's faster solver."""
    instructions = families.parse(lines)
    bound = families.search_bound(lines, target)

    def forward_parsed() -> set[int]:
        return {start for start in range(-bound, bound + 1) if part1.execute_program(instructions, start) == target}

    solutions = part2.reverse_program(instructions, target)
    require(families.forward_search(lines, target) == solutions == forward_parsed(), name)
    sizes = profile(instructions, target)
    reverse = best_time(lambda: part2.reverse_program(instructions, target))
    reference, parsed = best_time(lambda: families.forward_search(lines, target)), best_time(forward_parsed)
    return [name, f"{len(lines):,}", f"{2 * bound + 1:,}", f"{len(solutions):,}", f"{sum(sizes[:-1]):,}", f"{(2 * bound + 1) * len(lines):,}",
            milliseconds(reverse), milliseconds(parsed), milliseconds(reference), f"{parsed / reverse:,.2f}×"]


def comparison_programs():
    yield "Official example", families.OFFICIAL_EXAMPLE.splitlines(), part2.TARGET
    yield "One predecessor", families.single_predecessor_program(random.Random(20), 20, 0)[0], 0
    yield "Linear growth", families.linear_program(100, 0), 0
    yield "Exponential growth", families.doubling_program(12, 0), 0
    dense = ["acc = 0 - acc if acc > 0", *families.doubling_program(10, 0)]
    for reflections in (10, 100, 1_000):
        yield "Every start is a solution", ["acc = 0 - acc"] * reflections + dense, 0


def digits_row(digits: int) -> list[str]:
    """90 unconditional instructions with operands of this length, then 10 doublings with steps half as long."""
    generator = random.Random(digits)
    target, scale = 10**digits - 1, 10 ** (digits // 2)
    lines = [families.operation_text(generator.random() < 0.5, generator.randrange(10 ** (digits - 1), 10**digits)) for _ in range(90)]
    lines += families.doubling_program(10, target, scale)
    instructions = families.parse(lines)
    solutions = part2.reverse_program(instructions, target)
    require(len(solutions) == 2**10, "digits: count")
    require(all(part1.execute_program(instructions, start) == target for start in solutions), "digits: forward run")
    visits = sum(profile(instructions, target)[:-1])
    seconds = best_time(lambda: part2.reverse_program(instructions, target))
    return [f"{digits:,}", f"{len(solutions):,}", f"{visits:,}", milliseconds(best_time(lambda: families.parse(lines))), milliseconds(seconds),
            per_instruction(seconds, visits), size_text(peak_memory(lambda: part2.reverse_program(instructions, target)))]


def growth_row(count: int) -> list[str]:
    target = part2.TARGET
    instructions = families.parse(families.doubling_program(count, target))
    solutions = set(range(target - 2**count + 1, target + 1))
    with_lists = reverse_with_lists(instructions, target)
    require(part2.reverse_program(instructions) == solutions == set(with_lists) and len(with_lists) == len(solutions), "doubling")
    with_sets_seconds = best_time(lambda: part2.reverse_program(instructions))
    with_lists_seconds = best_time(lambda: reverse_with_lists(instructions, target))
    memory = peak_memory(lambda: part2.reverse_program(instructions))
    return [str(count), f"{2**count:,}", milliseconds(with_sets_seconds), per_instruction(with_sets_seconds, 2**count - 1), size_text(memory),
            milliseconds(with_lists_seconds), size_text(peak_memory(lambda: reverse_with_lists(instructions, target)))]


def reverse_by_sorting(intervals: list[part2.Interval], instruction: Instruction) -> list[part2.Interval]:
    """Undo one instruction by collecting all intervals in any order, sorting them, and merging neighbours."""
    operand, threshold = instruction.operand, instruction.threshold
    if instruction.subtract:
        undone = [(operand - right, operand - left) for left, right in intervals]
    else:
        undone = [(left - operand, right - operand) for left, right in intervals]
    if instruction.comparison is None:
        return sorted(undone)
    if instruction.comparison == "<":
        pieces = [*part2.clip_below(undone, threshold - 1), *part2.clip_above(intervals, threshold)]
    else:
        pieces = [*part2.clip_above(undone, threshold + 1), *part2.clip_below(intervals, threshold)]
    merged: list[part2.Interval] = []
    for left, right in sorted(pieces):
        if merged and left <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], right))
        else:
            merged.append((left, right))
    return merged


def reverse_by_joining(intervals: list[part2.Interval], instruction: Instruction) -> list[part2.Interval]:
    """Undo one instruction by putting one branch after the other. The threshold separates them, so only one pair can touch."""
    undone, threshold = part2.undo_arithmetic(intervals, instruction), instruction.threshold
    if instruction.comparison is None:
        return list(undone)
    if instruction.comparison == "<":
        lower, upper = list(part2.clip_below(undone, threshold - 1)), list(part2.clip_above(intervals, threshold))
    else:
        lower, upper = list(part2.clip_below(intervals, threshold)), list(part2.clip_above(undone, threshold + 1))
    if lower and upper and lower[-1][1] + 1 == upper[0][0]:
        upper[0] = (lower.pop()[0], upper[0][1])
    return lower + upper


def reverse_with(step, instructions: list[Instruction], target: int) -> list[part2.Interval]:
    intervals = [(target, target)]
    for instruction in reversed(instructions):
        intervals = step(intervals, instruction)
        if not intervals:
            break
    return intervals


def interval_profile(instructions: list[Instruction], target: int) -> tuple[list[int], list[int]]:
    """Return the numbers of candidates and of intervals at the start and after each undone instruction."""
    intervals = [(target, target)]
    candidates, counts = [1], [1]
    for instruction in reversed(instructions):
        intervals = part2.reverse_intervals(intervals, instruction)
        candidates.append(part2.count_intervals(intervals))
        counts.append(len(intervals))
        if not intervals:
            break
    return candidates, counts


def short(number: int) -> str:
    """Write a number in full, or as a power of ten if it is very long."""
    return f"{number:,}" if number < 10**15 else f"about 10^{len(str(number)) - 1}"


def ratio(candidates: int, intervals: int) -> str:
    return f"{candidates / intervals:.2f}" if candidates < 100 * intervals else short(candidates // intervals)


def interval_workloads():
    """Yield each workload's name, program, target, and expected number of solutions."""
    target = part2.TARGET
    yield "Official example", families.OFFICIAL_EXAMPLE.splitlines(), target, 40
    yield "One predecessor", families.single_predecessor_program(random.Random(10_000), 10_000, target)[0], target, 1
    yield "Linear growth", families.linear_program(1_000, target), target, 1_001
    for count in (10, 18, 40, 1_000):
        yield "Dense exponential growth", families.doubling_program(count, target), target, 2**count
    for count in (10, 14, 18):
        yield "Sparse exponential growth", families.sparse_program(count, target), target, 2**count
    for gap in (1, 3, 10):
        yield f"Mirrored copies, gaps up to {gap}", families.mirrored_program(random.Random(gap), 16, target, gap), target, 2**16
    yield "Growth and pruning", families.sawtooth_program(100, 10, target), target, 1
    ending = [families.pruning_line(0, 2**10, target), *families.doubling_program(10, target)]
    yield "Early exhaustion", unconditional_program(989) + ending, target, 0
    generator, far = random.Random(1_000), 10**1_000
    lines = [families.operation_text(generator.random() < 0.5, generator.randrange(far)) for _ in range(90)]
    yield "1,000-digit values, dense", lines + families.doubling_program(10, far), far, 2**10
    yield "1,000-digit values, sparse", lines + families.sparse_program(10, far), far, 2**10


def interval_row(name: str, lines: list[str], target: int, solutions: int) -> list[str]:
    instructions = families.parse(lines)
    candidates, counts = interval_profile(instructions, target)
    found = part2.reverse_program_intervals(instructions, target)
    require(part2.count_intervals(found) == solutions == candidates[-1], name)
    require(reverse_with(reverse_by_sorting, instructions, target) == found, f"{name}: sorting")
    visits = sum(candidates[:-1])
    seconds = best_time(lambda: part2.reverse_program_intervals(instructions, target))
    memory = peak_memory(lambda: part2.reverse_program_intervals(instructions, target))
    if visits <= SET_VISIT_LIMIT:
        require(families.intervals_of(part2.reverse_program(instructions, target)) == found, f"{name}: sets")
        set_cells = [milliseconds(best_time(lambda: part2.reverse_program(instructions, target))),
                     size_text(peak_memory(lambda: part2.reverse_program(instructions, target)))]
    else:
        set_cells = ["skipped", "skipped"]
    return [name, f"{len(lines):,}", short(solutions), short(max(candidates)), f"{max(counts):,}", ratio(max(candidates), max(counts)),
            short(visits), f"{sum(counts[:-1]):,}", set_cells[0], milliseconds(best_time(lambda: reverse_with(reverse_by_sorting, instructions, target))),
            milliseconds(seconds), set_cells[1], size_text(memory)]


def merging_row(count: int) -> list[str]:
    """Compare three ways of combining the branches on a fully fragmented set."""
    instructions = families.parse(families.sparse_program(count, part2.TARGET))
    expected = part2.reverse_program_intervals(instructions)
    cells = []
    for step in (reverse_by_sorting, part2.reverse_intervals, reverse_by_joining):
        require(reverse_with(step, instructions, part2.TARGET) == expected, step.__name__)
        seconds = best_time(lambda: reverse_with(step, instructions, part2.TARGET))
        cells += [milliseconds(seconds), per_instruction(seconds, 2**count - 1)]
    return [f"{2**count:,}", *cells, milliseconds(best_time(lambda: part2.reverse_program(instructions)))]


def cardinality_row(exponent: int) -> list[str]:
    """Count 10**exponent consecutive solutions, moved by 10 reflections and additions, from the program text."""
    size, target = 10**exponent, part2.TARGET
    generator = random.Random(exponent)
    lines = [families.operation_text(generator.random() < 0.5, generator.randint(-1000, 1000)) for _ in range(10)]
    text = "\n".join(lines + families.consecutive_program(size, target))
    require(part2.solve(text) == size, "cardinality")
    ((first, last),) = part2.find_initial_intervals(text)
    ends = [part1.solve(text, start) == target for start in (first - 1, first, last, last + 1)]
    require(ends == [False, True, True, False], "cardinality: ends")
    return [f"10^{exponent}", f"{text.count(chr(10)) + 1:,}", "1", milliseconds(best_time(lambda: part2.solve(text))), size_text(peak_memory(lambda: part2.solve(text)))]


def main() -> None:
    set_tables()
    interval_tables()


def interval_tables() -> None:
    table("G. Sets and intervals",
          ["Workload", "Instructions", "Solutions", "Largest K", "Largest I", "K / I", "Candidate visits", "Interval visits",
           "Sets (ms)", "Intervals, sorted (ms)", "Intervals, merged (ms)", "Sets, peak memory", "Intervals, peak memory"],
          (interval_row(*workload) for workload in interval_workloads()))
    table("H. Ways of combining the two branches, sparse growth",
          ["Intervals", "Sort and merge (ms)", "ns per visit", "Linear merge (ms)", "ns per visit", "Direct join (ms)", "ns per visit", "Sets (ms)"],
          map(merging_row, (10, 14, 18)))
    table("I. Counting consecutive solutions from text", ["Solutions", "Instructions", "Intervals", "solve (ms)", "Peak memory"],
          map(cardinality_row, (6, 9, 12, 100, 1_000)))


def set_tables() -> None:
    official_example()
    table("B. Unconditional programs",
          ["Instructions", "Parse and store (ms)", "Reverse (ms)", "ns per instruction", "Peak memory, parsing", "Peak memory, reversing"],
          map(unconditional_row, UNCONDITIONAL_SIZES))
    table("C1. Conditional workloads",
          ["Workload", "Instructions", "Conditional", "Undone", "Final", "Largest", "Visits", "Reverse (ms)", "ns per visit", "Peak memory"],
          (workload_row(*workload) for workload in workloads()))
    table("C2. Candidates after each undone instruction", ["Workload", *map(str, range(PROFILE_STEPS + 1))], profile_rows())
    table("D. Reverse execution against trying every start in the proved interval",
          ["Program", "Instructions", "Starts", "Solutions", "Visits", "Forward steps", "Reverse (ms)", "Forward, parsed (ms)",
           "Forward, reference (ms)", "Forward, parsed / reverse"],
          (comparison_row(*program) for program in comparison_programs()))
    table("E. Large integers, 100 instructions",
          ["Digits", "Solutions", "Visits", "Parse (ms)", "Reverse (ms)", "ns per visit", "Peak memory"], map(digits_row, DIGITS))
    table("F. Exponential growth, measured",
          ["Conditional instructions", "Candidates", "Sets (ms)", "ns per visit", "Sets, peak memory", "Lists (ms)", "Lists, peak memory"],
          map(growth_row, DOUBLINGS))
    per_candidate = peak_memory(lambda: part2.reverse_program(families.parse(families.doubling_program(18, part2.TARGET)))) / 2**18
    table(f"F, continued. Calculated, not measured, at {per_candidate:.0f} bytes per candidate", ["Conditional instructions", "Candidates", "Memory"],
          ([str(count), f"{2**count:,}", f"{2**count * per_candidate / 1e9:,.1f} GB"] for count in CALCULATED_DOUBLINGS))


if __name__ == "__main__":
    main()
