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

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (it is ignored by Git), then run these from the repository root:

```sh
# Solution
python3 "Day 4 - Perilous Pier/part1.py"

# Tests (no puzzle input needed)
python3 "Day 4 - Perilous Pier/test_part1.py" -v
```

## AI assistance

I formulated the original reasoning above, and the modulo-based refinement and optimization were agreed in a technical discussion. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
