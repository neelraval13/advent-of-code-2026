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

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (it is ignored by Git), then run these from the repository root:

```sh
# Solution
python3 "Day 2 - Fulminating Farmland/part1.py"

# Tests (no puzzle input needed)
python3 "Day 2 - Fulminating Farmland/test_part1.py" -v
```

## AI assistance

I formulated the simulation algorithm above, and the two refinements were agreed in a technical discussion. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
