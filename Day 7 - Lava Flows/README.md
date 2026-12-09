# Day 7: Lava Flows

Puzzle: <https://adventofcode.com/2026/day/7>

## Part 1

### Problem summary

Each line of the input places one named location on a two-dimensional grid. A location can be:
- **Absolute:** placed at fixed coordinates.
- **Relative:** placed at an offset from another location.
- **Midpoint:** placed exactly halfway between two other locations.

Names are made of capital letters, and the lines can come in any order. Many lines have nothing to do with the location we want, and some of them mention locations that are never defined. A name can also appear on more than one line (see [Duplicate definitions](#duplicate-definitions-a-corrected-assumption)). The task is to find the coordinates of the location called `SHOVEL`.

### My initial observations

I identified two main challenges:

1. Many instructions are unrelated to the answer.
2. Some locations depend on other locations whose coordinates are not yet known.

My initial approach was to find the instruction that defines SHOVEL, and to represent every instruction as a key-value pair. Each line is split at the word ` is `:
- **Key:** the location's name, to the left of ` is `.
- **Value:** the instruction that places it, to the right.

### The three instruction types

| Type | Written as | Coordinates |
| --- | --- | --- |
| Absolute | `A is at 10606,13707` | Given directly |
| Relative | `B is +17,-161 from A` | A's coordinates plus the offset |
| Midpoint | `D is between E and B` | Exactly halfway between E and B |

When parsed, each value becomes a small named tuple: `Absolute(x, y)`, `Relative(dx, dy, reference)` or `Midpoint(first, second)`. This keeps the three types distinct.

### A directed dependency graph

In our technical discussion, we recognized that the instructions form a directed dependency graph:
- **Nodes:** each location.
- **Edges:** each location points to the locations its instruction needs.

| Type | Number of dependencies |
| --- | ---: |
| Absolute | 0 |
| Relative | 1 |
| Midpoint | 2, or the same location twice |

Resolving SHOVEL means following these edges until only absolute locations remain, then calculating back up.

**Only reachable locations matter.** SHOVEL's coordinates depend only on the locations reachable from it along these edges. Every other definition can be read and stored but never evaluated. So a definition that mentions an undefined location, or belongs to a cycle, does no harm as long as SHOVEL never reaches it. Starting from SHOVEL, rather than resolving every location, is what makes the unrelated instructions irrelevant.

### An explicit dependency stack

I proposed keeping an explicit stack of the dependencies still being worked out, and solving them one at a time. We refined this into an iterative depth-first search with memoization and cycle detection. It uses four structures:

| Structure | Holds | Purpose |
| --- | --- | --- |
| Instruction dictionary | Every location's parsed instruction, or a record of its conflicting definitions | Read only; never changed while resolving |
| Dependency stack | The chain of locations currently being worked out, SHOVEL at the bottom | The top is the next location to resolve |
| Resolved coordinates | Every location calculated so far | Memoization: nothing is calculated twice |
| Active set | Exactly the locations on the stack | Detects a cycle in constant expected time |

Each step looks at the location on top of the stack:
- **Conflicting definitions:** if the location is defined in different ways, resolution stops with an error (see [Duplicate definitions](#duplicate-definitions-a-corrected-assumption)).
- **No missing dependencies:** if all its dependencies are already resolved (always true for an absolute location), its coordinates are calculated and stored. It is then removed from the stack and from the active set.
- **A missing dependency:** otherwise, its first missing dependency is pushed onto the stack. Before that, the dependency is checked: it must be defined, and it must not already be active.

**Why iterative.** Python limits recursion depth to about 1,000 calls by default. A recursive search would fail on a longer chain of dependencies, while an explicit stack is limited only by memory. The tests resolve a chain of 50,000 locations.

### Memoization and shared dependencies

Several locations often depend on the same location. For example, two branches can start from one fixed point and later meet at a midpoint.
- **Reuse:** once a location is resolved, its coordinates are reused wherever they are needed. It is never pushed again.
- **Exactly once:** each reachable location is therefore calculated exactly once.
- **Constant inspections:** it is inspected at most three times: once to push each missing dependency, and once to calculate it.

Without memoization the answers would be the same, but a ladder of 12 diamonds already needs 16,382 calculations instead of 38. A ladder of 1,000 diamonds has 2^1000 different routes to its base.

### Cycle detection

The active set contains exactly the locations on the stack. Each location on the stack depends on the one below it, so the stack is a path through the dependency graph. If the dependency about to be pushed is already active, it is somewhere on that path. The path then leads from it back to itself, which is a circular dependency. The error shows the whole cycle, for example `circular dependency: A -> C -> D -> A`.

**Shared dependencies are not cycles.** A location that has already been resolved is reused, never checked against the active set, and it has already left the active set anyway. Only a location that is still waiting for its own dependencies can complete a cycle.

**Reachable cycles are unsupported.** The solver evaluates dependencies; it does not solve simultaneous equations. Some cyclic systems could in principle have a solution: for example, A is at an offset from B while B is halfway between A and a fixed point. Any cycle that SHOVEL reaches is still reported as an error. Cycles that SHOVEL never reaches are never visited, so they cause no error.

### Exact midpoint arithmetic

A midpoint of two whole-number points can fall halfway between whole numbers. The puzzle does not mention fractions, and the answer is expected to be whole numbers, but nothing is rounded, floored or truncated along the way.
- **Exact fractions:** all coordinates are Python `fractions.Fraction` values, so every midpoint is exact, whatever its size.
- **Intermediate fractions allowed:** a later step can bring a fraction back to whole numbers. For example, the midpoint of (1/2, 3/2) and (3/2, 1/2) is (1, 1).
- **Final check:** only SHOVEL's final coordinates must be whole numbers. If they are not, the program prints an error such as `SHOVEL is at (1/2, 1/2), which is not a pair of whole numbers as the answer format expects`. It never prints a rounded answer.

Floating-point numbers would not be safe. They are exact only up to 2^53, about 9 × 10^15, and the tests include coordinates beyond that.

### Missing and unrelated locations

**Checked when needed.** Missing locations are checked only when SHOVEL actually needs them.
- **Missing dependency:** if a location SHOVEL depends on mentions an undefined location, the error names both, for example `location A depends on C, which is not defined`.
- **Unrelated references:** a reference to an undefined location from an unrelated definition is never looked at.
- **No SHOVEL:** if SHOVEL itself is not defined, the error says so. A name like `SHOVELS` or `BIGSHOVEL` does not count, because names are matched exactly.

**Parse errors and resolution errors are separate.**
- **Parsing:** malformed lines are rejected while reading the input.
- **Resolving:** missing dependencies, circular dependencies and conflicting definitions are only errors when the resolution reaches them.

### Duplicate definitions (a corrected assumption)

**The original assumption.** The first version assumed that every location is defined exactly once. Its parser rejected any name that appeared on a second line, even if both lines were identical. The rule applied to every line of the input, whether SHOVEL needed the location or not.

**What happened.** All 45 tests of the first version passed. When I ran it on my own puzzle input, it stopped before resolving anything:

```text
Error: line 28: location BQGG is already defined on line 4
```

This README makes no claim about that location. We have not established whether SHOVEL needs it, or whether its two definitions agree, and the input was not inspected to find out.

**Why the tests passed.**
- **Same assumption:** every test input was built on the same assumption. The official example defines each name once, and the synthetic generator created each name exactly once.
- **Rule enforced, not checked:** the one duplicate test checked that duplicates were rejected. It confirmed that the rule was enforced, not that the rule was right.
- **Limits of mutation testing:** mutation testing shows that the tests notice departures from the specified behaviour. It cannot show that the specification matches real inputs.

**Why the global rule was too strict.** The resolver was designed so that only what SHOVEL needs matters, and undefined references and cycles in unrelated lines are ignored. The duplicate check was the exception. It ran on every line before resolution began, so a repeated name anywhere stopped the program, including one SHOVEL may never reach. That contradicted the target-driven design.

**The revised rules.**

| Situation | Result |
| --- | --- |
| Name defined once | Resolved normally |
| Name repeated, and every definition means the same | Stored once and resolved normally |
| Name defined in different ways, and never needed by the target | Ignored, like any unrelated line |
| Name defined in different ways, and needed by the target | An error naming the location, each distinct definition with its line numbers, and the dependency path that needs it |

No definition is ever chosen over another: not the first, and not the last.

**When two definitions mean the same.** Two definitions count as identical when they give the same coordinates, whatever the coordinates of the locations they refer to. They are compared after parsing, not as text:
- **Numbers by value:** `+0`, `-0` and `0` are equal, and so are `5`, `+5` and `05`.
- **Midpoint order:** `between A and B` means the same as `between B and A`.
- **A midpoint with itself:** `between A and A` means the same as `+0,+0 from A`.

Anything else counts as different, even if the two definitions happen to give the same coordinates. For example, `B is at 30,40` and `B is +20,+20 from A` conflict even when A is at 10,20. Treating them as the same would mean resolving every definition of a location and comparing the results, which is outside the agreed approach.

**Representation.** The dictionary still has one entry per name, so lookups stay O(1) expected:
- **Merging:** parsing collects the lines of each repeated name and merges them once every line has been read.
- **One meaning:** a name defined once, or only in equivalent ways, maps to a single instruction (the first one written), exactly as before.
- **Different meanings:** a name defined in different ways maps to a `Conflict` record. It holds each distinct instruction as first written, with every line number that gives it.
- **No extra cost for single names:** names that appear only once are stored exactly as before.

**Detection during resolution.** The conflict check runs when a location reaches the top of the stack, before anything else is done with it. Because the stack is the dependency path, the error can show how the target came to need the location:

```text
location BASE has conflicting definitions: 'at 1,2' on line 6; 'at 1,3' on line 7 (required via SHOVEL -> TOP -> MID -> LOW -> BASE)
```

The stack, memoization, active set, cycle detection and exact arithmetic are all unchanged.

**Regression examples.** These two inputs are now part of the tests:

| Input | Result |
| --- | --- |
| `A is at 10,20` / `SHOVEL is +2,+4 from A` / `B is at 30,40` / `B is at 50,60` | Prints `12,24`. SHOVEL never needs B, so B's conflict is ignored |
| `A is at 10,20` / `A is at 30,40` / `SHOVEL is +2,+4 from A` | `Error: location A has conflicting definitions: 'at 10,20' on line 1; 'at 30,40' on line 2 (required via SHOVEL -> A)` |

### Input format and validation

- **Lines:** each non-blank line holds one definition. Blank lines, and whitespace at either end of a line (including Windows line endings), are ignored.
- **Separator:** each line is split at its first ` is `, which is exactly one space, `is`, one space. The name on the left must be one or more ASCII capital letters.
- **Instructions:** the instruction on the right must be exactly one of these:
  - `at X,Y`
  - `DX,DY from NAME`
  - `between NAME and NAME`

  Words are separated by exactly one space, and there are no spaces inside a coordinate pair.
- **Numbers:** each number is ASCII digits with an optional `+` or `-`, so `+0` and `-0` both mean 0. Leading zeros are accepted and read by value.
- **Repeated names:** these are allowed, as described in [Duplicate definitions](#duplicate-definitions-a-corrected-assumption). Every line must still be well-formed, including a line that repeats a name.
- **Errors:** each parsing error names its line number. Input with no definitions is an error.

When run as a script, every error is printed to stderr with exit code 1.

### Worked example

The official example defines A to G, and SHOVEL. G refers to H, which is never defined.

| Step | Stack (bottom → top) | Action |
| ---: | --- | --- |
| 1 | SHOVEL | SHOVEL needs F and C; F is missing, so push F |
| 2 | SHOVEL, F | F is at (9960, 13817); store it and pop |
| 3 | SHOVEL | C is still missing, so push C |
| 4 | SHOVEL, C | C needs D, so push D |
| 5 | SHOVEL, C, D | D needs E and B; push E |
| 6 | SHOVEL, C, D, E | E is at (10379, 13888); store and pop |
| 7 | SHOVEL, C, D | B is still missing, so push B |
| 8 | SHOVEL, C, D, B | B needs A, so push A |
| 9 | SHOVEL, C, D, B, A | A is at (10606, 13707); store and pop |
| 10 | SHOVEL, C, D, B | B = A + (17, −161) = (10623, 13546); store and pop |
| 11 | SHOVEL, C, D | D = midpoint of E and B = (10501, 13717); store and pop |
| 12 | SHOVEL, C | C = D + (−91, 60) = (10410, 13777); store and pop |
| 13 | SHOVEL | SHOVEL = midpoint of F and C = (10185, 13797); store and pop |

The stack at step 9, `SHOVEL, C, D, B, A`, is the dependency chain from the technical discussion. Seven locations are calculated, each once. G and H are never looked at, so the undefined H causes no error. The program prints `10185,13797`.

### Final algorithm

1. Parse the input into the instruction dictionary, rejecting malformed lines. Merge the definitions of each repeated name: a single instruction if they all mean the same, otherwise a conflict record.
2. Check that the target is defined. Start the stack and the active set with the target.
3. While the stack is not empty, look at the location on top:
   - **It has conflicting definitions:** raise an ambiguity error that shows its definitions, their line numbers and the stack path.
   - **All its dependencies are resolved:** calculate its coordinates exactly, store them, and remove it from the stack and the active set.
   - **Otherwise:** take its first unresolved dependency.
     - If that dependency is undefined, raise a missing-location error.
     - If it is already active, raise a circular-dependency error.
     - Otherwise, push it and mark it active.
4. Return the target's coordinates.
5. On the command line, check that SHOVEL's coordinates are whole numbers and print them as `x,y`.

The resolver, `resolve_location`, accepts any target name, so the tests can resolve every location.

### Implementation

[`part1.py`](part1.py) uses only the Python standard library.

| Function | Role |
| --- | --- |
| `parse_instruction` | Converts the text after ` is ` into `Absolute`, `Relative` or `Midpoint` |
| `standard_form` | Gives every instruction with the same meaning the same form, for comparison only |
| `merge_definitions` | Merges a repeated name's definitions into one instruction, or a `Conflict` record |
| `parse_instructions` | Builds the instruction dictionary, rejecting malformed lines and merging repeated names |
| `offset_point`, `midpoint` | Exact arithmetic on coordinates |
| `whole_number_coordinates` | Converts the final coordinates to integers, or reports that they are not whole |
| `dependencies` | The locations an instruction needs, in the order they are resolved |
| `evaluate` | Calculates one location once its dependencies are resolved |
| `describe`, `describe_lines`, `conflict_message` | Write the ambiguity error |
| `resolve_location` | The iterative depth-first search with the stack, memoization, the active set and the conflict check |
| `main` | Reads `input.txt`, then prints `x,y` or an error |

Nothing is kept between calls: each call to `resolve_location` builds a fresh stack, active set and resolved dictionary.

### Correctness

These invariants hold before every step:
- **The active set mirrors the stack.** Every push adds to both and every pop removes from both.
- **The stack is a dependency path.** Each location on the stack depends on the location directly below it.
- **Every resolved location has its true coordinates.** A location is calculated only once all its dependencies are resolved, and the arithmetic is exact.

These invariants give the following results:
- **Only reachable locations are visited.** The target is pushed first, and after that only dependencies of locations on the stack are pushed.
- **Each location is pushed at most once.** It is pushed only while unresolved and inactive. It then stays active until it is resolved, and a resolved location is never pushed again.
- **Termination.** Each step pushes, pops or raises an error, and there are at most K pushes and K pops, so the search takes at most 2K steps.
- **Cycles are reported.** A dependency that is already active lies on the stack path, so pushing it would close a cycle. Conversely, suppose SHOVEL reached a cycle and no error were raised. The target is only calculated after everything it reaches, so some location on the cycle would be calculated. The first such location would have needed another location on the cycle to be calculated before it, which is impossible. An error must therefore be raised before the target is resolved.
- **Conflicts are never resolved, and are reported only when needed.**
  - **Needed:** a location is calculated only while it is on top of the stack, after the conflict check. So a location with conflicting definitions is never calculated, and the target can only be resolved if none of its dependencies has a conflict.
  - **Not needed:** a location the target never reaches is never placed on the stack, so its conflict is never examined.
  - **Equivalent definitions:** merging them cannot change a result, because by definition they give the same coordinates.

### Complexity

Since duplicate definitions are allowed, the number of lines and the number of names are no longer the same. Let:
- **N:** the number of definition lines;
- **M:** the number of distinct names (M ≤ N);
- **C:** the number of lines whose name has conflicting definitions (C ≤ N);
- **K:** the number of locations reachable from the target (K ≤ M);
- **D:** the number of dependency edges among them (D ≤ 2K);
- **L:** the deepest chain on the stack (L ≤ K).

| Step | Time | Space |
| --- | --- | --- |
| Parsing and indexing | O(N) expected, for lines of bounded length | O(M) dictionary entries, plus O(N − M) for repeated lines while parsing |
| Merging repeated names | O(N − M) expected | O(C) line numbers kept in conflict records |
| Resolving the target | O(K + D) expected | O(K) for resolved coordinates |
| Stack and active set | | O(L) |
| Overall | O(N + K + D), that is O(N) | O(N) at the peak of parsing; O(M + C) kept afterwards |

- **What changed.** Before the revision, N counted both lines and names, because each name appeared exactly once. Parsing time is still linear in the number of lines.
  - **Dictionary:** it now has M entries rather than one per line.
  - **Repeated lines:** each costs O(1) expected to set aside and merge.
  - **Conflict records:** they keep one line number per line of a conflicting name.
  - **Resolution:** its cost is unchanged apart from one constant-time conflict check each time a location is looked at.
- **Unrelated definitions are cheap.** Parsing must still read every line, so unrelated definitions, including unrelated duplicates and conflicts, cost O(N) in total to index. They are never evaluated, and resolution time does not grow with them.
- **Each step is constant work.** Each push, pop, lookup and membership test is expected O(1), and an instruction has at most two dependencies.
- **Error messages** copy part of the stack (and, for a conflict, that location's definitions), but only once, when an error is raised.

**Arithmetic is not constant-time in general.** The bounds above count operations, assuming each addition or halving takes constant time. That holds for numbers of bounded size, but not for arbitrary-precision exact fractions.
- **Cost grows with size:** the cost of a `Fraction` operation grows with the lengths of its numerators and denominators, including the greatest-common-divisor step that keeps them reduced.
- **Midpoints lengthen denominators:** each nested midpoint can double the denominator, so a chain of m nested midpoints can produce denominators of m bits.
- **No unconditional linear bound:** the total bit-level cost can therefore grow faster than linearly in the worst case, so no linear bound is claimed for it.

On whole-number inputs of ordinary size, which is what the puzzle uses, the numbers stay short.

### Relationship to real-world systems

The same idea appears in many systems that compute things from other things on demand. These are analogies, not claims that those systems use this exact algorithm:
- **Build systems such as Make:** these build a target only after its prerequisites, build only what the requested target needs, reuse anything that is already up to date, and report circular dependencies.
- **Package managers:** these install a package's dependencies before the package and install a shared dependency once. They must also deal with cycles. Most also choose between versions that satisfy constraints, a much harder search problem. Here nothing is chosen: a location with conflicting definitions is an error if it is needed.
- **Spreadsheet engines:** these calculate a cell after the cells it refers to, keep track of dependencies so they recalculate only what is needed, and warn about circular references.

### Independent reference testing

The tests include a separate reference evaluator that uses no stack at all:
- **Repeated passes:** it sweeps over the unresolved lines again and again, calculating each line whose locations are already known.
- **Stopping:** it stops as soon as the target is known, and fails if a whole pass makes no progress.
- **Independence:** it parses the text with its own simple splitting and does its own `Fraction` arithmetic, sharing no code with `part1.py`.
- **Duplicates:** it groups each name's lines by meaning, using its own key built from the split words. A name whose lines have more than one meaning is never resolved, so a target that needs it makes no progress and fails.

**Generating synthetic inputs.**
- **Dependency order:** locations are created one at a time, each fixed or built from earlier locations, so every expected coordinate is known as it is written.
- **SHOVEL last:** SHOVEL is the last location created.
- **Unrelated lines:** some depend on undefined locations, some form cycles, and some build on the graph without SHOVEL needing them.
- **Equivalent repeats:** some lines repeat a location's definition in another form that means the same: a different sign or zero, swapped midpoint names, or a midpoint with itself written as a zero offset. These can be any location, including SHOVEL and its dependencies.
- **Unrelated conflicts:** some lines give a different definition to a location SHOVEL never needs, either an unreachable location of the graph or a new name. Any location that depends on one of these is left out of the expected coordinates.
- **Shuffling:** all lines are shuffled.

**Checking.** The resolver and the reference must both match the generated coordinates. The tests also check that the resolver looks up exactly the locations SHOVEL depends on, and nothing else. Every location blocked by a conflict must fail in both.

**Coverage:**
- 60 seeded inputs of 2 to 400 locations, with up to 60 unrelated additions and up to 40 duplicate lines. 59 of them contain at least one conflict, and SHOVEL itself is repeated in 29.
- 20 inputs with coordinates up to 10^18.
- Every location of a 60-location graph used as the target, including the locations blocked by conflicts.
- One input with 20,000 unrelated additions, and one with 20,000 duplicate lines (5,151 conflicting names).

### Testing

[`test_part1.py`](test_part1.py) uses only the official example and synthetic data, and never reads `input.txt`. Tests of the command-line entry point use temporary files.

- **Parsing:**
  - **Instruction forms:** all three types; positive, negative and signed-zero numbers; multi-letter names.
  - **Names and order:** exact matching of `SHOVEL` against `SHOVELS`, `BIGSHOVEL` and `SHOVE`; whitespace rules; any line order.
  - **Errors:** 25 malformed lines (each checked for its message and line number), a malformed line that repeats a name, and empty input.
  - **Not errors:** undefined references, and repeated names. Repeated names are merged into one instruction or a `Conflict` record.
- **Arithmetic:**
  - **Offsets and signs:** offsets in every direction, and negative coordinates.
  - **x and y order:** the two coordinates are never swapped.
  - **Midpoints:** midpoints across zero, fractions that later become whole numbers, and a fractional answer that is reported rather than rounded.
  - **Large numbers:** integers beyond floating-point precision.
- **Resolution:**
  - **Official example:** every official location is checked, and G and H are never looked up. The command line prints `10185,13797`.
  - **Shapes of target:** SHOVEL as each instruction type, other targets, nested midpoints, mixed instructions, and a midpoint of one location with itself.
  - **Sharing:** shared dependencies, eight branches converging on one root, and a 12-rung diamond ladder. Each is checked to evaluate every location exactly once.
  - **State:** the instruction dictionary is unchanged, and independent calls share no state.
  - **Unrelated definitions:** unrelated missing references and cycles, and 20,000 unrelated definitions that are never looked up.
  - **Errors:** missing dependencies, direct and indirect cycles (each checked for its exact message).
  - **Depth:** a chain of 50,000 locations, well past Python's recursion limit.
- **Duplicate definitions** (added with the revision):
  - **Identical repeats:** identical absolute, relative and midpoint definitions, written with different signs and leading zeros. Midpoints with their names swapped, and a midpoint with itself written as a zero offset.
  - **Signed zero:** six ways of writing a zero pair, all treated as one definition.
  - **Conflicts:** in an unrelated location (ignored, and never looked up); in SHOVEL itself; in a required dependency; and five levels deep, after a sibling branch has already been resolved and popped.
  - **Order:** the same duplicates in 30 shuffled orders, with the reported line numbers checked against each order.
  - **Scale:** 20,000 duplicate lines, giving 5,151 conflicting names. The result must be unchanged, and the same as with every repeated line removed.
  - **Diagnostics:** exact messages, including a location with three different meanings, two of them repeated on several lines.
  - **State:** the instruction dictionary is unchanged after both successful and failed resolutions.
- **Command line:** output, including negative coordinates and the unrelated-conflict example (`12,24`). Errors for:
  - a missing file, an empty file or a malformed line
  - no SHOVEL, a missing dependency or a cycle
  - a conflicting required location
  - a fractional answer

Lookups and evaluations are counted only in the tests: one wraps the instruction dictionary to record lookups, the other wraps `evaluate`. The solution itself contains no instrumentation.

Result: all 59 tests pass. The first version had 45; the revision replaced the duplicate-rejection test and added 14.

### Mutation testing

**Method.** Modified copies of `part1.py` were made outside the repository. `part1.py` and the tests were checksummed before and after each round and never changed.
- **Running:** every test method was run separately against each copy, with an 8-second limit, so a copy that never finishes is still attributed to the tests it hangs.
- **Two rounds:** the first round tested the original version. The second, after the duplicate-definition revision, tested the new duplicate handling.

#### First round: the original version (45 tests)

Twenty-three copies:
- **Twenty-one plausible mistakes:** these cover arithmetic, resolution, validation and efficiency.
- **Two valid alternatives:** these are included as controls.

| Deliberate change | Kind of defect | Tests that caught it |
| --- | --- | --- |
| Offsets subtracted instead of added | Wrong answer | 23: official example, arithmetic, reference comparisons, command line |
| x and y offsets swapped | Wrong answer | 20: x and y order, official example, reference comparisons |
| Negative offsets read as positive | Wrong answer | 19: parsing, official example, reference comparisons |
| Midpoint written as `a + b / 2` | Wrong answer | 21: midpoint arithmetic, nested midpoints, official example |
| Midpoint rounded | Wrong answer | 9: fractional arithmetic, reference comparisons, command line |
| Midpoint floored with `//` | Wrong answer | 9: the same tests |
| Midpoint calculated in floating point | Wrong answer for large numbers | 2: large-integer arithmetic, and large-coordinate reference comparisons |
| Fractional answer truncated instead of reported | Wrong answer, silently | 2: the fractional-answer tests |
| Only a midpoint's first dependency resolved | Crash | 23: most resolution tests |
| Locations calculated before their dependencies (missing ones taken as the origin) | Wrong answer | 28 |
| Requested target ignored (always SHOVEL) | Wrong answer for other targets | 8: other-target tests, every official location |
| Every location resolved up front, with errors | Fails on unrelated lines | 15: the official example fails on G's undefined H |
| Every location resolved up front, errors ignored | Breaks the target-driven invariant; answers still correct | 8: lookup and evaluation counts; the 50,000-long chain times out |
| Memoization removed | Breaks the efficiency guarantee; answers still correct | 3: evaluation counts (16,382 instead of 38 on the diamond ladder) |
| Recursive search instead of the explicit stack | Fails on deep input | 1: the 50,000-long chain (RecursionError) |
| Cycle check scans the stack list instead of the set | Performance only | Only by the time limit: see below |
| Completed locations left in the active set | Memory only | Not detected: see below |
| Reachable cycles not detected | Never finishes | 2: the cycle tests hang |
| Shared dependencies treated as cycles | Wrongly rejects valid input | 29 |
| Missing required dependency not checked | Unclear crash (KeyError) instead of a clear error | 3: missing-location tests |
| Duplicate definitions silently overwritten | Accepts invalid input | 2: duplicate-definition tests |

The last row tested the original rule that every repeated name is an error. That rule turned out to be wrong (see [Duplicate definitions](#duplicate-definitions-a-corrected-assumption)), and the second round replaces this row.

**Survivors and near-survivors:**
- **Floating-point midpoints:** at first, only one test caught this. The synthetic coordinates, up to 10^6, are small enough for floats to stay exact. That was a real gap, so the reference comparison now also runs on coordinates up to 10^18, which floats cannot represent exactly.
- **Scanning the stack list instead of the set:** answers stay correct, but each cycle check becomes O(L) instead of O(1).
  - **Without a limit:** the 50,000-long chain test passes, slowly, in 44.7 s instead of 1.4 s.
  - **Why no test was added:** a wall-clock test would be unreliable across machines, so the benchmark is where this would show.
- **Completed locations left in the active set:** genuinely undetectable from outside.
  - **Why it is harmless:** a dependency is checked against the active set only while it is unresolved, and a completed location is always resolved, so a leftover entry is never consulted.
  - **The only cost:** the active set grows to K entries instead of L.
  - **Why no test was added:** a test would have to reach into the function's local variables.

**Equivalent alternatives.** These two controls behave correctly:

| Alternative | Result |
| --- | --- |
| Midpoint as `a + (b − a) / 2` | Passes every test: the same exact value |
| Resolve a midpoint's second dependency first | Same answers. Caught by 1 test, because when two dependencies are both missing it reports the other one first, which is also a valid error |

**Re-run after the revision.** The other 22 copies were rebuilt from the revised `part1.py` and run against the 59 revised tests.
- **Defects:** every defect was still caught, most by more tests than before. For example, subtracted offsets were caught by 29 tests instead of 23.
- **Survivors:** the same two copies survived. The stack-scan copy was caught only by the time limit, and the leftover active-set copy was undetectable.
- **Alternatives:** both behaved as before.

#### Second round: duplicate definitions (59 tests)

Fourteen new copies:
- **Twelve plausible mistakes:** these are in duplicate handling.
- **Two valid alternatives:** these are included as controls.

| Deliberate change | Category | Effect | Tests that caught it |
| --- | --- | --- | --- |
| Global duplicate rejection restored | Input validation | Rejects valid input | 18: every duplicate test, synthetic comparisons, command line |
| First conflicting definition silently used | Functional correctness | Wrong answer instead of an error | 11: conflict tests, blocked synthetic locations, command line |
| Last conflicting definition silently used | Functional correctness | Wrong answer instead of an error | 12: the same, plus the check that the first-written form is kept |
| Identical duplicates treated as conflicts | Input validation | Rejects valid input | 11: identical-repeat and signed-zero tests, synthetic comparisons |
| Duplicates compared exactly as parsed, so midpoint order matters | Input validation | Rejects equivalent definitions | 6: swapped-midpoint tests, synthetic comparisons |
| A midpoint with itself not matched to a zero offset | Input validation | Rejects equivalent definitions | 2: the midpoint-repeat test, seeded synthetic graphs |
| Conflict check removed | Diagnostics | Required conflicts crash with `AttributeError` | 8: required-conflict tests, command line |
| Conflicts checked only for the requested target | Input validation | Deeper required conflicts crash | 7: required and deep conflict tests, command line |
| Conflicting locations dropped | Diagnostics | Reported as "not defined", which is misleading | 11: conflict tests, command line |
| Conflicts rejected while parsing, even unrelated ones | Input validation | Rejects valid input | 14: unrelated-conflict tests, synthetic comparisons, command line |
| Only the first line of each distinct definition recorded | Diagnostics | Message leaves out repeated lines | 4: exact-message tests with repeated lines |
| Dependency path left out of the conflict message | Diagnostics | Message does not say why the location is needed | 5: exact-message tests |

All twelve mistakes were caught, so there are no survivors in this round.

| Alternative | Result |
| --- | --- |
| Standard form that sorts midpoint names in reverse | Passes every test |
| Conflict checked before a dependency is pushed, instead of when it reaches the top of the stack | Same results and messages. Flagged by 2 tests only because it looks each dependency up once more, which the lookup counters in the converging-branches and diamond-ladder tests notice |

### Synthetic performance measurements

[`benchmark_part1.py`](benchmark_part1.py) is kept separate from the solution and the unit tests, and never reads `input.txt`.
- **Inputs:** each input is shuffled before parsing.
- **Columns:**
  - **Definitions N:** these inputs never repeat a name, so the number of lines N equals the number of names M.
  - **Depth:** the longest chain of locations on the stack, known from how each input is built.
  - **Evaluations:** counted in a separate, untimed run.
- **Timing:** times are from a single run of the revised version on the development machine. The benchmark script needed no changes for the revision.

**Deep dependency chains:**

| Case | Definitions N | Reachable K | Edges D | Depth L | Parse (s) | Resolve (s) | Total (s) | Evaluations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Chain of 100 | 101 | 101 | 100 | 101 | 0.000 | 0.001 | 0.001 | 101 |
| Chain of 1,000 | 1,001 | 1,001 | 1,000 | 1,001 | 0.003 | 0.007 | 0.009 | 1,001 |
| Chain of 10,000 | 10,001 | 10,001 | 10,000 | 10,001 | 0.034 | 0.074 | 0.108 | 10,001 |
| Chain of 100,000 | 100,001 | 100,001 | 100,000 | 100,001 | 0.340 | 0.903 | 1.244 | 100,001 |

**Unrelated definitions around a fixed chain of 1,000:**

| Case | Definitions N | Reachable K | Edges D | Depth L | Parse (s) | Resolve (s) | Total (s) | Evaluations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 unrelated | 1,001 | 1,001 | 1,000 | 1,001 | 0.003 | 0.006 | 0.008 | 1,001 |
| 10,000 unrelated | 11,001 | 1,001 | 1,000 | 1,001 | 0.032 | 0.011 | 0.043 | 1,001 |
| 100,000 unrelated | 101,001 | 1,001 | 1,000 | 1,001 | 0.346 | 0.008 | 0.354 | 1,001 |
| 1,000,000 unrelated | 1,001,001 | 1,001 | 1,000 | 1,001 | 4.091 | 0.010 | 4.101 | 1,001 |

**Shared dependencies (diamond ladders):**

| Case | Definitions N | Reachable K | Edges D | Depth L | Parse (s) | Resolve (s) | Total (s) | Evaluations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 rungs (2^10 paths) | 32 | 32 | 41 | 22 | 0.000 | 0.000 | 0.000 | 32 |
| 100 rungs (2^100 paths) | 302 | 302 | 401 | 202 | 0.001 | 0.003 | 0.003 | 302 |
| 1,000 rungs (2^1000 paths) | 3,002 | 3,002 | 4,001 | 2,002 | 0.009 | 0.023 | 0.031 | 3,002 |
| 10,000 rungs (2^10000 paths) | 30,002 | 30,002 | 40,001 | 20,002 | 0.095 | 0.274 | 0.368 | 30,002 |

- **Unrelated definitions:** resolution time stays between 0.006 and 0.011 seconds from none to a million unrelated definitions, while parsing grows linearly with the input.
- **Memoization:** evaluations always equal K, even with 2^10000 routes through a ladder.
- **Compared with the first version:** the timings are within normal run-to-run variation. Parsing does the same per-line work as before, and resolution adds only one type check per step.
- **The 100,000 chain:** it resolved about 12 times slower than the 10,000 chain, a little more than the tenfold increase in size. (The first version's run showed about 13 times.)
  - **Garbage collection:** this explains only a small part. With the first version, disabling it changed a repeat measurement from 0.86 s to 0.77 s.
  - **The rest:** most likely memory and cache effects as the working set grows. The number of evaluations stays exactly K.
- **Optimization:** as agreed, none has been made.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (it is ignored by Git), then run these from the repository root:

```sh
# Solution (prints x,y)
python3 "Day 7 - Lava Flows/part1.py"

# Tests (no puzzle input needed)
python3 "Day 7 - Lava Flows/test_part1.py" -v

# Synthetic benchmark (optional, takes 10 to 15 seconds)
python3 "Day 7 - Lava Flows/benchmark_part1.py"
```

## AI assistance

I identified the two main challenges (unrelated instructions, and locations that depend on unknown locations), proposed representing the instructions as key-value pairs split at ` is `, and proposed the explicit dependency stack. Recognising the instructions as a directed dependency graph, resolving only what SHOVEL depends on, and refining the stack into an iterative depth-first search with memoization and cycle detection were agreed in a technical discussion. I found the duplicate-definition problem by running the first version on my own input, and specified the revised duplicate handling and its regression tests. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
