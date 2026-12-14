# Day 12: Unfathomable Workshop

Puzzle: <https://adventofcode.com/2026/day/12>

## Part 1

### Problem summary

The workshop is a maze made of rooms inside rooms. Each type of room has a one-character name and two square grids:
- **the recursive blueprint**, in which every character is the name of another room;
- **the mundane blueprint**, a floor plan of walls (`#`) and floors (`.`), with one doorway in each of the four outer walls.

The map starts as the recursive blueprint of room `T`. Eight times, every name on the map is replaced by the recursive blueprint of that room. Then every remaining name is replaced by its floor plan. The answer is the fewest steps from any floor in the leftmost column of the resulting maze to any floor in the rightmost one, moving up, down, left and right.

### My original reasoning

1. I first found the recursive expansion difficult to understand.
2. It became clear once I separated two steps: names are expanded into more names, and only at the very end does each name become physical walls and floors.
3. After that, it was recognizably a shortest-path problem in a maze.
4. Because the map is recursive, I considered a Hilbert Curve Scan, which visits space recursively.
5. My next idea came from game development, where a game does not load its whole world but only the chunks around the player. The maze could be generated the same way, around the current position.

### Refinements agreed in discussion

- **A Hilbert curve gives an order, not a path.** It says in which order to visit cells, but it does not find shortest paths around obstacles.
- **Lazy generation solves only half of the problem.** It avoids storing the maze, but the search still has to walk through it, and even the shortest path of the official example is more than 19 million steps long.
- **Summarize chunks instead of loading them.** A room type appears again and again, so its paths need to be worked out only once. What other rooms need to know about it is which of its doorways are connected, and in how many steps. That is a small weighted graph.
- **Build the summaries from the bottom up.** The graph of an expanded room is put together from the graphs of the rooms in its blueprint, and then simplified again.
- **Simplify exactly.** Vertices between two neighbours are replaced by a longer edge, and dead ends and useless components are removed. Doorways keep their exact positions, because a large room has many of them.
- **Search the final graph with Dijkstra's algorithm.** Its edges have different lengths, so breadth-first search is not enough. All the starting cells are put in the queue at once.

### Why the maze cannot be built

The official example ends up 9,765,625 cells wide, which is 95,367,431,640,625 cells. At one byte per cell, that is about 95 TB, before counting anything the search needs.

The solver never builds the maze or its full map of names. Only the tests and the benchmark do so, for mazes below a fixed size that is checked first.

### Depths and expansions

The solver counts **depths**, which are easy to confuse with the puzzle's **expansions**:
- at depth 0, a room is its floor plan;
- at depth d, a room is its recursive blueprint, with every name replaced by that room at depth d − 1.

The puzzle starts with `T` already deployed once, so after n expansions `T` has depth n + 1. The answer needs `T` at **depth 9**.

With a blueprint of R × R names and a floor plan of M × M cells, a room at depth d is M × Rᵈ cells wide. R and M may be different, but each must be the same for all rooms. Otherwise the rooms would not fit together, so the parser checks this.

**Example** with two rooms and R = 2, showing only the names:

```
blueprints      T after 0 expansions    after 1 expansion
T: Tb           Tb                      TbbT
   bb           bb                      bbTT
b: bT                                   bTbT
   TT                                   TTTT
```

The top left `Tb / bb` of the second map is the blueprint of `T`, and the three other quarters are the blueprint of `b`. Each letter then becomes a floor plan, so with rooms of 5 × 5 cells the two mazes are 10 and 20 cells wide, at depths 1 and 2.

### A floor plan as a graph

Every floor is a vertex, identified by its row and column, and floors next to each other are joined by an edge of length 1. This is room `t` of the official example and its graph after simplification:

```
##.##
##..#       (0, 2) ──4── (2, 4)       top to right
..#..       (2, 0) ──4── (4, 2)       left to bottom
#..##
##.##
```

The two halves are not connected, so a route that enters from the top can only leave to the right. Room `9` has no connection between any two doorways, and its graph becomes empty.

### Simplifying a graph

**Vertices inside the room** (not at an outer wall) are removed if they have fewer than three neighbours:

| Neighbours | What happens | Why |
| ---: | --- | --- |
| 0 or 1 | The vertex is dropped | It is a dead end: a route that enters it can only go back |
| 2 | It is replaced by an edge as long as the way through it | A route that enters from one side leaves on the other |
| 3 or more | It is kept | It is a real junction |

```
A ──3── B ──4── C      becomes      A ──7── C
```

If A and C are already joined, the shorter edge is kept. Removing a vertex can leave its neighbours with fewer neighbours, so they are put back in the queue. Degrees never increase. A vertex in the queue therefore stays removable, and the only outdated entries are vertices that have already been removed, which are skipped.

**Cells at the outer walls** are never removed for having few neighbours, because another room may be connected to them.

**Whole components** can be discarded, depending on how many single steps lead out of them. A cell at a wall has one such step, a cell in a corner has two, and a cell inside has none.

| Component | Steps out | What happens |
| --- | ---: | --- |
| No cell at a wall | 0 | Discarded: nothing can reach it |
| One doorway that is not in a corner | 1 | Discarded: a route would have to leave the way it came |
| One cell in a corner | 2 | Kept: a route can enter from one neighbouring room and leave to another |
| Two or more cells at the walls, even at the same wall | 2 or more | Kept |

A component that cannot be crossed from left to right is *not* useless. A larger room may need it for a detour, for example to turn around.

**Corners in real puzzle inputs.** If rooms are at least 2 cells wide and every wall has exactly one doorway, a doorway in a corner is always an isolated cell: the cells next to it belong to walls that already have their doorway. It only ever touches corner cells of the neighbouring rooms, so no crossing uses it. The graph functions do not rely on this, and also support walls with several doorways. Those are tested separately, because the parser rejects them.

### Combining rooms

Let S be the width of the rooms of the depth below.
1. **Copy.** The room at row i and column j of the blueprint has its top left corner at (i × S, j × S), so its vertex (r, c) becomes (i × S + r, j × S + c). The copy shares nothing with the original graph, which is needed again.
2. **Join.** Where a cell in the last column of one room is next to a cell in the first column of the room to its right, they are joined by an edge of length 1. The same is done from top to bottom. Doorways that do not face each other are not joined.
3. **Simplify.** Most doorways are now inside the larger room, so they can be contracted or removed.

**Example.** The first row of `T` in the official example is `92tt9`. The third and fourth rooms are both `t`, and S = 5. The right doorway (2, 4) of the third becomes (2, 14), and the left doorway (2, 0) of the fourth becomes (2, 15), so the two are joined.

For the whole of `T` at depth 1, this gives a graph of 74 vertices and 61 edges. After simplification, two vertices and one edge are left:

```
(12, 0) ──40── (12, 24)
```

That is the answer for zero expansions.

### The agreed algorithm

```
graphs = the simplified floor plan of every room
repeat 9 times:
    graphs = for every room: combine the graphs of the rooms in its blueprint, and simplify
run Dijkstra's algorithm on the graph of T, from the first column to the last
```

Rooms may refer to themselves or to each other. That is no problem, because a graph only needs the graphs of the depth below.

### Implementation

| Function | Purpose |
| --- | --- |
| `parse_rooms(text)`, `check_room` | Read and check the definitions |
| `build_mundane_graph(floor_plan)` | The graph of a floor plan |
| `simplify(graph, width)` | Both kinds of simplification, with `simplify_inside` and `prune_components` |
| `facing_doorways(blueprint, children, child_width)` | The pairs of cells that join two rooms |
| `composed_size(...)`, `compose_room_graph(...)` | The exact size of a combined graph, and the graph itself |
| `build_room_graph(rooms, name, depth)` | Any room at any depth, from the bottom up |
| `build_workshop_graph(rooms, expansions=8)` | Room `T` after a number of expansions: the only place that converts expansions into depths |
| `shortest_crossing(graph, width)` | Dijkstra's algorithm; `None` if there is no route |
| `solve(text, expansions=8)` | All of it |

- **Graphs** are dictionaries: for every cell, its neighbours and the number of steps to each. Two ways between the same cells are stored as the shorter one, and an edge from a cell to itself cannot arise.
- **Each graph is built once per depth.** Only the graphs of two depths are kept.
- **Only the rooms that are needed** are built at each depth. In particular, only `T` is needed at the last one. This is a small addition to the agreed algorithm, so that a room that plays no part cannot reach a limit.
- **The parser is strict.** It reports malformed headers, missing or non-square grids, different sizes, unknown characters, duplicate or undefined rooms, and walls without exactly one doorway. Blank lines, spaces around lines, and Unix, Windows or old Mac line endings are accepted. Names are case-sensitive.
- **Without a route,** the command line prints an error and no number.

### Official example

The puzzle gives two of these distances. The others were found in an earlier experiment and have now been confirmed in two more ways.

| Expansions | Width | Shortest path | Source | Whole maze built | Walked cell by cell |
| ---: | ---: | ---: | --- | --- | --- |
| 0 | 25 | **40** | Puzzle | agrees | agrees |
| 1 | 125 | 222 | Experiment | agrees | agrees |
| 2 | 625 | 1,168 | Experiment | agrees | agrees |
| 3 | 3,125 | 6,006 | Experiment | agrees | agrees |
| 4 | 15,625 | 30,520 | Experiment | too large | agrees |
| 5 | 78,125 | 154,062 | Experiment | too large | agrees |
| 6 | 390,625 | 774,688 | Experiment | too large | agrees |
| 7 | 1,953,125 | 3,886,566 | Experiment | too large | agrees |
| 8 | 9,765,625 | **19,472,200** | Puzzle | too large | agrees |

Both checks are described under "Independent references".

**The graphs stay tiny.** These are the vertices and edges left for each room after simplification:

| Depth | `T` | `t` | `9` | `2` |
| --- | ---: | ---: | ---: | ---: |
| 0 (floor plans) | 6 / 5 | 4 / 2 | 0 / 0 | 4 / 2 |
| Every depth from 1 to 9 | 2 / 1 | 4 / 2 | 0 / 0 | 4 / 2 |

Each room behaves the same at every size: `t` always leads from top to right and from left to bottom, `2` from top to left and from right to bottom, and `9` nowhere. Of the 4 × 5ᵈ doorways that a room has at depth d, at most the four in the middle of the walls matter. Nothing in the solver relies on this.

### Correctness

Let Mₓ(d) be the real maze of room X at depth d, and d_M(u, v) the distance between two of its cells. A *step out* is a step from a cell at a wall to the outside, in one particular direction. The claim is that the simplified graph G of X at depth d has these three properties:

1. Every edge of G is a walk in Mₓ(d) with as many steps as the length of the edge.
2. A cell at a wall is in G exactly if its component in Mₓ(d) has at least two steps out.
3. For any two cells at the walls that are in G, the distance in G equals the distance in Mₓ(d).

**A. Floor plans.** Before simplification, the vertices are exactly the floors and the edges exactly the legal steps, so all distances are equal.

**B. Removing vertices inside the room.** All lengths are positive, so a shortest path visits no vertex twice.
- A vertex with at most one neighbour cannot lie on a shortest path between two *other* vertices, because the path would have to leave it the way it came. Removing it changes no other distance.
- If B has exactly the neighbours A and C, a shortest path through B contains A–B–C or the reverse. The new edge replaces that part with the same length. Conversely, the new edge can always be replaced by A–B–C, so no distance becomes shorter than before. If there was already an edge between A and C, a shortest path never needs the longer of the two, so keeping the minimum is enough.

Both steps keep property 1. Repeating them keeps all distances between the remaining vertices, whatever the order. Cells at the walls are never removed here.

**C. Combining rooms.** Suppose that the three properties hold for all rooms at depth d. Take a room at depth d + 1, with the maze M and the combined graph H. Let u and v be two cells at its walls, connected in M and different from each other.

- *No distance in H is too short.* Every edge of H is an edge of a child, which is a walk by property 1, or a real step between two rooms.
- *No distance in H is too long.* Take a shortest path from u to v in M and cut it wherever it passes from one child to another. It may pass through the same child several times; each visit is a separate piece. Every piece enters its child by one step out, taken inwards, and leaves by another. The two are different, because otherwise the path would visit the same outside cell twice. At the two ends, u and v have a step out of the larger room, which is also a step out of their child. So the component of every piece has at least two steps out, its end cells are in the child's graph by property 2, and that graph has a path between them that is no longer, by property 3. The steps between the pieces are edges of H. Together, this is a path in H that is no longer than the original.

**D. Discarding components.** By C, cells at the walls of the new room are connected in H exactly if they are connected in M. If a component of M has at least two steps out, its cells at the walls are all in H: if u's child had discarded its component, u's own step out would have been the only one, so the component could not be joined to anything and would have only one step out in M too. So each component has the same steps out in H and in M, and discarding those with at most one gives property 2. Other components are not touched, so property 3 remains.

This also covers the cases in the table above. With no step out, or with one, the component is discarded. One corner cell has two, so it is kept, and so are several doorways in the same wall.

**E. All depths.** A, B and D give the three properties for depth 0: there, H is the floor plan itself. C, B and D carry them from depth d to d + 1. By induction, they hold at every depth.

**F. The answer.** Let u be a floor in the first column and v one in the last, connected in the maze. Their component has at least two steps out: from u to the left and from v to the right. These are different even if u and v are the same cell, in a maze that is one cell wide. So u and v are both in the final graph, with their exact distance. Dijkstra's algorithm, started from all floors in the first column at distance 0, finalizes vertices in order of their distance from the nearest start. The first one in the last column therefore has the smallest distance of all pairs. If the queue runs empty first, no pair is connected, and there is no route.

### Complexity

Q is the number of room types, R the width of a recursive blueprint, M the width of a floor plan, and D = expansions + 1 the final depth. The maze is M × Rᴰ cells wide and has M² × R²ᴰ cells. The solver's work does not depend on that number directly, but on the sizes of its graphs.

For one room at one depth, let V and E be the vertices and edges of the combined graph. That is the sum over the R² child graphs, plus the edges between them.

| Step | Time |
| --- | --- |
| Calculating the size | O(R²), plus the vertices of the different child graphs, plus the facing doorways |
| Copying and translating | O(V + E) |
| Finding facing doorways | Already included in the size |
| Removing vertices inside | O(V + E): each removal takes constant time and puts at most two vertices back in the queue |
| Discarding components | O(V + E) |
| **One room** | **O(R² + V + E)** |
| Dijkstra's algorithm on the final graph | O((V + E) log V) |

- **Total time:** the sum over at most Q rooms at each of D + 1 depths, plus M² per floor plan.
- **Memory:** the finished graphs of two depths, and one combined graph before simplification.
- **Assumptions:** dictionary operations take constant time on average, and integers have bounded length. Coordinates and distances actually grow by about log₂ R bits per depth. In the official example, they stay far below 64 bits.

**The depth alone does not determine the running time.**
- If every simplified graph stays below a fixed size B, the work is O(D × Q × R² × B). It then grows with the *logarithm* of the maze's width, as in the official example.
- If each room connects a fixed share of its doorways, a graph has about as many vertices as the room has doorways, and grows R times per depth.
- If junctions survive everywhere, graphs grow R² times per depth, as fast as the maze itself. The worst case is exponential in D.

### Testing

There are 67 tests, which run in about four seconds and use only the official example and synthetic rooms.

| Class | Tests | What it covers |
| --- | ---: | --- |
| `OfficialExampleTests` | 6 | All nine distances, both references, the graph sizes at every depth, and peak memory below 1 MB |
| `ParsingTests` | 7 | Order, case, line endings, 31 malformed inputs, sizes, and rooms that are not needed |
| `MundaneGraphTests` | 4 | Steps, independent and missing connections, junctions, cycles, dead ends, and doorways at other positions |
| `SimplificationTests` | 12 | Chains, dead ends, parallel routes, cycles, junctions, cells at walls and corners, components, and random weighted graphs |
| `CompositionTests` | 7 | Coordinates, facing and misaligned doorways, several doorways in one wall, corners, unchanged children, and sizes known in advance |
| `DepthTests` | 5 | Depths against expansions, rooms that refer to each other, each graph built once, and the reported sizes |
| `CrossingTests` | 9 | Weighted routes, every start and destination, no route, distances around 10⁴⁰⁰, and the special routes below |
| `ReferenceComparisonTests` | 6 | The comparisons below |
| `LimitTests` | 4 | Exact limits, stopping before anything is built, and all room types counted together |
| `MainTests` | 7 | Output, paths, errors, exit codes, diagnostics and limits |

Three small mazes have a known answer that depends on a particular rule:
- the only route passes through the same room twice, on two separate ways;
- the only route turns around in a room that cannot be crossed from left to right, because it only connects two doorways in its left wall;
- the only route passes through a single corner cell.

The command-line tests write their input to a temporary directory and replace the default path, so they cannot read a real `input.txt`.

### Independent references

Neither reference uses the solver's graphs, its simplification or its way of combining rooms.

**Building the maze.** The names are expanded step by step, the floor plans are deployed, and a breadth-first search runs over the cells. The number of cells is checked first: the tests build at most 400,000, and the benchmark at most 10,000,000.

**Walking through it.** For larger mazes, the second reference does what the chunk-loading idea suggested. It works out each cell from its coordinates when it is needed, and moves one step at a time from all starting cells at once, keeping only the cells at the last two distances. It never builds the maze, but it does take every step:

| Expansions | Cells visited | Time | Where |
| ---: | ---: | ---: | --- |
| 4 | 143,028 | 0.2 s | Test suite and benchmark |
| 5 | 839,738 | 1.3 s | Benchmark |
| 6 | 4,847,368 | 6.4 s | Run once |
| 7 | 27,557,758 | 40.9 s | Run once |
| 8 | 154,626,428 | 274.5 s | Run once, with a peak of 1.7 GB |

The three larger runs used a version with larger caches. They confirm all the distances above on the real cells, and they also show why lazy generation is not enough: the work grows almost sixfold with every expansion.

**Comparisons:**

| Comparison | Mazes | Cells built | With a route | Without | Disagreements |
| --- | ---: | ---: | ---: | ---: | ---: |
| Random rooms, in the test suite | 2,000 | 1,145,237 | 747 | 1,253 | 0 |
| Random rooms with any doorways, in the test suite | 1,000 | 129,978 | 652 | 348 | 0 |
| Every floor plan of up to 4 × 4 cells, in the test suite | 1,683 | 742,476 | 102 | 1,581 | 0 |
| Every arrangement of two 3 × 3 rooms, in the test suite | 3,136 | 112,896 | 206 | 2,930 | 0 |
| Random rooms with other seeds, run once | 20,000 | 11,492,888 | 7,189 | 12,811 | 0 |
| Random rooms with any doorways and other seeds, run once | 20,000 | 2,803,248 | 12,798 | 7,202 | 0 |
| Two 3 × 3 rooms with every blueprint of both, run once | 50,176 | 7,225,344 | 3,260 | 46,916 | 0 |

- **Random rooms** have one to four types, up to 6 × 6 cells, blueprints of up to 3 × 3 names and up to two expansions. Walls are placed at random, and 40% of the mazes consist of rooms with chosen connections. Most doorways face each other, because otherwise there would hardly ever be a route.
- **What they contain:** of the 2,000 in the test suite, 830 end with a junction in the final graph, 638 with a cycle, 1,093 with several doorways in one wall, and 302 with a component at a single wall. In 75, the shortest path is longer than a straight line, and 425 have a route after at least one expansion.
- **Any doorways:** these rooms have random cells at their walls too, so they also cover several doorways per wall and corners that matter. The parser would reject them, so they are given to the graph functions directly.
- **The sets that were run once** were compared before the limits were changed to count all graphs together. That change only affects when the solver stops, not how it builds or simplifies a graph. The sets in the test suite are compared again every time.
- **The exhaustive sets** cover all 561 valid floor plans of up to 4 × 4 cells, repeated two by two for zero to two expansions, and every pair of the 14 valid 3 × 3 floor plans. Nothing was left out.

### Distances between all doorways

The right answer could still come from a wrong graph, if the mistake happens to be somewhere else. So the distances are also compared one by one, for every pair of cells at the walls:

| Comparison | Graphs | Distances compared | Disagreements |
| --- | ---: | ---: | ---: |
| Every room of 400 random sets at depths 0 to 2, against the real maze, in the test suite | 2,781 | 290,104 | 0 |
| The same with other seeds, run once | 55,042 | 5,824,277 | 0 |
| Random weighted graphs before and after simplification, in the test suite | 500 | more than 5,000 | 0 |

Cells at a wall that are no longer in the graph are checked as well: each must belong to a component with at most one step out, and every other one must still be there. In the test suite, 20,432 of 26,103 were kept.

### Mutation testing

134 deliberate changes were applied, one at a time, to scratch copies of the solver. Each was run against all 67 tests with limits on time and memory, and none reached a limit.

| Kind of change | Changes | Caught |
| --- | ---: | ---: |
| Functional defects: wrong answers or wrong graphs | 64 | 64 |
| Validation defects: the wrong input is accepted or rejected | 18 | 18 |
| Limit defects: limits that do not hold, or answers after stopping | 16 | 16 |
| Diagnostic defects: messages, streams, exit codes and reported sizes | 17 | 17 |
| Same answers, but more work | 8 | 8 |
| Same answers, but a different number of vertices held at once | 1 | 1 |
| Equivalent implementations | 10 | 0, as intended |

The functional defects, with the number of tests that fail for each:

| Area | Changes |
| --- | --- |
| Depths and rooms | One depth too low, so that the floor plan of `T` is used at zero expansions (23); one too high (22); seven (6) or nine (6) expansions by default; first room in the file instead of `T` (7); blueprint deployed as a floor plan (26) or the reverse (31); names not case-sensitive (13); wrong (17) or constant (28) width |
| Reuse | Rooms of the same depth used instead of the depth below (14); floor plans used at every depth (21); a child's graph shared instead of copied (7) |
| Inside a room | Diagonal steps (21); no steps up or down (19); walkable walls (31); steps of length 2 (24) |
| Combining | Wrong offsets (33); rows and columns exchanged for rooms (25) or the blueprint (25); no joints from left to right (29) or from top to bottom (19); doorways joined that do not face each other, left to right (10) or top to bottom (10); only one joint between two rooms (7); corners joined diagonally (4); joints of length 0 (25) or 2 (25), or in one direction only (34); lengths not copied (20) |
| Contracting | Length from the longer half only (29), one too short (29) or one too long (29); of two parallel routes, the longer (6), the old (4) or the new (5) one always kept; junctions removed (20); vertices with two neighbours dropped (33) |
| Cells at walls | Removed like any other (40), or with no (10), one (37) or two (8) neighbours; right (37) or bottom (21) wall ignored; last row and column off by one (38) |
| Components | Discarded with two steps out (33), with a single corner cell (10), at a single wall (6), or without a crossing of their own (22); only the largest kept (13) |
| Search | Only the first start (5) or destination (8); top to bottom (23); an extra step at the start (24) or end (24); fewest edges (7); edges counted instead of steps (23); returning when a destination is found rather than finalized (6); floating-point distances (1) |
| Result | No route reported as 0 (11), infinity (11) or `None` (1); number of expansions (10) or file argument (6) ignored |

- **Limits.** The changes include ignoring the limits, building first and checking afterwards, counting only some of the graphs, leaving out rooms that are too large, and printing an answer after stopping.
- **Same answers, but more work.** These are not correctness defects: simplifying nothing, leaving out one of the simplifications, not looking at the neighbours again, and building rooms that are not needed or building them twice. They fail tests of the graphs or of the limits.
- **One change survived at first:** accepting text after a header. Two more malformed headers are now tested.
- **Equivalent implementations.** All ten pass: three other orders of removing vertices, repeated scans instead of a queue, discarding components earlier as well, searching from right to left, Dijkstra's algorithm with a set of finished vertices, Bellman-Ford, looking up facing doorways in the finished graph, and another way to recognize walls.
- **The limits were tested once more** after this experiment, with 11 further changes to them. One survived: not checking the limits at the last depth. The solver does check them there, but no test noticed the difference, so an existing test now covers it. All 11 are caught, and so are the 22 earlier changes that concern the limits. The rest of the experiment was not repeated, so the numbers of failing tests above are from before that test was extended.
- **Building the rooms of a depth in another order** gives the same answers, but fails the three tests that check exactly how much is held at once. How much has been finished when the largest graph is built depends on the order.
- **Two different structures** were compared by their answers only, because the tests look at the graphs: remembering graphs top-down instead of building them bottom-up, and storing each cell as one integer. Both agree with the solver on the official example and on 5,000 random mazes.

### Synthetic performance measurements

`benchmark_part1.py` uses the official example and generated rooms, and checks every distance before timing it. Times are the fastest of at least five runs (three for runs longer than a second), and memory is traced in separate runs. Sizes are given as vertices / edges. These results are from Python 3.13.2 on an Apple M2 Max.

**How far to trust the times.** Other programs were running on the computer during the benchmark, which may have affected the times. The final code was measured in three complete runs, and all tables here come from the second one. A fourth run was interrupted and is not used.
- **Sizes, counts, distances and outcomes** were the same in all three runs. They do not depend on the speed of the computer, and the conclusions below rest mainly on them. Peak memory was the same for the solver on the official example, and differed by up to a quarter for the cell-by-cell walk.
- **The same measurement took up to 2.4 times as long** in one run as in another. Building the official example with eight expansions took between 4.0 and 7.1 ms across all tables and runs. The tables below show it as 4.0 ms in one place and 5.9 to 6.5 ms in others, although the work is the same.
- **Only large differences mean anything,** even within a table. In the comparison with the two references, for example, the solver's time jumps at five expansions, but not in the first table. The measurements were not repeated until they agreed.

**Official example.** Building includes simplification, but not parsing, which takes 0.025 ms.

| Expansions | Width | Cells | Graphs built | Largest composed | Largest simplified | Final graph | Distance | Building (ms) | Search (ms) | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 25 | 625 | 5 | 74 / 61 | 6 / 5 | 2 / 1 | 40 | 0.180 | 0.001 | 24.3 kB |
| 1 | 125 | 15,625 | 9 | 76 / 64 | 6 / 5 | 2 / 1 | 222 | 0.630 | 0.001 | 31.3 kB |
| 2 | 625 | 390,625 | 13 | 76 / 64 | 6 / 5 | 2 / 1 | 1,168 | 1.101 | 0.001 | 38.8 kB |
| 3 | 3,125 | 9,765,625 | 17 | 76 / 64 | 6 / 5 | 2 / 1 | 6,006 | 1.608 | 0.001 | 44.3 kB |
| 4 | 15,625 | 244,140,625 | 21 | 76 / 64 | 6 / 5 | 2 / 1 | 30,520 | 2.097 | 0.001 | 48.2 kB |
| 5 | 78,125 | 6,103,515,625 | 25 | 76 / 64 | 6 / 5 | 2 / 1 | 154,062 | 2.590 | 0.001 | 48.6 kB |
| 6 | 390,625 | 152,587,890,625 | 29 | 76 / 64 | 6 / 5 | 2 / 1 | 774,688 | 3.078 | 0.001 | 49.1 kB |
| 7 | 1,953,125 | 3,814,697,265,625 | 33 | 76 / 64 | 6 / 5 | 2 / 1 | 3,886,566 | 3.562 | 0.001 | 49.6 kB |
| 8 | 9,765,625 | 95,367,431,640,625 | 37 | 76 / 64 | 6 / 5 | 2 / 1 | 19,472,200 | 4.045 | 0.001 | 50.0 kB |

- Every further expansion costs about the same, half a millisecond in this table, although the maze gets 25 times larger. The search takes about a microsecond, because the final graph is a single edge.
- The largest graph that is ever put together has 76 vertices.

**What each step removes**, for the official rooms as floor plans and after combining the untouched floor plans at depth 1:

| Room | Depth | Before | Dead ends removed | Degree two contracted | Components pruned | Wall cells kept |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `T` | 0 | 11 / 10 | 11 / 10 | 6 / 5 | 6 / 5 | 4 of 4 |
| `t` | 0 | 10 / 8 | 10 / 8 | 4 / 2 | 4 / 2 | 4 of 4 |
| `9` | 0 | 8 / 4 | 4 / 0 | 4 / 0 | 0 / 0 | 0 of 4 |
| `2` | 0 | 10 / 8 | 10 / 8 | 4 / 2 | 4 / 2 | 4 of 4 |
| `T` | 1 | 237 / 214 | 59 / 40 | 20 / 1 | 2 / 1 | 2 of 20 |
| `t` | 1 | 236 / 212 | 66 / 48 | 20 / 2 | 4 / 2 | 4 of 20 |
| `9` | 1 | 236 / 212 | 20 / 0 | 20 / 0 | 0 / 0 | 0 of 20 |
| `2` | 1 | 238 / 216 | 66 / 48 | 20 / 2 | 4 / 2 | 4 of 20 |

The distances between the remaining doorways were checked after every step. All three steps are needed: at depth 1, removing dead ends takes away most of the vertices, contraction turns paths into single edges, and discarding components removes up to 20 doorways that lead nowhere.

**Against the two references:**

| Expansions | Cells in the maze | Built (ms) | Built, memory | Cells walked | Walked (ms) | Walked, memory | Solver (ms) | Solver, memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 625 | 0.096 | 10.2 kB | 108 | 0.144 | 9.3 kB | 0.181 | 24.3 kB |
| 1 | 15,625 | 0.652 | 51.2 kB | 658 | 0.906 | 29.8 kB | 0.634 | 31.3 kB |
| 2 | 390,625 | 7.205 | 793.4 kB | 3,968 | 5.797 | 143.4 kB | 1.106 | 38.8 kB |
| 3 | 9,765,625 | 116.3 | 13.7 MB | 23,958 | 36.2 | 991.3 kB | 1.618 | 44.3 kB |
| 4 | 244,140,625 | skipped | skipped | 143,028 | 218.1 | 6.4 MB | 2.108 | 48.2 kB |
| 5 | 6,103,515,625 | skipped | skipped | 839,738 | 1,341.4 | 32.6 MB | 5.364 | 48.6 kB |
| 8 | 95,367,431,640,625 | skipped | skipped | skipped | skipped | skipped | 6.485 | 50.0 kB |

- With one expansion, the solver takes about as long as building the maze. From two expansions on, it was faster than both references in all three runs.
- The breadth-first search only visits the cells that can be reached, so most of the time for the built maze goes into building it. The next one would have 244 million cells, above the bound of 10 million.
- Walking keeps memory low, but its time grows with the length of the path.

**Building each graph once.** Without reuse, the graph of every single room in the maze would be built again:

| Expansions | Rooms in the maze | Graphs built | Ratio | Built once (ms) | Built every time (ms) | Every time / once |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 26 | 5 | 5.2× | 0.265 | 0.653 | 2.5× |
| 1 | 651 | 9 | 72.3× | 0.926 | 15.5 | 16.8× |
| 2 | 16,276 | 13 | 1,252× | 1.512 | 390.9 | 258× |
| 3 | 406,901 | 17 | 23,935× | 2.368 | 10,847.0 | 4,581× |
| 4 | 10,172,526 | 21 | 484,406× | 3.083 | skipped | skipped |
| 8 | 3,973,642,985,026 | 37 | 107,395,756,352× | 6.464 | skipped | skipped |

At eight expansions, 37 graphs stand for almost four trillion rooms. The version without reuse was skipped above 500,000 graphs.

**Where simplification works well.** Each floor plan here is a random maze without loops, so almost all of it is dead ends. Copies of it form one long corridor:

| Floor plan | Expansions | Cells in the maze | Mundane graph | Largest composed | Final graph | Distance | Building (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 × 5 | 8 | 9,685,512,225 | 7 / 4 | 6 / 5 | 2 / 1 | 98,414 | 0.507 |
| 15 × 15 | 8 | 87,169,610,025 | 97 / 94 | 6 / 5 | 2 / 1 | 452,708 | 0.720 |
| 45 × 45 | 8 | 784,526,490,225 | 967 / 964 | 6 / 5 | 2 / 1 | 10,569,770 | 2.982 |
| 135 × 135 | 8 | 7,060,738,412,025 | 8,977 / 8,974 | 6 / 5 | 2 / 1 | 46,353,464 | 23.0 |

The size of the floor plan only matters at depth 0, where its graph is simplified once. After that, the largest maze costs as little per depth as the smallest.

**Where it does not.** These workloads were stopped at 100,000 vertices at once:

| Workload | Depth | Cells in the maze | Composed | Simplified | Growth | This depth (ms) | Per vertex (µs) | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Parallel corridors | 2 | 2,025 | 54 / 45 | 18 / 9 | 3.00× | 0.122 | 2.26 | 15.4 kB |
| Parallel corridors | 4 | 164,025 | 486 / 405 | 162 / 81 | 3.00× | 1.023 | 2.11 | 175.1 kB |
| Parallel corridors | 6 | 13,286,025 | 4,374 / 3,645 | 1,458 / 729 | 3.00× | 9.591 | 2.19 | 2.2 MB |
| Parallel corridors | 8 | 1,076,168,025 | 39,366 / 32,805 | 13,122 / 6,561 | 3.00× | 96.1 | 2.44 | 20.6 MB |
| Crossroads | 1 | 225 | 45 / 48 | 21 / 24 | 4.20× | 0.092 | 2.05 | 13.3 kB |
| Crossroads | 2 | 2,025 | 189 / 252 | 117 / 180 | 5.57× | 0.317 | 1.68 | 58.5 kB |
| Crossroads | 3 | 18,225 | 1,053 / 1,728 | 837 / 1,512 | 7.15× | 1.525 | 1.45 | 351.3 kB |
| Crossroads | 4 | 164,025 | 7,533 / 13,932 | 6,885 / 13,284 | 8.23× | 12.1 | 1.61 | 3.3 MB |
| Crossroads | 5 | 1,476,225 | 61,965 / 120,528 | 60,021 / 118,584 | 8.72× | 100.6 | 1.62 | 29.5 MB |
| Loops with four exits | 1 | 225 | 72 / 84 | 48 / 60 | 6.00× | 0.134 | 1.86 | 19.0 kB |
| Loops with four exits | 2 | 2,025 | 432 / 576 | 360 / 504 | 7.50× | 0.586 | 1.36 | 140.5 kB |
| Loops with four exits | 3 | 18,225 | 3,240 / 4,644 | 3,024 / 4,428 | 8.40× | 4.575 | 1.41 | 1.3 MB |
| Loops with four exits | 4 | 164,025 | 27,216 / 40,176 | 26,568 / 39,528 | 8.79× | 37.5 | 1.38 | 12.6 MB |
| Open floor | 2 | 16 | 16 / 24 | 16 / 24 | 4.00× | 0.039 | 2.44 | 6.8 kB |
| Open floor | 4 | 256 | 256 / 480 | 256 / 480 | 4.00× | 0.363 | 1.42 | 99.5 kB |
| Open floor | 6 | 4,096 | 4,096 / 8,064 | 4,096 / 8,064 | 4.00× | 5.822 | 1.42 | 1.9 MB |
| Open floor | 8 | 65,536 | 65,536 / 130,560 | 65,536 / 130,560 | 4.00× | 99.6 | 1.52 | 31.0 MB |

- **Parallel corridors** are simplified perfectly, to one edge each, but their number grows with the width of the room: 3 times per depth, like the maze's width.
- **Crossroads and loops** keep all their junctions. Growth approaches 9 times per depth, as fast as the maze itself.
- **An open floor** cannot be simplified at all.
- From about 100 vertices on, the time per vertex stays between 1.3 and 2.5 microseconds while the graphs of one workload grow up to 300 times larger. This fits the analysis, which says that the work is linear in the size of the graphs. The sizes are the problem.

**How typical is the official example?** To find out, some of the 100 letters in its blueprints were replaced at random. The floor plans stayed the same:

| Letters changed | Variants | Finished | With a route | Stopped | Largest graph, median | Largest graph, maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 100 | 100 | 100 | 0 | 76 | 76 |
| 1 | 100 | 74 | 48 | 26 | 76 | 3,092 |
| 2 | 100 | 63 | 31 | 37 | 76 | 8,362 |
| 5 | 100 | 32 | 7 | 68 | 102 | 8,398 |
| 10 | 100 | 9 | 0 | 91 | 86 | 2,090 |
| 25 | 100 | 0 | 0 | 100 | – | – |

**The official example is a friendly case.** A single changed letter can make the graphs grow until the limit stops them, and with 25 changed letters all 100 variants were stopped. The sizes in the first tables are therefore a property of carefully made blueprints, not of the algorithm. These variants say nothing definite about any real puzzle input. Mine stayed within the limits, as described under "Result on my own input".

**Leaving out one step**, on the official example:

| Version | Largest, 1 expansion | ms | Largest, 2 expansions | ms | Largest, 8 expansions | ms | Most expansions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All simplifications | 76 | 0.922 | 76 | 1.616 | 76 | 5.912 | 8 |
| Without contracting degree two | 823 | 2.643 | 4,169 | 14.0 | stopped | stopped | 4 |
| Without pruning dead ends | 98 | 1.112 | 170 | 2.074 | 78,794 | 174.4 | 8 |
| Without pruning components | 500 | 1.725 | 2,500 | 7.111 | stopped | stopped | 4 |
| Only pruning components | 964 | 2.017 | 4,592 | 10.3 | stopped | stopped | 4 |
| No simplification | 5,913 | 4.882 | stopped | stopped | stopped | stopped | 1 |

- **Contraction and discarding components** are both essential. Without either one, the graphs grow about 5 times per expansion.
- **Removing dead ends** matters less here, because discarding components removes many of them anyway. Without it, the solver still finishes, with graphs about a thousand times as large.
- **Reuse** matters most of all, as shown above.

**Where the time goes:**

| Workload | Expansions | Total (ms) | Parsing | Size check | Composing | Contracting | Components | Search | Other |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Official example | 8 | 6.051 | 1% | 13% | 32% | 45% | 6% | 0% | 3% |
| Crossroads | 4 | 188.5 | 0% | 1% | 30% | 6% | 20% | 39% | 4% |

### Diagnostics and limits

Day 11 showed that a correct solver can still run out of memory, so this one has limits from the start.

- `--diagnostics` prints one line per depth on stderr: the number of room types, the time, how many vertices were contracted and pruned, the size of the largest graph before and after simplification and of the largest one it was made of, and the most held at once. It shows no names and no distances.
- `--max-vertices N` and `--max-edges N` stop the solver when more would be needed at once. The defaults are 1,000,000 and 2,000,000.

```
depth 2: 4 room types in 0.000 s, 106 vertices contracted, 166 pruned; vertices/edges of the largest child 4/2, composed 76/64, simplified 4/2, all at once 88/69
```

For example, rooms of a single open cell with 3 × 3 blueprints cannot be simplified at all:

```
Stopped without an answer: depth 7 needs 5,314,410 vertices and 10,622,988 edges at once, but the limits are 1,000,000 and 2,000,000
```

- **What is counted:** the finished graphs of the current depth and of the one below, and the next combined graph before it is simplified. The limit therefore covers all room types together, however many there are.
- **When it is checked:** before the combined graph is built, because its exact size can be calculated from the graphs it is made of. Only floor plans are built first, and those are never larger than the input file.
- **What happens:** the solver stops with a message and exit code 2. It never drops vertices or prints an approximate answer.
- **What it means for memory:** in three synthetic workloads with 300,000 to 900,000 vertices, the whole process needed 560 to 600 bytes per vertex, so the default allows roughly 0.6 GB. Temporary sets of doorways and the search's queue are not counted.

The limit for a combined graph includes vertices that simplification would remove right away. A maze that only just fits may therefore need a higher limit than its simplified graphs suggest.

### Result on my own input

I ran the solver on my own puzzle input, with limits well below the defaults. It finished, and Advent of Code accepted the answer.

| Check | Result |
| --- | --- |
| Tests | All 67 passed, in 3.934 s |
| Solver, wall-clock time | 0.780 s |
| Recursive levels | All nine completed |
| Limits of 200,000 vertices and 400,000 edges | Not reached |
| Peak memory | Not measured |

This was a single run, not a benchmark. The graphs stayed bounded on this input, but that depends on its blueprints and is no guarantee for another one.

### Limitations

- The worst case is still exponential. If the graphs of an input keep growing, the solver stops at the limit, and a higher limit only helps for one or two more depths.
- **A possible refinement** is to discard doorways that never face an open doorway. Which rooms are next to each other, and which are at the edge of the maze, can be worked out for every depth from the blueprints alone. A doorway that only ever faces walls could then be treated as a dead end. In a scratch prototype, this gave the same answers on 20,000 random mazes. With a limit of 20,000 vertices per graph, it solved 357 instead of 321 of 400 variants with one changed letter, and 320 instead of 236 with two. It did not help with 100 changed letters. It is not implemented, because neither the official example nor my own input needed it.
- All room types must have blueprints of the same size, and every wall must have exactly one doorway, as the puzzle describes.
- Only the first problem in the input is reported.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (it is ignored by Git), then run these from the repository root:

```sh
# Solution (another file can be given as an argument); prints only the distance
python3 "Day 12 - Unfathomable Workshop/part1.py"

# With graph sizes on stderr, and limits below the defaults of 1,000,000 and 2,000,000
python3 "Day 12 - Unfathomable Workshop/part1.py" --diagnostics --max-vertices 200000 --max-edges 400000

# Tests (no puzzle input needed)
python3 "Day 12 - Unfathomable Workshop/test_part1.py" -v

# Synthetic benchmark (optional)
python3 "Day 12 - Unfathomable Workshop/benchmark_part1.py"   # about two minutes
```

Errors are printed to stderr, with exit code 1. This includes a maze without a route. If the solver stops at a limit, the exit code is 2.

## AI assistance

I worked out how the expansion is structured, recognized the shortest-path problem, and suggested the Hilbert curve and then the chunk loading from game development. In a technical discussion, we established that a Hilbert curve does not find shortest paths and that lazy generation does not shorten the search. The chunk idea became precomputed summaries of rooms, which are reused at every depth and combined from the bottom up, with exact contraction, pruning and Dijkstra's algorithm.

I then specified the depth convention, the rules for contraction and for discarding components, including corners, the parsing requirements, the proof outline, the references, the tests, the mutation experiments, the benchmarks and the limits. An independent experiment from that discussion had already given the distances for one to seven expansions. Afterwards I ran the solver on my own input, and the answer was accepted.

The following were decided or found during implementation:
- building only the rooms that are needed at each depth;
- calculating the exact size of a combined graph before building it, and counting all graphs held at once, so that the limit does not depend on the number of room types;
- the observation that a corner doorway is never part of a crossing in valid inputs;
- the second reference, which walks through mazes of any size and confirmed all nine distances;
- the variants of the official example, which show how much it depends on its blueprints;
- the refinement that looks at facing doorways, which was tried only in a scratch prototype.

The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
