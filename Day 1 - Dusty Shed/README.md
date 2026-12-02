# Day 1: Dusty Shed

Puzzle: <https://adventofcode.com/2026/day/1>

## Part 1

### Problem summary

The input is a list of integer IDs, one per line, in which IDs can repeat. Find the three IDs that occur most often and return their product.

### My original approach

1. Sort the input array in ascending order.
2. Group identical elements and construct a dictionary mapping each ID to its frequency.
3. Sort the dictionary entries by frequency in descending order.
4. Extract the three most frequently occurring IDs and multiply them.

### Technical discussion and potential optimization

During a technical review, we identified that sorting the initial array (step 1) is unnecessary: frequencies can be accumulated directly in a dictionary during a single pass over the unsorted input.

That would replace the O(n log n) sort with an O(n) pass and remove the need for a sorted copy of the input. Steps 3 and 4 would stay the same.

This is recorded as a potential optimization only. The implementation deliberately keeps the original algorithm.

### Implementation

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

### Complexity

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

## Part 2

### Problem summary

Using the same list of IDs, find the three IDs that occur least often and return their product.

### My original approach

Part 2 reuses the algorithm developed for Part 1:

1. Sort the input array.
2. Group identical elements into a frequency dictionary.
3. Sort the entries by frequency in descending order.
4. Instead of selecting the first three IDs, select the last three IDs.
5. Multiply those three IDs.

### Shared input and code reuse

Both parts use the same puzzle input, so `part2.py` reads `input-part1.txt`. There is no separate input file for Part 2.

[`part2.py`](part2.py) imports `INPUT_PATH`, `parse_ids` and `count_frequencies` from `part1.py`, so steps 1 and 2 run the same code in both parts. `part1.py` did not need any changes.

### Implementation

| Function | Role |
| --- | --- |
| `select_bottom_ids` | Steps 3 and 4: the same descending sort as Part 1, then the last three entries, including the edge-case checks |
| `solve` | Combines the steps and multiplies the three IDs |
| `main` | Reads `input-part1.txt`, then prints the result or an error |

Blank lines, invalid lines, fewer than three unique IDs and script errors are handled as in Part 1. The tie rule is mirrored:

- **A tie between the third-last and fourth-last places** raises a `ValueError` listing the tied IDs, because the bottom three are not uniquely determined.
- **Ties entirely within the bottom three** are accepted, since order does not affect the product.

### Complexity

The same as Part 1: O(n log n) time and O(n) extra space. Selecting from the other end of the sorted entries is still O(1). The potential optimization noted for Part 1 would apply equally here, and is likewise not implemented.

### Testing

[`test_part2.py`](test_part2.py) covers the example, the selection order, ties at and away from the boundary, too few unique IDs, the shared input path, and the script's output and errors. It reuses the example data from `test_part1.py`, which already tests parsing and frequency counting.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input-part1.txt` in this directory (both parts use it, and it is ignored by Git), then run these from the repository root:

```sh
# Solutions
python3 "Day 1 - Dusty Shed/part1.py"
python3 "Day 1 - Dusty Shed/part2.py"

# Tests (no puzzle input needed)
python3 "Day 1 - Dusty Shed/test_part1.py" -v
python3 "Day 1 - Dusty Shed/test_part2.py" -v
```

## AI assistance

I formulated the Part 1 algorithm and its adaptation for Part 2, as described above. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
