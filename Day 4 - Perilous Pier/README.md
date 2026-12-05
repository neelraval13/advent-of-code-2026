# Day 4: Perilous Pier

Puzzle: <https://adventofcode.com/2026/day/4>

## Part 1

### Problem summary

Each line of the input is a damaged barcode made of the colours `r`, `o`, `y`, `g`, `b` and `v`, with `?` wherever a colour can no longer be read. A printer takes a sequence of instructions and repeats it until the barcode is long enough, cutting the last repetition short if needed. A `?` may stand for any colour, but every known colour must stay where it is.

The printer charges per instruction, not per printed character. For each barcode, find the shortest instruction sequence that could have printed it, then add those lengths together.

### My original reasoning

My initial approach was to:

1. Traverse each barcode independently.
2. Examine the frequency and positions of recurring colours.
3. Calculate the distances between recurring colours to identify potential repeating patterns.
4. Account for unknown characters when determining whether a pattern is valid.

I also considered using a key-value mapping to represent the colours.

### Why unknown characters complicate direct pattern discovery

During our technical discussion, we identified two problems with discovering the pattern directly:

- **Missing characters hide the intervals.** In `o??v???y`, no colour appears twice, so there are no distances between recurring colours to measure. The answer is still 5.
- **A colour can fill several slots.** In `rrbrrb`, the pattern is `rrb`. The two neighbouring `r`s are one apart, but the pattern length is 3.

### Technical discussion and agreed refinement

Instead of trying to discover a repeating pattern directly, test candidate pattern lengths in ascending order and reject those that produce conflicts.

For a candidate pattern length `p`, the character at original index `i` comes from pattern slot `i % p`. A candidate is valid if no slot is given two different known colours. The full barcode length is always a valid fallback, because every index then has its own slot.

### The pattern-slot dictionary

For each candidate, a dictionary maps pattern slots to the known colour assigned to them. It is sparse: only slots that hold a known character get an entry, rather than allocating an array of length `p` for every candidate. Each known character is handled in one of three ways:

- **Slot unassigned:** assign the colour.
- **Same colour already there:** continue.
- **Different colour already there:** reject the candidate.

### Question marks

A `?` could have been printed by any instruction, so it never conflicts with anything and imposes no constraint. Its position still matters: removing the `?`s would shift every later character to a different index, and therefore a different slot. In `r?b`, `r` and `b` are two apart and share a slot when `p` is 2, so the answer is 3. With the `?` removed, `rb` would wrongly give 2.

### Known-character preprocessing

Each barcode is scanned once to collect only its known characters, with their original indices. For `o??v???y`, this gives `[(0, "o"), (3, "v"), (7, "y")]`. Each candidate then checks those three entries instead of all eight characters.

### Early rejection and early acceptance

- **Early rejection:** a candidate is rejected at the first conflict, without checking the remaining known characters.
- **Early acceptance:** the search stops at the first valid candidate, without trying longer ones.

### Worked example: `o??v???y`

| Candidate p | Slots for o, v, y | Outcome |
| ---: | --- | --- |
| 1 | 0, 0, 0 | Rejected at `v`: slot 0 already holds `o` |
| 2 | 0, 1, 1 | Rejected at `y`: slot 1 already holds `v` |
| 3 | 0, 0, 1 | Rejected at `v`: slot 0 already holds `o` |
| 4 | 0, 3, 3 | Rejected at `y`: slot 3 already holds `v` |
| 5 | 0, 3, 2 | **Accepted:** no slot is shared, so the minimum is 5 |

### Why the first valid candidate is the minimum

A rejected candidate has a slot that would need two different colours, so no pattern of that length can print the barcode. A valid candidate can: fill each assigned slot with its colour and any other slot with any colour, and every known character is reproduced.

Candidates are tried in ascending order, so when one is accepted, every smaller length has already been rejected. It is therefore the minimum.

Validity is not monotonic. For `rbrb`, lengths 2 and 4 are valid, but 3 is not, because `r` at index 0 and `b` at index 3 share a slot. This is why every length is tried in order, with no binary search.

### Implementation

[`part1.py`](part1.py) uses only the Python standard library. It never reconstructs the barcode or generates the printer's output.

| Function | Role |
| --- | --- |
| `parse_barcodes` | Validates the input and returns one barcode per line |
| `collect_known_positions` | Collects the known colours with their original indices |
| `is_valid_pattern_length` | Assigns known colours to slots in a sparse dictionary, rejecting at the first conflict |
| `minimum_pattern_length` | Tries lengths from 1 to the barcode length, returning the first valid one |
| `total_minimum_lengths` | Adds up the minimum lengths of all the barcodes |
| `main` | Reads `input.txt`, then prints the total or an error |

Input validation decisions:

- **Surrounding whitespace** around the input and around each line is ignored.
- **Empty input** raises a `ValueError`, so a blank file is reported instead of printing 0.
- **A blank line between barcodes** raises a `ValueError`. No pattern can print an empty barcode, and skipping the line could hide a malformed file.
- **Invalid characters**, including uppercase letters and spaces inside a barcode, raise a `ValueError` that gives the barcode number, position and character.

When run as a script, these errors and a missing `input.txt` are printed to stderr with exit code 1.

### Complexity

For one barcode, with n characters and m known characters (m ≤ n):

| | Time | Auxiliary space |
| --- | --- | --- |
| Preprocessing known characters | O(n) | O(m) |
| Validating one candidate | O(m) expected | O(m) |
| **Total per barcode, worst case** | **O(n + n × m), which is O(n²)** | **O(m)** |

- **Candidate validation** is expected rather than worst-case time because dictionary operations take O(1) on average.
- **Worst case:** this happens when the only valid candidate is the full length and each rejection is found late. `"r" * (n - 1) + "b"` is an example: every length up to n is rejected only at the final `b`. Most barcodes stop much earlier, because a conflict is found quickly or a short pattern is valid.
- **Auxiliary space** excludes the stored input. Only one candidate's dictionary exists at a time.

For the whole file, with B barcodes and N characters in total:

- **Parsing:** O(N) time.
- **Solving:** the sum of the per-barcode costs, at most O(Σ n²) and so at most O(N × the longest barcode length).
- **Auxiliary space:** O(the largest m), excluding the O(N) list of barcodes, because barcodes are solved one at a time.

On synthetic data, the worst case took 0.05 s for one barcode of length 1,000, 0.19 s for length 2,000 and 0.77 s for length 4,000. 1,000 typical barcodes of length 100 took 0.02 s.

### Independent distance-based reference

The tests include a separate implementation inspired by my original distance-based reasoning. Two known characters share a slot exactly when the distance between their original indices is a multiple of the candidate length. For each candidate, the reference examines every pair of known characters with different colours and rejects the candidate if any such distance is divisible by it. It uses no slots or dictionary, and takes O(n × m²) time per barcode, which is fine for test data.

### Testing

[`test_part1.py`](test_part1.py) uses only official examples and synthetic data, and never reads `input.txt`. Tests of the command-line entry point use temporary files.

- **Examples:** all six official examples, their combined total of 16, and the three technical-review cases (`r?b` gives 3, `r?r` gives 1, `rrrgggbbb` gives 9).
- **Synthetic cases:** single known and unknown characters, fully illegible barcodes, a single known colour, no shorter pattern, repeating patterns with and without unknowns, lengths that do not divide the barcode length, a colour in several slots, unknowns at the beginning, middle and end, non-adjacent conflicts, several valid lengths, non-monotonic validity (`rbrb`), and independent barcodes.
- **Input handling:** whitespace, empty input, blank lines, invalid characters, and the script's output and errors.
- **Reference comparison:** the production code and the distance-based reference agree on all 1,092 barcodes of length 1 to 6 over `r`, `b` and `?`. They also agree on 400 seeded synthetic barcodes using all six colours, and on the official examples and review cases.
- **Defect detection:** six deliberately broken copies, made outside the repository, all failed the tests:
  - question marks removed, shifting indices
  - conflicting slots overwritten instead of rejected
  - lengths required to divide the barcode length
  - candidates starting at 2
  - the largest valid length returned instead of the smallest
  - a binary search that assumes validity is monotonic

Result: all 35 tests pass.

## Part 2

### Problem summary

The input turns out to be one long barcode, broken up by unnecessary line breaks rather than a list of separate barcodes. With the whitespace removed, find the shortest instruction sequence that could have printed the whole barcode, under the same rules as Part 1.

### My original approach

The Part 1 algorithm can be reused without modification; only the interpretation of the input changes:

1. Read the input as a single document.
2. Remove all whitespace.
3. Treat the resulting string as one barcode.
4. Pass it to the existing minimum-pattern-length function.
5. Return the result directly, rather than summing the results of separate barcodes.

The modulo-based validation, known-character preprocessing, wildcard handling and early termination all stay as they are.

### Technical discussion

The algorithm is identical, but combining every barcode into one substantially increases the theoretical worst-case workload. Part 1 solves several short barcodes independently, while Part 2 solves one potentially much longer barcode. We agreed to keep the existing algorithm and to measure performance before considering any optimization. The measurements are below.

### Reusing the Part 1 algorithm

[`part2.py`](part2.py) imports `INPUT_PATH`, `parse_barcodes` and `minimum_pattern_length` from `part1.py`, and adds no pattern-matching code of its own. `part1.py` did not need any changes.

| Function | Role |
| --- | --- |
| `combine_barcode` | Removes all whitespace, then validates the result with Part 1's `parse_barcodes` |
| `solve` | Passes the combined barcode to Part 1's `minimum_pattern_length` |
| `main` | Reads `input.txt`, then prints the result or an error |

### Whitespace removal and question marks

`combine_barcode` removes every whitespace character, wherever it appears: line breaks of any style (`\n`, `\r\n`, `\r`), blank lines, and spaces or tabs at the start, end or middle of a line. Whitespace is removed before any index is calculated, so indices count only barcode characters.

Question marks are not whitespace, so every `?` stays in place and keeps its index in the combined barcode. In `r?\nb`, the combined barcode is `r?b`, which needs 3. Dropping the `?` would give `rb`, which needs only 2.

### Why positions continue across line breaks

The line breaks are not part of the barcode, so the pattern runs straight through them. The first character of a line continues from the last character of the line before, rather than restarting at slot 0:

- **Patterns can span lines.** In `rg\nbr\ngb`, each line on its own would need 2, but together they repeat `rgb`, which needs 3.
- **Conflicts can span lines.** In `rb\nrr`, the lines on their own would need 2 and 1. Combined, the `b` at index 1 and the `r` at index 3 share a slot when the length is 2, so the answer is 3.

Restarting at each line, or counting line breaks as positions, would give the wrong answer in both cases.

### Input validation

Validation reuses Part 1's `parse_barcodes` on the combined barcode, so both parts accept exactly the same characters.

- **Blank lines** are accepted here, unlike in Part 1, because whitespace carries no meaning once removed.
- **Empty and whitespace-only documents** raise a `ValueError`.
- **Invalid characters** raise a `ValueError` giving their position in the combined barcode, counted from 1, for example `barcode 1, position 5`.

When run as a script, these errors and a missing `input.txt` are printed to stderr with exit code 1.

### Complexity compared with Part 1

With N as the combined barcode length, M as its number of known characters, and n and m as the same values for a single Part 1 barcode:

| | Part 1 | Part 2 |
| --- | --- | --- |
| Worst-case time | O(Σ n²), summed over the barcodes | O(N²) |
| Refined worst-case time | O(Σ (n + n × m)) | O(N + N × M) |
| Algorithm auxiliary space | O(the largest m) | O(M) |

- **Time:** because Σ n² ≤ N², Part 2's worst case is never smaller than Part 1's. For B lines of equal length, Part 2's worst-case bound is B times larger.
- **Typical cost:** in practice, the time depends on how many candidates are tried. Each candidate up to the answer costs at most M checks, so a short answer is fast even for a long barcode.
- **Memory for the input:** separate from the algorithm's auxiliary space, reading and combining the input holds the document text, a temporary list of its non-whitespace pieces, and the O(N) combined barcode. The algorithm's own O(M) is for the known positions and one candidate's slot dictionary.

### Synthetic performance benchmark

[`benchmark_part2.py`](benchmark_part2.py) is kept separate from the solution and the unit tests, and never reads `input.txt`. It times `part2.solve` on generated documents with 60 characters per line. These are the measured times, from a single run each on the development machine:

| Workload | Wildcards | N = 2,000 | N = 4,000 | N = 8,000 | N = 16,000 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pattern of 16 | 0% | < 0.001 s | 0.001 s | 0.002 s | 0.002 s |
| Pattern of N/10 | 0% | 0.001 s | 0.005 s | 0.018 s | 0.071 s |
| Pattern of N/2 | 0% | 0.027 s | 0.109 s | 0.433 s | 1.720 s |
| Worst case | 0% | 0.189 s | 0.757 s | 3.062 s | 12.365 s |
| Pattern of N/2 | 50% | 0.015 s | 0.061 s | 0.246 s | 0.982 s |
| Worst case | 50% | 0.013 s | 0.059 s | 0.150 s | 0.768 s |
| Pattern of N/2 | 90% | 0.004 s | 0.014 s | 0.061 s | 0.229 s |
| Worst case | 90% | 0.001 s | 0.003 s | 0.006 s | 0.040 s |

- **Worst case:** every character is red except a final blue, so each shorter length is rejected only at the last character. Without wildcards, doubling N multiplies the time by about four, as O(N²) predicts. Extrapolating, N = 32,000 would take about 50 s.
- **Wildcards:** hidden characters reduce M, and in the worst case they also let a shorter length pass early, so those runs are much faster.
- **Short patterns:** stay fast at every length, because the search stops at the answer.

The full output, including the actual minimum found for each run, is printed by the script. As agreed, no optimization has been made.

### Testing

[`test_part2.py`](test_part2.py) uses only the official example and synthetic data, and never reads `input.txt`. Tests of the command-line entry point use temporary files.

- **Official example:** the whitespace removal, the combined barcode's minimum of 16 and the full document are each tested independently. The tests also confirm that repeating `rrovbrgogryybvro` reproduces every known character.
- **Synthetic examples:** `rg\nbrg\nb` gives 3, `r?\nb` gives 3, and `??\n??` gives 1.
- **Input handling:** single and multiple lines, Unix, Windows and old Mac line endings, blank lines, leading, trailing and inner whitespace, preserved question marks, fully illegible documents, invalid characters, and empty and whitespace-only input.
- **Line boundaries:** patterns and conflicts that span lines.
- **Reuse:** the same input path and the same `minimum_pattern_length` function object as Part 1.
- **Comparison with Part 1:**
  - All 1,092 barcodes of length 1 to 6 over `r`, `b` and `?` were split at every possible point (4,923 documents). Part 2 matched the distance-based reference from the Part 1 tests on each.
  - The 400 seeded barcodes from the Part 1 tests were spread over lines with random line endings, blank lines and padding. Part 2 matched Part 1's `minimum_pattern_length` on the directly concatenated barcode, and the reference.
- **Defect detection:** five deliberately broken copies, made outside the repository, all failed the tests:
  - each line solved independently
  - question marks removed with the whitespace
  - positions reset at each line break
  - line breaks kept as barcode positions
  - only line breaks removed, leaving spaces and tabs

Result: all 24 tests pass, and the 35 Part 1 tests still pass.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (both parts use it, and it is ignored by Git), then run these from the repository root:

```sh
# Solutions
python3 "Day 4 - Perilous Pier/part1.py"
python3 "Day 4 - Perilous Pier/part2.py"

# Tests (no puzzle input needed)
python3 "Day 4 - Perilous Pier/test_part1.py" -v
python3 "Day 4 - Perilous Pier/test_part2.py" -v

# Synthetic benchmark (optional, takes under a minute)
python3 "Day 4 - Perilous Pier/benchmark_part2.py"
```

## AI assistance

I formulated the Part 1 reasoning and the Part 2 approach above. The Part 1 refinement and optimization, and the decision to measure Part 2's performance before optimizing, were agreed in technical discussions. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
