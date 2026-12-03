# Day 3: Foggy Forest

Puzzle: <https://adventofcode.com/2026/day/3>

## Part 1

### Problem summary

The input is a grid of trees (`#`) and empty ground (`.`). Count every grid-aligned square, of any side length from 1 upwards, that has a tree at each of its four corners. Only the corners matter: squares may overlap, share corners, and have anything inside them or along their edges.

### My original algorithm

1. Traverse the grid row by row, from left to right.
2. Whenever a tree is encountered, treat it as a potential top-left corner.
3. Identify every other tree to its right on the same row.
4. Calculate the horizontal distance between those two trees.
5. Move down by the same distance from both trees to determine the expected bottom-left and bottom-right corners.
6. If both bottom corners exist within the grid and contain trees, increment the square counter.
7. Repeat until the entire grid has been processed.
8. Return the total number of squares.

### Technical discussion and agreed refinement

Rather than repeatedly searching a row for other trees, collect the column indices containing trees once per row, then evaluate every unique pair of those columns. This preserves the original algorithm: each pair is still a top-left tree and another tree to its right.

### How the top corners determine the rest

A grid-aligned square has equal width and height. Once the two top corners are fixed at columns c1 and c2 (c1 < c2) on row r, the side length is d = c2 - c1, and only one square can extend downwards from them:

| Corner | Position |
| --- | --- |
| Top-left | (r, c1) |
| Top-right | (r, c2) |
| Bottom-left | (r + d, c1) |
| Bottom-right | (r + d, c2) |

The top corners are already known to be trees, so only the two bottom corners need checking.

### Why squares cannot be counted twice

Every square has exactly one top row, one left column and one right column. Each row is visited once, and each pair of tree columns in it is evaluated once, with the smaller column on the left. Corners are only ever looked up downwards, so a square is never found from its bottom edge. Each valid square is therefore counted exactly once, and no deduplication set is needed.

### Implementation

[`part1.py`](part1.py) uses only the Python standard library.

| Function | Role |
| --- | --- |
| `parse_grid` | Validates the text and converts it to a list of equally long rows |
| `count_squares` | Collects the tree columns in each row, then checks the bottom corners for every pair |
| `main` | Reads `input.txt`, then prints the result or an error |

`itertools.combinations` generates the pairs. The columns are collected from left to right, so the first of each pair is always the left one. The bottom row is checked against the grid height before the grid is accessed. No column check is needed, because both columns come from the grid and all rows have the same length.

Edge cases:

- **Rectangular grids** are supported, whether wide or tall.
- **Whitespace** around the grid and around each row is ignored.
- **Empty input** raises a `ValueError`. A valid grid with no trees gives 0.
- **Invalid characters** raise a `ValueError` that gives the row, the column and the character.
- **Inconsistent row lengths**, including a blank line inside the grid, raise a `ValueError` that gives the row.

When run as a script, these errors and a missing `input.txt` are printed to stderr with exit code 1.

### Complexity

With R rows, C columns, and t trees in a given row (t ≤ C):

| | Time | Auxiliary space |
| --- | --- | --- |
| Parsing and validation | O(R · C) | O(R · C) for the stored grid |
| Original algorithm | O(R · C²) worst case | O(1) |
| **With the refinement, as implemented** | **O(R · C²) worst case** | **O(C)** |

- **Original algorithm:** for each tree, the rest of its row is searched, which costs up to C steps per tree.
- **With the refinement:** each row costs C steps to collect its trees, plus t(t - 1)/2 pairs with constant-time checks. The worst case, a row full of trees, is unchanged, but rows with few trees need much less work.
- **Auxiliary space:** this excludes the stored grid. The refinement holds the tree columns of one row at a time.

### Testing

[`test_part1.py`](test_part1.py) uses only example and synthetic data, and never reads `input.txt`. Tests of the command-line entry point use temporary files.

- **Examples:** all ten official examples: four with 1 square, four with 2 squares, the spaced 5 × 5 grid (5 squares) and the full 5 × 5 grid (30 squares).
- **Synthetic grids:** no trees, a single tree, further one-square and two-square grids (including nested, overlapping and corner-sharing squares), non-square rectangles, rotated squares, missing corners, rectangular grids and boundary conditions.
- **Input handling:** whitespace, empty input, invalid characters and inconsistent row lengths.
- **Reference comparison:** an independent brute-force counter tries every top-left position with every side length. It agrees with `count_squares` on all 512 possible 3 × 3 grids and on 24 seeded random rectangular grids. The examples and synthetic grids are also checked against it.

Result: all 23 tests pass.

## Part 2

### Problem summary

The grid is the same, but a square may now be at any angle: grid-aligned, a diamond at 45 degrees, or tilted at any other angle. Count every square that has a tree at each of its four corners.

### My original approach

- **Expanding search:** I first considered searching outwards from each tree, looking at neighbouring positions and widening the search radius until other trees were found.
- **Perpendicular movement:** the movement from one tree to another determines another corner through vector rotation. In the example below, the movement from A to B, turned through 90 degrees, leads from A to C and from B to D.
- **Both sides:** the same two trees can form a square on either side of the line connecting them.
- **Deduplication:** my initial idea was to store the coordinates of visited trees.

| Step | Value |
| --- | --- |
| Tree A | (0, 1) |
| Tree B | (3, 0) |
| Movement from A to B | row +3, column -1 |
| Perpendicular movement | row +1, column +3 |
| Tree C, from A | (1, 4) |
| Tree D, from B | (4, 3) |

### Technical discussion and agreed refinements

- Collect all tree coordinates into a set by traversing the grid once, rather than repeatedly expanding through empty positions.
- Evaluate every unique pair of distinct trees as a potential side.
- Use integer vector rotation to determine the remaining corners.
- Check both possible perpendicular rotations.
- Store discovered squares rather than visited trees, because different squares may share trees.
- Represent each square canonically, as a sorted tuple of its four coordinate tuples.

### Final algorithm

For each unique pair of trees A and B:

1. Calculate dr = B.row - A.row and dc = B.column - A.column.
2. Calculate both perpendicular vectors: (-dc, dr) and (dc, -dr).
3. For each perpendicular vector, calculate C by adding it to A, and D by adding it to B.
4. Check whether C and D exist in the tree coordinate set.
5. If both exist, sort the four coordinates and add the resulting tuple to a set of discovered squares.
6. Return the number of unique squares discovered.

### Vector rotation and the remaining corners

Turning the movement (dr, dc) through 90 degrees gives (-dc, dr) one way and (dc, -dr) the other. Each rotated vector has the same length as the original and is perpendicular to it. Adding the same vector to A and to B therefore gives the opposite side of a square, with C next to A and D next to B. The two rotations give the two squares on either side of the line through A and B.

Both rotations only swap the two components and change a sign, so every corner is an exact integer coordinate. No square roots, floating point or angles are involved.

For the worked example, with (dr, dc) = (3, -1):

| Rotation | Vector | C = A + vector | D = B + vector | Square? |
| --- | --- | --- | --- | --- |
| (-dc, dr) | (1, 3) | (1, 4) | (4, 3) | Yes, both are trees |
| (dc, -dr) | (-1, -3) | (-1, -2) | (2, -3) | No, both are outside the grid |

### Deduplication and canonical form

**Why deduplication is needed.** Each square is discovered once from each of its four sides, because for every side, one of the two rotations points into the square. A diagonal pair never produces it, since the rotated corners are not part of that square.

**Why visited trees cannot be used.** Trees are shared between squares. Two squares sharing a side share two trees, and the full 7 × 7 example has 196 squares on only 49 trees. Skipping trees that have already been used would miss squares. A test version that skipped visited trees undercounted on several grids, including the official examples.

**Canonical representation.** Each square is stored as a sorted tuple of its four (row, column) tuples. This is the same whichever side it was found from and whatever order the corners were calculated in, so the set holds each square exactly once.

### Implementation

[`part2.py`](part2.py) imports `INPUT_PATH`, `TREE` and `parse_grid` from `part1.py`, so both parts read the same `input.txt` and validate it in the same way. `part1.py` did not need any changes.

| Function | Role |
| --- | --- |
| `collect_trees` | Traverses the grid once and returns the set of tree coordinates |
| `squares_from_side` | Steps 1 to 5 for one pair: both rotations, the corner checks and the canonical form |
| `count_squares` | Evaluates every pair with `itertools.combinations` and counts the distinct squares |
| `main` | Reads `input.txt`, then prints the result or an error |

Coordinates outside the grid, including negative ones, are never in the tree set, so no separate boundary checks are needed. Rectangular grids work in the same way.

### Correctness

- **Everything counted is a square:** each side from C to D is the side from A to B moved by a vector of the same length at 90 degrees, and all four corners are trees.
- **Every square is found:** its sides are pairs of trees, every pair is evaluated, and for each side one of the two rotations gives the other two corners.
- **Each square is counted once:** the canonical form makes all four discoveries identical, and the set keeps one.

### Observation: one rotation would be enough for counting

Testing showed that checking only one of the two rotations would still count every square. Pairs are evaluated in one fixed order, and for at least one side of every square, that order points the same way round the square as the rotation does. If all four sides pointed the other way, each corner would have to come before the next one all the way round, which is impossible in a fixed order.

Both rotations are kept, as in the agreed algorithm. This is recorded as a potential simplification only.

### Complexity

With R rows, C columns, T trees and S distinct squares:

| | Time | Auxiliary space |
| --- | --- | --- |
| Parsing and validation (shared with Part 1) | O(R · C) | O(R · C) for the stored grid |
| Collecting the trees | O(R · C) | O(T) |
| Evaluating pairs | O(T²) expected | O(S) |
| **Total, as implemented** | **O(R · C + T²) expected** | **O(T + S)** |

There are T(T - 1)/2 pairs, and each takes constant work: two rotations, four set lookups and, for a square, sorting four points. The time is expected rather than worst case because set operations take O(1) on average. A pair can be a side of at most two squares, and each square has four sides, so S is at most T(T - 1)/4. Auxiliary space excludes the stored grid.

Part 1 only needed pairs within the same row. Part 2 must consider every pair, so a dense grid takes much longer than in Part 1.

### Testing

[`test_part2.py`](test_part2.py) uses only example and synthetic data, and never reads `input.txt`. Tests of the command-line entry point use temporary files.

- **Examples:** all eight official examples, including the full 7 × 7 grid (196 squares).
- **Synthetic grids:** grid-aligned, diamond and tilted squares; squares sharing a side or a corner; nested and overlapping squares; rectangles and rhombuses that are not squares; missing corners; rectangular grids; corners beyond the grid edges; no trees, one tree and two trees.
- **`squares_from_side`:** the worked example, squares on both sides of one pair, both orders of a pair, a diagonal pair, and one discovery from each of a square's four sides.
- **Reference comparison:** an independent brute-force counter checks every set of four trees by its six squared pairwise distances. It agrees with `count_squares` on all 512 possible 3 × 3 grids and on 24 seeded random grids of up to 36 cells. The examples and synthetic grids are also checked against it.
- **Comparison with Part 1:** Part 2 never counts fewer squares than Part 1 on any of those 536 grids.
- **Defect detection:** seven deliberately broken copies, made outside the repository, all failed the tests: each single rotation on its own, a reflection instead of a rotation, a sign error in the rotation, no deduplication, an unsorted square key, and deduplication by visited trees. Because of the observation above, the single-rotation defects are caught only by the direct tests of `squares_from_side`.

Result: all 27 tests pass, and the 23 Part 1 tests still pass.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (both parts use it, and it is ignored by Git), then run these from the repository root:

```sh
# Solutions
python3 "Day 3 - Foggy Forest/part1.py"
python3 "Day 3 - Foggy Forest/part2.py"

# Tests (no puzzle input needed)
python3 "Day 3 - Foggy Forest/test_part1.py" -v
python3 "Day 3 - Foggy Forest/test_part2.py" -v
```

## AI assistance

I formulated the Part 1 algorithm and the Part 2 reasoning above, and the refinements to each part were agreed in technical discussions. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approaches and requirements.
