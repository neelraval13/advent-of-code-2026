# Day 5: Rhythmic Factory

Puzzle: <https://adventofcode.com/2026/day/5>

## Part 1

### Problem summary

A microwave display starts at 0, and the input lists its buttons, each written inside square brackets. Each button changes the displayed number in a particular way. Find every distinct number that can be on the display after at most three presses, and add them up. Buttons may be pressed in any order, and the same button may be pressed more than once.

### My original approach

1. Traverse the input string.
2. Identify opening and closing square brackets.
3. Extract the contents of each bracket pair into an operations array.
4. Evaluate possible sequences of operations, starting from 0.
5. Evaluate all ordered pairs and triples of operations, allowing repetition.
6. Collect the resulting numbers and calculate their sum.

### The missing single presses

During our technical discussion, I recognized that single button presses must also be included. "At most three presses" covers sequences of one, two and three presses. The starting value 0, with no presses at all, also counts. A number reached only by a single press, such as 9 with the `[9]` button, would otherwise be missed.

### Why order and repetition matter

- **Order:** buttons do not generally commute. Starting from 0, pressing `[2]` then `[*3]` shows 6, but `[*3]` then `[2]` shows 2.
- **Repetition:** pressing the same button again can give something new. `[3]` pressed three times shows 3, then 33, then 333.

The search must therefore cover ordered sequences with repetition: every button is available at every press.

### Technical discussion and breadth-first refinement

We recognized that the exhaustive search can be represented as a directed graph over states:

- **Nodes:** displayed numbers.
- **Edges:** single button presses.
- **Start:** the node 0.
- **Depth limit:** three presses.
- **Shared nodes:** different sequences can reach the same node.
- **Loops:** a press can leave the number unchanged or return to an earlier one.

We agreed to use a depth-limited breadth-first search over this graph, rather than building every possible sequence.

### Implicit state-space graph

The graph is never stored. Its edges are worked out when needed: the neighbours of a number are the results of pressing each button once. Only the numbers reached so far are kept in memory, and the edges between them never are.

### State deduplication

What a button press does depends only on the number currently displayed, not on how it was reached. Two sequences that reach the same number after the same number of presses have exactly the same futures. Within each round, numbers are therefore kept in a set and expanded once, however many sequences reached them. This deduplicates numbers, not sequences. The final answer is also a set of numbers, so each distinct number is added to the sum only once.

### Button operations

| Button | Operation | Examples |
| --- | --- | --- |
| `[A]` | **Append** the digits of A; a display of 0 is replaced by A | 0 → 3 with `[3]`, 3 → 33, 12 → 129 with `[9]` |
| `[*A]` | **Multiply** by A | 123 → 1353 with `[*11]` |
| `[/A]` | **Floor-divide** by A, using integer division | 118 → 16 with `[/7]` |
| `[A->B]` | **Replace** every occurrence of the digits A with B | 101 → 808 with `[1->8]`, 0 → 8 with `[0->8]` |
| `[oct]` | **Octal:** write the number in base 8 and read those digits as decimal | 123 → 173, 173 → 255 |
| `[bksp]` | **Backspace:** remove the last digit | 26 → 2, 2 → 0, 0 → 0 |

Details:

- **Replacement:**
  - **Leading zeros:** the result is converted back to an integer, which drops any leading zeros. For example, 102 with `[1->0]` gives `002`, which is 2, and 10 with `[1->0]` gives 0.
  - **Matching:** A and B are treated as strings of digits and may have more than one digit. Matches are found from left to right and do not overlap, so 111 with `[11->2]` gives 21.
  - **Operand zeros:** both operands may have leading zeros, because they are matched as text. 101 with `[01->5]` gives 15.
  - **No match:** the number is left unchanged.
- **Octal:** this uses the base-8 digits only, without Python's `0o` prefix.
- **Backspace:** removing the last decimal digit of a non-negative integer is the same as floor division by 10.
- **Integer arithmetic:** all six operations use integers only, so very large values stay exact. No operation can make the display negative.

### Input format and validation

- **Separators:** buttons may be separated by any whitespace, including line breaks, or written next to each other. Any other character outside brackets is an error, so labels or punctuation between buttons would be reported rather than ignored.
- **Brackets:** an unmatched `]`, a `[` that is never closed, a `[` inside another bracket, and empty brackets `[]` are errors, reported with their position.
- **Exact labels:** spaces inside brackets are not allowed, and `oct` and `bksp` must be lowercase. Any other label is an unsupported operation.
- **Numbers for append, multiply and divide:** these must be ASCII digits, with no sign and no leading zero, apart from 0 itself. A leading zero would make append ambiguous, since `[05]` could add either `05` or `5`. It is rejected rather than guessed, and the same rule applies to multiply and divide for consistency.
- **Replacement operands:** these may be any non-empty strings of ASCII digits, since they are matched as text.
- **Division by zero:** `[/0]` is rejected when the input is parsed.
- **Duplicate buttons:** these are allowed, and change nothing.
- **Empty input:** input with no buttons is an error.

Each error names the button number and its label. When run as a script, these errors and a missing `input.txt` are printed to stderr with exit code 1.

### Final algorithm

1. Parse the bracketed operations into an array.
2. Initialize `current_states` with 0.
3. Initialize `all_reachable` with 0.
4. Perform three rounds of exploration.
5. In each round:
   - Initialize an empty `next_states` set.
   - For every value in `current_states`, apply every available operation.
   - Add the resulting values to `next_states`.
   - Merge `next_states` into `all_reachable`.
   - Replace `current_states` with `next_states`.
6. Return the sum of `all_reachable`.

### Implementation

[`part1.py`](part1.py) uses only the Python standard library.

| Function | Role |
| --- | --- |
| `extract_button_labels` | Reads the input one character at a time and collects the contents of each bracket pair |
| `parse_operation` | Converts one label into an `Operation` holding its kind and operands |
| `parse_operations` | Parses every button, naming the button in any error |
| `apply_operation` | Returns the displayed number after one press |
| `reachable_values` | The breadth-first search, with the number of presses as a parameter that defaults to 3 |
| `sum_reachable_values` | Adds up the distinct reachable numbers |
| `main` | Reads `input.txt`, then prints the sum or an error |

### Correctness

- **One round at a time:** after round k, `current_states` holds exactly the numbers shown after k presses. This is true for k = 0, where only 0 is shown. Every sequence of k + 1 presses is a sequence of k presses followed by one more button, and every button is applied to every number from the previous round. Keeping each number once loses nothing, because its future depends only on its value.
- **Union of rounds:** `all_reachable` is the union of rounds 0 to 3. It therefore holds every number shown after at most three presses, including those reachable only after fewer presses, and nothing else.
- **Summation:** summing a set adds each distinct number once.

### Complexity

With B buttons, exhaustive enumeration considers 1 + B + B² + B³ sequences: the empty sequence, B single presses, B² pairs and B³ triples.

- **State transitions:** round k presses every button from every number in the previous round, which holds at most B^(k-1) numbers. That gives at most B + B² + B³ transitions in total, which is O(B³).
- **Auxiliary space:** the sets hold at most 1 + B + B² + B³ numbers, which is O(B³).
- **Effect of deduplication:** it reduces the practical workload without changing these worst-case bounds. For the official example, the 259 sequences produce only 22 distinct numbers. The search makes 54 presses, against 726 for running each sequence separately (6 + 2 × 36 + 3 × 216). The worst case occurs when no two sequences produce the same number.
- **Cost of each operation:** the bounds above count transitions, not the cost of each one. Each operation works on a Python integer whose cost grows with its number of digits. Appending, multiplying and replacing can all lengthen the number, and octal conversion makes it about 11% longer. Converting between integers and decimal strings, as append, replace and octal do, takes time that grows with the digit count. Within three presses, numbers stay short unless the operands themselves are very long.

On synthetic data, the worst case took 0.03 s for B = 50, 0.27 s for B = 100 and 0.97 s for B = 150 (3,397,651 distinct numbers). Here every button appends a different three-digit number, so no two sequences collide. Random button sets of the same sizes were faster, because many sequences collide.

### Potential optimization

The search could also skip numbers that already appeared in an earlier round. Such a number had at least as many presses left when it was first expanded, so expanding it again cannot produce anything new. This would reduce repeated work when presses loop back, without changing the worst case. It is recorded as a potential optimization only. The implementation follows the agreed algorithm, which deduplicates within each round.

### Independent exhaustive reference

The tests include a straightforward reference that uses `itertools.product` to generate every ordered sequence of 0, 1, 2 and 3 buttons, with repetition. It runs each sequence from 0 and collects the final numbers in a set. It shares only the button semantics (`apply_operation`) with the solution, so it checks the search independently. Each button's semantics has its own tests.

### Testing

[`test_part1.py`](test_part1.py) uses only the official example and synthetic data, and never reads `input.txt`. Tests of the command-line entry point use temporary files.

- **Official example:** the complete set of 22 reachable numbers, its size and its sum of 4268 are each tested independently.
- **Operations:**
  - **Append:** to zero and non-zero values, with multi-digit and zero operands.
  - **Multiply:** by zero and one.
  - **Floor division:** including exact division of a 31-digit number.
  - **Replace:** multiple occurrences, zeros and leading zeros, no match, and multi-digit operands.
  - **Octal:** single and repeated conversions.
  - **Backspace:** on zero, one-digit and multi-digit values.
- **Search:** zero, one, two and three presses, repeated presses, order, several sequences reaching one number, self-loops and revisited states, numbers reachable only at an earlier depth, the three-press limit and duplicate buttons.
- **Parsing:** malformed brackets, text outside brackets, unsupported operations, invalid operands and division by zero.
- **Command line:** output and errors.
- **Reference comparison:** the breadth-first search and the exhaustive reference produce identical sets and sums for the official example (at every depth limit from 0 to 4) and for 200 seeded button sets that between them use all six operation types.
- **Defect detection:** seven deliberately broken copies, made outside the repository, all failed the tests:
  - single-press results excluded
  - duplicate numbers counted more than once
  - repeated presses disallowed
  - operation order ignored
  - rounding instead of floor division
  - octal digits read back as octal
  - four presses instead of three

Result: all 38 tests pass.

## Part 2

### Problem summary

The microwave starts at 0 and has the same kinds of buttons, but two rules change. There is no longer any limit on the number of presses, and the display can show at most four digits, so only 0 to 9999. A press whose result would not fit has no effect, and the display keeps its previous number. Find every distinct number the display can show, and add them up.

### My original approach

I recognized that the graph-based approach from Part 1 could be reused. Instead of stopping after three rounds, the search continues until every reachable number has been found.

### Overflowing intermediate states

During our technical discussion, I raised a question: could a press that overflows briefly create a new state, from which a division or backspace then produces a valid number? We clarified that it cannot. Every individual press must respect the four-digit limit, and an overflowing press leaves the display unchanged.

For example, from 8192:

- **`[*2]`** would give 16384, so the press has no effect and the display stays at 8192.
- **`[/2]`** gives 4096.
- **`[bksp]`** gives 819.

16384 is never a state, so it can never be divided back down. Each button is tried independently from the current number, so one overflowing button does not stop the others from being tried.

### The four-digit display

The limit is applied only in [`part2.py`](part2.py), after every single press: a result outside 0 to 9999 is discarded. The button semantics in `part1.py` are unchanged, and Part 1 still has no limit.

### From depth-limited search to complete reachability

Part 1 explored exactly three rounds and deduplicated within each round. Part 2 has no depth limit, so it needs complete reachability with global deduplication: once a number has been found, it is never explored again.

**Why unlimited presses do not make the graph infinite.** There are infinitely many press sequences, but every node is a number the display can show, and only 10,000 exist. The search visits nodes, not sequences, so it handles at most 10,000 of them, however long the sequences get.

### Why global deduplication is necessary

The graph has cycles and self-loops:

- **Cycles:** `[9]` and `[bksp]` move between 9 and 99, and back.
- **Self-loops:** `[*1]` always leaves the number unchanged, and `[bksp]` does at 0.
- **Overflowing presses:** these are also self-loops, since the display keeps its number.

With only per-round deduplication, as in Part 1, a cycle would put the same numbers back into every round, and the search would never end. A single visited set across the whole search prevents this. A press's result depends only on the current number, so exploring a number a second time cannot reveal anything new.

An overflowing press would lead back to the current number, which is already visited, so skipping it is equivalent to following it.

### Queue-based traversal

1. Reuse Part 1's operation parser and operation execution function.
2. Initialize a queue (`collections.deque`) containing 0.
3. Initialize a global visited set containing 0.
4. While the queue is not empty:
   - Remove the next value from the queue.
   - Apply every available button independently to that value.
   - If the resulting value exceeds 9999, skip that operation and continue evaluating the remaining buttons.
   - If the resulting value is already visited, skip it.
   - Otherwise, add it to the visited set and enqueue it for future exploration.
5. Once the queue is empty, return the sum of all visited values.

A number is marked as visited when it is added to the queue, not when it is removed. It can therefore never be in the queue twice, even if several presses reach it before it is explored.

### Implementation

[`part2.py`](part2.py) imports `INPUT_PATH`, `parse_operations` and `apply_operation` from `part1.py`, so both parts read the same `input.txt`, accept the same buttons and give them the same meaning. `part1.py` did not need any changes.

| Function | Role |
| --- | --- |
| `reachable_values` | The breadth-first search, with the display limit and the global visited set |
| `sum_reachable_values` | Adds up the distinct reachable numbers |
| `main` | Reads `input.txt`, then prints the sum or an error |

The range check is written as `0 <= result <= 9999`. No operation can produce a negative number, but the check states the full display range.

### Correctness

- **Only reachable numbers are visited.** 0 is shown at the start, and every other visited number is a valid result of one press from a number already visited.
- **Every reachable number is visited.** Take any number v that some valid sequence reaches, and use induction on the length of the shortest such sequence. The number shown just before v is visited, so it is eventually removed from the queue, and every button is applied to it, including the one that gives v. v fits on the display, so it is visited then if it has not been already.
- **Overflowing presses lose nothing.** They leave the display unchanged, so they never lead to a new number.
- **Summation:** summing the visited set adds each distinct number once.

### Termination

Every number enters the visited set at most once and is never removed. A number is added to the queue only at the moment it enters the visited set, so there are at most 10,000 additions to the queue, one for each value from 0 to 9999. Each loop iteration removes one number and presses B buttons, so the loop runs at most 10,000 times and then the queue is empty.

### Complexity

With B buttons and V distinct reachable numbers (V ≤ 10,000):

| | Value |
| --- | --- |
| Traversal time | O(V × B) expected, assuming constant-time operations and set lookups |
| Traversal auxiliary space | O(V), for the visited set and the queue |
| Maximum number of states | 10,000 |
| Maximum number of presses evaluated | 10,000 × B |
| Maximum possible sum | 0 + 1 + … + 9999 = 49,995,000 |

These bounds count presses, not the cost of handling the buttons themselves. Parsing takes time proportional to the length of the input, and storing the buttons takes space proportional to their number and their operand lengths. A press works on a number of at most four digits, but a long operand can briefly create a longer number before it is rejected. Appending a 50-digit operand, for example, builds a 54-digit number. With short operands, each press costs constant time.

| | Part 1 | Part 2 |
| --- | --- | --- |
| Exploration | Depth-limited to three presses | Complete, with no depth limit |
| Deduplication | Within each round | Global, across the whole search |
| State space | Unbounded numbers | 0 to 9999 |
| Worst-case transitions | O(B³) | O(V × B), at most 10,000 × B |

Part 2's work is bounded by the size of the display rather than the number of presses. It grows linearly with B, while Part 1's grows with B³.

### Independent fixed-point reference

The tests include a separate reference that works without a queue. It starts with the set {0}, presses every button from every number found so far, and treats an overflowing press as returning the original number. It merges the results into the set and stops when a full pass adds nothing new. It shares only the button semantics (`apply_operation`) with the solution, since those have their own tests in Part 1.

### Testing

[`test_part2.py`](test_part2.py) uses only the official example and synthetic data, and never reads `input.txt`. Tests of the command-line entry point use temporary files.

- **Official example:** the sum of 35,332,647. Every value fits on the display, 9999 is reached even though it needs four presses, and every Part 1 number is included.
- **Synthetic cases:**

  | Buttons | Reachable numbers | Sum |
  | --- | --- | ---: |
  | `[9]` | 0, 9, 99, 999 and 9999 | 11,106 |
  | `[9] [bksp]` (cyclic) | 0, 9, 99, 999 and 9999 | 11,106 |
  | `[*1] [oct] [bksp]` (self-loops only) | 0 | 0 |
  | All ten digits | Every number from 0 to 9999 | 49,995,000 |

  For the complete state space, a wrapper counts the presses: exactly 100,000, which is 10,000 numbers × 10 buttons. This confirms the numbers are found by searching, not returned from a formula.
- **Search behaviour:**
  - **Starting state:** 0 is always included.
  - **Expanded once:** each number is expanded exactly once, with presses counted equal to V × B.
  - **Duplicates:** duplicate buttons change nothing, and a number reached by several sequences counts once.
  - **Termination:** the search finishes on cycles and self-loops.
- **Display limit:**
  - **Boundary:** 9999 is valid, and 10000 is rejected.
  - **Overflow sources:** append, multiplication, replacement and octal conversion.
  - **Other buttons:** these are still tried after an overflowing one.
  - **No intermediates:** an overflowed value is never used as an intermediate step, for example 12356 / 10 or 99999 with a backspace.
  - **Part 1 unaffected:** the limit does not apply to Part 1.
- **Shared code:** the same input path, `parse_operations` and `apply_operation` as Part 1.
- **Reference comparison:** the search and the fixed-point reference produce identical sets and sums for the official example, the seven synthetic cases above and in the display-limit tests, and 60 seeded button sets that between them use all six operation types.
- **Defect detection:** ten deliberately broken copies, made outside the repository, were each run with a 20-second limit, and all were caught:
  - **Failed the tests:**
    - the three-press limit kept from Part 1
    - 9999 rejected
    - the rest of the buttons skipped after an overflow
    - overflow truncated to the first or last four digits
    - an overflowed value used for one more press
    - duplicate arrivals counted in the sum
  - **Never finished, killed after 20 seconds:** values above 9999 allowed, and two versions without global deduplication. Run on its own, the press-counting test fails all three quickly, because the count would go past 10,000 per button.
  - **Control:** a copy that returns the original number on overflow, instead of skipping the press, passed every test, confirming the two are equivalent.

Result: all 27 tests pass, and the 38 Part 1 tests still pass.

### Synthetic performance measurements

[`benchmark_part2.py`](benchmark_part2.py) is kept separate from the solution and the unit tests, and never reads `input.txt`. Times are from a single run on the development machine:

| Workload | Buttons B | Reachable V | Presses V × B | Seconds |
| --- | ---: | ---: | ---: | ---: |
| Official example | 6 | 8,040 | 48,240 | 0.011 |
| Every digit (complete state space) | 10 | 10,000 | 100,000 | 0.023 |
| Cycles and duplicates (15 buttons × 10) | 150 | 10,000 | 1,500,000 | 0.354 |
| Random mix of 10 buttons | 10 | 1,000 | 10,000 | 0.003 |
| Random mix of 50 buttons | 50 | 7,221 | 361,050 | 0.089 |
| Random mix of 100 buttons | 100 | 9,568 | 956,800 | 0.214 |
| Random mix of 500 buttons | 500 | 9,994 | 4,997,000 | 1.107 |
| Random mix of 1,000 buttons | 1,000 | 10,000 | 10,000,000 | 2.243 |

- **Scaling:** the time grows in proportion to V × B, at about 0.22 microseconds per press.
- **Duplicate buttons:** these cost a press each, but add no new numbers.
- **Optimization:** as agreed, none has been made.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (both parts use it, and it is ignored by Git), then run these from the repository root:

```sh
# Solutions
python3 "Day 5 - Rhythmic Factory/part1.py"
python3 "Day 5 - Rhythmic Factory/part2.py"

# Tests (no puzzle input needed)
python3 "Day 5 - Rhythmic Factory/test_part1.py" -v
python3 "Day 5 - Rhythmic Factory/test_part2.py" -v

# Synthetic benchmark (optional, takes a few seconds)
python3 "Day 5 - Rhythmic Factory/benchmark_part2.py"
```

## AI assistance

I formulated the Part 1 bracket-parsing and exhaustive-search approach, including the observation about single presses, and the reuse of the graph approach for Part 2. The Part 1 breadth-first refinement, the resolution of my question about overflowing intermediate states, and the Part 2 traversal were agreed in technical discussions. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
