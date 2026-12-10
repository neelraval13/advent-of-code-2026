# Day 9: Peaceful Parlor

Puzzle: <https://adventofcode.com/2026/day/9>

## Part 1

### Problem summary

The input is a rectangular mainboard drawn with one character per tile.
- **What a tile can be:** an obstruction, a known electrical trace, or a damaged trace whose shape has been lost.
- **The rules for traces:**
  - every trace connects in exactly two of the four directions;
  - connections are reciprocal: a trace that connects to its right-hand neighbour needs that neighbour to connect back to its left;
  - no trace connects off the board or into an obstruction.
- **The task:** repair as many damaged traces as can be deduced, using the local reasoning shown in the puzzle's examples, without guessing.
- **The answer:** the total printing time of every known trace, original and repaired.

### The six trace shapes

| Symbol | Shape | Connects | Base printing time (µs) |
| --- | --- | --- | ---: |
| `\|` | Vertical pipe | Up, down | 2 |
| `-` | Horizontal pipe | Left, right | 3 |
| `F` | Top-left corner | Down, right | 5 |
| `7` | Top-right corner | Down, left | 7 |
| `L` | Bottom-left corner | Up, right | 11 |
| `J` | Bottom-right corner | Up, left | 13 |
| `#` | Obstruction | Nothing | 0 |
| `.` | Damaged trace | Exactly two directions, not yet known | 0 |

A corner is named after the corner of a loop it would sit in. `F` is a loop's top-left corner, so its two arms point down and right, towards the rest of the loop. The six shapes are exactly the six ways of choosing two of the four directions, so a trace's shape and its pair of directions determine each other.

### My original reasoning

I first approached the problem geometrically:
1. identify the four corners of the board;
2. fill damaged corners with `F`, `7`, `L` and `J` according to their orientation;
3. go through the board and find the obstructions;
4. use obstructions along the boundaries to identify more corner pieces;
5. connect the known shapes with horizontal and vertical pipes;
6. keep repairing the board using the newly found traces.

**My boundary obstruction rules:**

| Boundary | Immediately before the obstruction | Immediately after it |
| --- | --- | --- |
| First row | `7` on its left | `F` on its right |
| Last row | `J` on its left | `L` on its right |
| First column | `L` above | `F` below |
| Last column | `J` above | `7` below |

These deductions hold when the tile concerned is damaged and the required connections are possible.

**Dividing the board.** I also suggested dividing the board around obstructions, and reconsidering only the areas affected by newly repaired traces.

### Refinements agreed in discussion

- **One general rule.** The corner and boundary rules are special cases of a single rule about a tile and its four neighbours, described below.
- **Pointing corners do not imply a straight pipe.** Two corners pointing towards each other do not have to be joined by a straight run of pipes, because the traces between them may bend elsewhere. Here are two valid completions of the same damaged board:

  ```text
  damaged    completion 1    completion 2
  F...7      F---7           F7F-7
  .....      L---J           LJL-J
  ```

  So the top row cannot be filled with `-` just because nothing blocks it.
- **A Sudoku-like approach.** This led to candidate elimination, as in Sudoku. Each damaged tile starts with all six possible shapes. Its neighbours rule shapes out, and the tile is filled in only when exactly one shape remains.
- **No division into regions.** Dividing the board into independent regions would only be valid where the constraints are genuinely disconnected. Instead of connected-component decomposition, information is passed on locally with a queue: a repair can only affect its four neighbours, so only they are looked at again.
- **What is kept.** The final algorithm keeps my geometric reasoning, but generalizes it from corners and boundaries to every position on the board.

### Required, forbidden and undetermined directions

For a damaged tile, each of the four directions is in one of three states:

| State | When |
| --- | --- |
| Required | The neighbour is a known trace that connects towards this tile, so this tile must connect back |
| Forbidden | The direction leads off the board, into an obstruction, or to a known trace that does **not** connect towards this tile |
| Undetermined | The neighbour is itself damaged, so its connection towards this tile is not yet known |

A known neighbour does not automatically mean a connection: because connections are reciprocal, a neighbouring trace that points elsewhere rules the connection out.

### Candidate elimination

A shape is still possible when it connects in every required direction and in no forbidden one:
- **No shape left:** a local contradiction, which is reported as an error.
- **One shape:** the tile is repaired.
- **Several shapes:** the tile stays damaged for now.

The printing times play no part in this; a cheaper shape is never preferred.

Going through all 3⁴ = 81 combinations of states shows how much each kind of information decides:

| Directions decided | Possible shapes |
| --- | --- |
| None | All 6 |
| One, required or forbidden | 3 |
| Two, both forbidden or both required | 1: the shape is forced |
| Two: one required, one forbidden | 2 |
| Three or four | 1 if consistent, otherwise 0 |

Overall, 42 of the 81 combinations force a single shape, 18 are contradictions, 12 leave two shapes, 8 leave three and one leaves all six.

**My boundary rules are special cases.** Each of them is a tile with two forbidden directions:
- a damaged board corner has two edges beside it, so for example the top-left corner can only be `F`;
- a damaged tile in the first row immediately left of an obstruction has the edge above and the obstruction on its right, so it can only connect down and left: `7`.

The same rule gives the straight pipes and internal corners. A tile between a known trace connecting right and one connecting left has two required directions, so it must be `-`.

**The ambiguous example.** In the example above, the tile right of `F` must connect left and cannot connect up, which leaves `-` and `7`. It therefore stays damaged, exactly as the two completions require.

### The agreed algorithm

- **Start:** every damaged tile is queued (`collections.deque`). This covers corners, tiles beside boundary and internal obstructions, tiles beside known traces, and tiles that cannot be decided yet, without any special cases.
- **Each step:** take a tile from the front of the queue.
  - **Already repaired:** skip it.
  - **Otherwise:** work out its possible shapes from its four neighbours.
  - **One shape:** write it into the board, then queue each neighbour that is still damaged, because that repair is new information for it.
  - **Several shapes:** leave the tile alone; it is queued again only if a neighbour is repaired later.
  - **No shape:** report a contradiction.
- **End:** stop when the queue is empty.

Neighbours are queued only after a successful repair, so an unchanged tile is never reconsidered without new information. There is no backtracking, guessing, search, global constraint solving, region decomposition or carrying of candidate sets between tiles.

### Implementation

[`part1.py`](part1.py) uses only the Python standard library.

| Function | Role |
| --- | --- |
| `parse_grid` | Reads the board into a list of rows of tile characters |
| `connection_constraints` | The required and forbidden directions for one tile |
| `possible_shapes` | The shapes that fit given required and forbidden directions |
| `check_known_traces` | Rejects known traces that connect off the board, into an obstruction, or to a known trace that does not connect back |
| `repair_grid` | The queue propagation. It returns a repaired copy and counts from the queue, and leaves its input unchanged |
| `printing_time` | The total printing time of a board |
| `solve` | Parses, repairs and returns the printing time |
| `main` | Reads `input.txt` next to the script, then prints only the total, or an error on stderr with exit status 1 |

Directions are `(row, column)` steps: `UP = (-1, 0)`, `RIGHT = (0, 1)`, `DOWN = (1, 0)` and `LEFT = (0, -1)`. `CONNECTIONS` maps each shape to its two directions as a `frozenset`, `OPPOSITE` maps each direction to its reverse, and `BASE_PRINT_TIMES` gives each tile's base time. There is no global mutable state.

**Decisions made during implementation:**
- **The input is not changed.** `repair_grid` repairs a copy, so the caller's board is never altered and repeated calls are independent.
- **No pending set.** There is no set of queued tiles, so a tile can be in the queue more than once. Each extra entry comes from a neighbour's repair, so the total stays within the bound below; an entry whose tile has since been repaired is skipped.
- **Counts are returned.** `repair_grid` returns the number of damaged and repaired tiles, queue entries added and processed, candidate evaluations and the largest queue length, for the tests and the benchmark.
- **Contradictions have their own error.** `ContradictionError` is a kind of `ValueError`, so the command line reports it like any other input error.

### Input format and validation

These rules are my implementation's choices; the puzzle only shows well-formed boards.

| Topic | Rule |
| --- | --- |
| Line endings | Trailing whitespace on each row and blank lines at the end are ignored, so a final newline and Windows line endings are accepted |
| Rows | A blank row anywhere else, including before the board, is an error. Every row must have as many tiles as the first |
| Tiles | Only `\|`, `-`, `F`, `7`, `L`, `J`, `#` and `.`. Anything else, including a space inside or before a row, is an error naming its row and column |
| Known traces | Before repairing, every known trace must connect only to the board's interior, never into an obstruction, and only to known traces that connect back. A connection towards a damaged tile is allowed |
| Damaged tiles | A damaged tile left with no possible shape is a contradiction, reported with its required and forbidden directions |
| Narrow boards | A board one tile high or wide gets no special treatment. No trace there can have two connections, so any trace on it is a contradiction; a board of obstructions only is valid and costs 0 |
| Positions in errors | Rows and columns are counted from 1, as in a text editor. The printing-time formula counts from 0 |

**Detecting a contradiction is not the same as proving that a board can be completed.** The checks find local contradictions only, and a board can pass every check and still have no valid completion.
- **An example:** a 3 × 5 board of damaged tiles.
- **What happens:** the local rule repairs it to `F...7` / `|...|` / `L...J` and stops without any contradiction.
- **Why it cannot be completed:** every trace lies on a closed loop, every loop on a grid has an even number of tiles, and 15 is odd.
- **What is not claimed:** the implementation does not decide global satisfiability.

### Printing time

Each tile costs its base time multiplied by a position factor of 1 + row + 1000 × column, with rows and columns counted from 0:
- **Steps:** one row down adds 1 to the factor, and one column right adds 1000.
- **Example:** the puzzle's `J` at row 25, column 2 has factor 1 + 25 + 2000 = 2026, and costs 13 × 2026 = 26,338 µs.
- **What costs nothing:** obstructions and unresolved damaged tiles.
- **Exact:** the sum is computed with integers, in microseconds.

### Official examples

All three examples are reproduced exactly, grid and total:

| Example | Damaged | Repaired | Still damaged | Queue entries | Evaluations | Printing time (µs) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 (6 × 6) | 30 | 13 | 17 | 50 | 44 | 290,521 |
| 2 (3 × 3, already complete) | 0 | 0 | 0 | 0 | 0 | 50,104 |
| 3 (10 × 10) | 77 | 45 | 32 | 136 | 122 | 1,853,455 |

Example 1 shows propagation clearly. The second tile of the first row has three possible shapes at first, because only up is ruled out. It becomes `-` only after the corner on its left is repaired as `F` and the tile on its right, beside the obstruction, as `7`.

```text
...#..      F-7#F7
......      L.....
F...F.  →   F..JF.
L..7..      L..7..
......      F.....
...#..      L-J#LJ
```

### Correctness

Assume the board as given has at least one valid completion: a way to give every damaged tile a shape so that all the rules hold.

**Soundness.**
- **Base case.** In every valid completion, a damaged tile connects towards each known neighbour that connects to it, and away from edges, obstructions and known neighbours that do not. So the tile's shape in that completion is among its possible shapes.
- **Repairs.** If exactly one shape is possible, every valid completion has that shape there, so writing it in removes no valid completion.
- **Induction.** By induction over the repairs, the repaired board has exactly the same valid completions as the original. Each repaired tile is therefore correct in every one of them.

**Locality.** A tile's possible shapes depend only on its four neighbours and the board's edges. A repair therefore changes the information available only to its four neighbours, and only those are queued again.

**Termination.**
- **Repairs:** each repair permanently turns one damaged tile into a known trace, and no tile is ever damaged again. So there are F ≤ D repairs, where D is the number of damaged tiles at the start.
- **Queue entries:** each repair adds at most four entries. So at most D + 4F entries are ever added, every iteration removes one, and the queue empties. This holds without a pending set.

**Fixed point.**
- **Every tile is looked at with up-to-date information.** Every damaged tile is queued at the start, and again after each repair of a neighbour, so it is examined after the last change to its neighbourhood.
- **Nothing is left to deduce locally.** That examination found at least two shapes, since one would have repaired it and none would have stopped with an error. Its neighbours have not changed since, so when the queue is empty, no remaining damaged tile can be repaired by the rule.

**The order of processing does not matter.**
- **Candidates only shrink.** Repairs only turn undetermined directions into required or forbidden ones, and never change a known tile. So a tile's set of possible shapes can only shrink, and a shape that is forced stays forced.
- **Different orders agree.** It follows that any two processing orders that finish without a contradiction reach the same board. This is why a stack, a reversed initial worklist or repeated sweeps are equivalent alternatives, and the tests compare production with randomly ordered propagation.
- **Contradictions agree too.** If one order reports a contradiction, so does every other order, although which tile is named may differ.

**Preservation.** Only tiles that are `.` are ever written. Original traces and obstructions are never changed, which the tests check on hundreds of boards.

**What this does not establish.**
- **Not global uniqueness.** The fixed point is reached under the single-tile rule only. A tile left damaged may have several shapes across valid completions, or it may have the same shape in all of them, with no single tile's neighbourhood showing it.
- **Not completeness.** The local rule does not find every globally forced shape.
- **An example.** Rows and columns here are counted from 1. The input is on the left and the local fixed point on the right:

  ```text
  ....      F..7
  L...      L..J
  ..##  →   F.##
  ..##      ..##
  ....      ..-7
  .-..      L--J
  ```

  - **What the local rule sees.** The tile at row 3, column 2 must connect left (to `F`) and cannot connect right (an obstruction), so locally it could be `7` or `J`.
  - **Why it must be `7`.** Suppose it were `J`.
    - The tile above it must then connect down and left: `7`.
    - The tile above that cannot connect down, so it is `-`, and so is the next one along.
    - That leaves the tile at row 2, column 3 able to connect only to its right, which is impossible.
  - **What the oracle shows.** Enumerating every completion confirms that all 4 have `7` there.
  - **Why it is not repaired.** Seeing this means following a hypothesis through several tiles. That is beyond the agreed rule, so the tile is left damaged.
- **Not a satisfiability check.** An empty queue does not prove that the remaining damaged tiles can be completed at all; the 3 × 5 board above is an example.

### Independent reference testing

The tests include a reference solver that works differently:
- **Repeated full sweeps.** Each sweep examines every damaged tile against the same board, collects every repair it finds, and applies them all together after the sweep. It repeats until a sweep finds nothing.
- **Shares no code.** It has its own truth table of shapes, written as up, right, down and left flags, and its own neighbour checks and printing-time calculation.
- **Synchronous rounds.** These make it independent of the queue's scheduling. After each round, it checks that the repairs applied together are consistent with one another.

Most comparisons use **planted boards**.
- **How they are made:** valid complete boards are built first, then a random selection of their traces is replaced by `.`, with obstructions never touched. The original board is therefore always a valid completion of the damaged one.
- **Winding loops:** the board is divided into 2 × 2 cells, each starting as a small `F7`/`LJ` loop or as obstructions. Neighbouring loops are merged along a random spanning forest, each merge swapping two parallel links for two crossing ones. This gives large winding loops that use all six shapes.
- **Other constructions:**
  - tilings of small loops;
  - concentric rectangular loops around obstructions;
  - tall thin loops side by side ("combs");
  - boards padded with obstruction rows and columns.
- **Sizes and densities:** boards range from 2 to about 24 tiles a side, with varied obstruction and damage densities and fixed random seeds.

| Comparison | What is checked |
| --- | --- |
| Official examples | The reference reproduces all three grids and totals |
| 300 planted boards | Same grid, same number of repairs and unresolved tiles, same total. Every repaired tile matches the planted board. In all, 8,082 tiles were repaired and 16,567 left unresolved; 178 boards kept unresolved tiles and 114 were fully repaired |
| 300 perturbed boards | Planted boards with one tile changed at random, which may make them contradictory. Both solvers rejected the same 220 boards and agreed exactly on the other 80 |
| 150 planted boards, 3 random orders each | Propagation that always takes a random pending tile reaches the same board as production |
| 400 tiny planted boards | Every valid completion is enumerated by backtracking (test-only, never production). All 2,201 repaired tiles have that shape in every completion. 1,792 unresolved tiles really do have several shapes |
| The examples above | A tile forced in all completions but left damaged; and the 3 × 5 board, which finishes without a contradiction but has no completion |

The 400 tiny boards happened to contain no tile that was forced but left unresolved. A separate search over 3,000 such boards found 20, including the example above.

### Testing

[`test_part1.py`](test_part1.py) has 71 tests, using only the official examples and synthetic boards. They run in about one second.
- **Parsing:**
  - **Accepted:** the official examples, rectangular and square boards, every valid symbol, Windows line endings, trailing whitespace and blank lines.
  - **Rejected:** invalid symbols, including spaces, tabs and lookalike characters; empty input; empty rows; rows of different lengths.
  - **Narrow boards:** boards one tile high or wide.
- **Shapes:**
  - **Definitions:** each shape's directions, checked both against the table and against a small drawing of each shape.
  - **Structure:** every pair of directions is exactly one shape; the opposite-direction mapping and the direction vectors; the base times.
- **Candidates:**
  - **Hand-worked cases:** no constraints; one or two forbidden directions; one or two required directions; mixed; contradictory; three required; too few directions left.
  - **Exhaustive:** all 81 combinations of direction states against a truth table, and all 4,096 combinations of four neighbouring tiles against the reference.
- **Known traces:** connections off each edge, into an obstruction, and to a trace that does not connect back; connections towards damaged tiles allowed; narrow boards.
- **Geometric deductions:**
  - **My original rules:** the four board corners, and my eight boundary obstruction rules.
  - **The general rule:** internal obstructions; straight pipes and internal corners forced by known neighbours; known neighbours that do not connect back; damaged neighbours that decide nothing.
  - **End to end:** 20 planted boards with an obstruction in the middle of each edge, every trace damaged.
- **Ambiguity:** the `F...7` example, with both of its completions; a fully damaged open board, where only the four corners are forced; already complete boards; boards of obstructions only; independent loops and separate regions.
- **Propagation:**
  - **Chains:** repairs that enable later ones, including a tile with three possible shapes at first that is repaired later. A comb whose damaged top and bottom rows of 40 tiles are solved inwards one tile at a time from each end, over 20 successive rounds.
  - **Preservation and counting:** original tiles kept on 100 boards; the queue bound on 200 boards.
  - **No needless work:** each damaged tile examined exactly once when nothing can be repaired.
  - **Fixed point:** reached and idempotent on 150 boards, with every remaining tile having at least two shapes.
  - **Order:** the same result in random processing orders; repeated calls; the input left unchanged.
- **Printing time:**
  - **Values:** every base time; the factor at the top-left corner, one row down, one column right and at row 999, column 999; the official `J` at row 25, column 2.
  - **What counts:** a hand-worked rectangular board; obstructions and damaged tiles costing nothing; original and repaired traces both counted.
  - **Totals:** the official totals, and 100 random boards against the reference's own calculation.
- **Command line:** exact output for each official example; a missing file, an empty file, an unknown tile, uneven rows, a known trace off the board and a damaged tile with no shape. Each error gives an exact message on stderr and exit status 1. Every test uses a temporary file.

### Mutation testing

Forty deliberate changes were made to copies of `part1.py` outside the repository: 34 defects, and 6 equivalent alternatives as controls.
- **Setup:** each copy ran with the tests and no `input.txt`.
- **Limits:** each of the 71 test methods ran in its own process, with a 10-second limit and a 1 GB memory guard. The whole suite normally takes about one second. A test stopped by the time limit is counted separately from one that fails. No test reached the memory guard.
- **Safety:** the production files were checksummed before and after, and never changed.

In the table, "errors" are tests stopped by an unexpected exception rather than a failed assertion. For the geometry and propagation defects, every such exception was a `ContradictionError` on a board that has a valid completion: the defect made a correct board look contradictory. The two diagnostic defects with errors are explained below the table.

| Deliberate change | Category | Tests that caught it (of 71) |
| --- | --- | ---: |
| `F` and `7` orientations swapped | Functional | 42 (17 errors) |
| `L` and `J` orientations swapped | Functional | 41 (17 errors) |
| `F`'s directions reversed, to up and left | Functional | 43 (23 errors) |
| `\|` and `-` exchanged | Functional | 42 (15 errors) |
| Neighbour checked for the same direction instead of the opposite one | Functional | 30 (22 errors) |
| Connections off the board permitted | Functional | 25 |
| Connections into obstructions permitted | Functional | 20 |
| Every known neighbour treated as requiring a connection | Functional | 21 (13 errors) |
| Known neighbours that do not connect back ignored | Functional | 16 |
| Damaged neighbours treated as forbidden | Functional | 30 (21 errors) |
| Damaged neighbours treated as required | Functional | 30 (20 errors) |
| First candidate chosen when several remain | Functional | 20 (14 errors) |
| Zero-candidate contradictions ignored | Functional | 4 |
| No neighbour queued after a repair, so the board is processed in a single pass | Functional | 13 |
| Only neighbours that the repaired trace connects to queued | Functional | 8 |
| Only horizontal neighbours queued | Functional | 9 |
| Only vertical neighbours queued | Functional | 11 |
| A tile examined once never reconsidered | Functional | 13 |
| Every tile queued, so known traces and obstructions can be overwritten | Functional | 24 (18 errors) |
| Unresolved tiles queued again indefinitely | Algorithmic invariant | 21, all by the time limit |
| Every damaged tile queued again after each repair | Efficiency | 1 |
| Row and column multipliers swapped | Functional | 8 |
| Position factor without the initial 1 | Functional | 9 |
| Column multiplier 100 instead of 1000 | Functional | 8 |
| Base time of `L` 12 instead of 11 | Functional | 9 |
| Original traces left out of the total | Functional | 2 |
| Repaired traces left out of the total | Functional | 2 |
| Damaged tiles cost 1 | Functional | 8 |
| Obstructions cost 1 | Functional | 9 |
| Known traces not checked before repairing | Diagnostics | 2 |
| Known-trace check allows connections into obstructions | Diagnostics | 2 (both errors) |
| Known-trace check ignores traces that do not connect back | Diagnostics | 2 |
| Only file errors caught | Diagnostics | 1 (an error) |
| Exit status 0 after an error | Diagnostics | 1 |

**Every defect was caught.**
- **One defect covers two suggestions.** "Perform only one initial traversal" and "fail to enqueue neighbours after a repair" are the same change to this code: without re-queuing, the initial queue is a single pass over the board. It is counted once.
- **Queuing only connected neighbours is a real defect.** It was caught by 8 tests, because a repaired trace also gives information in the directions where it does *not* connect: that is how a neighbour learns that a direction is forbidden.
- **The endless re-queuing defect never finishes.** It re-queues every tile that still has several shapes, so whenever one remains, the queue never empties. Only the time limit stops it, which is why its catches are all timeouts.
- **The efficiency defect gives correct results.** Re-queuing every damaged tile after each repair produces the right board, but takes O(D × F) work. Only the test that checks the queue counts against D + 4F catches it.
- **The diagnostic defects are caught by the error-reporting tests.** They are caught by the command-line and known-trace tests, and by the comparison in which both solvers must reject the same perturbed boards.
  - **Obstructions in the check:** when the known-trace check stops treating obstructions specially, it looks up `#` among the trace shapes and raises a `KeyError`.
  - **Narrower error handling:** when the command line catches only file errors, a contradiction escapes as an uncaught exception instead of an error message.

**The six controls:**

| Alternative | Result |
| --- | --- |
| A stack instead of a queue | Passes every test |
| Neighbours queued in the order left, down, right, up | Passes every test |
| The initial worklist reversed | Passes every test |
| The candidate test written with set differences | Passes every test |
| A pending set that prevents duplicate queue entries | Passes every test, with fewer evaluations |
| Repeated full sweeps instead of a queue | Passes every result test. Fails only the queue-count test, because sweeps re-examine every damaged tile on every pass and exceed D + 4F evaluations |

The full-sweep alternative is equivalent in results, as the order-independence argument predicts, but not in cost. The one test it fails checks the agreed queue's work bound, not the answer.

**The experiments changed two tests, and added one.**
- **The changed test rejected legitimate alternatives.** In the first run, the stack and the reversed worklist each failed one test. The contradiction test's board had two damaged tiles with no possible shape, and it required the message to name a particular one, although which is found first depends on the processing order. It now accepts either tile, and a board with a single contradictory tile checks the exact message. After the change, both controls pass every test.
- **The other change made a failure easier to read.** In one run, the planted-board comparison stopped with an error in the test code itself, because a count was only assigned inside the block whose first assertion had failed. That count is now computed first, so the off-board defect is reported as an ordinary failure. Its count is unchanged.
- **The added test documents a limitation.** The 3 × 5 board example was found while writing up the limitations, and now has its own test.

### Synthetic performance measurements

[`benchmark_part1.py`](benchmark_part1.py) generates its own boards and never reads `input.txt`. It took about two and a half minutes on the development machine.
- **Boards:** every board is built complete and valid with the planted-board generators, then damaged.
- **Checks:**
  - every repaired tile is compared with the planted board;
  - the queue counts are checked against D + 4F;
  - `solve` must give the same total.
- **Timing:** each time is the best of several runs, with short operations repeated in batches of at least 0.05 seconds.
- **Memory:** peak memory was measured for `solve` with `tracemalloc` in a separate run, so tracing does not affect the timings.

In every run, the number of queue entries processed equalled the number added, so only one is shown.

**1. Board characteristics at 250 × 250 (62,500 tiles).**

| Board | Obstructions | Known traces | Damaged D | Repaired F | Unresolved | Queue entries / D + 4F | Evaluations | Peak queue | Parse (ms) | Repair (ms) | Printing (ms) | Total (ms) | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fully repaired | 6,288 | 56,212 | 0 | 0 | 0 | 0 / 0 | 0 | 0 | 1.27 | 55.39 | 4.15 | 60.28 | 1.0 MB |
| Mostly undamaged | 6,084 | 53,700 | 2,716 | 2,716 | 0 | 2,973 / 13,580 | 2,722 | 2,716 | 1.25 | 58.36 | 4.12 | 63.63 | 1.1 MB |
| Highly damaged | 6,296 | 5,594 | 50,610 | 3,218 | 47,392 | 55,751 / 63,482 | 55,016 | 50,611 | 1.26 | 73.79 | 3.74 | 79.96 | 4.2 MB |
| Low obstruction density | 0 | 31,393 | 31,107 | 22,287 | 8,820 | 51,582 / 120,255 | 40,586 | 31,107 | 1.28 | 102.02 | 4.17 | 110.64 | 2.9 MB |
| High obstruction density | 30,968 | 15,833 | 15,699 | 13,690 | 2,009 | 25,201 / 70,459 | 18,046 | 15,699 | 1.28 | 51.05 | 4.11 | 55.40 | 1.9 MB |
| Many small loops | 6,096 | 28,395 | 28,009 | 21,782 | 6,227 | 47,195 / 115,137 | 35,849 | 28,009 | 1.25 | 90.76 | 4.22 | 95.41 | 2.7 MB |
| Mostly ambiguous | 0 | 0 | 62,500 | 4 | 62,496 | 62,508 / 62,516 | 62,508 | 62,501 | 1.18 | 69.04 | 3.69 | 75.48 | 4.9 MB |
| Long chains | 0 | 62,000 | 500 | 500 | 0 | 998 / 2,500 | 500 | 500 | 1.22 | 59.00 | 4.02 | 63.88 | 1.0 MB |

The boards:
- **Mostly ambiguous:** every tile damaged and no obstructions, so only the four corners can be repaired.
- **Long chains:** combs whose damaged top and bottom rows can only be solved one tile at a time from each end.
- **Fully repaired:** no damage at all, measuring the fixed cost of validation alone.

**2. Increasing board size.**

| Board | Size | Damaged D | Repaired F | Queue entries / D + 4F | Evaluations | Repair (ms) | Total (ms) | Total per tile (µs) | Peak memory |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Highly damaged | 10 × 10 | 82 | 11 | 101 / 126 | 98 | 0.13 | 0.14 | 1.4 | 6 kB |
| Highly damaged | 50 × 50 | 2,060 | 127 | 2,275 / 2,568 | 2,254 | 3.00 | 3.24 | 1.30 | 69 kB |
| Highly damaged | 100 × 100 | 8,159 | 492 | 8,954 / 10,127 | 8,838 | 12.07 | 12.82 | 1.28 | 587 kB |
| Highly damaged | 250 × 250 | 50,610 | 3,218 | 55,751 / 63,482 | 55,016 | 74.83 | 79.03 | 1.26 | 4.2 MB |
| Highly damaged | 500 × 500 | 202,224 | 12,419 | 222,199 / 251,900 | 219,457 | 311.22 | 333.04 | 1.33 | 20.1 MB |
| Highly damaged | 1000 × 1000 | 810,457 | 48,583 | 888,758 / 1,004,789 | 878,548 | 1,270.64 | 1,362.40 | 1.36 | 87.4 MB |
| Mostly ambiguous | 10 × 10 | 100 | 4 | 108 / 116 | 108 | 0.12 | 0.14 | 1.4 | 6 kB |
| Mostly ambiguous | 50 × 50 | 2,500 | 4 | 2,508 / 2,516 | 2,508 | 2.74 | 2.95 | 1.18 | 97 kB |
| Mostly ambiguous | 100 × 100 | 10,000 | 4 | 10,008 / 10,016 | 10,008 | 10.99 | 11.82 | 1.18 | 706 kB |
| Mostly ambiguous | 250 × 250 | 62,500 | 4 | 62,508 / 62,516 | 62,508 | 68.90 | 73.67 | 1.18 | 4.9 MB |
| Mostly ambiguous | 500 × 500 | 250,000 | 4 | 250,008 / 250,016 | 250,008 | 286.38 | 306.32 | 1.23 | 23.9 MB |
| Mostly ambiguous | 1000 × 1000 | 1,000,000 | 4 | 1,000,008 / 1,000,016 | 1,000,008 | 1,158.41 | 1,248.58 | 1.25 | 104.1 MB |
| Long chains | 10 × 10 | 20 | 20 | 38 / 100 | 20 | 0.11 | 0.12 | 1.2 | 5 kB |
| Long chains | 50 × 50 | 100 | 100 | 198 / 500 | 100 | 2.36 | 2.59 | 1.04 | 50 kB |
| Long chains | 100 × 100 | 200 | 200 | 398 / 1,000 | 200 | 9.24 | 10.13 | 1.01 | 177 kB |
| Long chains | 250 × 250 | 500 | 500 | 998 / 2,500 | 500 | 57.30 | 62.29 | 1.00 | 1.0 MB |
| Long chains | 500 × 500 | 1,000 | 1,000 | 1,998 / 5,000 | 1,000 | 235.56 | 260.49 | 1.04 | 4.1 MB |
| Long chains | 1000 × 1000 | 2,000 | 2,000 | 3,998 / 10,000 | 2,000 | 960.52 | 1,064.12 | 1.06 | 16.2 MB |

**3. The queue against repeated full sweeps at 100 × 100.**
- **Comparison:** each board was repaired by production and by the test suite's sweep reference.
- **Timing:** the queue time includes parsing. The sweep time starts from a list of rows, and includes the reference's consistency check after each round.

| Board | Damaged D | Repaired F | Same result | Sweeps T | Tiles visited by sweeps (N × T) | Sweep evaluations | Queue evaluations | Sweeps (ms) | Queue (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fully repaired | 0 | 0 | yes | 1 | 10,000 | 0 | 0 | 5.7 | 9.07 |
| Mostly undamaged | 459 | 455 | yes | 3 | 30,000 | 472 | 459 | 18.2 | 9.43 |
| Highly damaged | 8,159 | 492 | yes | 6 | 60,000 | 46,667 | 8,838 | 164.6 | 12.09 |
| Low obstruction density | 4,996 | 3,543 | yes | 11 | 110,000 | 21,755 | 6,526 | 128.1 | 16.19 |
| High obstruction density | 2,436 | 2,155 | yes | 8 | 80,000 | 4,971 | 2,741 | 39.9 | 7.83 |
| Many small loops | 4,431 | 3,432 | yes | 12 | 120,000 | 17,528 | 5,640 | 115.3 | 14.27 |
| Mostly ambiguous | 10,000 | 4 | yes | 2 | 20,000 | 19,996 | 10,008 | 68.6 | 11.25 |
| Long chains | 200 | 200 | yes | 51 | 510,000 | 5,100 | 200 | 309.3 | 9.51 |

What the synthetic measurements show:
- **Every repair was correct, and the bound held.**
  - **Correctness:** every repaired tile on every board matched the planted board.
  - **The bound:** queue entries never exceeded D + 4F, and were usually well below it, because many repairs have neighbours that are already known.
  - **No pending set:** without one, the peak queue length can exceed D, but only slightly: it was at most D + 2 here.
- **Time is linear in the number of tiles.** Over a 10,000-fold range of board sizes, the total time stays between 1.0 and 1.4 µs per tile for all three kinds of board: 1.1 to 1.4 seconds for a million tiles.
- **Most of the time is spent passing over the whole board.** The fixed passes are parsing, checking the known traces, copying the board, the initial scan and the printing time.
  - **With nothing to repair:** `repair_grid` still takes 55 ms on the fully repaired board at 250 × 250.
  - **With the most to repair:** the most heavily repaired board, low obstruction density, takes 102 ms.
  - **Damage that cannot be resolved costs little.** The million-tile "mostly ambiguous" board evaluates every tile and repairs almost none, and takes 1.25 seconds. The long chains, which have only 2,000 damaged tiles, take 1.06 seconds.
- **Evaluations stay close to the number of queue entries.** They are lower when entries refer to tiles that have already been repaired. For long chains, each damaged tile is evaluated exactly once, at the moment it becomes forced.
- **Memory grows linearly.**
  - **With most tiles damaged:** it is dominated by the queue's (row, column) pairs, about 104 MB for a million damaged tiles.
  - **Otherwise:** it is dominated by the two copies of the board, about 16 MB at a million tiles.
- **Sweeps cost more, by T.**
  - **Agreement:** both methods agreed on every board, as the order-independence argument predicts.
  - **Long chains:** the sweep reference needed T = 51 sweeps, one per two columns plus a final sweep that finds nothing. It evaluated 5,100 tiles where the queue evaluated 200, and took 309 ms against 9.5 ms.
  - **Highly damaged boards:** it evaluated about five times as many tiles as the queue.
  - **Fully repaired board:** with nothing to repair, the reference is faster, because the queue's time includes parsing.
  - **Caveat:** the reference is test code written for independence, not speed, so the evaluation counts are the fairer comparison.
- **Optimization:** as agreed, none has been made beyond the agreed propagation.

### Complexity

Let R and C be the numbers of rows and columns, N = R × C, D the number of damaged tiles at the start and F the number repaired.

| Part | Time | Why |
| --- | --- | --- |
| Parsing | O(N) | Each character is checked once |
| Known-trace check | O(N) | At most two connections per tile |
| Initial queue | O(N) | One pass to find the D damaged tiles |
| Queue processing | O(D) | At most D + 4F ≤ 5D entries, each examined with a fixed amount of work |
| One candidate evaluation | O(1) | Four neighbours and six shapes, whatever the board's size |
| Printing time | O(N) | One pass over the board |
| **Overall** | **O(N)** | |

**Space is O(N).**
- **Boards:** the parsed board and its repaired copy, a list of N tile references each.
- **The queue:** at most D + 4F entries at once, so O(D).
- **No pending set:** there is none. With one, the queue could never hold more than D entries at once.
- **Fixed:** the shape, direction and time dictionaries have a fixed size.

**Repeated full sweeps cost more.** The reference examines every tile in every sweep, so it costs O(N × T) for T sweeps.
- **How large T can be:** each sweep except the last repairs at least one tile, so T ≤ D + 1. It can grow with the board: the comb boards need about one sweep per two columns.
- **Why the queue avoids this:** it only revisits tiles whose neighbourhood has changed.

**Region decomposition is unnecessary here.** The queue already confines work to where information changes, and the cost is linear without it. Splitting the board into components would add bookkeeping without improving the bound.

**What this does not claim.** The linear bound is for the agreed local rule. Deciding every globally forced tile, or whether a board can be completed at all, is a global constraint problem, and nothing here solves it in linear time.

### Limitations

- **Local deductions only.** As agreed, tiles that are forced only by reasoning across several damaged tiles, like the example above, stay damaged and add nothing to the total.
- **No proof of completability.** Contradictions are found only when a single tile, or a pair of known traces, shows one. An empty queue does not prove that the board can be completed.
- **The validation rules are my choices.** These cover whitespace, blank lines, error positions and narrow boards; the puzzle does not specify them.
- **The measurements are synthetic.** They come from a single machine and vary between runs.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (it is ignored by Git), then run these from the repository root:

```sh
# Solution (prints only the total printing time)
python3 "Day 9 - Peaceful Parlor/part1.py"

# Tests (no puzzle input needed)
python3 "Day 9 - Peaceful Parlor/test_part1.py" -v

# Synthetic benchmark (optional, about two and a half minutes)
python3 "Day 9 - Peaceful Parlor/benchmark_part1.py"
```

## AI assistance

I approached the problem geometrically, by identifying the board's corners and filling damaged corners with `F`, `7`, `L` and `J` according to their orientation. I worked out the eight boundary obstruction rules for the tiles immediately before and after an obstruction on each edge, and proposed continuing to repair the board from newly found traces, connecting known shapes with straight pipes. I suggested dividing the board around obstructions so that only affected areas would be reconsidered. In a technical discussion, we recognized that my corner and boundary rules are special cases of a single rule over each tile's four neighbours, and that corners pointing towards each other do not imply a straight run of pipes. This led to a Sudoku-like candidate elimination over the six shapes, using required, forbidden and undetermined connection states. We chose local queue-based propagation, which re-examines only the neighbours of each repair, instead of decomposing the board into regions. I specified the correctness argument to be documented, without any claim of global completeness, along with the tests, the independent full-sweep reference on planted boards, the mutation experiments and the benchmark. The following were decided during implementation:
- repairing a copy rather than the caller's board;
- allowing duplicate queue entries instead of keeping a pending set;
- the separate contradiction error and the queue statistics;
- the parsing and validation policy, and one-based positions in error messages;
- the order-independence argument;
- the two limitation examples, which were found with a test-only exhaustive search.

The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
