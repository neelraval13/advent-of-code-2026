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

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (it is ignored by Git), then run these from the repository root:

```sh
# Solution (prints only the password)
python3 "Day 8 - Word Pass/part1.py"

# Tests (no puzzle input needed)
python3 "Day 8 - Word Pass/test_part1.py" -v

# Synthetic benchmark (optional, about one second)
python3 "Day 8 - Word Pass/benchmark_part1.py"
```

## AI assistance

I identified that the required sequence length can be determined in advance from the password's start and length. I proposed the step counter and the while loop that finds each segment's starting character, reads its characters in reverse and appends them, followed by extracting the password, and I recognized the resemblance to stack-based LIFO behaviour. Using Python slicing and list extension instead of an explicit stack or character-by-character traversal, and the corrections for one-based positions, were agreed in a technical discussion. I specified the tests, the independent reference, the mutation experiments and the benchmark. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
