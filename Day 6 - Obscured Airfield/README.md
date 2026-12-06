# Day 6: Obscured Airfield

Puzzle: <https://adventofcode.com/2026/day/6>

## Part 1

### Problem summary

A square grid of lights, each with its own numeric ID, is wired so that every light is connected to the lights directly above, below, left and right of it. The input lists the wires but not where any light sits: each line gives a light, a dash, and the lights it is connected to, separated by commas. A wire listed from one end also connects the other end. Find the ID of the light in the exact centre of the grid.

### My original approach

My first idea was to sort the lights by their number of connections, from most to least.

### Incomplete connection information on each line

I recognized that the number of lights listed on a single line is not necessarily a light's full number of connections. Other lines can list further connections to the same light, either from that light or from the other end. A light can even appear only in other lights' lists. Its connections are only known once the whole input has been read.

### Undirected adjacency dictionary

The wiring is an undirected graph:
- **Nodes:** each light.
- **Edges:** each wire.

It is stored as a dictionary that maps each light ID to the set of lights it is connected to. Each connection is recorded in both directions as soon as it is read. Because these are sets, a wire listed twice, or listed from both ends, is stored only once and does not inflate any count.

### Corner, boundary and interior degrees

In a square grid, the number of connections (the degree) depends only on a light's position:

| Position | Connections |
| --- | ---: |
| Corner | 2 |
| Boundary, not a corner | 3 |
| Interior | 4 |

An n × n grid therefore has 4 corners, 4(n − 2) other boundary lights and (n − 2)² interior lights.

### Why sorting by degree cannot find the centre

Sorting by degree separates the boundary from the interior, but nothing more. In any grid of 5 × 5 or larger, many interior lights have four connections, and the centre is indistinguishable from them by degree alone. In the 3 × 3 case, the centre happens to be the only light with four connections.

### Removing successive boundary layers

I recognized that removing the outermost boundary makes the second outermost layer lose connections, so it becomes the new boundary. Repeating this should eventually leave only the central light, like peeling the layers of an onion.

### Why coordinates are unnecessary

I also considered rebuilding the physical grid as a two-dimensional array. We agreed that the connections alone are enough:
- **Recognising the boundary:** a light is on the current boundary exactly when it has fewer than four remaining connections.
- **No positions needed:** no light's position, orientation or row ever needs to be known.

### Simultaneous boundary removal

Each layer must be removed all at once. A light that becomes exposed during a round belongs to the next layer, and must not be removed until the following round.

The order matters for two reasons:
- **Final layer:** removing exposed lights straight away would remove part of the next layer, and eventually the centre itself.
- **Stopping early:** checking for a single remaining light after each removal, instead of after each layer, could stop partway through a layer. A grid without a centre, such as 4 × 4, could then appear to have one.

### Final algorithm

1. Parse the input into an undirected adjacency dictionary.
2. Calculate the degree of every light.
3. Maintain a set of all remaining lights.
4. Identify the initial boundary as all lights with fewer than four connections.
5. While more than one light remains:
   - Remove the whole current boundary layer from the remaining lights.
   - For each removed light, decrease the remaining degree of each surviving neighbour by one.
   - Collect the surviving lights whose degree has fallen below four into the next layer. Because it is a set, each light is scheduled only once.
6. Repeat with the next layer.
7. Return the ID of the single remaining light, even though its own degree has fallen below four by then.

Each layer is held in a set, which serves as that round's queue. The original adjacency dictionary is never changed. Removals and degree changes are kept in a separate set of remaining lights and a separate dictionary of remaining degrees.

### Input format and validation

- **Line format:** each non-blank line must be a light ID, a dash, and one or more light IDs separated by commas. Blank lines and whitespace at either end of a line are ignored. Spaces inside a line are not allowed.
- **Light IDs:**
  - **Allowed:** any non-negative whole number, written in ASCII digits. IDs need not be consecutive.
  - **Rejected:** a leading zero, as in `07`, because `07` and `7` would otherwise silently become the same light.
  - **Not expressible:** negative IDs, because the dash already separates the light from its list.
- **Rejected lines:** a missing dash, an empty list, an empty item between commas, and a light connected to itself.
- **Empty input:** input with no connections is an error.

Each parsing error names its line number. After parsing, the search checks:
- **No light has more than four connections.**
- **The lights are connected.** One pass checks that every light can be reached from any other.
- **A boundary exists in every round.** Some lights with fewer than four remaining connections must be left while more than one light remains. In a graph where every light has four connections, such as a grid that wraps around, no boundary is ever found.
- **Exactly one light is left at the end.** Grids of even size and non-square rectangles fail this: their last layer holds several lights, so peeling removes all of them.

When run as a script, these errors and a missing `input.txt` are printed to stderr with exit code 1.

**Limitations:**
- **No full shape check.** As agreed, the input is not checked to be exactly a square grid, which the puzzle guarantees. Doing so would mean matching the whole graph against a grid.
- **Non-grid shapes can pass.** A connected graph with at most four connections per light that still peels down to one light is accepted. For example, five lights in a plus shape return their middle light.
- **The number of lights is not checked.** It is not required to be an odd perfect square.

### Implementation

[`part1.py`](part1.py) uses only the Python standard library.

| Function | Role |
| --- | --- |
| `parse_light_id` | Checks and converts one light ID |
| `parse_connections` | Builds the undirected adjacency dictionary, naming the line in any error |
| `calculate_degrees` | Counts each light's distinct connections |
| `is_connected` | Checks that every light can be reached, with one depth-first pass |
| `peel_layer` | Removes one whole layer and returns the next |
| `find_centre` | Checks the graph, then peels layers until one light remains |
| `main` | Reads `input.txt`, then prints the centre's ID or an error |

### Correctness

- **Each layer is exactly the current boundary.** At the start of every round, the layer contains exactly the remaining lights with fewer than four remaining connections:
  - This is true at the start, by construction.
  - A surviving light's remaining degree only falls when one of its neighbours is removed. At that moment it is checked, and added to the next layer if it has fallen below four.
  - The next layer is therefore found without rescanning the remaining lights.
- **Remaining degrees are exact.** Each removed light lowers the count of each surviving neighbour exactly once. Each light's count therefore equals its number of neighbours that have not been removed.
- **Each round removes one ring.** Suppose the remaining lights form a k × k block of the grid, with k odd and at least 3:
  - The block's own corners have 2 remaining connections, its other boundary lights 3, and its interior lights 4.
  - Removing the block's boundary leaves the (k − 2) × (k − 2) block inside it. The new block's corners lose two connections, its other boundary lights lose one, and its interior keeps all four.
  - By induction, after r rounds the central (n − 2r) × (n − 2r) block of an n × n grid remains.
  - After (n − 1) / 2 rounds, only the 1 × 1 block remains: the centre.
- **Each layer is one distance from the outer boundary.** Since no light has more than four connections, every survivor next to a removed light falls below four in that same round. Round r therefore removes exactly the lights whose shortest distance to the original boundary is r. The independent reference below computes this distance directly.

A consequence of the last point is that, on a valid grid, miscounting the decrements would not change which lights are removed. Such a mistake would still give the right centre. The tests therefore check the remaining degrees after each round directly, as well as the final answer.

### Termination

- **Odd square grid:** for an n × n grid with n odd, each round removes one complete ring and leaves a smaller odd square. After exactly (n − 1) / 2 rounds, one light remains and the loop stops. A 1 × 1 grid needs no rounds at all.
- **Any graph:** the loop also ends on invalid input. Each round either removes at least one light or raises an error because the layer is empty. A removed light never returns, because only surviving lights are added to the next layer. There are therefore at most V rounds.

### Complexity

Let V be the number of lights, E the number of distinct connections, and M the number of connections listed in the input, counting every repeat.

| Step | Time | Space |
| --- | --- | --- |
| Building the graph | O(V + M) expected, excluding reading and converting the text | O(V + E) for the adjacency dictionary |
| Degrees and the first boundary | O(V) | O(V) |
| Connectivity check | O(V + E) | O(V) |
| Layer peeling | O(V + E) expected | O(V) besides the adjacency dictionary |
| Multi-source BFS reference (tests only) | O(V + E) expected | O(V) besides the adjacency dictionary |

- **Building the graph:** each listed connection costs two set insertions.
- **Storage:** each distinct connection is stored twice, once at each end.
- **Peeling:** each light is removed at most once. When it is removed, its neighbour set is read once, so the whole search reads at most 2E neighbour entries. Its extra storage is the set of remaining lights, the dictionary of remaining degrees, and the current and next layers.

**Distinct connections and listed connections.**
- **M is never less than E:** every connection is listed at least once.
- **Repeats only raise M:** a connection listed from both ends, or listed again, adds to M but not to E.
- **Example:** a synthetic 9 × 9 test grid has 144 distinct connections, written as 203 listed connections because of reciprocal and duplicate listings.

**For an n × n grid**, V = n² and E = 2n(n − 1), which is less than 2V. Graph storage and the search are therefore linear in the number of lights.

**Why rescanning and sorting are unnecessary.**
- **Rescanning each round:** finding each layer by rescanning every remaining light would cost O(V) per round. Over (n − 1) / 2 rounds that is O(V × n), or about O(V^1.5).
- **Sorting:** sorting by degree costs O(V log V) and separates only the boundary from the interior.
- **Layer peeling:** only the neighbours of removed lights are touched, so the total work stays linear.

### Independent multi-source BFS reference

The tests include a separate reference that never removes a light or changes a degree:
1. It starts a breadth-first search from every light with fewer than four connections at once, each at distance 0.
2. It records each light's shortest distance to the boundary.
3. It returns the single light with the greatest distance, and raises an error if several lights share it.

It shares no code with the solution beyond the parsed graph.

### Testing

[`test_part1.py`](test_part1.py) uses only the official example and synthetic grids, and never reads `input.txt`. Tests of the command-line entry point use temporary files.

- **Official example:** three results are tested independently:
  - **Adjacency dictionary:** it matches the dictionary given, and that dictionary in turn matches one built from the example's physical layout.
  - **Degrees:** four corners have 2, four boundary lights have 3, and one light has 4.
  - **Centre:** it is 6, which is also the middle light of the layout.
  - **Robustness:** the same results hold for 25 random reorderings of the lines and of the lights within each line.
- **Parsing:**
  - **Connection forms:** a connection listed from one end, from both ends, or several times; several neighbours on one line; a light listed on several lines; lights that appear only in other lights' lists.
  - **Formatting:** arbitrary and nonconsecutive IDs including 0, and blank lines and Windows line endings.
  - **Errors:** 25 malformed inputs, each checked for its error message, and line numbers in errors.
- **Degrees:** corner, boundary and interior degrees on synthetic 3 × 3, 4 × 4, 5 × 5 and 9 × 9 grids with duplicate listings, and that duplicates do not inflate degrees.
- **Single rounds:**
  - **Official example:** one round leaves only the centre, which loses all four connections in that round.
  - **5 × 5 grid with known IDs:** after the first round, the newly exposed ring is still present and scheduled for the next round. The ring's corners have lost two connections, its other lights one, and the centre none. After the second round, only the centre is left.
  - **Adjacency untouched:** `peel_layer` never changes the adjacency dictionary.
- **Whole search:**
  - **Adjacency untouched:** the adjacency dictionary is unchanged afterwards.
  - **Single light:** a graph of one light returns that light.
  - **Stopping:** for grids from 1 × 1 to 9 × 9, the search stops after exactly (n − 1) / 2 rounds.
  - **No unique centre:** even grids, rectangles, a path and a ring are rejected.
  - **Invalid graphs:** a wrap-around grid, a light with five connections, two separate grids, and a grid beside a separate pair of lights are rejected. Without the connectivity check, the last of these would return the grid's centre.
- **Three-way comparison:** for 37 seeded synthetic grids, three results agree:
  - **Coordinates:** the centre taken from the grid's own coordinates.
  - **Production search:** the layer peeling.
  - **Reference:** the multi-source BFS.

  The grids:
  - **Sizes:** 3, 5, 7, 9, 11, 15, 21, 31 and 51, with four grids each, plus one 101 × 101 grid.
  - **IDs:** random and nonconsecutive.
  - **Listing:** each connection is listed from a random end, sometimes from both, and in half the grids sometimes twice. Some lights' lists are split across two lines, and lines and neighbours are shuffled.

  The search and the reference also both reject 2 × 2, 4 × 4, 8 × 8 and 3 × 7 grids.
- **Command line:** output for the official example and a synthetic grid, and errors for a missing file, empty input, a malformed line, a self-connection, an even grid and a disconnected graph.

**Defect detection.** Twelve deliberately broken copies, made outside the repository and each run with a 20-second limit, all failed the tests:

| Defect | Tests failed |
| --- | ---: |
| Connections recorded in one direction only | 19 |
| Duplicate connections counted more than once | 14 |
| Highest-degree light chosen as the centre | 7 |
| Only corners removed | 4 |
| Newly exposed lights removed immediately (one stack for all layers) | 11 |
| One first-in, first-out queue for all layers, stopping mid-layer | 5 |
| Lights in a layer removed one at a time | 2 |
| Surviving neighbours never decremented | 8 |
| Only one decrement per surviving light per round | 2 |
| Two decrements per removed neighbour | 2 |
| Final centre removed instead of stopping | 3 |
| Connectivity check skipped | 2 |

- **Correct centre, wrong process:** seven of these still find the right centre on every valid odd grid:
  - only corners removed
  - one queue stopping mid-layer
  - lights in a layer removed one at a time
  - both miscounted decrements
  - final centre removed
  - connectivity check skipped
- **How they are caught:** only by the single-round tests, the round count, and the graphs without a unique centre.
- **Official example:** choosing the highest-degree light also gives the right answer, because 6 is its only light with four connections. Larger grids catch it.

Result: all 32 tests pass.

### Synthetic performance measurements

[`benchmark_part1.py`](benchmark_part1.py) is kept separate from the solution and the unit tests, and never reads `input.txt`.
- **Grids:** each grid has random IDs and each connection is listed once, from a random end, with the lines shuffled.
- **Check:** every centre is compared with the one taken from the grid's coordinates.
- **Timing:** times are from a single run on the development machine. "Find centre" includes the connectivity check, which was also timed on its own.

| Grid | Lights V | Connections E | Parse (s) | Find centre (s) | Connectivity check alone (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 11 × 11 | 121 | 220 | 0.000 | 0.000 | 0.000 |
| 51 × 51 | 2,601 | 5,100 | 0.007 | 0.004 | 0.001 |
| 101 × 101 | 10,201 | 20,200 | 0.034 | 0.029 | 0.011 |
| 201 × 201 | 40,401 | 80,400 | 0.166 | 0.150 | 0.054 |
| 401 × 401 | 160,801 | 320,800 | 0.811 | 0.716 | 0.271 |

- **Scaling:** each step to the next grid size multiplies the number of lights by about four, and the times by about five. This is close to linear. The small excess is probably from memory and caching effects as the dictionaries grow.
- **Optimization:** as agreed, none has been made.

## Part 2

### Problem summary

The wiring is the same, but now the question is where a particular light sits. The grid has to be rebuilt from its connections, then turned or mirrored and shifted so that three reference lights land on their required coordinates. The answer is the target light's coordinates, printed as `x,y`. The reference lights, their coordinates and the target light are constants in [`part2.py`](part2.py), kept separate from the general solving functions so tests can supply their own.

### My original approach

I recognized that rebuilding the grid is like solving a jigsaw puzzle, and proposed to:

1. Identify a corner light by its two connections.
2. Follow its two adjacent edges to establish the boundaries.
3. Progressively reconstruct the remaining grid using the known connections.
4. Represent the reconstructed grid as a two-dimensional array.

For positioning, I recognized that the two coordinate components can be treated independently. In the official example, the difference between each light's array indices and its required coordinates is the same for every light, so a single offset positions the whole grid.

In our technical discussion, these ideas were refined into four stages:
- **Boundary traversal:** tracing the first row and column.
- **Common-neighbour intersections:** filling in the rest.
- **Orientation testing:** finding which way the grid faces.
- **Coordinate translation:** shifting it into place.

### Why Part 1 did not need positions but Part 2 does

- **Part 1:** it asked only which light is in the middle. Every turn, mirror or shift of the grid leaves the same light in the middle, and the middle can be found from the connections alone. Peeling layers was enough.
- **Part 2:** it asks where a light is, and that depends on which way the grid faces and where it starts. The connections alone cannot tell: the wiring is identical in all eight orientations and at every shift. Part 2 therefore needs an explicit layout, plus the reference lights to fix its orientation and position.

### Stage 1: rebuilding the grid

**Size.** The grid is n × n, where n is the integer square root of the number of lights. Any other count is rejected.

**A temporary orientation.** Any corner (a light with two connections) is placed at row 0, column 0. One of its neighbours is placed to its right and the other below it. Either choice gives the true grid in one of its eight orientations, which Stage 2 corrects.

**The first row and column.** From the corner, each side is traced by repeatedly moving to the next light that is:
- not the light the walk just came from, and
- not an interior light, meaning one with four connections.

The rule picks exactly one light. A non-corner boundary light has three neighbours: two along the side and one inside the grid. One side neighbour is where the walk came from and the inside one has four connections, so one light is left.

The walk stops at the next corner, and the side must then hold exactly n lights. The side traced through the right-hand neighbour becomes the first row, and the other becomes the first column.

**Filling the rest by common neighbours.** Every other position (r, c) is filled in row-major order, so three lights are always already placed:
- **Above:** grid[r − 1][c].
- **Left:** grid[r][c − 1].
- **Upper left:** grid[r − 1][c − 1].

The missing light is the common neighbour of the lights above and to the left, other than the upper-left light.

Geometrically, the lights above and to the left are diagonal to each other. In a square grid, two diagonal positions have exactly two positions next to both of them: the upper-left one and (r, c). A grid has no triangles, so any light connected to both must sit at one of those two places. The upper-left light is already placed, which leaves exactly one candidate.

**Worked example.** The official example, starting at corner 4 with light 9 to its right:

- **First row:** 4 → 9 → 2. Light 9's neighbours are 2, 4 and 6. Light 4 is where the walk came from and light 6 has four connections, so the walk moves to 2. Light 2 is a corner, and the side has 3 lights.
- **First column:** 4 → 1 → 3, in the same way.
- **Position (1, 1):** the neighbours of 9 are {2, 4, 6} and those of 1 are {3, 4, 6}. They share {4, 6}, and 4 is already placed at the upper left, so the light is 6.
- **Position (1, 2):** 2 and 6 share {5, 9}. Removing 9 gives 5.
- **Position (2, 1):** 6 and 3 share {1, 8}. Removing 1 gives 8.
- **Position (2, 2):** 5 and 8 share {6, 7}. Removing 6 gives 7.

```text
4 9 2
1 6 5
3 8 7
```

Starting at another corner gives the same grid turned or mirrored. For example, starting at corner 7 with light 8 to its right gives it turned by 180 degrees.

**Positions.** A dictionary then maps every light to its (row, column) in this temporary grid.

**Checks.**
- **No duplicates:** no light may be placed twice.
- **Final verification:** every light must appear exactly once, and each light's neighbours in the grid must be exactly its neighbours in the input.

The final verification proves that the input really is a square grid, which Part 1 assumed but did not check.

### Stage 2: the eight orientations

A square can be turned four ways and, if mirrored first, four more. Each orientation is written for positions in an n × n grid, using only integer swaps and subtractions from n − 1. There is no floating point and no trigonometry.

| Number | Orientation | (row, column) becomes |
| ---: | --- | --- |
| 0 | Unchanged | (r, c) |
| 1 | Quarter turn clockwise | (c, n − 1 − r) |
| 2 | Half turn | (n − 1 − r, n − 1 − c) |
| 3 | Three quarter turns clockwise | (n − 1 − c, r) |
| 4 | Mirrored left to right | (r, n − 1 − c) |
| 5 | Mirrored, then a quarter turn | (n − 1 − c, n − 1 − r) |
| 6 | Mirrored, then a half turn | (n − 1 − r, c) |
| 7 | Mirrored, then three quarter turns | (c, r) |

### Stage 3: anchoring and translation

For each orientation in turn:

1. The first reference light's position is transformed.
2. Its required coordinates minus its transformed position give the offset, one component at a time. This uses my observation that the two components are independent.
3. Every other reference light is transformed, shifted by the same offset, and must land exactly on its required coordinates.

**Exactly one orientation must fit.**
- **None fits:** the reference coordinates are inconsistent with the wiring, and an error is raised.
- **Several fit:** the orientation is ambiguous, and an error is raised.

**When references are ambiguous.**
- **Two reference lights** are not always enough. If the line through them is a mirror line of the grid (a row, a column or a diagonal), the mirror image in that line fits too.
- **Three lights not on one line** always fix the orientation.
- **Collinear lights can still fix it.** Three lights on a steeper line, such as two rows down for each column across, still fix it, because no orientation of the grid mirrors in such a line.

For this reason the code counts the orientations that fit, rather than testing whether the reference lights are collinear.

**Coordinate conventions.**
- **No fixed origin:** the offset can be negative, zero or positive, and no coordinate system is assumed to start at (0, 0).
- **Pairing:** the first component of a position is matched with x and the second with y. All eight orientations are tried, including those that swap the two components, so this pairing is not a restriction.

### Why only a few coordinates are transformed

Each orientation is just a rule for moving one position. Deciding which orientation fits needs only the reference lights, and the answer needs only the target. The search therefore makes eight transforms per reference light, plus one for the target, however large the grid is.

Building eight complete turned or mirrored copies of the grid would cost O(V) time and space per copy, and give the same answer.

### Final algorithm

1. Parse the input into Part 1's undirected adjacency dictionary.
2. Check that every reference light and the target light exist.
3. Rebuild the grid:
   - Check the light count is a perfect square and the lights are connected.
   - Place a corner and its two neighbours.
   - Trace the first row and column along the boundary.
   - Fill every other position with the unique common neighbour.
   - Verify the result against the input.
4. Map each light to its (row, column).
5. Try all eight orientations. Keep the one in which a single offset puts every reference light on its required coordinates.
6. Transform and shift the target light's position the same way, and print it as `x,y`.

### Errors

Each of these raises an error, which the command line prints to stderr with exit code 1:
- **References and target:** no reference lights, a missing reference light, or a missing target light.
- **Graph shape:** a light count that is not a perfect square, a disconnected graph, or no corner.
- **Rebuilding:**
  - a side that cannot be followed, or does not have n lights
  - a position whose two lights do not share exactly one other neighbour
  - a light placed twice
  - a grid that does not match the input
- **Orientation:** no orientation that fits, or more than one.

The connectivity check and the duplicate-placement check exist to give earlier and clearer messages. The final verification alone would also reject those graphs.

A 1 × 1 grid looks the same in all eight orientations, so it is always reported as ambiguous. It cannot come from a valid input, which needs at least one connection.

### Implementation

[`part2.py`](part2.py) imports `INPUT_PATH`, `parse_connections`, `calculate_degrees`, `is_connected` and `INTERIOR_DEGREE` from `part1.py`. `part1.py` was not changed.

| Function | Role |
| --- | --- |
| `grid_size` | The grid's side length, by integer square root |
| `trace_boundary` | Follows one side from a corner to the next corner |
| `common_neighbour` | Finds the light shared by the lights above and to the left, other than the upper-left one |
| `verify_grid` | Checks the grid holds every light once, wired exactly as in the input |
| `reconstruct_grid` | Rebuilds the grid in a temporary orientation. The starting corner and right-hand neighbour can be chosen for testing |
| `light_positions` | Maps each light to its (row, column) |
| `orient` | Moves one position into one of the eight orientations |
| `translate` | Shifts one position by an offset |
| `fit_orientation` | Returns the offset that fits every reference light in one orientation, or nothing |
| `find_orientation` | Returns the only orientation and offset that fit |
| `locate_light` | The whole solution, for any graph, reference lights and target |
| `main` | Uses the puzzle's reference lights and target, and prints `x,y` or an error |

### Correctness

- **Sides:** at each step the onward light is unique, as shown above, so the first row and column are traced exactly. Each side ends at a corner after n lights.
- **Filling:** by induction in row-major order, every light placed so far sits at its true position in the temporary orientation. The common-neighbour argument then places the correct light at (r, c).
- **The result is the grid:** the final verification guarantees that the grid returned is exactly the wiring in the input.
- **Orientation and shift:**
  - The temporary grid is the true layout in one of its eight orientations, and each orientation followed by a shift keeps every distance and connection.
  - Trying all eight orientations therefore tries every way of placing the grid with its connections intact.
  - The one that puts every reference light in place is the true placement. The target's coordinates follow from the same orientation and offset.
- **Uniqueness:** requiring exactly one fitting orientation guarantees the answer does not depend on the arbitrary starting corner. A test checks this: all eight starts give the same answer.

### Complexity

With V lights, E distinct connections, M listed connections in the input, and n × n = V:

| Step | Time | Extra space |
| --- | --- | --- |
| Building the graph (Part 1) | O(V + M) expected, excluding text conversion | O(V + E) adjacency |
| Size, degrees and finding a corner | O(V) | O(V) |
| Connectivity check | O(V + E) | O(V) |
| Tracing the first row and column | O(n), that is O(√V) | O(n) |
| Filling the grid | O(V) | O(V) |
| Final verification | O(V + E) | O(V) |
| Position dictionary | O(V) | O(V) |
| Orientation and translation | O(1) | O(1) |

- **Tracing:** each step looks at no more than four neighbours.
- **Filling:** each position intersects two sets of at most four lights, so it costs constant time.
- **Orientation and translation:** this is eight orientations times a fixed number of reference lights, plus one transform of the target.

For a square grid, E = 2n(n − 1), which is less than 2V. Rebuilding and positioning the grid therefore take time and space linear in the number of lights, apart from repeated listings in the input and the cost of converting text.

### Independent synthetic reference testing

The test suite's expectations never come from `part2.py`.

**Generating each grid:**
- **Layout:** a synthetic grid with random, nonconsecutive IDs is generated as a layout with known (row, column) positions.
- **Symmetry:** one of the eight symmetries is applied, using formulas written separately in the test file. Each symmetry is named, not numbered, so the tests do not depend on `part2`'s numbering.
- **Shift:** a shift is applied that is zero, positive, or negative.

**What the solution receives:**
- **Wiring:** written as input text, with each connection listed from a random end, sometimes from both ends and sometimes twice, and with lines and neighbours shuffled.
- **Reference lights:** three of them, not on one line.
- **Target:** a target ID.

**Checking:** the expected coordinates are computed directly from the layout, the symmetry and the shift.

**Coverage:** grids of 2 × 2, 3 × 3, 4 × 4, 5 × 5, 8 × 8, 13 × 13 and 31 × 31 are each tested in all eight symmetries. Targets include a corner, a boundary light, an interior light and a random light. A 101 × 101 grid is tested in two symmetries.

### Testing

[`test_part2.py`](test_part2.py) uses only the official example and synthetic grids, and never reads `input.txt`. Tests of the command-line entry point use temporary files. It reuses the grid-generation helpers from [`test_part1.py`](test_part1.py).

- **Official example:**
  - **Reconstruction:** the rebuilt grid is one of the eight orientations of the given arrangement, computed separately by rotating lists. Starting at corner 4 with 9 to its right gives exactly the arrangement.
  - **Answer:** light 7 is located at (12, 22) and printed as `12,22`.
  - **All lights:** every one of the nine lights is placed at (10 + row, 20 + column) of the given arrangement, which checks orientation and translation for the whole grid.
- **Rebuilding:**
  - **Sides:** both sides traced from a corner.
  - **Fill:** the worked common-neighbour example, and every inner position of a 5 × 5 grid.
  - **Starts:** all four starting corners with both neighbour assignments, which together give all eight orientations.
  - **Synthetic grids:** grids from 2 × 2 to 64 × 64 with duplicate and reciprocal listings in shuffled order. Every connection is preserved, every light appears exactly once, and the adjacency dictionary is never changed.
- **Malformed graphs:**
  - **Wrong shape:** empty, non-square counts, and 2 × 8 and 3 × 12 rectangles, which have square counts.
  - **Not a grid:** disconnected lights, and a grid that wraps around.
  - **Wrong wiring:** an extra connection, a moved connection that reaches a light twice, a wire between two interior lights that only the final verification catches, a missing connection, and a diagonal connection.
  - **Bad starts:** an invalid starting corner or neighbour.
- **Orientations:**
  - **Numbering:** each of the eight is checked by number against its formula, on every position of grids from 1 × 1 to 5 × 5.
  - **Preservation:** each keeps the grid and its connections.
  - **Shifts:** positive, zero and negative shifts.
- **Anchoring:**
  - **Every symmetry:** all eight symmetries with four different shifts. Every light of the grid is then checked, not only the target.
  - **Reference positions:** reference lights at corners, on the boundary, inside the grid, and on a steep line.
  - **Rejected anchors:** a reference that contradicts the other two, references too far apart, and ambiguous references (one light, a row, a column, a diagonal, two lights).
- **Errors and output:**
  - **Missing input:** missing reference and target lights, and no references.
  - **Command line:** negative coordinates printed correctly. The real puzzle's target, run on the example input, gives a clear error because light 2026 does not exist there.

Result: all 41 tests pass, and the 32 Part 1 tests still pass.

### Mutation testing

**Genuine defects.** Seventeen deliberately broken copies, made outside the repository and each run with a 20-second limit, all failed the tests:

| Defect | Tests failed |
| --- | ---: |
| Boundary walk follows an interior connection | 18 |
| Neighbours of either light used instead of their common neighbours | 16 |
| Upper-left light not excluded | 17 |
| Duplicate placements allowed | 1 |
| Only rotations tried, no reflections | 8 |
| Offset components swapped | 14 |
| Coordinates printed as `y,x` | 2 |
| Reflection sign error (c − (n − 1) instead of (n − 1) − c) | 14 |
| Quarter turn written as a plain swap | 15 |
| Offset sign reversed | 13 |
| Offset taken from the untransformed reference light | 11 |
| Only two reference lights checked | 7 |
| Only the first reference light used | 16 |
| Target read from the temporary reconstruction | 7 |
| First fitting orientation taken without checking for ambiguity | 2 |
| Final verification skipped | 1 |
| Connectivity check skipped | 1 |

- **Final verification skipped:** at first, this copy passed every test. It turned out that a 5 × 5 grid with an extra wire between two interior lights is accepted as a perfect grid without the final verification. That graph was added to the tests.
- **Duplicate check and connectivity check removed:** the final verification still rejects the same graphs, so these copies are caught only by tests of the error message. The two checks improve messages rather than correctness.

**Equivalent alternatives.** Five alternative versions give the same answer in every test, and fail only tests that pin down a documented detail:

| Alternative | Why the answers are the same | Tests failed |
| --- | --- | ---: |
| Take the unplaced common neighbour instead of excluding the upper-left light | In row-major order, the only unplaced common neighbour is the missing light | 1, an error message |
| Mirror after turning instead of before | Same eight orientations, numbered differently | 2, pinned numbering |
| Turn anticlockwise instead of clockwise | Same eight orientations, numbered differently | 2, pinned numbering |
| Mirror using n instead of n − 1 | Each position moves by a constant, which the offset absorbs | 3, pinned positions |
| Turn using n instead of n − 1 | Each position moves by a constant, which the offset absorbs | 3, pinned positions |

### Synthetic performance measurements

[`benchmark_part2.py`](benchmark_part2.py) is kept separate from the solution and the unit tests, and never reads `input.txt`.
- **Grids:** each grid has random IDs, with each connection listed once from a random end and the lines shuffled.
- **Placement:** the grid is mirrored in its main diagonal and shifted by a random offset.
- **Check:** every answer is compared with the coordinates taken from the layout.
- **Timing:** times are from a single run on the development machine.
  - "Reconstruct" includes the connectivity check and the final verification, which was also timed on its own.
  - "Total" runs the whole solution again, from parsing to answer.

| Grid | Lights V | Connections E | Parse (s) | Reconstruct (s) | Final verification alone (s) | Positions (s) | Orient and translate (ms) | Total (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 11 × 11 | 121 | 220 | 0.000 | 0.000 | 0.000 | 0.000 | 0.016 | 0.001 |
| 51 × 51 | 2,601 | 5,100 | 0.003 | 0.004 | 0.002 | 0.000 | 0.011 | 0.008 |
| 101 × 101 | 10,201 | 20,200 | 0.010 | 0.014 | 0.007 | 0.002 | 0.010 | 0.026 |
| 201 × 201 | 40,401 | 80,400 | 0.047 | 0.064 | 0.028 | 0.003 | 0.015 | 0.111 |
| 401 × 401 | 160,801 | 320,800 | 0.235 | 0.315 | 0.138 | 0.017 | 0.019 | 0.593 |

- **Orientation and translation:** these take about 0.01 to 0.02 milliseconds at every size, as expected for a constant amount of work.
- **Other steps:** these grow close to linearly, taking about 4.3 to 5.3 times as long for 4 times as many lights.
- **Variation between sessions:** a repeat run gave nearly the same figures. Timings do vary between sessions, though. Parsing Part 1's 401 × 401 benchmark grid took 0.81 s when the Part 1 measurements above were taken, and 0.22 s when these were.
- **Optimization:** as agreed, none has been made.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (both parts use it, and it is ignored by Git), then run these from the repository root:

```sh
# Solutions
python3 "Day 6 - Obscured Airfield/part1.py"
python3 "Day 6 - Obscured Airfield/part2.py"   # prints x,y

# Tests (no puzzle input needed)
python3 "Day 6 - Obscured Airfield/test_part1.py" -v
python3 "Day 6 - Obscured Airfield/test_part2.py" -v

# Synthetic benchmarks (optional, a few seconds each)
python3 "Day 6 - Obscured Airfield/benchmark_part1.py"
python3 "Day 6 - Obscured Airfield/benchmark_part2.py"
```

## AI assistance

I formulated the original degree-based approach, the observation that a single line may not list all of a light's connections, and the idea of removing successive boundary layers. The adjacency-dictionary representation, the decision not to rebuild coordinates, and the simultaneous, queue-based layer peeling were agreed in a technical discussion. For Part 2, I formulated the jigsaw-puzzle analogy, the corner-first reconstruction along the boundaries into a two-dimensional array, and the observation that the two coordinate components can be positioned independently with a constant offset. Their refinement into boundary traversal, common-neighbour intersections, orientation testing and coordinate translation was agreed in a technical discussion. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
