# Day 2: Fulminating Farmland

Puzzle: <https://adventofcode.com/2026/day/2>

## Part 1

### Problem summary

Six coloured waypoints, `roygbv`, repeat endlessly along a path, and a robot starts on a red one. Each character of its program names a colour, and the robot moves forward to the next waypoint of that colour. It always moves at least one step, even if it is already on that colour. Find the total number of steps taken over the whole program.

### My original approach

1. Define the repeating waypoint string as `roygbv`.
2. Convert the input program into an array of instructions.
3. Initialize the robot at index 0 and its total distance travelled to 0.
4. Look at the first remaining instruction.
5. Move forward one waypoint at a time, incrementing the distance with each movement, until the required colour is found.
6. Remove the completed instruction.
7. Extend the repeating waypoint string as necessary.
8. Repeat until no instructions remain.
9. Return the total distance travelled.

### Technical discussion and agreed refinements

We identified two implementation improvements:

- **Circular waypoints:** represent the repeating waypoints as a circular sequence using modulo indexing, instead of physically extending the string (step 7).
- **Sequential iteration:** iterate through the instructions in order, instead of repeatedly removing the first array element (step 6).

Both refinements preserve the original simulation-based algorithm. The robot still moves one waypoint at a time, with no direct distance calculation or precomputed lookup table.

### Implementation

[`part1.py`](part1.py) uses only the Python standard library.

| Function | Role |
| --- | --- |
| `parse_instructions` | Validates the program and converts it to a list of single-colour instructions |
| `simulate` | Moves the robot one waypoint at a time and returns the total distance |
| `main` | Reads `input.txt`, then prints the result or an error |

For each instruction, `simulate` moves first and checks the colour afterwards. This guarantees at least one step, so a request for the robot's current colour costs a full lap of six.

Edge cases:

- **Surrounding whitespace** is ignored.
- **Invalid characters**, including uppercase letters and whitespace inside the program, raise a `ValueError` that gives the instruction number and the character.
- **Empty input** raises a `ValueError` when parsed, so that a blank input file is reported instead of printing 0. Calling `simulate` with an empty list returns 0.

`simulate` relies on this validation, because a search for a colour that does not exist would never end.

When run as a script, these errors and a missing `input.txt` are printed to stderr with exit code 1.

### Complexity

With n as the number of instructions. There are always six waypoint colours, so each instruction takes between one and six steps, and the total distance is at most 6n.

| | Time | Auxiliary space |
| --- | --- | --- |
| Original approach | O(n²) worst case | O(n) |
| **Refined approach, as implemented** | **O(n)** | **O(1)** |

- **Original approach:** the movement itself is O(n). Removing the first element of a Python list shifts all the others, so n removals cost O(n²). The extended waypoint string grows with the distance travelled, which takes O(n) space, and copying it on each extension can also cost O(n²).
- **Refined approach:** modulo indexing removes the growing string, and sequential iteration removes the shifting. Only the position and the distance are stored.

Auxiliary space excludes the instruction list, which is O(n) in both approaches.

### Testing

[`test_part1.py`](test_part1.py) uses only example and synthetic data, and never reads `input.txt`. It covers the four example programs, single instructions, repeated colours, wraparound, whitespace, empty input, invalid instructions, and the script's output and errors.

## Part 2

### Problem summary

The same instructions can now be put in a different order. At each decision, the robot takes whichever remaining instruction sends it furthest. Find the total distance travelled.

### My original approaches

**Approach 1: dynamic greedy selection.** Evaluate the remaining colours, select the one that produces the greatest travel distance, and exhaust all its occurrences before evaluating the next colour. Repeated instructions of the same colour each contribute a distance of 6.

**Approach 2: predetermined greedy ordering (preferred, and implemented).** Because the waypoint sequence is always `roygbv`, the greedy selection order starting at red must follow `rvbgyo`. There is no need to repeatedly evaluate the remaining candidates: count the occurrences of each colour and process them in this order.

### Why the order is predetermined

The distance to a colour depends only on how far ahead it is in the repeating pattern. From any waypoint, the furthest colour is the current colour itself (6 steps), followed by the colour just behind it in the pattern (5 steps), then the one behind that (4 steps), and so on.

Starting at red, the robot therefore takes every red first. Once red is exhausted, the furthest colour is violet, then blue, green, yellow and orange. This is the pattern read backwards from red: `rvbgyo`.

### Why repeated colours contribute 6

After moving to a colour, the robot is standing on it. The next waypoint of that colour is one full repetition of the six-colour pattern ahead, so every further occurrence adds exactly 6. No other colour is further away, so the whole group is finished before moving on.

### Technical discussion and refinement

- **Missing colours:** the first movement into a new colour group is not necessarily 5. Absent colours are skipped, so the distance is calculated from the previously visited colour. From violet straight to green, for example, it is 4. Skipping does not change the order of the remaining colours.
- **No rearranged program:** the rearranged program does not need to be physically constructed. The counts are enough.

### Implementation

[`part2.py`](part2.py) imports `INPUT_PATH`, `WAYPOINTS` and `parse_instructions` from `part1.py`. Both parts therefore read the same `input.txt` and reject invalid or empty input in the same way. `part1.py` did not need any changes.

| Function | Role |
| --- | --- |
| `steps_to_next` | Calculates the distance from one colour to the next waypoint of another, or a full lap for the same colour |
| `greedy_distance` | Counts the colours, then totals the groups in the order `rvbgyo` |
| `main` | Reads `input.txt`, then prints the result or an error |

For each colour present, `greedy_distance` adds the first movement into the group, then 6 for each remaining occurrence, and records the colour as the robot's new position. The first movement into the red group is also 6, because the robot starts on red.

### Complexity

With n as the number of instructions and a fixed set of six colours:

| | Time | Auxiliary space |
| --- | --- | --- |
| Input parsing (shared with Part 1) | O(n) | O(n) for the instruction list |
| Approach 1, with colour counts | O(n) | O(1) |
| **Approach 2, as implemented** | **O(n)** | **O(1)** |

In both approaches, the O(n) is for counting the colours. After that, Approach 2 makes one pass over six colours, while Approach 1 compares the remaining colours before each group. For a general number of colours c, that selection work would be O(c) instead of O(c²) colour evaluations. With six colours both are constant, so the gain from Approach 2 is mainly simplicity.

The auxiliary space for the algorithm is at most six counters, and excludes the instruction list. Physically constructing the rearranged program would have needed O(n).

### Testing

[`test_part2.py`](test_part2.py) uses only example and synthetic data, and never reads `input.txt`. It covers the four example programs, single instructions, repeated colours, absent red, transitions that skip several colours, instruction order, invalid and empty input, and the script's output and errors.

It also cross-checks the solution against Part 1's simulation. A test helper builds the rearranged program with Approach 1, and the tests confirm that it follows `rvbgyo` and that simulating it gives the same distance. This runs for the examples and for every mix of zero to two of each colour (729 programs).

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (both parts use it, and it is ignored by Git), then run these from the repository root:

```sh
# Solutions
python3 "Day 2 - Fulminating Farmland/part1.py"
python3 "Day 2 - Fulminating Farmland/part2.py"

# Tests (no puzzle input needed)
python3 "Day 2 - Fulminating Farmland/test_part1.py" -v
python3 "Day 2 - Fulminating Farmland/test_part2.py" -v
```

## AI assistance

I formulated the Part 1 simulation algorithm and both Part 2 approaches, including the predetermined `rvbgyo` order. The refinements to each part came from technical discussions. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approaches and requirements.
