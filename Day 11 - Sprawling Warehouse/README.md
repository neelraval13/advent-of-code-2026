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

## Part 2

### Problem summary

Part 2 turns the question around. The program's starting value is a location ID, and its final value is an item number. The task is to count the distinct integers that the program turns into 2026. Location IDs can be any integer, including zero and negative numbers, and the puzzle gives no range to search.

### From composing the function to working backwards

Part 1 was a direct simulation from one known starting value. Here the final value is known, and the starting values are not.

**My first idea** came from the affine view in Part 1. Compose all the instructions into one piecewise affine function f, then solve f(x) = 2026. This is valid: every piece has slope 1 or −1, so each contains at most one solution. But it describes what the program does to every integer, and almost all of that has nothing to do with 2026.

**In a technical discussion**, we found a more targeted way. Both operations are easy to undo, so the program can be run backwards from 2026, keeping only the values that lead there. A condition complicates this, because the instruction may have run or may have been skipped, and both possibilities have to be considered.

I first expected the set of candidates to shrink as more constraints were applied. It does not have to: one value can have no, one or two possible predecessors, so the set can shrink, stay the same size or grow.

| | Composing the whole function | Working backwards |
| --- | --- | --- |
| What it computes | The result for every integer | Only the starting values that lead to the target |
| What it stores | Every piece: its range, slope and offset | The current set of candidates |
| A different target | Solve the same pieces again | Run backwards again |
| Worst case | The number of pieces can double with each condition | The number of candidates can double with each condition |

### Undoing one instruction

Let y be the value after an instruction, and x the value before it.

- **If it ran:** y = x + X gives x = y − X, and y = X − x gives x = X − y. Subtraction is its own inverse.
- **If it was skipped:** x = y.

Without a condition, the first case always applies. With one, each case is possible only if the condition agrees, and the condition is always checked against x, the value *before* the instruction:
- the instruction can have run only if the condition **holds** for that x;
- it can have been skipped only if the condition **does not hold** for y, because then x = y.

| Instruction | y | x if it ran | x if it was skipped | Predecessors |
| --- | ---: | --- | --- | --- |
| `acc = acc + 10 if acc < 100` | 105 | 95: 95 < 100, possible | 105: not < 100, possible | {95, 105} |
| `acc = acc + 10 if acc < 100` | 5 | −5: −5 < 100, possible | 5: 5 < 100, so it would have run | {−5} |
| `acc = acc + 10 if acc < 100` | 110 | 100: not < 100, so it would not have run | 110: not < 100, possible | {110} |
| `acc = 100 - acc if acc < 50` | 40 | 60: not < 50, so it would not have run | 40: 40 < 50, so it would have run | {} |

In the last row, no value can ever produce 40.

### The agreed algorithm

```
candidates = {2026}
for each instruction, from last to first:
    candidates = every valid predecessor of every candidate
    stop if there are none
return candidates
```

The answer is the size of the final set. An empty program leaves {2026}, so its answer is 1. If the set becomes empty, it stays empty, so the search can stop early.

### First implementation: sets of integers

This is the first version of the solver. It is correct, but its sets became too large on my own input, as described under "When the sets became too large". It is still in `part2.py`, as the reference for small programs.

`part2.py` reuses `Instruction`, `parse_program` and the input path from `part1.py`, so the grammar, the line numbers in errors and the handling of line endings are the same.

| Function | Purpose |
| --- | --- |
| `condition_holds(acc, instruction)` | Whether the instruction runs at this value; always true without a condition |
| `valid_predecessors(output, instruction)` | The none, one or two values that the instruction turns into `output` |
| `reverse_instruction(outputs, instruction)` | The predecessors of a whole set, as a new set |
| `reverse_program(instructions, target=2026)` | The complete set of starting values |
| `find_initial_values(text, target=2026)` | The same, for a program held in a string |

- **The whole program is parsed first.** Otherwise an invalid line could go unnoticed when the search stops early. This means the instructions are stored, unlike in Part 1.
- **The solver records no statistics.** The tests and the benchmark get the intermediate sets by calling `reverse_instruction` themselves, so measuring cannot affect an answer.
- **The command line prints only the count,** never the values.

### Official example

The official example has **40** starting values that end at 2026:

```
412 415 416 421 422 423 424 429 430 433 438 441 442 447 448 449 450 455 456 459
460 463 464 469 470 471 472 477 478 481 486 489 490 495 496 497 498 503 504 507
```

Working backwards from {2026}:

| Undone instruction | Candidates | Size |
| --- | --- | ---: |
| `acc = acc + -359` | 2385 | 1 |
| `acc = 4769 - acc if acc < 2385` | 2384, 2385 | 2 |
| `acc = acc + -1 if acc < 2384` | 2384, 2385 | 2 |
| `acc = 4765 - acc if acc < 2382` | 2380, 2381, 2384, 2385 | 4 |
| `acc = acc + 1 if acc > 2380` | 2380, 2383, 2384 | 3 |
| `acc = 4773 - acc if acc > 2385` | 2380, 2383, 2384, 2389, 2390, 2393 | 6 |
| `acc = 3937 - acc` | 1544, 1547, 1548, 1553, 1554, 1557 | 6 |
| `acc = acc + -8 if acc > 1554` | 1544, 1547, 1548, 1553, 1554, 1555, 1556, 1561, 1562, 1565 | 10 |
| `acc = acc + 513` | the same values − 513 | 10 |
| `acc = 2109 - acc if acc > 1055` | both branches are valid for all 10 | 20 |
| `acc = 1538 - acc` | reflected | 20 |
| `acc = acc + 48 if acc < 460` | both branches are valid for all 20 | 40 |

The set grows, stays the same and, in the fifth step, shrinks. There, 2381 has no predecessor: running from 2380 is not allowed, and 2381 would not have been skipped.

### Correctness

Write the program as instructions T₁, …, T_N. Each is a function from integers to integers, and the whole program is F = T_N ∘ … ∘ T₁. Let S_N = {2026}, and let S_(i−1) be the set of *all* integers that Tᵢ maps into Sᵢ. This set is the preimage of Sᵢ. It exists whether or not Tᵢ has an inverse function.

**One instruction without a condition.** x + X and X − x are one-to-one and reach every integer, so each y has exactly one predecessor.

**One instruction with a condition.** Any x falls into exactly one of two cases:
- the condition holds for x, so T(x) is the arithmetic result, and T(x) = y exactly when x is the undone value y − X or X − y;
- the condition does not hold for x, so T(x) = x, and T(x) = y exactly when x = y.

So the predecessors of y are the undone value if the condition holds for it, and y itself if the condition does not hold for y. That is what `valid_predecessors` returns. Since the two cases cover every integer, nothing is missed. There are at most two predecessors.

**The whole program.** By induction from the last instruction backwards, the candidates after undoing instructions N to i + 1 are exactly Sᵢ. This is true at the start, and the previous step preserves it. At the end, the set is S₀ = {x : F(x) = 2026}.
- **Soundness:** every value returned really ends at 2026.
- **Completeness:** every integer that ends at 2026 is returned. If x ends at 2026, the value after each instruction on its run is in the matching set, so x is never lost.

**No search range is needed.** The argument never limits x. The candidates are calculated from the target rather than picked from a range.

**The answer is finite.** The search starts with one value, and each instruction at most doubles the set, so there are at most 2^C solutions for C conditional instructions.

### Is removing duplicates necessary?

No. A set never actually has a duplicate to remove here:
- **Different outputs cannot share a predecessor.** An instruction turns x into one value, so x cannot be a predecessor of two.
- **The two cases for one output cannot give the same value.** One needs the condition to hold for its value and the other needs it not to, so they cannot both accept the same x. For example, `acc = acc + 0 if acc < 5` proposes y twice, but accepts it once.

So a plain list of candidates would be equivalent. The set remains because it states directly what the candidates are, and the correctness of the count does not then depend on this argument. The list is compared with it under "Synthetic performance measurements" below.

### How far the candidates can grow

There are two limits on the number of candidates K.

1. **Conditions:** K ≤ 2^C, from doubling at each conditional instruction.
2. **Magnitude:** undoing an instruction that ran gives x = y − X or x = X − y, so |x| is at most |y| + |X|. Undoing a skipped one changes nothing. So every solution satisfies

   |x| ≤ B, where B = |target| + the sum of every |X|,

   and K ≤ 2B + 1. For an intermediate set, only the instructions undone so far count towards B.

The second limit keeps growth modest when the operands are small. If every operand is at most m in size, K is at most 2(|target| + N × m) + 1, which grows linearly with N. Exponential growth needs operands that grow exponentially too. An earlier version of this page concluded that growth is usually modest. That was too optimistic: large operands leave plenty of room.

Both limits can be reached. These families show each kind of behaviour:

| Family, from last instruction to first | Why | Candidates |
| --- | --- | --- |
| One predecessor: any operation, with a condition that is true for both possible values or false for both | Only one case is ever possible | 1 throughout |
| Linear: `acc = acc + 1 if acc < Y`, where Y is the smallest candidate | Every candidate stays, and Y − 1 is added | 1, 2, 3, 4, … |
| Exponential: `acc = acc + 2^j if acc < Y`, for j = 0, 1, 2, …, where Y is the smallest candidate | See below | 1, 2, 4, 8, … |
| Growth and pruning: several doublings, then `acc = acc + -(K − 1) if acc < target + 1` | Every output but the lowest candidate is impossible | 1, 2, 4, 8, 1, 2, … |
| Exhaustion: several doublings, then `acc = acc + -K if acc < target + 1` | Every candidate is an impossible output | 1, 2, 4, 8, 0 |

**Why the exponential family doubles.** Suppose the candidates are the 2^j integers from Y to the target. Undoing `acc = acc + 2^j if acc < Y` keeps all of them, because none is below Y and so each can have been skipped. It also adds each one minus 2^j. Those lie just below Y, because the range is only 2^j long, so the instruction can have run from there, and they do not overlap the first group. The result is 2^(j+1) consecutive integers, again ending at the target.

**The second limit is exact.** Take target 0 and the exponential family, which gives every integer from −B to 0. Undoing `acc = 0 - acc if acc > 0` then adds every integer from 1 to B. All 2B + 1 integers in the range are now solutions.

### Complexity

N is the number of instructions, Kᵢ the number of candidates before each undone instruction, and M the largest set.

| | Bound |
| --- | --- |
| Time | O(N + ΣKᵢ) |
| Space | O(N + M): the stored instructions and the candidate sets |
| Worst case of M | min(2^C, 2B + 1) |

Parsing reads all N instructions, and undoing them visits ΣKᵢ candidates in total. These bounds assume that lines and integers have bounded length, and that set operations take constant time on average. Without those assumptions:
- parsing depends on the total length of the text, and converting long decimal integers takes more than linear time in their digits;
- adding, comparing and hashing an integer take time proportional to its digits;
- the integers themselves take space proportional to their digits, for every candidate.

### Testing

The set-based solver has 32 tests, which run in about a second and use only the official example and synthetic programs.

| Class | Tests | What it covers |
| --- | ---: | --- |
| `OfficialExampleTests` | 3 | All 40 values, the forward search, and the reverse steps above |
| `PredecessorTests` | 5 | Unconditional inverses; zero, one and two predecessors for all four conditional forms; strict boundaries; no repeated predecessors |
| `ReverseInstructionTests` | 3 | A new set each time, the empty set, and size limits |
| `ProgramTests` | 7 | Empty, unconditional and unsolvable programs; inverses; stopping early; other targets; repeated calls |
| `GrowthTests` | 7 | The families above, the exact limit, and values around 10¹²⁰ |
| `ForwardSearchTests` | 2 | The comparisons below |
| `MainTests` | 5 | Output, paths, line splitting, errors, and validation of the whole program |

### Independent reference testing

The reference solves the problem the other way round. It runs Part 1's reference interpreter, which shares no code with either solver, forwards from every integer between −B and B. The magnitude limit above proves that no solution lies outside that range, so the search is complete rather than a guess. It never undoes an instruction.

Complete sets are compared, not only their sizes.

| Comparison | Cases | Starting values tried | No solution | One | Several | Largest set | Disagreements |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Official example | 1 | 49,695 | 0 | 0 | 1 | 40 | 0 |
| Random programs, in the test suite | 2,000 | 152,472 | 329 | 747 | 924 | 9 | 0 |
| Every short program, in the test suite | 103,686 | 201,834 | 36,484 | 35,359 | 31,843 | 7 | 0 |
| Random programs with another seed, run once | 50,000 | 3,888,908 | 8,636 | 19,040 | 22,324 | 19 | 0 |

- **Random programs** have 0 to 10 instructions, with operands up to 2, 8 or 25 in size. Thresholds are mostly placed within one of the value before or after the instruction on one forward run. In the test suite, 420 undone values and 827 outputs fall exactly on a threshold.
- **Every short program** covers two sets. Each program is run forwards once, and the results are used for all its targets:
  - 70 instructions, with operands from −2 to 2 and thresholds from −1 to 1, in every program of up to two instructions, for targets −4 to 4;
  - 20 instructions, with operands −1 and 2 and thresholds 0 and 1, in every program of up to three instructions, for targets −3 to 3.

These comparisons are evidence that the code matches the proof. The proof itself is what covers every program and every integer.

### Mutation testing

61 deliberate changes were applied, one at a time, to scratch copies of `part2.py`, before the intervals were added. Each was run against all 32 tests with limits on time and memory, and none reached a limit.

| Kind of change | Changes | Caught |
| --- | ---: | ---: |
| Functional defects | 41 | 41 |
| Validation defects: the wrong programs are accepted | 4 | 4 |
| Diagnostic defects: a wrong message, stream or exit code | 6 | 6 |
| Same answers, but more work | 1 | 1 |
| Equivalent implementations | 9 | 0, as intended |

The defects, with the number of tests that fail for each:

| Area | Changes |
| --- | --- |
| Inverse arithmetic | Addition undone by adding (23); X − y reversed (15); the two inverses exchanged (25); sign of the operand ignored (15); 32-bit (3), 64-bit (3) or floating-point (3) arithmetic |
| Which value a condition uses | Executed case checked against the output (21); skipped case checked against the undone value (21) |
| Comparisons | `<` as `<=` (18); `>` as `>=` (7); `<` and `>` exchanged (21); conditions ignored (22) |
| The two cases | Executed case never accepted (25), or only without a condition (21); skipped case never accepted (21), or accepted when the condition holds (23); both accepted unchecked (17); only one accepted, trying the executed case (19) or the skipped case (19) first |
| Order of instructions | Undone first to last (16); last (18) or first (18) one missed; each undone twice (17) |
| Candidate sets | Earlier candidates kept (15); the caller's set overwritten (1); negative values (13), zero (11) or values beyond 10⁹ (2) rejected |
| Stopping | At a single candidate (11); when the set grows (15) or shrinks (7); an empty set replaced by the target, continuing (6) or returning it (6) |
| Target and result | Starts from 0 (18); target ignored by `reverse_program` (13) or by `solve` (1); default target 2025 (9); largest value returned instead of the count (2); values printed instead of the count (3); file argument ignored (4) |
| Validation | Lines parsed only when they are undone (2); invalid lines skipped (1); text split by `splitlines` (1) or only at line feeds (1) |
| Diagnostics | Blank lines not counted (1); exit code 0 after an error (3); errors on stdout (3); invalid programs (2) or missing files (1) not caught; extra arguments ignored (1) |

- **Overwriting the caller's set** does not change any program's answer. It breaks only the promise that `reverse_instruction` leaves its argument alone.
- **Removing the early stop** does not change any answer either, because the empty set has no predecessors. One test checks that the remaining instructions are not read.
- **Equivalent implementations.** All nine pass every test:
  - candidates visited in sorted order;
  - the skipped case checked first;
  - indexed reverse iteration;
  - the inverse written as `a * (y - b)`;
  - comparisons written the other way round;
  - the executed condition restated as a condition on the output, with the threshold moved and, for subtraction, the direction reversed;
  - both possible values run forwards, keeping those that give the output;
  - an explicit loop with `update`;
  - lists instead of sets, with an added check that no value ever repeats.

### Synthetic performance measurements

These measurements are of the set-based solver. `benchmark_part2.py` uses the official example and generated programs, and checks every answer before timing it. Times are the fastest of at least five runs (three for runs longer than a second), memory is traced in separate runs, and candidates are counted in a separate pass. A *visit* is one candidate examined at one instruction. These results are from Python 3.13.2 on an Apple M2 Max.

**Official example.** 85 visits take 0.023 ms, after 0.010 ms of parsing. Peak memory is 6.5 kB, without the parsed instructions.

**Unconditional programs.** There is always exactly one candidate, so the time depends only on N.

| Instructions | Parsing (ms) | Reverse execution (ms) | Per instruction (ns) | Peak memory, parsing | Peak memory, reversing |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 0.068 | 0.029 | 290 | 13.1 kB | 0.7 kB |
| 1,000 | 0.686 | 0.280 | 280 | 114.9 kB | 0.7 kB |
| 10,000 | 7.303 | 2.879 | 288 | 1.1 MB | 0.7 kB |
| 100,000 | 77.7 | 28.6 | 286 | 11.2 MB | 0.7 kB |
| 1,000,000 | 924.7 | 292.6 | 293 | 112.8 MB | 0.7 kB |

Both steps are linear, and parsing takes 70% to 76% of the time. Almost all the memory is the stored program.

**Conditional programs.** The memory is for reverse execution only.

| Workload | Instructions | Conditional | Undone | Solutions | Largest set | Visits | Time (ms) | Per visit (ns) | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| One predecessor | 1,000 | 1,000 | 1,000 | 1 | 1 | 1,000 | 0.385 | 385 | 0.7 kB |
| One predecessor | 100,000 | 100,000 | 100,000 | 1 | 1 | 100,000 | 40.1 | 401 | 0.7 kB |
| Linear growth | 100 | 100 | 100 | 101 | 101 | 5,050 | 1.286 | 255 | 22.3 kB |
| Linear growth | 1,000 | 1,000 | 1,000 | 1,001 | 1,001 | 500,500 | 127.2 | 254 | 106.4 kB |
| Linear growth | 3,000 | 3,000 | 3,000 | 3,001 | 3,001 | 4,501,500 | 1,145.7 | 255 | 383.1 kB |
| Exponential growth | 5 | 5 | 5 | 32 | 32 | 31 | 0.009 | 293 | 4.5 kB |
| Exponential growth | 10 | 10 | 10 | 1,024 | 1,024 | 1,023 | 0.272 | 266 | 98.9 kB |
| Exponential growth | 15 | 15 | 15 | 32,768 | 32,768 | 32,767 | 9.190 | 280 | 4.0 MB |
| Growth and pruning | 110 | 110 | 110 | 1 | 1,024 | 20,470 | 5.152 | 252 | 98.9 kB |
| Growth and pruning | 11,000 | 11,000 | 11,000 | 1 | 1,024 | 2,047,000 | 528.5 | 258 | 98.9 kB |
| Early exhaustion | 1,000 | 11 | 11 | 0 | 1,024 | 2,047 | 0.496 | 242 | 98.9 kB |
| Early exhaustion | 100,000 | 11 | 11 | 0 | 1,024 | 2,047 | 0.495 | 242 | 98.9 kB |

- The time per visit stays between 242 and 401 ns in this table, so the total follows the number of visits, as the analysis predicts. It is highest with one candidate, where the cost of each instruction is not shared.
- The final count says little about the work: growth and pruning ends with one solution after two million visits.
- With early exhaustion, 100,000 instructions are undone as fast as 1,000, although all of them are still parsed.

**Candidates after each undone instruction**, for short programs of each kind:

| Workload | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| One predecessor | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| Linear growth | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 |
| Exponential growth | 1 | 2 | 4 | 8 | 16 | 32 | 64 | 128 | 256 | 512 | 1,024 | 2,048 | 4,096 |
| Growth and pruning | 1 | 2 | 4 | 8 | 16 | 1 | 2 | 4 | 8 | 16 | 1 | 2 | 4 |
| Early exhaustion | 1 | 2 | 4 | 8 | 0 | – | – | – | – | – | – | – | – |

**Against trying every starting value.** Both forward versions try all 2B + 1 values. The test suite's reference splits the text of every instruction each time, so it is slow by design. The fairer comparison is the version that runs Part 1's solver on instructions parsed once.

| Program | Instructions | Starts 2B + 1 | Solutions | Visits | Forward steps | Reverse (ms) | Forward, parsed once (ms) | Forward, reference (ms) | Forward, parsed once / reverse |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Official example | 12 | 49,695 | 40 | 85 | 596,340 | 0.022 | 65.4 | 193.5 | 2,951.79× |
| One predecessor | 20 | 21,739 | 1 | 20 | 434,780 | 0.008 | 46.6 | 159.3 | 6,039.59× |
| Exponential growth | 12 | 8,191 | 4,096 | 4,095 | 98,292 | 1.094 | 8.725 | 31.2 | 7.97× |
| Linear growth | 100 | 201 | 101 | 5,050 | 20,100 | 1.299 | 1.594 | 5.662 | 1.23× |
| Every start is a solution | 21 | 2,047 | 2,047 | 22,517 | 42,987 | 4.285 | 4.326 | 12.1 | 1.01× |
| Every start is a solution | 111 | 2,047 | 2,047 | 206,747 | 227,217 | 37.3 | 21.8 | 50.0 | 0.59× |
| Every start is a solution | 1,011 | 2,047 | 2,047 | 2,049,047 | 2,069,517 | 363.5 | 193.2 | 427.2 | 0.53× |

- Working backwards never makes more visits than trying every start takes steps, because each set fits inside the same range.
- **It is not always faster, though.** A visit costs about twice as much as a forward step, because it considers two cases and adds to a set. When nearly every start stays a candidate throughout, as in the last two rows, trying every start takes about half the time.
- That needs small operands and a very full range. With large operands, only working backwards is practical.

**Large integers.** Each program has 90 unconditional instructions, then 10 from the exponential family with steps about half as long as the target. All 1,024 solutions are checked with a forward run. Trying every start was not attempted: for 10-digit operands the range already holds more than 10¹¹ integers.

| Digits | Solutions | Visits | Parsing (ms) | Reverse execution (ms) | Per visit (ns) | Peak memory |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 1,024 | 93,183 | 0.072 | 19.7 | 211 | 139.9 kB |
| 100 | 1,024 | 93,183 | 0.109 | 20.1 | 216 | 221.8 kB |
| 1,000 | 1,024 | 93,183 | 1.037 | 43.7 | 468 | 1.0 MB |
| 4,000 | 1,024 | 93,183 | 12.7 | 131.6 | 1,412 | 3.8 MB |

The size of the values hardly matters up to 100 digits. After that, the arithmetic, the hashing and the storage grow with the digits.

**Exponential growth, with sets and with lists:**

| Conditional instructions | Candidates | Sets (ms) | Sets, peak memory | Lists (ms) | Lists, peak memory |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | 16 | 0.005 | 2.1 kB | 0.004 | 0.8 kB |
| 8 | 256 | 0.069 | 25.2 kB | 0.067 | 11.5 kB |
| 10 | 1,024 | 0.274 | 98.9 kB | 0.257 | 45.9 kB |
| 12 | 4,096 | 1.118 | 385.4 kB | 1.048 | 174.0 kB |
| 14 | 16,384 | 4.575 | 1.6 MB | 4.287 | 719.8 kB |
| 16 | 65,536 | 18.5 | 6.3 MB | 16.9 | 2.9 MB |
| 18 | 262,144 | 76.6 | 23.5 MB | 69.9 | 11.8 MB |

Lists take slightly less time and about half the memory, because a set keeps spare room in its hash table. That buys less than one more doubling of the candidates, so the set's clearer meaning is worth keeping.

Larger sizes were not run. At about 90 bytes per candidate, as measured for 18 conditional instructions, 24 of them would need about 1.5 GB, 30 about 96 GB and 40 about 98 TB. These are calculations, not measurements.

### When the sets became too large

The set-based solver agreed with the independent searches in every one of 155,686 synthetic comparisons. Then I ran it on my own puzzle input, and it did not finish:
- Python kept about one core fully busy;
- its memory use was 19 GB at one moment and 28 GB 13 seconds later, on a machine with 64 GiB;
- I interrupted it after 403.05 seconds, of which 385.01 were user CPU time and 16.55 system CPU time. It had not produced an answer.

The interruption landed in `reverse_instruction`, while it was building the next set:

```python
return {predecessor for output in outputs for predecessor in valid_predecessors(output, instruction)}
```

This strongly suggests that the set of candidates had grown too large. The number of candidates was not measured.

The tests had not been wrong. They showed that the solver gives the right set whenever it finishes, and it still does. But a program could only be compared with a complete search if it was small enough for that search, so the candidate sets were small too. The benchmark did show exponential growth, but only on programs built for it, with at most 262,144 candidates. Correctness and scalability are separate claims, and these comparisons tested only the first.

Working backwards was still right. What needed to change was how the candidates are stored.

### Intervals instead of integers

A set stores every candidate separately, even when they are consecutive. The agreed redesign stores each run of consecutive integers as one **interval** (L, R), which stands for every integer from L to R, both included. The set {100, 101, …, 999999} becomes the single pair (100, 999999).

The intervals are kept in **canonical** form: in ascending order, none empty, none overlapping and none adjacent. Each set of integers then has exactly one representation.

**Undoing the arithmetic** moves a whole interval at once:

| Instruction | Outputs L to R come from |
| --- | --- |
| `acc = acc + X` | L − X to R − X |
| `acc = X - acc` | X − R to X − L: the ends change places, because a larger output needs a smaller input |
| Skipped | L to R |

**Conditions** keep only part of an interval. All values are integers, so each strict condition has an inclusive limit:

| Condition | Where it ran, keep | Where it was skipped, keep |
| --- | --- | --- |
| `if acc < Y` | values up to Y − 1 | values from Y |
| `if acc > Y` | values from Y + 1 | values up to Y |

As before, the limit applies to the value *before* the instruction. An interval with nothing left is dropped.

**Example.** Undoing `acc = acc + 10 if acc < 100` for the outputs 102 to 105 gives 92 to 95 where it ran and 102 to 105 where it was skipped: two intervals. For the outputs 100 to 109, the two parts are 90 to 99 and 100 to 109, which are adjacent and become the single interval (90, 109).

**The answer** is the sum of R − L + 1 over the final intervals. The integers are never listed.

| Function | Purpose |
| --- | --- |
| `undo_arithmetic(intervals, instruction)` | The intervals before the arithmetic, in ascending order |
| `clip_below`, `clip_above` | The parts of the intervals on one side of a limit |
| `merge_intervals(*streams)` | Ordered streams combined into canonical intervals, in one pass |
| `reverse_intervals(intervals, instruction)` | The predecessors of all the intervals, in canonical form |
| `reverse_program_intervals(instructions, target=2026)` | All starting values, as intervals |
| `find_initial_intervals(text, target=2026)` | The same, for a program held in a string |
| `count_intervals(intervals)` | How many integers the intervals contain |
| `solve(text, target=2026)` | The number of starting values |

`solve` and the command line use these functions. The set-based functions are unchanged and serve as a reference. The whole program is still parsed before any of it is undone.

The official example ends with its 40 values in 19 intervals, starting 412, 415–416, 421–424, 429–430, 433.

### Merging in one pass

Sorting the new intervals after every instruction is not needed, because they can be produced in order:
- **Addition** moves every interval by the same amount, so their order stays the same.
- **Reflection** reverses the order. Reading the intervals from last to first reverses it again, so they come out in ascending order.
- **Clipping** removes or shortens intervals, which does not change the order of the rest.

This gives one ordered stream where the instruction ran and one where it was skipped. `merge_intervals` always takes the lower of the two next intervals. It extends the last interval of the result if the new one overlaps it or directly follows it, and otherwise starts a new one. For I intervals, this takes O(I) steps.

**The two streams never interleave.** Every value in the first satisfies the condition, and every value in the second does not. All of one stream therefore lies below the threshold's limit and all of the other above it. Within each stream, the gaps between intervals are unchanged. So at most one pair of intervals can ever be joined: the last of the lower stream and the first of the upper one. Overlaps cannot occur at all, and handling them only makes `merge_intervals` correct for any input.

### Why the intervals are exact

1. **Arithmetic.** x → y = x + X and x → y = X − x are one-to-one between integers. L ≤ x + X ≤ R holds exactly when L − X ≤ x ≤ R − X, and L ≤ X − x ≤ R exactly when X − R ≤ x ≤ X − L. Each interval of outputs therefore comes from exactly the interval in the table, with no integer gained or lost.
2. **Clipping.** For integers, x < Y means x ≤ Y − 1, and x > Y means x ≥ Y + 1. Keeping the part within the limit keeps exactly the values for which the branch is possible.
3. **Both branches.** A value either satisfies the condition or does not, so the two clipped streams together are the whole preimage of the intervals, as in the earlier proof.
4. **Merging.** Joining overlapping intervals does not change which integers they contain. The same is true of adjacent ones: there is no integer between R and R + 1, so (L, R) and (R + 1, S) contain the same integers as (L, S). As ranges of real numbers they would not be equal, because the numbers between R and R + 1 would be missing. One missing integer is enough to keep two intervals apart.
5. **The whole program.** By induction over the undone instructions, the intervals contain exactly the integers that the set-based solver would hold at the same point. Both start with the target alone, and each step gives the same preimage.
6. **Counting.** Canonical intervals do not overlap, so no integer is counted twice, and (L, R) contains R − L + 1 integers.

### What intervals cost

N is the number of instructions, K the number of candidates and I the number of intervals that hold them. I is never larger than K.

| | Sets | Intervals |
| --- | --- | --- |
| Time | O(N + ΣK) | O(N + ΣI) |
| Space | O(N + largest K) | O(N + largest I) |

As before, these bounds assume lines and integers of bounded length.

**How much this helps depends entirely on how the candidates lie.**
- **Dense:** in the exponential family described earlier, the candidates are always consecutive. After 1,000 instructions there are 2¹⁰⁰⁰ of them, in one interval.
- **Sparse:** use `acc = acc + 2 × 3^j if acc < Y` instead, where Y is again the smallest candidate. The steps are now longer than the range, so the copies never touch, and every candidate is at least 2 away from the next. After C instructions there are 2^C candidates in 2^C intervals.

So the worst case is still exponential. An interval also needs more memory than a single integer, which means that for sparse candidates this version is worse than the sets.

### Testing the intervals

The 32 earlier tests are unchanged and still pass. 24 new ones bring Part 2 to 56 tests, which run in about two seconds.

| Class | Tests | What it covers |
| --- | ---: | --- |
| `IntervalOperationTests` | 4 | Undoing arithmetic, clipping, merging and counting, with negative, zero and very large values |
| `ReverseIntervalTests` | 5 | All four conditional forms by hand; Y − 1 and Y + 1; every small input; the two branches never interleaving |
| `IntervalProgramTests` | 10 | The official example, the comparisons below, the program families, and up to 10¹⁰⁰ solutions |
| `IntervalMainTests` | 5 | The command line, diagnostics and the interval limit |

Complete sets of integers are compared, never only their sizes. The intervals must also equal the canonical ones built from the set, one integer at a time.

| Comparison | Cases | Against | Disagreements |
| --- | ---: | --- | ---: |
| One instruction, on every set of integers from −3 to 4 | 17,920 | Forward run | 0 |
| The 2,000 random programs used earlier | 2,000 | Forward search | 0 |
| The short programs used earlier | 103,686 | Set solver | 0 |
| Longer programs built to keep splitting, after every instruction | 300 programs, 3,965 sets | Set solver | 0 |
| The same kind with another seed, run once | 10,000 programs, 129,279 sets | Set solver | 0 |
| Random programs with another seed, run once | 50,000 | Forward search | 0 |

In the longer programs, up to 194 candidates were held at once. The median was 1.00 candidates per interval, so these programs hardly compress at all.

The programs with up to 10¹⁰⁰ consecutive solutions are checked against the known first and last solution. Running forwards confirms that both end at the target and that the integers just outside do not. In that test, the functions that handle single integers are replaced by ones that fail, so the set-based solver cannot be used by accident.

### Mutation testing the intervals

75 changes were applied to scratch copies, and each was run against all 56 tests.

| Kind of change | Changes | Caught |
| --- | ---: | ---: |
| Functional defects | 45 | 45 |
| Not canonical, although the count stays right | 1 | 1 |
| Only `merge_intervals` with unusual input affected | 2 | 2 |
| Validation defects | 4 | 4 |
| Diagnostic defects: messages, streams, exit codes and progress | 13 | 13 |
| Same answers, but more work | 4 | 4 |
| Equivalent implementations | 6 | 0, as intended |

The functional defects, with the number of tests that fail for each:

| Area | Changes |
| --- | --- |
| Arithmetic | Addition undone by adding (21); only one end moved (19); reflection without swapping the ends (14) or reversing the order (13); the two inverses exchanged (20); 64-bit endpoints (1); negative endpoints raised to 0 (6) |
| Limits for `<` | Runs at Y (8); does not run at Y − 1 (17); not skipped at Y (19); skipped at Y − 1 (8) |
| Limits for `>` | Runs at Y (7); does not run at Y + 1 (14); not skipped at Y (14); skipped at Y + 1 (13) |
| Clipping | Applied before undoing the arithmetic (22); missing where it ran (16) or was skipped (16); partly clipped intervals dropped (16) or kept whole (15); empty intervals kept (12) |
| Branches | Executed (20) or skipped (20) branch dropped; `<` and `>` exchanged (22); conditions ignored (22) |
| Merging | Across one missing integer (10); streams not put in order (15); joined interval keeps its old upper end (18) |
| Traversal and target | Undone first to last (16); last (18) or first (16) instruction missed; each undone twice (16); stops at one interval (15); target returned when nothing is left (6); starts with two values (18); custom target ignored (8), or only by `solve` (5) |
| Result | Upper end not counted (15); intervals counted instead of integers (13); intervals printed (6); file argument ignored (7) |
| Interval limit | Intervals cut off at the limit (2); result returned at the limit (2); limit one too low (4); option ignored (1) |

- **Adjacent intervals left apart** still contain the right integers, so the count is right. It breaks the canonical form, and it removes all the benefit: every dense candidate would have its own interval.
- **Overlaps in `merge_intervals`.** Two changes mishandle them. No program can cause an overlap, so only the direct test of the function notices.
- **The same answers with more work:** using the set solver in `solve` or on the command line, listing every integer to count them, and not stopping early. Listing every integer was stopped by the experiment's 1 GB memory limit rather than by a failing test.
- **Two improvements came from this experiment.** A change to how `solve` splits lines survived at first, so a test was added. The test with 10¹⁰⁰ solutions now runs with an interval limit first, because a fault in the merging made it use up the memory.
- **Equivalent implementations:** sorting and then merging, giving the streams in the other order, joining the branches directly, clipping with strict comparisons, merging after unconditional instructions too, and counting from the sums of the ends.

The earlier changes to the set-based functions were repeated against the 56 tests. All 37 functional defects and the missing early stop are still caught, and the nine equivalent versions still pass.

### Performance of sets and intervals

These tables come from the same benchmark and machine as before. K and I are the largest numbers of candidates and intervals at any step. The set solver was skipped above five million candidate visits. The problem on my own input was not reproduced.

| Workload | Instructions | K | I | K / I | Sets (ms) | Intervals (ms) | Sets, memory | Intervals, memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Official example | 12 | 40 | 19 | 2.11 | 0.023 | 0.025 | 6.5 kB | 3.8 kB |
| One predecessor | 10,000 | 1 | 1 | 1.00 | 3.972 | 16.8 | 0.7 kB | 2.7 kB |
| Linear growth | 1,000 | 1,001 | 1 | 1,001 | 131.3 | 1.921 | 106.4 kB | 2.5 kB |
| Dense exponential growth | 18 | 262,144 | 1 | 262,144 | 74.5 | 0.034 | 23.5 MB | 2.4 kB |
| Dense exponential growth | 40 | 1,099,511,627,776 | 1 | 1,099,511,627,776 | skipped | 0.076 | skipped | 2.4 kB |
| Dense exponential growth | 1,000 | about 10³⁰¹ | 1 | about 10³⁰¹ | skipped | 1.965 | skipped | 3.0 kB |
| Sparse exponential growth | 10 | 1,024 | 1,024 | 1.00 | 0.291 | 0.392 | 98.4 kB | 79.4 kB |
| Sparse exponential growth | 14 | 16,384 | 16,384 | 1.00 | 4.923 | 6.975 | 1.6 MB | 2.6 MB |
| Sparse exponential growth | 18 | 262,144 | 262,144 | 1.00 | 82.9 | 116.1 | 23.5 MB | 42.3 MB |
| Mirrored copies, gaps up to 1 | 32 | 65,536 | 6,465 | 10.14 | 41.3 | 3.663 | 8.4 MB | 1.7 MB |
| Mirrored copies, gaps up to 3 | 32 | 65,536 | 59,378 | 1.10 | 41.9 | 35.6 | 8.4 MB | 15.2 MB |
| Mirrored copies, gaps up to 10 | 32 | 65,536 | 65,024 | 1.01 | 44.8 | 38.6 | 8.4 MB | 16.7 MB |
| Growth and pruning | 1,100 | 1,024 | 1 | 1,024 | 52.8 | 2.067 | 98.9 kB | 2.7 kB |
| Early exhaustion | 1,000 | 1,024 | 1 | 1,024 | 0.508 | 0.021 | 98.9 kB | 2.4 kB |
| 1,000-digit values, dense | 100 | 1,024 | 1 | 1,024 | 43.7 | 0.083 | 1.0 MB | 4.2 kB |
| 1,000-digit values, sparse | 100 | 1,024 | 1,024 | 1.00 | 45.1 | 25.6 | 1.0 MB | 2.0 MB |

- **Where intervals help:** for dense candidates, the work no longer depends on how many there are.
- **Where they do not:** for sparse growth, they take 1.4 times as long as the sets at 18 instructions and 1.8 times the memory. With a single candidate they are about four times slower, because handling an interval takes more steps than handling an integer.
- **The official example compresses only about twofold.** The "mirrored copies" programs imitate its reflections, which copy the candidates to the other side of a nearby point. If the copies are up to 3 integers away, almost nothing is compressed. These are synthetic programs, and they say nothing definite about any particular input.

**Combining the two branches**, on sparse programs with a fully fragmented result:

| Intervals | Sort, then merge (ms) | Merge in one pass (ms) | Direct join (ms) | Sets (ms) |
| ---: | ---: | ---: | ---: | ---: |
| 1,024 | 0.326 | 0.401 | 0.189 | 0.297 |
| 16,384 | 7.133 | 6.991 | 3.730 | 4.949 |
| 262,144 | 121.4 | 114.6 | 64.3 | 82.5 |

Merging in one pass is the better algorithm on paper, but here it gains at most 6%, and it is slower for small sets. Python's sort recognizes parts that are already in order, so it does close to linear work on this data, and it runs in C. Merging gained more only with sparse 1,000-digit values, where it took 25.6 ms against 37.0 ms. A direct join uses the fact that the branches never interleave: it puts one after the other and checks only the pair that meets. It takes about half the time of the one-pass merge. The solver keeps the general merge that was agreed, and the direct join is a possible optimization.

**Counting consecutive solutions**, from the program text to the answer:

| Solutions | Instructions | Intervals | Time (ms) | Peak memory |
| ---: | ---: | ---: | ---: | ---: |
| 10⁶ | 30 | 1 | 0.070 | 8.9 kB |
| 10⁹ | 40 | 1 | 0.096 | 12.0 kB |
| 10¹² | 50 | 1 | 0.128 | 15.3 kB |
| 10¹⁰⁰ | 343 | 1 | 1.098 | 231.5 kB |
| 10¹⁰⁰⁰ | 3,332 | 1 | 37.7 | 15.6 MB |

### Diagnostics and the interval limit

Normal runs print only the answer. Two options help with a run that might not finish:
- `--diagnostics` reports progress on stderr, at most once per second and at the end: instructions undone, intervals now, the most so far, and the time. It shows no candidate values.
- `--max-intervals N` stops once more than N intervals are needed. It prints no answer, because the result would be incomplete, and exits with code 2.

On a synthetic sparse program of 30 instructions, with both options and a limit of 2,000,000:

```
Stopped without an answer: 2,097,152 intervals after undoing 21 of 30 instructions, but the limit is 2,000,000
21 of 30 instructions undone, 2,097,152 intervals now, 2,097,152 at most, 0.98 s
```

One instruction at most doubles the intervals, so the limit also bounds the memory. At about 160 bytes per interval, as measured at 262,144 intervals, a limit of 10,000,000 keeps the search to roughly 3.2 GB. Values of many digits need more.

### Result on my own input

I ran the interval version on my own puzzle input. It finished, and Advent of Code accepted the answer.

| | Sets | Intervals |
| --- | --- | --- |
| Outcome | Interrupted, no answer | Finished, answer accepted |
| Wall-clock time | More than 403.05 s | 0.349 s |
| Memory | At least 28 GB when last observed | Not measured |

- **Speed:** the interval version was at least about 1,154 times as fast (403.05 ÷ 0.349). This is a lower bound, because the set version never finished and its full running time is unknown.
- **Time spent searching:** `--diagnostics` reported 0.09 seconds. That covers undoing the instructions, but not starting Python or reading and parsing the file.
- **Interval limit:** the run had a limit of 1,000,000 intervals and did not reach it.
- **Memory:** the peak memory of this run was not measured, so no reduction is claimed.

Changing how the candidates are stored was enough, and the search itself is still the reverse execution agreed at the start. This is one input, though. It does not change the exponential worst case described above.

### A possible alternative: counting forwards

If the candidates on some input were too fragmented, intervals would run out of memory as the sets did. There is a way to get the count without storing candidates at all. It is not implemented here, because the interval version is sufficient for this puzzle.

Let c(y) be the number of starting values that reach y after the instructions so far. At first, c(y) = 1 for every integer. Each instruction moves the part of c where its condition holds through the arithmetic, leaves the other part where it is, and adds the two together. The answer is c(2026) at the end.

c is a step function, and it stays simple. The threshold puts each existing step on one side or the other, so a step either moves or stays, but is never copied. The cut itself adds at most two steps. After C conditional instructions there are at most 2C steps, however many candidates there are and however they are scattered. The work is O(N × C) instead of exponential.

It is close to my first idea of composing the whole function. It avoids that idea's exponential number of pieces by keeping only how many starting values reach each result, not which ones. So it gives the count, but not the values.

A scratch prototype, which is not part of this repository, agreed with the set-based solver on 20,000 random programs and 10,300 of the longer splitting programs. It counted the 2¹⁰⁰⁰ solutions of a sparse program with 1,000 instructions in about 0.1 seconds.

### Limitations

- The worst case is still exponential. The interval version was fast on my own input, but that depends on how the candidates lie. Without `--max-intervals`, a program with sparse candidates can use all available memory.
- The whole program is stored, so Part 2 cannot stream its input as Part 1 does.
- An empty file is a valid program, so running one prints 1.
- The strict grammar and the 4,300-digit limit from Part 1 apply here too.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (both parts use it, and it is ignored by Git), then run these from the repository root:

```sh
# Solutions (another file can be given as an argument)
python3 "Day 11 - Sprawling Warehouse/part1.py"   # prints only the final accumulator
python3 "Day 11 - Sprawling Warehouse/part2.py"   # prints only the number of starting values

# Part 2 with progress on stderr, stopping before it uses too much memory
python3 "Day 11 - Sprawling Warehouse/part2.py" --diagnostics --max-intervals 10000000

# Tests (no puzzle input needed)
python3 "Day 11 - Sprawling Warehouse/test_part1.py" -v
python3 "Day 11 - Sprawling Warehouse/test_part2.py" -v

# Synthetic benchmarks (optional)
python3 "Day 11 - Sprawling Warehouse/benchmark_part1.py"   # about two minutes
python3 "Day 11 - Sprawling Warehouse/benchmark_part2.py"   # about two minutes
```

Errors are printed to stderr, with exit code 1. If `part2.py` stops at the interval limit, the exit code is 2.

## AI assistance

**Part 1.** I designed the simulation: start at 2026, split the input into an array of instructions, then execute and remove the first one until the array is empty. In a technical discussion, we recognized that removing the first element of a list shifts all the others, and that iterating over the instructions gives the same result without it. The affine view of the two operations also came from that discussion.

I then specified the strict parsing without `eval`, the interface, the preference for streaming, the proof outline, the tests, the independent reference, the mutation experiments and the benchmark comparison.

The following were decided during implementation:
- a single regular expression, with exactly one space between the parts of an instruction;
- rejecting a leading `+`, and accepting leading zeros;
- separating `parse_program` from `execute_program`, so that parsing and execution can be timed separately;
- splitting the text in `solve` by the same rules as a file;
- placing thresholds at or next to the current value in the random programs;
- the test that the command line streams its input.

**Part 2.** My first idea was to compose the instructions into one piecewise affine function and solve it for 2026, building on the affine view from Part 1. In a technical discussion, we moved to calculating only the values that lead to 2026, by undoing the instructions in reverse order. I had expected the candidates to shrink as constraints were applied, and we established that they can also grow, because a conditional instruction can have zero, one or two valid predecessors.

I then specified the algorithm with sets, the rules for both cases, the validation of the whole program, the proof outline, the search range for the reference, the tests, the mutation experiments and the benchmarks. I also suggested powers of two for the exponential family, and asked whether removing duplicates is necessary at all.

The following were decided during implementation:
- keeping all measurement outside the solver, by undoing one instruction in its own function;
- the exact thresholds of the program families, and the program in which every integer in the range is a solution;
- the comparison with a forward search that parses only once, which shows where working backwards is slower;
- the list version in the benchmark.

**Part 2, intervals.** I ran the set-based solver on my own input, measured its memory growth, and interrupted it. I then specified the redesign: inclusive intervals in canonical form, the clipping limits, merging two ordered streams in one pass, counting from the ends, keeping the sets as a reference, and the optional diagnostics and limit. I also asked for a sparse family based on powers of three, to show where compression fails. Afterwards I ran the interval version on my own input, and the answer was accepted.

The following were decided or found during implementation:
- the proof that the two branches never interleave, and the comparison with a direct join;
- the "mirrored copies" programs, and the observation that the official example itself compresses only about twofold;
- `--diagnostics` and `--max-intervals` as options of `part2.py`;
- the alternative of counting forwards, which was tried only in a scratch prototype.

The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
