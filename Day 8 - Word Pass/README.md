# Day 8: Word Pass

Puzzle: <https://adventofcode.com/2026/day/8>

## Part 1

### Problem summary

The input gives a seed made of letters, plus the starting position and length of a password. The seed is grown in numbered steps. On step N, the N characters beginning at the Nth character are copied, reversed and added to the end. Once the sequence is long enough, the password is read from it: the given number of characters, starting at the given position, counting from 1.

### My original reasoning

- **The required length is known in advance.** The password's start and length are enough to tell how long the sequence must become before it can be read.
- **My proposed approach:**
  - start with the seed and a step counter;
  - in a while loop, extend the sequence until it is long enough;
  - on each step, use the counter to find the starting character;
  - read the required number of characters in reverse order;
  - append them to the sequence;
  - finally, extract the password using its start and length.
- **A stack-like operation.** Reversing the selected characters resembles stack-based last-in, first-out (LIFO) behaviour.

### Refinements agreed in discussion

- **Slicing and list extension.** Instead of maintaining an explicit stack or walking the string one character at a time, each step takes a slice of a mutable list and extends the list with that slice reversed.
- **One-based positions.** The puzzle counts positions from 1, while Python indexes from 0 and its slice ends are exclusive. The indexing was corrected accordingly:

| Quantity | One-based positions in the puzzle | Python slice |
| --- | --- | --- |
| Characters read on step N | N to 2N − 1 | `sequence[N - 1 : 2N - 1]` |
| Password | P to P + K − 1 | `sequence[P - 1 : P - 1 + K]` |
| Required final position | R = P + K − 1 | the sequence needs at least R characters |

The step counter starts at 1, not 0, because step N both selects N characters and starts at position N.

### Why reversal resembles LIFO

If the N characters were pushed onto a stack in reading order and then popped, they would come off in reverse: the last character pushed is the first one popped. That is exactly the order in which they are appended.

### Why a separate stack is unnecessary

- **The slice already holds the characters.** A slice copies the N characters, so it is a snapshot of the sequence before anything is appended.
- **`reversed` reads it from the end.** `reversed(segment)` is an iterator over the slice, back to front, so it does not build a second reversed copy.
- **One call appends them all.** `list.extend` appends the whole reversed segment in a single call, implemented in C.
- **A stack would repeat the same work.** Pushing N characters and popping N characters would do the same copying in two Python-level loops, with more interpreter overhead and no change in the result.

### The agreed algorithm

```python
sequence = list(seed)
n = 1

required_length = password_start + password_length - 1

while len(sequence) < required_length:
    start = n - 1
    end = start + n

    segment = sequence[start:end]
    sequence.extend(reversed(segment))

    n += 1

start = password_start - 1
end = start + password_length

password = "".join(sequence[start:end])
```

- **Segment from before the step.** The segment is copied before the append, so it always comes from the sequence as it was before that step.
- **No in-place reversal.** The existing sequence is never reversed or changed.
- **No unnecessary steps.** The loop stops as soon as the sequence is long enough. If the seed already contains the password, no step is performed.

### Official example

Seed `abcde` (S = 5), password start 60 and length 8, so R = 60 + 8 − 1 = 67. Every intermediate sequence was checked against the official one:

| Step N | Positions read | Characters read | Appended | Length after |
| ---: | --- | --- | --- | ---: |
| 1 | 1 | `a` | `a` | 6 |
| 2 | 2 to 3 | `bc` | `cb` | 8 |
| 3 | 3 to 5 | `cde` | `edc` | 11 |
| 4 | 4 to 7 | `deac` | `caed` | 15 |
| 5 | 5 to 9 | `eacbe` | `ebcae` | 20 |
| 6 | 6 to 11 | `acbedc` | `cdebca` | 26 |
| 7 | 7 to 13 | `cbedcca` | `accdebc` | 33 |
| 8 | 8 to 15 | `bedccaed` | `deaccdeb` | 41 |
| 9 | 9 to 17 | `edccaedeb` | `bedeaccde` | 50 |
| 10 | 10 to 19 | `dccaedebca` | `acbedeaccd` | 60 |
| 11 | 11 to 21 | `ccaedebcaec` | `ceacbedeacc` | 71 |

- **Characters from earlier steps.** From step 6 onwards, every character read was itself appended by an earlier step.
- **Stopping point.** After step 10 the sequence has 60 characters, fewer than 67. After step 11 it has 71, so generation stops after 11 steps, 4 characters past R.
- **The password.** Positions 60 to 67 are the last character appended by step 10 (`d`) and the first seven appended by step 11 (`ceacbed`): **`dceacbed`**.

### Triangular-number growth

Step N appends exactly N characters, so after N steps the length is the seed length plus a triangular number:

L(N) = S + (1 + 2 + … + N) = S + N(N + 1)/2

- **Steps needed.** Generation needs the smallest N with L(N) ≥ R.
  - If R ≤ S, that is N = 0.
  - Otherwise N is the smallest whole number with N(N + 1)/2 ≥ R − S, which is ⌈(√(8(R − S) + 1) − 1)/2⌉.
  - So N = Θ(√(R − S)): the number of steps grows only with the square root of the required length.
- **Minimality.** When at least one step is performed, L(N − 1) < R ≤ L(N).
- **Overshoot.** Since L(N) = L(N − 1) + N, the final sequence overshoots R by fewer than N characters.
- **The official example.** L(10) = 5 + 55 = 60 < 67 ≤ L(11) = 5 + 66 = 71.

The tests and the benchmark compute these values independently from the formula and compare them with the simulation. The simulation itself never uses the formula.

### Does the source segment always exist?

Before step N, the sequence has L(N − 1) = S + N(N − 1)/2 characters, and the step reads positions N to 2N − 1. So the segment exists exactly when

S + N(N − 1)/2 ≥ 2N − 1, that is, N² − 5N + 2 + 2S ≥ 0.

- **S ≥ 2: always.** For S = 2 the condition is (N − 2)(N − 3) ≥ 0, which holds for every whole number N, because no whole number lies strictly between 2 and 3. A longer seed only makes the left side larger. With a two-letter seed, steps 2 and 3 read right up to the last character, which the tests check.
- **S = 1: not always.** The condition becomes (N − 1)(N − 4) ≥ 0, which fails for N = 2 and N = 3. From the seed `q`, step 1 gives `qq`, and step 2 would need positions 2 and 3 when only 2 exist.
- **What happens in that case.** Python's slice would silently return a single character, breaking both "exactly N characters" and the length formula. Instead, the step function raises an error, which names the step and the missing positions.
- **What one-letter seeds can still do.** A password that ends within the first two characters needs at most step 1, so it still works.
- **This is a choice, not part of the puzzle.** The puzzle does not say what should happen here, and the example uses a five-letter seed.

### Input format and validation

These rules are my implementation's choices. Where they go beyond the official example, they are not guarantees from the puzzle statement.

| Topic | Rule |
| --- | --- |
| Line format | Each non-blank line is `Name: value`, split at the first colon. Spaces and tabs around the name and the value are ignored, and blank lines are skipped. |
| Names | Exactly `Seed`, `Password start` and `Password length`, case-sensitive and with single spaces. Each must appear exactly once, in any order. A repeated name is an error even with the same value. |
| Seed | One or more ASCII letters. Upper case is accepted and kept as it is: the example only shows lower case, and the operation copies characters without interpreting them. Digits, spaces, punctuation and non-ASCII letters are rejected. |
| Numbers | ASCII digits with an optional sign; leading zeros are allowed. Decimals, underscores, other number systems and non-ASCII digits are rejected. |
| Password start | At least 1. |
| Password length | At least 1: a zero-length password is rejected rather than printing an empty line. |
| Errors | Each error names its line where possible, and missing parameters are listed together. |

### Implementation

[`part1.py`](part1.py) uses only the Python standard library.

| Function | Role |
| --- | --- |
| `parse_seed`, `parse_positive_integer` | Check one value |
| `parse_parameters` | Reads the three parameters into a `Parameters` tuple, naming the line in any error |
| `required_length` | Returns R = P + K − 1 |
| `append_step` | Performs step N on a list in place, refusing if the N source characters do not all exist |
| `generate_sequence` | Runs steps 1, 2, … until the sequence is long enough; returns a new list and the number of steps |
| `extract_password` | Reads K characters from position P, checking that they exist |
| `find_password` | Generates just enough of the sequence, then extracts the password |
| `main` | Reads `input.txt` next to the script, then prints only the password, or an error on stderr with exit status 1 |

There is no global mutable state. Each call to `generate_sequence` builds its own list from the seed string, and `extract_password` does not change the sequence it reads.

### Correctness

These invariants hold after every step N, by induction on N:
- **Prefix preserved.** The sequence before the step is a prefix of the sequence after it. A step only appends, and never changes or reorders existing characters.
- **Exact append.** Step N appends exactly the characters at positions N to 2N − 1 of the previous sequence, in reverse order:
  - the slice `[N − 1 : 2N − 1]` covers those one-based positions;
  - the source segment exists (shown above for S ≥ 2, and checked at run time for every step);
  - the slice is copied before the append.
- **Length.** The length is S + N(N + 1)/2, because each step adds exactly N characters.
- **Origin.** Every character comes from the seed, because every appended character is copied from earlier in the sequence.

Termination and the result follow from these:
- **Minimal generation.** The loop checks the length before every step and stops as soon as it is at least R. So the number of steps is the smallest N with L(N) ≥ R, and no step is wasted.
- **Correct password.** Every position up to R exists when the loop stops. Because of the prefix invariant, the characters at positions P to R never change after they are first created. The slice `[P − 1 : P − 1 + K]` covers exactly those positions.
- **Termination.** For a seed of at least two letters, each step adds N ≥ 1 characters, so the length eventually reaches R.

### Complexity

Let S be the seed length, P the password start, K the password length, R = P + K − 1 the required final position, N the number of steps and L the final length.

- **Length.** L = S + N(N + 1)/2, and for R > S, N = Θ(√(R − S)).
- **Each step.** Step N copies N characters into the slice, iterates over them backwards and appends them. That takes time proportional to N.
- **Appended characters.** In total there are 1 + 2 + … + N = N(N + 1)/2 = L − S.
- **Generation:** O(S) to copy the seed into a list, plus O(L − S) for the steps, so O(L) in total.
- **Extraction:** O(K) to slice and join the password.
- **Time:** O(L + K) overall. Since a valid password lies within the sequence, K ≤ L, which simplifies to O(L).
- **Space:** O(L) for the sequence, plus O(N) for the temporary segment of the current step.
- **L is O(R + S).** The overshoot is fewer than N characters, so L < R + N when at least one step is needed. When no step is needed, L = S.

**Quadratic growth, linear work.** The length grows quadratically with the number of steps, because step N adds N characters. The work, however, is linear in the number of characters generated, because every character is produced exactly once, by one constant-time copy.

**Mutable lists and amortized extension.**
- **Lists:** CPython lists over-allocate when they grow, so appending a block of N items costs amortized O(N), and the whole generation stays O(L).
- **Strings:** a string is immutable, so building a new string on every step can copy the entire sequence each time. That costs O(L) per step and O(L · N) in total.
- **Hedge:** CPython can sometimes extend a string in place when nothing else refers to it, so measured behaviour may be better than that worst case. This is an implementation detail, not a guarantee.
- **Demonstration:** the efficiency experiment below shows the same effect with a list that is rebuilt on every step.

### Independent reference testing

The tests include a reference that follows my original reasoning literally:
- **Steps:** explicit index calculations, then a loop that walks each segment backwards and appends one character at a time.
- **Password:** a second loop reads it position by position.

It shares no code with `part1.py`, uses no slicing or `reversed`, and detects missing source characters on its own.

| Comparison | What is checked |
| --- | --- |
| Official example | The reference reproduces all 11 official intermediate sequences and the password |
| 400 deterministic random requests (fixed seed 2026) | Password, step count and the whole generated sequence agree. The requests cover: seeds of 2 to 40 letters with five letter distributions (one repeated letter, two letters, distinct letters, mixed case and random); 105 passwords ending exactly at a step boundary; 102 spanning several appended segments; 50 inside the seed; passwords up to 600 characters |
| One-letter seeds | For R ≤ 2 both agree; for R ≥ 3 both refuse |

Hand-worked examples are tested as well:
- the two-letter seeds `xy` → `xyxxyyxxxyyx` and `ab` → `abaabbaaabba`;
- twelve password positions around the official example's step boundaries.

### Testing

[`test_part1.py`](test_part1.py) has 44 tests, using only the official example and synthetic inputs. Command-line tests redirect the input path to temporary files.
- **Parsing:**
  - **Valid input:** the official input; values and their types; any order, blank lines, surrounding whitespace and Windows line endings; accepted spellings of numbers; letter case kept.
  - **Rejected input:** empty input; each missing parameter; duplicates; lines without a colon and unknown or wrongly cased names; malformed numbers; zero and negative starts and lengths; an empty seed; invalid seed characters.
- **Single steps:**
  - **What a step appends:** tokens that name their own positions show the start position, the count of exactly N, and the reversal order.
  - **What it keeps:** existing characters are kept.
  - **Official and edge cases:** every official step; reading characters appended by earlier steps; segments that end at the last character; refusal when characters are missing, leaving the list unchanged.
- **Generation:**
  - **Official sequences:** the seed alone, and every official sequence with its step count.
  - **Minimal steps:** generation stops at the first sufficient length, for every required length from −2 to 199. Steps are numbered 1, 2, … and each is performed exactly once.
  - **Seeds:** one-letter seeds; two-letter, repeated-letter and distinct-letter seeds.
  - **Independence:** repeated calls are independent.
- **Extraction:**
  - **Boundary cases:** inside the seed; from the first character; a single character; ending exactly at, just before or just after a step boundary; crossing a boundary; starting a newly appended segment; inside one appended segment; spanning several segments; a final length beyond R.
  - **Also:** every position and length within the official sequence, invalid requests, and the sequence left unchanged.
- **Invariants on 60 random seeds:** before each step, the source exists. After each step:
  - the previous sequence is a prefix;
  - exactly N characters were added;
  - the length is S + N(N + 1)/2;
  - the appended characters are the reversed source;
  - every character comes from the seed.

  Step counts and lengths for 200 more random requests are also checked against the formula.
- **Command line:**
  - **Output:** only the password and exit status 0.
  - **Errors:** a missing file, an empty file, a malformed line, a missing parameter, an invalid start and a one-letter seed that cannot be extended. Each gives an exact message on stderr and exit status 1.
  - **Input path:** `input.txt` is resolved next to the script.

All 44 tests pass in under 0.1 seconds.

### Mutation testing

Twenty-five deliberate changes were made to copies of `part1.py` outside the repository.
- **Setup:** each copy ran with the tests and no `input.txt`.
- **Running:** each test method ran in its own process, with a 10-second limit.
- **Safety:** the production files were checksummed before and after, and never changed.

| Deliberate change | Category | Tests that caught it (of 44) |
| --- | --- | ---: |
| Source starts at index N instead of N − 1 | Functional | 20 |
| N − 1 characters selected | Functional | 24 |
| N + 1 characters selected | Functional | 24 |
| Segment not reversed | Functional | 15 |
| Segment taken from the reversed whole sequence | Functional | 15 |
| Segment sorted in reverse alphabetical order instead of reversed | Functional | 13 |
| Segment read from the original seed instead of the current sequence | Functional | 16, all by the time limit |
| Step counter incremented by 2 | Functional | 16 |
| Stops one step too early | Functional | 16 |
| One-based password start used directly as a Python index | Functional | 7 |
| One password character too many | Functional | 7 |
| One password character too few | Functional | 7 |
| Password printed with quotes | Functional | 2 |
| Step counter starts at 0 | Algorithmic invariant | 9 |
| Required length computed without subtracting 1 | Algorithmic invariant | 3 |
| Extra step when the sequence is exactly long enough (`<=` instead of `<`) | Algorithmic invariant | 11 |
| Always one extra step | Algorithmic invariant | 15 |
| Missing source characters not detected | Algorithmic invariant | 4 |
| Short sequence not detected when extracting | Diagnostics | 1 |
| Only file errors caught | Diagnostics | 1 |
| Exit status 0 after an error | Diagnostics | 1 |
| Whole list rebuilt on every step | Efficiency | 0: survives |

**The invariant defects rarely change the answer.**
- **Step counter starting at 0.** The first iteration reads `sequence[-1:-1]`, an empty slice, so it appends nothing. The sequence and password are unaffected; the defect shows only in the step count reported when no step is needed (−1) and in the step numbers performed.
- **The three extra-step defects.** These are the required length without subtracting 1, `<=` instead of `<`, and always one extra step:
  - **Two or more letters:** none of them changed a single password in 3,000 random requests with seeds of two or more letters. The tests catch them through the step counts and the minimality checks.
  - **One letter:** each turns a valid request into an error. With seed `q`, start 1 and length 2, the extra step is step 2, which a one-letter seed cannot perform.
- **Missing source characters not detected.** This has no effect for seeds of two or more letters, as shown above. With one letter, slicing silently returns too few characters, so the program prints a password instead of reporting the problem.

**One hang.** Reading from the original seed makes the slices empty once they run past the seed, which happens from step 6 for a five-letter seed. The sequence then stops growing and the loop never ends, so only the time limit catches it.

**The one survivor is an efficiency defect.** Replacing `extend` with `sequence[:] = sequence + list(reversed(segment))` gives identical results, so no unit test can see it. The test suite deliberately has no timing tests, which would be unreliable. A separate timing of the same generation, best of 3, shows the cost:

| Required R | Production (ms) | List rebuilt on every step (ms) | Slower by |
| ---: | ---: | ---: | ---: |
| 1,000 | 0.018 | 0.055 | 3 times |
| 10,000 | 0.075 | 0.970 | 13 times |
| 100,000 | 0.431 | 27.3 | 63 times |
| 1,000,000 | 3.66 | 1,070 | 292 times |

Rebuilding copies the whole sequence on every step, so it costs O(L · N) = O(L^1.5). From 10,000 characters upwards, each tenfold increase in R multiplies its time by 28 to 39, against about 6 to 9 for production.

Three equivalent alternatives were included as controls, and each passes all 44 tests:

| Alternative | Result |
| --- | --- |
| `segment[::-1]` instead of `reversed(segment)` | Passes every test |
| A backwards index loop appending one character at a time | Passes every test |
| Slice end written as `2 * step - 1` instead of `start + step` | Passes every test |

The experiments changed the tests twice:
- **Step-0 mutant.** It was first caught only through the step count reported when no step is needed. A test now records the step numbers passed to `append_step`, which must be exactly 1, 2, …, N.
- **Slow failure reports.** With some mutants, one comparison test took more than five minutes to report its failures, because it built a full diff of each mismatching 3,000-character list. Long sequences are now compared by reporting only their first difference, and the same failure reports in under a second.

### Synthetic performance measurements

[`benchmark_part1.py`](benchmark_part1.py) generates its own seeds and never reads `input.txt`.
- **Checks:** every step count and length is compared with the triangular-number formula. Cases with R ≤ 100,000 are also compared with the literal reference.
- **Timing:** times are the best of 3 runs on the development machine.
- **Memory:** peak memory was measured with `tracemalloc` in a separate run, so tracing does not affect the timings.

**1. Increasing required length.** These cases use a five-letter seed (`dkqqu`) and an 8-character password ending at R.

| Required R | Generated L | Steps N | Appended | Generate (ms) | Extract (ms) | Total (ms) | Peak memory (MB) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 1,040 | 45 | 1,035 | 0.018 | 0.001 | 0.018 | 0.0 |
| 10,000 | 10,016 | 141 | 10,011 | 0.077 | 0.000 | 0.077 | 0.1 |
| 100,000 | 100,133 | 447 | 100,128 | 0.429 | 0.000 | 0.429 | 0.9 |
| 1,000,000 | 1,000,410 | 1,414 | 1,000,405 | 3.749 | 0.000 | 3.750 | 8.3 |
| 10,000,000 | 10,001,633 | 4,472 | 10,001,628 | 33.703 | 0.001 | 33.704 | 88.5 |

**2. Password shapes around 1,000,000 characters.**

| Case | Seed S | Start P | Length K | Required R | Generated L | Steps N | Generate (ms) | Extract (ms) | Peak memory (MB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Near the beginning | 5 | 1 | 8 | 8 | 8 | 2 | 0.001 | 0.000 | 0.0 |
| Near a distant position | 5 | 999,993 | 8 | 1,000,000 | 1,000,410 | 1,414 | 3.736 | 0.001 | 8.3 |
| Large password | 5 | 500,001 | 500,000 | 1,000,000 | 1,000,410 | 1,414 | 3.556 | 2.311 | 12.8 |
| Inside a long seed | 1,000,000 | 500,000 | 8 | 500,007 | 1,000,000 | 0 | 2.015 | 0.000 | 8.0 |
| Ending exactly at a boundary | 5 | 1,000,403 | 8 | 1,000,410 | 1,000,410 | 1,414 | 3.673 | 0.000 | 8.3 |
| Ending one past that boundary | 5 | 1,000,404 | 8 | 1,000,411 | 1,001,825 | 1,415 | 3.750 | 0.000 | 8.3 |

What the synthetic measurements show:
- **Steps grow with the square root.** Each tenfold increase in R multiplies the number of steps by about √10 ≈ 3.16 (45, 141, 447, 1,414, 4,472). Every count matches the formula, and the overshoot L − R is always smaller than N.
- **Time grows linearly.** From 100,000 characters upwards, each tenfold increase in R multiplies generation time by about 9 (0.43 ms, 3.7 ms, 33.7 ms). Below that, fixed overheads dominate.
- **Only R matters.**
  - **Short R:** a password near the beginning needs only two steps.
  - **A long seed:** a password inside a long seed needs no steps at all, and its time is just copying the seed into a list.
  - **Boundaries:** a password ending exactly at a boundary performs no extra step. Moving it one position further costs exactly one more step of 1,415 characters.
- **Extraction is proportional to K.** It is negligible for 8 characters, and 2.3 ms for a 500,000-character password.
- **Memory is about 8.3 to 8.9 bytes per character.** That is one 8-byte reference per character plus the list's spare capacity. In CPython, single-character strings are shared objects, so the characters themselves add almost nothing. The large-password case also holds the extracted slice and the password string.
- **Optimization:** as agreed, none has been made beyond the agreed simulation.

### Limitations

- **Memory grows with the required position.** The whole sequence up to R is kept in memory, about 9 bytes per character in these measurements. There is no upper limit on the password start, so a very large value would exhaust memory rather than produce an error.
- **One-letter seeds can only reach two characters.** Longer requests are reported as errors, as explained above. The puzzle does not specify this case.
- **The validation rules are my choices.** Case-sensitive names, accepted number spellings, upper-case seeds and the rejection of zero-length passwords are not stated by the puzzle.
- **The measurements are synthetic.** They come from a single machine and vary between runs.

## Part 2

### Problem summary

The seed and the growth rule are unchanged, and so is the password's length. The password now starts much further along: 100,000,000,000,000 (10^14) is added to the start given in the input. In the official example, the password therefore begins at position 100,000,000,000,060 instead of 60.

### My original reasoning

- **The Part 1 simulation would technically still work.** Only its stopping condition changes: the loop would run until the sequence reaches the new, much larger required length.
- **The new start is far too large for direct simulation.** Part 1's benchmark generated about 10 million characters in 33 milliseconds, using about 88.5 MB of traced memory. Extrapolating that list representation to 100 trillion characters would need hundreds of terabytes of memory.

### Why direct simulation is impractical

These figures are extrapolations from Part 1's measurements. The simulation was never attempted.

| Quantity | Part 1 benchmark, R = 10,000,000 | Extrapolated to R = 10^14 |
| --- | ---: | ---: |
| Characters generated | 10,001,633 | about 10^14 (10 million times as many) |
| Steps | 4,472 | 14,142,136 |
| Traced memory | 88.5 MB, about 8.85 bytes per character | about 885 TB |
| Time | 33.7 ms | about 94 hours, if the memory existed and the rate stayed linear |

A faster or more compact forward simulation would change those numbers, but not their scale: any method that builds the sequence must produce 10^14 characters.

### Refinements agreed in discussion

- **Every character comes from the seed.** Every appended character is a copy of a character that already existed. Following the copies backwards from any position must therefore end inside the seed. This is Part 1's origin invariant, read in reverse.
- **Backward index tracing.** Instead of constructing the sequence forwards, each password character is retrieved on its own:
  - work out which step created its position;
  - work out which earlier position that step copied it from;
  - repeat until the position lies inside the seed, then read the seed.
- **Closed-form, exact arithmetic.** The creation step comes from the triangular-number formula, evaluated with an exact integer square root and an integer correction rather than floating point. The source position is a single subtraction. Neither needs a search through the steps.
- **One-based positions** throughout the mathematics, as in the puzzle.
- **One offset, in one place.** The password retrieval works on actual positions, and the offset is added once, in the Part 2 entry point. The same retrieval therefore also reproduces Part 1's answers.

> Instead of optimizing the generation of an enormous sequence, we eliminate the need to generate that sequence at all.

### Triangular-number boundaries

From Part 1, step n appends exactly n characters, and after n steps the length is L(n) = S + n(n + 1)/2. So:
- step n creates positions L(n − 1) + 1 to L(n), that is S + n(n − 1)/2 + 1 to S + n(n + 1)/2;
- these ranges follow one another with no gaps or overlaps, so every position p beyond the seed was created by exactly one step: the n with L(n − 1) < p ≤ L(n);
- writing d = p − S for the distance beyond the seed and T(k) = k(k + 1)/2 for the kth triangular number, the condition becomes T(n − 1) < d ≤ T(n).

In the official example (S = 5), step 1 creates position 6, step 2 positions 7 to 8, step 3 positions 9 to 11, and so on, up to step 11, which creates positions 61 to 71.

### Finding the creation step

Solving T(n) = d for n and rounding up gives n = ⌈(√(8d + 1) − 1)/2⌉. Evaluated in floating point, that expression goes wrong for large positions (see measurement D below), so the implementation uses only integers:

```python
distance = position - seed_length
step = (isqrt(8 * distance + 1) - 1) // 2
if step * (step + 1) // 2 < distance:
    step += 1
```

**Why this is exact.** Here d ≥ 1, because the function is only used for positions beyond the seed.
1. For a whole number k ≥ 0, T(k) ≤ d ⟺ k² + k ≤ 2d ⟺ 4k² + 4k + 1 ≤ 8d + 1 ⟺ (2k + 1)² ≤ 8d + 1.
2. `isqrt(m)` is the largest whole number r with r² ≤ m. So, for a whole number j ≥ 0, j² ≤ m exactly when j ≤ isqrt(m).
3. Taking j = 2k + 1: T(k) ≤ d exactly when 2k + 1 ≤ isqrt(8d + 1). So `(isqrt(8d + 1) - 1) // 2` is the largest k with T(k) ≤ d. Since d ≥ 1, isqrt(8d + 1) ≥ 3, so k ≥ 1.
4. That leaves two cases, which the correction tells apart with one exact comparison:
   - **T(k) = d.** Then p = L(k): p is the last position appended by step k, so n = k. This is the exact-boundary case, where 8d + 1 = (2k + 1)² is a perfect square and `isqrt` returns 2k + 1 exactly.
   - **T(k) < d.** Because k is the largest whole number with T(k) ≤ d, d < T(k + 1). So T(k) < d ≤ T(k + 1), and n = k + 1.

Every operation acts on Python's arbitrary-precision integers, so the result is exact at any size.

**Why not floating point.** A float carries 53 bits of precision. Above 2^53 ≈ 9 × 10^15, not every whole number can be represented, and the square root of a 30-digit position has only about 16 correct digits. Measurement D shows the floating-point formula already off by one for positions of 30 digits, and off by about 2 × 10^13 at 60 digits. Beyond about 10^308 the conversion to a float fails altogether.

### Mapping back to the source

Before step n, the sequence has L(n − 1) = S + n(n − 1)/2 characters. Step n reads positions n to 2n − 1 and appends them in reverse order:

| Appended character | Its position | Copied from |
| --- | --- | ---: |
| First | L(n − 1) + 1 | 2n − 1 |
| Second | L(n − 1) + 2 | 2n − 2 |
| … | … | … |
| Last | L(n − 1) + n = L(n) | n |

So, with offset = p − L(n − 1), which runs from 1 for the first appended character to n for the last:

source = 2n − offset

Counting back from the end of the segment gives the same position as source = n + (L(n) − p), because L(n) − p = n − offset. The independent reference uses this second form.

For example, step 7 of the official example appends positions 27 to 33, copied from positions 13 down to 7.

Each mapping replaces p by its source. When p ≤ S, the character is the seed's character at position p, which is `seed[p - 1]` in Python.

### Official example

Seed `abcde` (S = 5), start 60 + 10^14 = 100,000,000,000,060, length 8. The first password character is traced like this:

| Position p | Creation step n | L(n − 1) | L(n) | Offset p − L(n − 1) | Source 2n − offset |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100,000,000,000,060 | 14,142,136 | 99,999,998,250,185 | 100,000,012,392,321 | 1,749,875 | 26,534,397 |
| 26,534,397 | 7,285 | 26,531,975 | 26,539,260 | 2,422 | 12,148 |
| 12,148 | 156 | 12,095 | 12,251 | 53 | 259 |
| 259 | 23 | 258 | 281 | 1 | 45 |
| 45 | 9 | 41 | 50 | 4 | 14 |
| 14 | 4 | 11 | 15 | 3 | 5 |

- **Result.** Six mappings lead to position 5 of the seed, which is `e`.
- **Shrinking.** The number of digits roughly halves with each mapping: 15, 8, 5, 3, 2, 2 and finally 1.
- **The whole password.** The eight characters need six or seven mappings each and give `edebcaac`, the expected Part 2 password.
- **Without the offset.** The same retrieval, started at 60, gives Part 1's `dceacbed`.

### Correctness and termination

Take a seed of at least two letters, a position p > S, and the creation step n computed above.

1. **The creation step is correct.** L(n − 1) < p ≤ L(n), as shown above, including positions exactly on a boundary.
2. **The offset lies within the appended segment.** Since L(n) − L(n − 1) = n, 1 ≤ offset ≤ n.
3. **The source lies within the copied segment.** So n ≤ 2n − offset ≤ 2n − 1, which are exactly the positions that step n reads.
4. **The source already existed.** Part 1 showed that S + n(n − 1)/2 ≥ 2n − 1 for every step when S ≥ 2. So 2n − 1 ≤ L(n − 1): every source position existed before step n.
5. **The character is preserved.** Step n puts a copy of the source's character at p. By Part 1's prefix invariant, no step ever changes a character once it exists, so both positions hold the same character in the final sequence.
6. **Strict decrease.** source ≤ 2n − 1 ≤ L(n − 1) < p.
7. **Termination.** Each mapping gives a smaller position that is still at least n ≥ 1. A strictly decreasing sequence of positive whole numbers is finite. The loop stops exactly when the position is at most S, that is, inside the seed.
8. **The result.** Applying point 5 once per mapping, the final seed position holds the requested character. Each password character is traced separately and joined in order, so the password is the K characters starting at the requested position.

**How quickly positions shrink.**
- **One mapping.** Since T(n − 1) < d, n(n − 1) ≤ 2d − 2, so (n − ½)² < 2d. The source is therefore at most 2n − 1 < √(8d) ≤ √(8p). The creation step is itself about √(2p), so one mapping roughly halves the number of digits.
- **Repeated mappings.** Writing q = p/9, the next value of q is below √q, so log₂ q at least halves with each mapping. If p has b bits, after ⌈log₂(b − 3)⌉ mappings the position is below 18.
- **Small positions.** An exhaustive check of every seed of 2 to 17 letters shows that positions below 18 need at most 5 more mappings.
- **Bound.** So for p ≥ 18 the number of mappings is H(p) ≤ 5 + ⌈log₂(b − 3)⌉, which is O(log log p).
- **Example.** For p = 10^14 (47 bits) the bound is 11; the official example's characters need 6 or 7.

These are proofs. The measurements below illustrate them but are not part of the argument.

### One-letter seeds

- **The model breaks down.** With S = 1, Part 1's source-segment condition (n − 1)(n − 4) ≥ 0 fails for n = 2 and n = 3. From the seed `q`, step 1 gives `qq`, and step 2 cannot be performed, so the sequence never grows beyond two characters.
- **The formulas would not notice.** Position 3 has creation step 2 and offset 1, so its source is 2 × 2 − 1 = 3: it would map to itself forever. The mutation experiments below confirm that removing the check makes the trace hang.
- **Positions 1 and 2 are answered,** and both are the seed letter. Any position above 2 is rejected, with the same explanation that Part 1 gives. With the offset, every Part 2 request on a one-letter seed is therefore an error.
- **Other rejected values.** An empty seed, which would also map position 1 to itself forever, and positions below 1 are rejected. Zero or negative password starts and lengths are already rejected by Part 1's parser, and `retrieve_password` repeats that check, with Part 1's message, for direct callers.
- **These are my implementation's choices.** The puzzle does not specify any of these cases, and the official example uses a five-letter seed.

### Implementation

[`part2.py`](part2.py) uses only the Python standard library. It imports `INPUT_PATH`, `Parameters` and `parse_parameters` from Part 1, so the input file, its format and its validation are exactly Part 1's. It never calls Part 1's sequence generation.

| Function | Role |
| --- | --- |
| `find_creation_step` | The step n that created a position beyond the seed, using `isqrt` and one correction |
| `source_position` | The earlier position that step n copied it from: 2n − offset |
| `check_position` | Rejects an empty seed, positions below 1, and positions that a one-letter seed never creates |
| `backward_trace` | Yields the position and then each source in turn, ending inside the seed; it holds only the current position |
| `trace_to_seed` | The whole trace as a list, for tests and diagnostics |
| `seed_position` | The seed position at the end of the trace |
| `character_at` | The character at any position, without generating the sequence |
| `retrieve_password` | The K characters from an actual start, each traced separately; it applies no offset |
| `find_offset_password` | Adds `PASSWORD_START_OFFSET` to the start, exactly once, then retrieves the password |
| `main` | Reads `input.txt`, then prints only the password, or an error on stderr with exit status 1 |

There is no state between calls: no caches and no global mutable data. As agreed, neighbouring password characters are traced separately, even though their traces often share later positions.

### Testing

[`test_part2.py`](test_part2.py) has 40 tests, using only the official example and synthetic inputs. They run in about 1.4 seconds.
- **Sources of expected values:** the official example, hand calculations, Part 1's simulation and its literal reference, an independent binary-search reference, and positions constructed forwards.
- **Never production:** no expected value is generated by the code under test.

The tests cover:
- **Creation step:**
  - **Small cases:** the first step for seed lengths from 1 to 10^12; the official boundaries; every position from 6 to 10,000.
  - **Segment edges:** for six seed lengths and the first 299 steps, the first and last position of each step and the positions just outside it.
  - **Huge cases:** 500 random steps of up to 400 bits, with each step's first, last and next position and one random position inside it; boundaries above 2^53 that floats cannot represent; positions up to 10^300, far beyond the offset.
- **Source mapping:**
  - **Against the real operation:** every position is numbered, one step is performed with Part 1's own `append_step`, and the copies show where each character came from. This covers steps 1 to 119 for four seed lengths.
  - **Segment ends:** the first appended position maps to 2n − 1, the last to n, and the ones in between in reverse.
  - **Random positions:** for 2,000 positions, the source lies within n to 2n − 1, existed before step n, and is smaller than p.
  - **Huge copies:** 300 copies placed analytically for steps of 60 to 600 bits must map back to their sources.
- **Characters:**
  - **Known values:** every seed character; all 71 characters of the official sequence; hand-worked traces; the full six-mapping official trace.
  - **Seeds:** repeated-letter, distinct-letter, mixed-case and two-letter seeds, compared with Part 1 over 5,000 positions each.
  - **Edge cases:** one-letter seeds (positions 1 and 2 answered; 3, 4, 100 and 10^14 rejected); invalid positions; repeated calls.
- **Passwords:**
  - **Official:** both official passwords.
  - **Positions:** inside the seed; a single character; ending exactly at a boundary; crossing one boundary or several; the whole official sequence.
  - **Large:** starts up to 10^100 and lengths up to 3,000 characters.
  - **Also:** order and length; the offset added exactly once, and to the start; invalid requests.
- **Structure:**
  - **No forward generation:** with Part 1's `generate_sequence`, `append_step`, `find_password` and `extract_password` replaced by functions that fail, Part 2 still produces the official password, both directly and through the command line.
  - **Memory:** a single lookup at 10^14, at the official position, at 10^100 and at 10^300 allocates less than 16 KB of traced memory. Materializing even a millionth of 10^14 characters would take nearly 900 MB.
  - **Mappings:** in 3,000 random traces of positions up to 1,000 bits, every mapping moves strictly backwards and the trace ends inside the seed.
  - **Mapping counts:** they stay within the O(log log p) bound above for positions of up to 300 digits, and the small-position constant of 5 is checked exhaustively.
  - **No hidden state:** calls leave the module's state unchanged.
- **Command line:**
  - **Output:** the official output in its exact format, with the offset applied to the start only.
  - **Errors:** a missing file, an empty file, a malformed line, a missing parameter, a zero length and a one-letter seed. Each gives an exact message on stderr and exit status 1.
  - **Consistency with Part 1:** parsing errors are identical to Part 1's, and the input path, parser and `Parameters` are Part 1's own.

### Independent references

| Reference | How it works | Scale | Used in |
| --- | --- | --- | --- |
| A: forward generation | Part 1's simulation, and the literal step-by-step reference from `test_part1.py`, build the sequence the way the puzzle describes | Positions up to 20,000 in the tests, 10 million in the benchmark | 300 random requests; every character of 25 generated sequences of 8,000 characters; the benchmark's forward-versus-backward comparison |
| B: binary search | Finds n by doubling an upper bound and bisecting on L(n) ≥ p, then maps with source = n + (L(n) − p) | Positions up to 1,000 bits | Whole traces of 1,500 random positions; 40 passwords with starts of up to 700 bits; every benchmark check |
| C: copies placed forwards | Starts at a known seed position and repeatedly places a copy of it with a chosen step, using only the definition of a step | Positions up to 2,631 digits | 400 chains of up to 11 copies, which the trace must retrace exactly |

Reference A's 300 requests cover seeds of 2 to 40 letters in five letter distributions:
- one repeated letter, two letters, distinct letters, mixed case and random;
- 102 passwords end exactly at a step boundary, 35 span several appended segments, and 29 lie inside the seed;
- passwords are up to 400 characters long.

How independent are they?
- **A shares nothing with production.** It checks that the backward model matches the actual operation, but only at positions small enough to generate.
- **B and C reach any size,** but rely on the same reading of the puzzle as production: L(n), and step n copying positions n to 2n − 1 in reverse. A misreading shared by all three would not show up in B or C. Reference A, the official example and the single-step test with Part 1's `append_step` guard against that.
- **B uses a different method.** Its search is a binary search rather than `isqrt`, and its source formula is different. A mistake in the square-root correction or the offset arithmetic would therefore show up as a disagreement.
- **C performs no step search at all.** It constructs positions whose source is known in advance, including positions exactly on a boundary L(n) and the first positions of steps. It therefore checks more than mere agreement between two implementations.

### Mutation testing

Thirty-one deliberate changes were made to copies of `part2.py` outside the repository: 26 defects, and 5 equivalent alternatives as controls.
- **Setup:** each copy ran with the tests and no `input.txt`. Each copy's `part1.py` was guarded to refuse generating more than a million characters, so no defect could start a 10^14-character simulation.
- **Running:** each of the 40 test methods ran in its own process, with a 6-second limit; the whole suite normally takes about 1.4 seconds. A test stopped by the limit is counted separately from a test that fails.
- **Safety:** the production files were checksummed before and after, and never changed.
- **Repeated:** the experiment was run before and after `backward_trace` and `seed_position` were introduced, with identical results.

| Deliberate change | Category | Tests that caught it (of 40) |
| --- | --- | ---: |
| Offset omitted | Functional | 6 |
| Offset applied twice | Functional | 6 |
| Offset of 10^13 instead of 10^14 | Functional | 6 |
| Offset added to the length instead of the start | Functional | 7, 6 of them by the time limit |
| Correction compares with T(k − 1) instead of T(k) | Functional | 29, 11 of them by the time limit |
| Square-root correction omitted | Functional | 27 |
| Correction applied unconditionally | Functional | 29, 11 of them by the time limit |
| Correction compares with `<=` instead of `<`, moving exact boundaries to the next step | Functional | 29, 11 of them by the time limit |
| Floating-point square root | Functional | 14 |
| Length after step n used instead of the length before it | Functional | 25, 12 of them by the time limit |
| Copies mapped in forward order instead of reverse | Functional | 19 |
| Source 2n − offset − 1 | Functional | 21 |
| Source 2n − offset + 1 | Functional | 23, 9 of them by the time limit |
| One-based seed position used as a zero-based index | Functional | 14 |
| Only one backward mapping | Functional | 21 |
| One password character too many | Functional | 10 |
| One password character too few | Functional | 11 |
| Password characters in reverse order | Functional | 9 |
| Trace continues while the position equals the seed length | Algorithmic invariant | 5 |
| One-letter seeds allowed beyond position 2 | Algorithmic invariant | 3, 2 of them by the time limit |
| Empty seed not rejected | Algorithmic invariant | 1, by the time limit |
| Password found with Part 1's forward simulation | Algorithmic invariant | 11 |
| Positions below 1 accepted | Diagnostics | 1 |
| Only file errors caught | Diagnostics | 2 |
| Exit status 0 after an error | Diagnostics | 2 |
| Creation step found by scanning steps 1, 2, 3, … | Efficiency | 22, all by the time limit |

**Why some defects hit the time limit.**
- **Cycles.** Several arithmetic defects break the strict decrease, so a trace can go round in a cycle and never reach the seed. With the correction always applied, position 3 of a two-letter seed maps to 4, and 4 maps back to 3. With source 2n − offset + 1, position 4 maps to itself.
- **Assertions as well.** Each of these defects also fails ordinary assertions in other tests.
- **Excessive work.** With the offset added to the length, a password of 10^14 characters would be retrieved.
- **Degenerate seeds.** Without their checks, one-letter and empty seeds cycle as described above.

**Three of the defects are really one.** The comparison with T(k − 1), `<=` instead of `<`, and applying the correction unconditionally all add 1 every time, because T(k − 1) < d and T(k) ≤ d always hold for the k found by `isqrt`.
- **Where they differ:** they differ from production only at exact boundaries, and they were caught by the same 29 tests.
- **Why they are listed separately:** they are different mistakes in the code, but they do not test different things.

**The floating-point square root passes the official example.** At 10^14 every value is below 2^53, so the float formula gives the correct step and the official password. Only the large-integer tests catch it:
- 8 fail on wrong results;
- 6 more stop with an `IndexError`, when a wrong step sends a trace to a negative or enormous position that cannot index the seed.

**Continuing the trace at the seed's last position never changes a character.** With `>=`, a trace that reaches position S takes one more mapping, to position 0. Python's `seed[-1]` is the seed's last character, the same as `seed[S - 1]`. Only the five tests that check whole traces or the final seed position catch it.

**The forward-simulation defect is correct for small positions.** That is why it counts as an invariant defect. The test that replaces Part 1's functions with failing ones catches it directly. In the experiment, the guard made it fail quickly at 10^14; without the guard, the tests at that scale would try to build the sequence.

**The efficiency defect is correct but cannot finish.**
- **Correct:** scanning for the creation step gives the right step, and the 18 tests that finished all passed.
- **Too slow:** at 10^14 it needs about 14 million iterations per mapping, so the 22 tests with large positions were stopped by the time limit.
- **Unlike Part 1:** Part 1's efficiency defect survived every test. This one cannot, because the tests use positions that only a closed-form step can reach.

Five equivalent alternatives were included as controls, and each passes all 40 tests:

| Alternative | Result |
| --- | --- |
| Source written as n + (L(n) − p) | Passes every test |
| Creation step found by doubling and binary search instead of `isqrt` | Passes every test. It gives the same results, but needs about 2 log₂ n iterations per mapping instead of one square root |
| Triangular numbers written as (n² + n)/2 and (n − 1)n/2 | Passes every test |
| Correction written as a `while` loop, which runs at most once | Passes every test |
| Password built from a list comprehension | Passes every test |

No test was added or changed because of the experiments, and none rejects a legitimate alternative.

### Synthetic performance measurements

[`benchmark_part2.py`](benchmark_part2.py) generates its own five-letter seed (`dkqqu`, the same as Part 1's benchmark) and never reads `input.txt`.
- **Checks:** every password is compared with the binary-search reference, up to 10,000 characters. In table C, every password is also compared with Part 1's simulation.
- **Timing:** each figure is the best of 5 repeats of a batch of calls lasting at least 0.05 seconds, divided by the batch size. Even microsecond operations are therefore timed well above the timer's resolution.
- **Memory:** peak traced memory was measured with `tracemalloc` in separate runs.
- **Duration:** the whole benchmark takes about 35 seconds, mostly in the repeated timing runs.
- **No forward simulation at 10^14.** It was never attempted; its memory is only estimated above.

**A. Increasing start position.** An 8-character password at each start.

| Start P | Seed S | Length K | Most mappings | Mean mappings | Total mappings | Time (µs) | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10^3 | 5 | 8 | 4 | 3.75 | 30 | 8.8 | 864 B |
| 10^6 | 5 | 8 | 5 | 4.75 | 38 | 11.1 | 928 B |
| 10^9 | 5 | 8 | 6 | 5.62 | 45 | 13.7 | 960 B |
| 10^12 | 5 | 8 | 6 | 5.88 | 47 | 14.5 | 960 B |
| 10^14 | 5 | 8 | 6 | 5.88 | 47 | 14.6 | 960 B |
| 10^18 | 5 | 8 | 7 | 6.62 | 53 | 17.8 | 960 B |
| 10^30 | 5 | 8 | 8 | 7.25 | 58 | 20.1 | 1,044 B |
| 10^100 | 5 | 8 | 9 | 8.88 | 71 | 33.6 | 1,288 B |

**B. Increasing password length at P = 10^14.**

| Length K | Mean mappings | Total mappings | Time (ms) | Per character (µs) | Peak memory | Checked by reference |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 6.00 | 6 | 0.002 | 2.16 | 960 B | Yes |
| 8 | 5.88 | 47 | 0.014 | 1.81 | 960 B | Yes |
| 16 | 6.06 | 97 | 0.030 | 1.88 | 1,024 B | Yes |
| 100 | 6.25 | 625 | 0.190 | 1.90 | 1,760 B | Yes |
| 1,000 | 6.22 | 6,224 | 1.877 | 1.88 | 10 kB | Yes |
| 10,000 | 6.20 | 61,970 | 18.409 | 1.84 | 95 kB | Yes |
| 100,000 | 6.19 | 618,796 | 184.341 | 1.84 | 901 kB | No: too slow for the reference |

**C. Forward simulation (Part 1) against backward tracing (Part 2).** There is no offset here, and an 8-character password ends at R.

| Required R | Same password | Mappings (most / mean) | Forward (ms) | Backward (ms) | Ratio | Forward peak memory | Backward peak memory |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | Yes | 4 / 3.62 | 0.017 | 0.0086 | 2 | 9,560 B | 864 B |
| 10,000 | Yes | 4 / 4.00 | 0.079 | 0.0093 | 9 | 87 kB | 864 B |
| 100,000 | Yes | 5 / 4.62 | 0.475 | 0.0111 | 43 | 869 kB | 928 B |
| 1,000,000 | Yes | 5 / 4.62 | 4.239 | 0.0110 | 384 | 8,341 kB | 928 B |
| 10,000,000 | Yes | 6 / 5.38 | 39.884 | 0.0122 | 3,263 | 88.5 MB | 928 B |

**D. Exact triangular boundaries of huge steps.** This table takes the first and last positions of step n and the first position of step n + 1. It compares the integer method with the floating-point formula, which is evaluated only for comparison and never by production.

| Step n | Position | Digits | Position exact as a float | Integer method | Floating-point formula | Mappings | Trace time (µs) |
| --- | --- | ---: | --- | --- | --- | ---: | ---: |
| 10^8 + 7 | First of step n | 16 | Yes | Correct | Correct | 7 | 2.1 |
| 10^8 + 7 | Last of step n | 16 | Yes | Correct | Correct | 6 | 1.8 |
| 10^8 + 7 | First of step n + 1 | 16 | Yes | Correct | Correct | 6 | 1.9 |
| 10^15 + 3 | First of step n | 30 | No | Correct | Wrong by −1 | 8 | 2.7 |
| 10^15 + 3 | Last of step n | 30 | No | Correct | Correct | 7 | 2.4 |
| 10^15 + 3 | First of step n + 1 | 30 | No | Correct | Wrong by −1 | 7 | 2.5 |
| 10^16 + 1 | First of step n | 32 | No | Correct | Wrong by −1 | 7 | 2.5 |
| 10^16 + 1 | Last of step n | 32 | No | Correct | Wrong by +1 | 8 | 2.7 |
| 10^16 + 1 | First of step n + 1 | 32 | No | Correct | Correct | 8 | 2.8 |
| 10^30 + 9 | First of step n | 60 | No | Correct | Wrong by about 2.0 × 10^13 | 8 | 3.3 |
| 10^30 + 9 | Last of step n | 60 | No | Correct | Wrong by about 2.0 × 10^13 | 8 | 3.2 |
| 10^30 + 9 | First of step n + 1 | 60 | No | Correct | Wrong by about 2.0 × 10^13 | 9 | 3.5 |
| 10^50 + 1 | First of step n | 100 | No | Correct | Wrong by about 7.6 × 10^33 | 9 | 4.2 |
| 10^50 + 1 | Last of step n | 100 | No | Correct | Wrong by about 7.6 × 10^33 | 9 | 4.1 |
| 10^50 + 1 | First of step n + 1 | 100 | No | Correct | Wrong by about 7.6 × 10^33 | 10 | 4.4 |
| 10^100 + 3 | First of step n | 200 | No | Correct | Wrong by about 1.6 × 10^83 | 9 | 5.8 |
| 10^100 + 3 | Last of step n | 200 | No | Correct | Wrong by about 1.6 × 10^83 | 10 | 6.0 |
| 10^100 + 3 | First of step n + 1 | 200 | No | Correct | Wrong by about 1.6 × 10^83 | 10 | 6.1 |

What the synthetic measurements show:
- **Mappings grow extremely slowly.** From 10^3 to 10^100, 97 more orders of magnitude, the most mappings per character rise only from 4 to 9.
  - **Time:** an 8-character password goes from 9 µs to 34 µs.
  - **Why:** partly the extra mappings, and partly arithmetic on integers of up to 333 bits.
- **Cost is proportional to the password length.** At 10^14 each character takes about 1.8 to 1.9 µs, from 1 character to 100,000. Memory grows with K only because of the password being built, about 9 bytes per character at 100,000.
- **Forward against backward.**
  - **Agreement:** both methods give the same password at every size.
  - **Forward:** time and memory grow linearly with R, to 40 ms and 88.5 MB at 10 million.
  - **Backward:** about 0.01 ms and under 1 KB throughout.
  - **The ratio:** it rises from 2 at R = 1,000 to about 3,300 at 10 million. At R = 1,000 both take only microseconds and fixed overheads dominate, so that ratio says little.
  - **At 10^14:** only backward tracing is possible.
- **Exact boundaries.**
  - **Integer method:** correct for every position on and next to a boundary, up to 200 digits.
  - **Floating-point formula:** at 16 digits, below 2^53, the float values are exact and it agrees. It is already off by one at 30 digits, and wrong by many orders of magnitude from 60 digits.
- **Mapping counts match the analysis.** They are 6 or 7 near 10^14 and at most 10 at 200 digits, well within the proved bound.

### Complexity

Let S be the seed length, P the actual password start (after the offset), K the password length, R = P + K − 1 the last position, b the number of bits in R, and H(p) the number of mappings for position p.

| Quantity | Part 2 |
| --- | --- |
| One mapping | A fixed number of arithmetic operations: one `isqrt`, a few multiplications, additions and a comparison |
| Mappings for one character | H(p) = O(log log p): at most 5 + ⌈log₂(b − 3)⌉ for p ≥ 18 with S ≥ 2, at most 5 below 18, and none inside the seed |
| One password | O(K · (1 + log log R)) arithmetic operations. The "1 +" is the fixed work per character, including characters inside the seed that need no mapping |
| Short passwords | For a fixed K such as 8, this is O(log log P). It is practically constant: at most 7 mappings at 10^14, and 9 at 10^100 in these measurements |
| Space | A fixed number of integers for each lookup, O(K) for the password, and O(S) for the seed |

**Arithmetic is not free for big integers.** The counts above treat each arithmetic operation as one unit.
- **Cost grows with bits.** The positions are arbitrary-precision integers, and the cost of `isqrt`, multiplication and division grows with their number of bits.
- **The first mapping dominates.** Each mapping roughly halves the bit length (333, 168, 85, 44, 24 bits and so on for 10^100), so the total cost of a trace is dominated by its first mapping.
- **Small positions are cheap.** At 10^14 (47 bits) every intermediate value fits in a couple of machine words, so each operation costs about the same.
- **Huge positions are slower.** At 10^100 an 8-character password took about 33 µs, against 14 µs at 10^14.

**Space is constant in integers, not in bits.**
- **What a lookup holds:** only the current position and the intermediate values of one mapping. Following a trace through `backward_trace` does not store the earlier positions.
- **Why that is not strictly constant memory:** in a bit-complexity model those integers have O(b) bits. Traced memory for one lookup was about 400 bytes at 10^14 and about 1 KB at 10^300.
- **What is never allocated:** anything proportional to P.

### Comparison with Part 1

| | Part 1: forward simulation | Part 2: backward tracing |
| --- | --- | --- |
| Approach | Builds the sequence until it reaches R | Traces each password character back into the seed |
| Time | O(R + S) | O(K · (1 + log log R)) arithmetic operations |
| Memory | O(R + S), about 9 bytes per character | A fixed number of integers per lookup, plus O(K) for the password |
| Password ending near 10^7 | 40 ms; 88.5 MB | 0.012 ms; under 1 KB |
| Password at 10^14 | About 885 TB of memory (estimate, not attempted) | 0.015 ms for 8 characters; under 1 KB |
| Main risk | Memory | Exactness of the arithmetic, so only integers are used |
| Shared | | The input format, parser, `Parameters` and input path |

Part 1's simulation is not wasted: it remains the reference that the backward model is tested against.

### Limitations

- **Seeds need at least two letters.** The proofs that sources exist, that positions decrease and that tracing ends all need S ≥ 2. A one-letter seed reaches only two characters, which the offset always exceeds, so every one-letter Part 2 request is an error. The puzzle does not specify this case.
- **Characters are traced separately.** Neighbouring characters often share most of their traces, but, as agreed, no work is reused. A 100,000-character password still takes time proportional to its length.
- **Validation rules come from Part 1.** They are my implementation's choices, not guarantees from the puzzle statement.
- **References B and C rely on the same reading of the puzzle.** They check the arithmetic at any size. The reading itself is checked against forward simulation only up to positions of 20,000 in the tests and 10 million in the benchmark.
- **There is no upper limit on the start or length.** A start with millions of digits would still be traced correctly, but each operation on it would be slow.
- **The measurements are synthetic.** They come from a single machine and vary between runs.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (both parts use it, and it is ignored by Git), then run these from the repository root:

```sh
# Solutions (each prints only the password)
python3 "Day 8 - Word Pass/part1.py"
python3 "Day 8 - Word Pass/part2.py"   # adds the 10^14 offset to the start

# Tests (no puzzle input needed)
python3 "Day 8 - Word Pass/test_part1.py" -v
python3 "Day 8 - Word Pass/test_part2.py" -v

# Synthetic benchmarks (optional)
python3 "Day 8 - Word Pass/benchmark_part1.py"   # about one second
python3 "Day 8 - Word Pass/benchmark_part2.py"   # about 35 seconds
```

## AI assistance

I identified that the required sequence length can be determined in advance from the password's start and length. I proposed the step counter and the while loop that finds each segment's starting character, reads its characters in reverse and appends them, followed by extracting the password, and I recognized the resemblance to stack-based LIFO behaviour. Using Python slicing and list extension instead of an explicit stack or character-by-character traversal, and the corrections for one-based positions, were agreed in a technical discussion. I specified the tests, the independent reference, the mutation experiments and the benchmark. For Part 2, I observed that the Part 1 simulation would technically still work by changing only its stopping condition, and immediately recognized that the new start is too large for direct simulation, extrapolating Part 1's benchmark to hundreds of terabytes of memory. In a technical discussion, we developed the alternative of tracing each password character backwards through the extension steps until it reaches the seed, together with its mathematics: the creation step from the triangular-number lengths, computed with an exact integer square root and correction, and the reversed source position 2n − offset. I specified the correctness and termination arguments to be documented, the treatment of one-letter seeds, the tests, the two independent references and the analytically constructed huge cases, the mutation experiments and the benchmarks. The explicit bound on the number of mappings and the generator that keeps only the current position were worked out during implementation. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
