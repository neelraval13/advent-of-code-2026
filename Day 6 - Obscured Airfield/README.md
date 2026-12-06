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

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (it is ignored by Git), then run these from the repository root:

```sh
# Solution
python3 "Day 6 - Obscured Airfield/part1.py"

# Tests (no puzzle input needed)
python3 "Day 6 - Obscured Airfield/test_part1.py" -v

# Synthetic benchmark (optional, takes a few seconds)
python3 "Day 6 - Obscured Airfield/benchmark_part1.py"
```

## AI assistance

I formulated the original degree-based approach, the observation that a single line may not list all of a light's connections, and the idea of removing successive boundary layers. The adjacency-dictionary representation, the decision not to rebuild coordinates, and the simultaneous, queue-based layer peeling were agreed in a technical discussion. The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
