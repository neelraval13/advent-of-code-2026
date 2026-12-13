# Day 11: Sprawling Warehouse

Puzzle: <https://adventofcode.com/2026/day/11>

## Part 1

### Problem summary

The warehouse software is a small program that works on one register, `acc`, which starts at the item number 2026.
- **Two operations:** add an integer to `acc`, or subtract `acc` from an integer.
- **An optional condition:** either operation can be limited to when `acc` is strictly less than, or strictly greater than, another integer. If the condition is false, the instruction is skipped and `acc` keeps its value.
- **Execution:** every instruction is processed exactly once, from top to bottom.
- **The answer:** the final value of `acc`.

### My original reasoning

I treated this as a direct simulation:
1. set `acc` to 2026;
2. split the input into an array of instructions, one per line;
3. execute the first instruction;
4. remove it from the array;
5. repeat until the array is empty;
6. return `acc`.

### Refinement agreed in discussion

That algorithm is correct, but step 4 does work that the problem never asked for. A Python list stores its elements next to each other, so `pop(0)` moves every remaining element one place forward. For N instructions, that is (N − 1) + (N − 2) + … + 0 = N(N − 1)/2 moves, which is quadratic.

Nothing needs to be removed. Every instruction is processed once and in order, so it is enough to iterate over the program:

```
acc = 2026
for each instruction, in order:
    if it has no condition, or its condition holds for acc:
        acc = acc + X   or   acc = X - acc
return acc
```

A `deque` would make the removal cheap and keep the original steps, but it would only speed up a step that is not needed.

The lesson of this puzzle is that a correct algorithm can still do unnecessary work because of the data structure it uses.

### Instruction grammar

There are six valid forms. X and Y are decimal integers, optionally with a leading minus sign.

| Operation | No condition | Less than | Greater than |
| --- | --- | --- | --- |
| Add | `acc = acc + X` | `acc = acc + X if acc < Y` | `acc = acc + X if acc > Y` |
| Subtract from | `acc = X - acc` | `acc = X - acc if acc < Y` | `acc = X - acc if acc > Y` |

The instructions look like Python, so `exec` could run them, but it would also run anything else in the file. Instead, one compiled regular expression describes exactly these six forms. It is applied with `fullmatch`, so nothing may come before or after the instruction.

- **Accepted:** whitespace around an instruction, blank lines (skipped, but counted in line numbers), and Unix, Windows or old Mac line endings.
- **Rejected:** everything else, with a message such as `line 3: invalid instruction 'acc = acc * 2'`. This includes `<=`, a leading `+` as in `+5`, `1_000`, two conditions, other registers, and spacing that differs from the forms above.
- **Empty program:** it has no instructions, so the answer is the starting value.

### Conditions are strict and use the current value

At equality, neither `<` nor `>` holds. The condition is checked against `acc` as it is just before the instruction, not its starting value and not the value the instruction would produce. In the puzzle's example, `acc = acc + 10 if acc < 100` is written twice and `acc` starts at 90. The first copy gives 100, and the second is skipped because 100 is not less than 100.

### Implementation

| Function | Purpose |
| --- | --- |
| `parse_instruction(line)` | Parse one line into an `Instruction`: whether to subtract, the operand, and an optional comparison and threshold |
| `parse_program(lines)` | Yield instructions one at a time from any iterable of lines, adding line numbers to errors |
| `execute_instruction(acc, instruction)` | Return the accumulator after one instruction |
| `execute_program(instructions, initial_acc=2026)` | Process every instruction in order |
| `solve(text, initial_acc=2026)` | Run a program held in a string |

`parse_program` is a generator and `execute_program` accepts any iterable. The command line passes the open file straight through both of them, so only one line and one instruction are held at a time. Nothing is printed until the whole program has run, so an invalid line never leaves a partial answer behind.

### Official example

The official example ends at **3545**. These are the values after each instruction:

| # | Instruction | Runs? | `acc` afterwards |
| ---: | --- | --- | ---: |
| 1 | `acc = acc + 48 if acc < 460` | no | 2026 |
| 2 | `acc = 1538 - acc` | yes | −488 |
| 3 | `acc = 2109 - acc if acc > 1055` | no | −488 |
| 4 | `acc = acc + 513` | yes | 25 |
| 5 | `acc = acc + -8 if acc > 1554` | no | 25 |
| 6 | `acc = 3937 - acc` | yes | 3912 |
| 7 | `acc = 4773 - acc if acc > 2385` | yes | 861 |
| 8 | `acc = acc + 1 if acc > 2380` | no | 861 |
| 9 | `acc = 4765 - acc if acc < 2382` | yes | 3904 |
| 10 | `acc = acc + -1 if acc < 2384` | no | 3904 |
| 11 | `acc = 4769 - acc if acc < 2385` | no | 3904 |
| 12 | `acc = acc + -359` | yes | 3545 |

### Correctness

**Invariant.** After the first k instructions have been processed, `acc` equals the register of the warehouse computer after the same k instructions.

1. **Initialization.** For k = 0, both hold the starting value.
2. **The next instruction runs.** By the invariant, both see the same `acc`, so they decide the condition the same way. If it holds, or there is none, both compute `acc + X` or `X − acc` from the same value, and Python's integers are exact, so they agree after k + 1 instructions.
3. **The next instruction is skipped.** Again both decide the same way. Neither changes its register, so they still agree.
4. **Termination.** The loop takes each instruction once, so it ends after N steps. The invariant for k = N says that the returned value is the computer's final register.

**Iterating gives the same result as removing.** After k removals, the array holds instructions k + 1 to N in their original order, so its first element is instruction k + 1. That is also what the loop reads next. Both versions therefore execute the same instructions in the same order. Only the moves are avoided.

### The program as a function

Both operations have the form `acc_new = a × acc_old + b`, with b = X, and a = 1 for addition or a = −1 for subtraction. Applying one such function after another gives a third of the same kind, so a program without conditions reduces to a single `±acc + b`. A condition chooses between its operation and leaving `acc` alone, depending on which side of Y the value lies. A whole program is therefore a piecewise affine function of its starting value.

This describes the problem, but the solver does not use it. There is only one starting value, so running the program is simpler and already linear.

### Complexity

N is the number of instructions. These bounds assume that lines and integers have bounded length.

| Approach | Time | Instructions stored | Extra space while executing |
| --- | --- | --- | --- |
| Front deletion from a list (original) | O(N²) | O(N) | O(1) |
| Direct iteration over a list | O(N) | O(N) | O(1) |
| `deque.popleft()` | O(N) | O(N) | O(1) |
| Streaming from a file (used by the command line) | O(N) | O(1) | O(1) |

Without those assumptions:
- **Parsing** depends on the total length of the text, not only on the number of lines. Converting a very long decimal integer also takes more than linear time in its number of digits.
- **Arithmetic** on arbitrarily large integers is not constant-time. Addition, subtraction and comparison can take time proportional to the number of digits.
- **Streaming memory** depends on the longest line and on the largest integer, including `acc`, as well as a fixed file buffer.
- **`solve(text)` is not constant-memory.** The caller already holds the whole text, and `solve` makes another copy to split it into lines as a file would be.

### Testing

There are 32 tests, which run in about a second and use only the official example and synthetic programs.

| Class | Tests | What it covers |
| --- | ---: | --- |
| `OfficialExampleTests` | 2 | The final answer, and the table above step by step |
| `ArithmeticTests` | 3 | Signs, zero, consecutive subtractions, and integers just past 31, 32, 63, 64 and 200 bits |
| `ConditionTests` | 4 | Below, at and above positive, zero and negative thresholds for both operations; which value a condition uses |
| `ProgramTests` | 7 | Empty, all-skipped and all-executed programs; order; repeated calls; lists, generators and text; streaming |
| `ParsingTests` | 6 | All six forms, signs, line endings, and 48 invalid instructions of 12 kinds |
| `ReferenceComparisonTests` | 2 | The comparisons described below |
| `MainTests` | 8 | Output, paths, errors, exit codes, line splitting, and memory while streaming |

The command-line tests write their programs to a temporary directory and replace the default path, so they cannot read a real `input.txt`.

### Independent reference testing

The test file has its own interpreter, which shares no code with the solver. It splits each line into words and reads the operand, the comparison and the threshold by position. It also decides conditions from the sign of `acc − Y` rather than by comparing the two.

| Comparison | Programs | Values compared | Disagreements |
| --- | ---: | ---: | ---: |
| Random programs, in the test suite | 2,000 | 30,488 intermediate values and 2,000 final answers | 0 |
| Every short program, in the test suite | 125,754 | 125,754 final answers | 0 |
| Random programs with another seed, run once | 100,000 | 1,499,452 intermediate values and 100,000 final answers | 0 |

- **Random programs** have 0 to 30 instructions, with operands up to 3, 50, 5,000 or 10¹² in size. Operations and condition types are equally likely. Intermediate values are compared so that two different executions cannot agree by coincidence at the end.
- **Equality** rarely happens by chance, so many thresholds are placed at the current value of `acc` or one away from it. In the test suite, 5,409 conditions are checked exactly at equality. Of the 30,488 instructions, 17,622 run and 12,866 are skipped.
- **Every short program** covers two sets:
  - 42 instructions, with operands and thresholds from −1, 0 and 1, in every program of up to two instructions, from starting values −3 to 3 (12,649 programs);
  - 12 instructions, with operands −1 and 1 and threshold 0, in every program of up to four instructions, from starting values −2 to 2 (113,105 programs).

  The first instructions of any program in a set also form a program in that set, so comparing final answers covers the intermediate values too.

### Mutation testing

66 deliberate changes were applied, one at a time, to scratch copies of the solver. Each was run against all 32 tests with limits on time and memory, and none reached a limit.

| Kind of change | Changes | Caught |
| --- | ---: | ---: |
| Execution defects: a valid program gives the wrong answer | 29 | 29 |
| Parsing defects: the wrong programs or values are accepted | 16 | 16 |
| Diagnostic defects: a wrong message, stream or exit code | 8 | 8 |
| Same answers, but more memory or time | 6 | 5 |
| Equivalent implementations | 7 | 0, as intended |

The defects, with the number of tests that fail for each:

| Area | Changes |
| --- | --- |
| Starting value | Starts from 2025 (9) or from 0 (11); `initial_acc` ignored (15); `acc` kept between calls (22) |
| Arithmetic | Operand subtracted instead of added (22); `X - acc` reversed (15); add and subtract exchanged (23); 32-bit (3), 64-bit (2) or floating-point (2) arithmetic |
| Comparisons | `<` as `<=` (5); `>` as `>=` (5); `<` and `>` exchanged (14); magnitudes compared (3); conditions inverted (14); all conditions ignored (13), only `<` (11) or only `>` (11) |
| Timing of conditions | Checked against the starting value (9) or after the operation (11) |
| Skipping | Resets `acc` to 2026 (12) or to 0 (12); ends the program (7) |
| Order | First (19) or last (22) instruction missed; reversed (13); each executed twice (19); repeated instructions executed once (6) |
| Parsing integers | Sign of the operand (10) or the threshold (4) ignored; negative integers rejected (12); `+5` (1) or non-ASCII digits (1) accepted |
| Parsing instructions | Trailing content accepted (3), or leading and trailing content (3); `<=` and `>=` accepted (1); capital letters (1) or any spacing (1) accepted |
| Parsing lines | Invalid lines skipped (4); a blank line ends the program (3) or is rejected (4); surrounding whitespace rejected (1); text split by `splitlines` (1) or only at line feeds (1) |
| Command line | File argument ignored (5); extra arguments ignored (1); exit code 0 after an error (3); errors on stdout (3); invalid programs (2) or missing files (1) not caught |
| Line numbers | Start at 0 (4); blank lines not counted (2); missing (4) |

**Same answers, different resources.** These changes are not correctness defects.
- Four ways of storing the program before running it fail only the two tests that check streaming: a list, a list with front deletion, a deque, and a list read by index. Every test of an answer still passes.
- Reading the whole file before running it survived at first. The command line is documented as streaming, so a test was added that its peak memory stays well below the size of the file, and the change is now caught.
- Storing every line inside `solve` survives. `solve` is given the whole text anyway, so no test is needed.

**Equivalent implementations.** All seven pass every test: `a * acc + b`; comparisons written the other way round, negated, or using `<= Y - 1`; one combined condition; `functools.reduce`; and `re.match` with an end anchor.

### Synthetic performance measurements

`benchmark_part1.py` generates every program and checks each approach against the reference interpreter before timing it. Operands lie between −1,000 and 1,000, and `acc` stays below 2³⁰, so the integers stay small and the timings reflect the iteration. Times are the fastest of at least five runs (three for runs longer than a second). Memory is traced in separate runs. These results are from Python 3.13.2 on an Apple M2 Max.

**Execution only.** The instructions are already parsed, and each list or deque is built before the clock starts. About two thirds of the instructions have conditions.

| Instructions | Front deletion (ms) | Direct iteration (ms) | Deque (ms) | Front deletion vs direct | Deque vs direct |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 0.014 | 0.011 | 0.012 | 1.34× | 1.15× |
| 1,000 | 0.177 | 0.108 | 0.125 | 1.64× | 1.16× |
| 10,000 | 6.177 | 1.097 | 1.247 | 5.63× | 1.14× |
| 100,000 | 743.6 | 11.0 | 12.6 | 67.40× | 1.14× |
| 1,000,000 | skipped | 113.4 | 128.7 | – | 1.13× |

- Direct iteration takes 107–113 ns per instruction at every size. Front deletion goes from 144 ns to 7,436 ns.
- Doubling the program from 25,000 to 200,000 instructions in three steps multiplies front deletion's time by 4.57, 3.78 and 3.97, against 2.11, 1.91 and 2.03 for direct iteration. That is quadratic against linear growth.
- Front deletion is skipped above 200,000 instructions, where it already takes 2.9 seconds.
- The deque is linear too, and about 15% slower than simply iterating.

**From a file to the answer.** This includes reading and parsing, and it is the only fair way to time streaming, where parsing and execution alternate.

| Instructions | File size | Front deletion (ms) | Direct iteration (ms) | Deque (ms) | Streaming (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 2.6 kB | 0.120 | 0.116 | 0.119 | 0.119 |
| 1,000 | 26.6 kB | 1.065 | 1.004 | 1.011 | 1.023 |
| 10,000 | 264.6 kB | 15.6 | 10.5 | 11.0 | 10.4 |
| 100,000 | 2.7 MB | 841.2 | 107.2 | 110.8 | 102.5 |
| 1,000,000 | 27.0 MB | skipped | 1,202.5 | 1,240.7 | 1,045.9 |

Up to 1,000 instructions, the choice hardly matters: front deletion costs about 6% more at most, because parsing dominates. My original approach would have been perfectly usable at that size. The difference shows from about 10,000 instructions.

**Peak traced memory** for the same work:

| Instructions | List, either way | Deque | Streaming | `solve(text)` |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 27 kB | 28 kB | 14 kB | 15 kB |
| 1,000 | 146 kB | 146 kB | 22 kB | 135 kB |
| 10,000 | 1.3 MB | 1.3 MB | 22 kB | 1.3 MB |
| 100,000 | 13.1 MB | 13.1 MB | 22 kB | 13.5 MB |
| 1,000,000 | 131.4 MB | 131.2 MB | 22 kB | 135.0 MB |

Streaming stays at 22 kB, most of it file buffering. `solve(text)` uses as much memory as storing the instructions, even though it executes them one at a time: it holds the text and an in-memory copy that takes four bytes per character. Front deletion was not measured at 1,000,000 instructions.

**Workloads** with 100,000 instructions:

| Workload | Instructions that run | Parsing (ms) | Direct iteration (ms) | Deque (ms) | Front deletion (ms) | Parsing share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Additions only | 100% | 69.6 | 9.699 | 11.3 | 743.0 | 88% |
| Additions and subtractions | 100% | 70.9 | 10.2 | 11.8 | 734.1 | 87% |
| Mixed conditions | 67% | 82.2 | 11.1 | 12.6 | 732.9 | 88% |
| Mostly skipped | 5% | 84.8 | 8.805 | 10.4 | 728.4 | 91% |

Parsing takes about 90% of the time in every workload, so a faster way to execute instructions would barely change the total. Skipping saves the arithmetic, but a conditional line takes longer to parse. One front-deletion time in an earlier trial run was 1,174 ms instead of about 730 ms, so small differences here should be treated as noise.

**Larger integers**, with 2,000 unconditional instructions:

| Digits per operand | Parsing, per instruction (ns) | Execution, per instruction (ns) |
| ---: | ---: | ---: |
| 3 | 679 | 99 |
| 30 | 774 | 108 |
| 300 | 2,132 | 127 |
| 3,000 | 72,338 | 417 |

From 300 to 3,000 digits, parsing takes 34 times as long for 10 times the digits. This is why the linear bounds above assume bounded integers.

### Limitations

- The grammar is strict. A program that uses different spacing or a leading `+` is rejected, even if its meaning is clear.
- Only the first invalid line is reported.
- An empty file is a valid program, so running one prints 2026 rather than an error.
- Python refuses to convert integers of more than 4,300 digits to or from text by default. An operand, threshold or answer beyond that gives an error.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (it is ignored by Git), then run these from the repository root:

```sh
# Solution (prints only the final accumulator; another file can be given as an argument)
python3 "Day 11 - Sprawling Warehouse/part1.py"

# Tests (no puzzle input needed)
python3 "Day 11 - Sprawling Warehouse/test_part1.py" -v

# Synthetic benchmark (optional, about two minutes)
python3 "Day 11 - Sprawling Warehouse/benchmark_part1.py"
```

Errors are printed to stderr, with exit code 1.

## AI assistance

I designed the simulation: start at 2026, split the input into an array of instructions, then execute and remove the first one until the array is empty. In a technical discussion, we recognized that removing the first element of a list shifts all the others, and that iterating over the instructions gives the same result without it. The affine view of the two operations also came from that discussion.

I then specified the strict parsing without `eval`, the interface, the preference for streaming, the proof outline, the tests, the independent reference, the mutation experiments and the benchmark comparison.

The following were decided during implementation:
- a single regular expression, with exactly one space between the parts of an instruction;
- rejecting a leading `+`, and accepting leading zeros;
- separating `parse_program` from `execute_program`, so that parsing and execution can be timed separately;
- splitting the text in `solve` by the same rules as a file;
- placing thresholds at or next to the current value in the random programs;
- the test that the command line streams its input.

The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
