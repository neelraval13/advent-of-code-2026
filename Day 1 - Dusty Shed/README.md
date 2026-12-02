# Day 1: Dusty Shed (Part 1)

Puzzle: <https://adventofcode.com/2026/day/1>

## Problem summary

The input is a list of integer IDs, one per line, in which IDs can repeat. Find the three IDs that occur most often and return their product.

## My original approach

1. Sort the input array in ascending order.
2. Group identical elements and construct a dictionary mapping each ID to its frequency.
3. Sort the dictionary entries by frequency in descending order.
4. Extract the three most frequently occurring IDs and multiply them.

## Technical discussion and potential optimization

During a technical review, we identified that sorting the initial array (step 1) is unnecessary: frequencies can be accumulated directly in a dictionary during a single pass over the unsorted input.

That would replace the O(n log n) sort with an O(n) pass and remove the need for a sorted copy of the input. Steps 3 and 4 would stay the same.

This is recorded as a potential optimization only. The implementation deliberately keeps the original algorithm.

## Implementation

[`part1.py`](part1.py) uses only the Python standard library.

| Function | Role |
| --- | --- |
| `parse_ids` | Converts the input text to a list of integers |
| `count_frequencies` | Steps 1 and 2: `sorted`, then `itertools.groupby` into a dictionary |
| `select_top_ids` | Step 3 and the extraction in step 4, including the edge-case checks |
| `solve` | Combines the steps and multiplies the three IDs |
| `main` | Reads `input-part1.txt`, then prints the result or an error |

Steps 1 and 2 share a function because `groupby` only merges adjacent equal elements, so the grouping is correct only on sorted data.

Edge cases:

- **Blank lines** are skipped, and whitespace around an ID is ignored.
- **Invalid lines** raise a `ValueError` that names the line number and value.
- **Fewer than three unique IDs** (including empty input) raises a `ValueError`.
- **A tie between third and fourth place** raises a `ValueError` listing the tied IDs, because the top three are not uniquely determined. Ties entirely within the top three are accepted, since order does not affect the product.

When run as a script, these errors and a missing `input-part1.txt` are printed to stderr with exit code 1.

## Complexity

With n as the number of IDs and k as the number of unique IDs (k ≤ n):

| | Time | Extra space |
| --- | --- | --- |
| Step 1: sort the input | O(n log n) | O(n) |
| Step 2: group and count | O(n) | O(k) |
| Step 3: sort the entries | O(k log k) | O(k) |
| Step 4: extract and multiply | O(1) | O(1) |
| **Total, as implemented** | **O(n log n)** | **O(n)** |
| With the potential optimization | O(n + k log k) | O(k) |

The optimized time is an average-case figure, since it relies on dictionary operations taking O(1) on average. Extra space excludes the parsed input list, which is O(n) in both versions.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input-part1.txt` in this directory (it is ignored by Git), then run these from the repository root:

```sh
# Solution
python3 "Day 1 - Dusty Shed/part1.py"

# Tests (no puzzle input needed)
python3 "Day 1 - Dusty Shed/test_part1.py" -v
```

## AI assistance

I formulated the four-step algorithm above. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my algorithm and requirements.
