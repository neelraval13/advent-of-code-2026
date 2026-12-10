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

## Part 2

### Problem summary

The board, tiles and printing times are the same as in Part 1, with one more requirement:
- **One circuit:** every trace must belong to a single connected, closed circuit.
- **Every tile on it:** every non-obstruction tile, original or repaired, must lie on that circuit.
- **Fully repaired:** every damaged tile must be given a shape.
- **The answer:** the printing time of the fully repaired board, with Part 1's formula unchanged. No damaged tile may remain when it is calculated.

### Why Part 2 rules out separate circuits

Part 1's rules are about one tile at a time: two connections each, reciprocal, never off the board or into an obstruction. A board can satisfy all of them as several separate closed loops. The `F...7` board from our Part 1 discussion shows this:

```text
damaged    completion A    completion B
F...7      F---7           F7F-7
.....      L---J           LJL-J
```

- **Both are valid under Part 1's rules.** Every tile has two reciprocal connections, which is why Part 1 cannot choose between them.
- **Only A is valid in Part 2.** Completion B is two separate circuits of 4 and 6 tiles.
- **Why that matters:** the new connectivity requirement eliminates possibilities that no single tile's neighbourhood can rule out.

### The Hamiltonian-cycle interpretation

Think of each non-obstruction tile as a vertex, and of each pair of orthogonally adjacent ones as a possible connection.
- **What Part 2 asks for:** a closed circuit through every vertex exactly once, that is, a Hamiltonian cycle of this grid graph.
- **The constraint from known traces:** the cycle must use every connection a known trace makes, and none that it rules out.
- **Why each tile is visited once:** each tile has exactly two connections, so a single circuit through all of them visits each tile exactly once.

### My original reasoning

- **The `F...7` board:** in our Part 1 discussion, we found that this board has at least two completions under Part 1's local rules (shown above). Both satisfy the requirement that every trace connects in exactly two directions. I observed that completion B contains two independent closed circuits, which makes it invalid in Part 2: the new global connectivity constraint can eliminate possibilities that local tile constraints alone cannot.
- **Much of the work was already done:** when I read Part 2, I recognized that much of the problem had already been solved.

### Refinements agreed in discussion

- **Connections as edges.** Each individual connection is represented as an edge with its own state, not just each tile as a shape.
- **Union-Find components.** The connected pieces of circuit established so far are tracked with Union-Find.
- **No premature closed circuits.** No connection may close a circuit that leaves some tiles out.
- **Keep going.** Propagation continues until every trace is determined, or until no further edge can be decided.

We prototyped these rules independently on both official Part 2 examples. Both were repaired completely, with the expected grids and printing times, without guessing or backtracking.

### Reusing Part 1

[`part2.py`](part2.py) imports from [`part1.py`](part1.py) and does not change it:
- **Shared definitions:** the input path, the parser, the direction vectors and their opposites, the shape-to-directions table, and `ContradictionError`.
- **The first step:** Part 1's `repair_grid`, which also runs `check_known_traces`. The Part 2 graph is built from the board Part 1 returns.
- **The total:** Part 1's `printing_time`.

Every known trace, whether it was given or repaired by Part 1, fixes all of its edges: its two directions are connected and the others are forbidden.

### The grid graph

| Element | Representation |
| --- | --- |
| Vertex | One per non-obstruction tile, numbered in reading order. Obstructions are not vertices |
| Edge | One per pair of orthogonally adjacent vertices. There are no edges off the board, into obstructions or between diagonal neighbours |
| Edge number | Each edge is numbered once, by its upper or left tile. Both tiles refer to that number, so "A connects to B" and "B connects to A" are the same edge with one state |
| Incident edges | For each vertex, a dictionary from direction to edge number, in the order up, right, down, left |

On a rectangular grid each vertex has at most four edges and each edge two ends, so E ≤ 2V.

### Three edge states

| State | Meaning |
| --- | --- |
| `UNKNOWN` | Not decided yet |
| `CONNECTED` | The connection must exist |
| `FORBIDDEN` | The connection cannot exist |

**States change in one direction only.** An edge can go from `UNKNOWN` to `CONNECTED` or to `FORBIDDEN`, and never changes again.
- **One place for changes:** every change goes through the solver's `decide` method.
- **Repeats do nothing:** deciding an edge again with the same state does nothing and is not counted.
- **Opposites are contradictions:** deciding it with the opposite state raises `ContradictionError`, naming the edge and the reasons for both decisions.

### The two degree rules

For each tile, `connected` counts its connected edges, and `available` counts its connected and unknown edges.

| Rule | When | Then |
| --- | --- | --- |
| 1 | `connected == 2` | Forbid every remaining unknown edge: the tile already has its two connections |
| 2 | `available == 2` | Connect every remaining unknown edge: both are needed to reach two connections |
| Contradiction | `connected > 2` or `available < 2` | Raise `ContradictionError` |

**These rules add nothing to Part 1 on their own.** Each fires only when a tile's shape is fully determined, which is exactly when Part 1's local rule repairs it.
- **Rule 1 and Part 1:** rule 1 fires on two connections, which Part 1 sees as two required directions.
- **Rule 2 and Part 1:** rule 2 fires on exactly two available directions, which Part 1 sees as exactly two directions that are not forbidden.
- **What the benchmark's ablation shows:** run on the board Part 1 returns, rules 1 and 2 alone decided no further edge on any board. Every edge Part 2 decides comes from rule 3, or from rules 1 and 2 acting on what rule 3 decided.

### Preventing premature circuits

**Rule 3.** An unknown edge whose two tiles are already in the same component of connected edges would close a circuit. If that component has fewer than all V tiles, the edge is forbidden:
- **Why:** once a closed circuit has formed, every tile on it has its two connections, so it can never join the remaining tiles.
- **The only allowed circuit:** a circuit through every tile.
- **Different components:** an edge joining two different components merges them, and is never forbidden by this rule.
- **The final circuit:** an edge closing a component that already holds every tile is the final circuit, and is allowed. Its tiles must still satisfy the degree rules.
- **A required premature circuit:** if a connection that rule 2 or a known trace requires would close a premature circuit, that is a contradiction.

### Union-Find

[`UnionFind`](part2.py) is a small class of its own, tested independently:
- **Representatives:** each component is identified by a representative, found by following parent pointers.
- **Path compression:** every element passed on the way to the representative is pointed directly at it.
- **Union by size:** the smaller component is attached under the larger one's representative, and the sizes are added.
- **What is counted:** sizes count tiles, that is vertices, not board positions, so obstructions are never included.

How the solver uses it:
- **Start:** every tile begins as its own component.
- **On every new connection:** `join` finds both tiles' representatives.
  - **Different representatives:** the components are merged.
  - **The same representative:** the edge closes a circuit. That is allowed only if the component holds all V tiles; otherwise it is a contradiction.
- **Only connected edges merge.** Forbidden and unknown edges never do. A repeated decision changes nothing, so a component is never merged twice.

### Path ends: how rule 3 is scheduled

Rule 3 is not local: a merge can make an unknown edge far from the new connection close a circuit. The example below is a test board of 3 × 4 tiles:
- **Two paths:** the upper path runs from `a` along row 1, and the lower path from `b` along row 3.
- **The new connection:** it joins them on the right, between rows 1 and 2 of column 4.
- **The effect:** `a` and `b` become the two ends of one path of 10 tiles. They are neighbours, so the edge between them must be forbidden, although neither of them is next to the new connection.

```text
row 1   F--7
row 2   ab.|
row 3   .L-J
```

**A worklist of tiles alone would miss this,** because neither tile of that edge changed. Instead of scanning every unknown edge after each round, the solver uses this fact:

**Before the final circuit closes, every component is a single tile or a simple path.**
- **Why:** no tile has more than two connections, and no circuit has closed. A graph with both properties is a set of paths.
- **The ends:** a path has exactly two ends, its only tiles with fewer than two connections. A single tile is both ends of its own component.

**The only edge that rule 3 must forbid itself is the edge between a path's two ends.**
- **Interior tiles:** an unknown edge between two tiles of the same component that touches an interior tile, which already has two connections, is forbidden by rule 1 anyway. That tile was scheduled when it reached two connections.
- **What is left:** a same-component unknown edge not touching an interior tile joins the path's two ends.

**I proposed this scheduling in my specification**, as a more efficient alternative to rescanning the unknown edges, to be used if it could be expressed cleanly and verified independently. It is used here, and the reference checks it against rescanning.

**So the solver keeps each component's two ends, stored at its representative, and checks them after every merge.**
- **Where the ends are:** a new connection joins an end of each path, because both of its tiles had at most one connection before it.
- **The new ends:** the merged path's ends are the two other ends.
- **The check:** if the new ends are orthogonal neighbours, their edge is unknown and the path holds fewer than V tiles, that edge is forbidden at once, by rule 3, inside the same `decide` call.
- **Why this is enough:** ends change only when components merge, and every merge is followed by this check. So every rule 3 deduction is found when it becomes possible, with no scan over the board.

**The closing check is a safety net.** With path ends tracked, a connection inside a proper component cannot happen without an earlier contradiction:
- **At an interior tile:** it would give that tile a third connection;
- **Between the two ends:** that edge was already forbidden by rule 3.

So the same-component check in `join` cannot be reached in normal operation. It is kept because a mandatory connection that closes a proper component is one of the contradictions the design requires to be detected, and this check detects it without relying on rule 3. A test exercises it with rule 3's path-end check switched off.

### Implementation

| Function or class | Role |
| --- | --- |
| `UnionFind` | Disjoint sets with path compression and union by size; counts its `find` operations |
| `TraceGraph` | Vertices, canonical edges and incident edges for a board; `edge_between` finds the edge joining two tiles |
| `CircuitSolver.decide` | The only way an edge's state changes. It checks for contradictions, updates the counts, schedules both tiles, and on a connection calls `join` |
| `CircuitSolver.join` | Merges components or closes the circuit, updates the path ends, and applies rule 3 |
| `CircuitSolver.process` | Rules 1 and 2 at one tile |
| `CircuitSolver.propagate` | Takes tiles from the worklist (`collections.deque`) until it is empty |
| `CircuitSolver.board` | Reads each tile's shape from its two connected edges, using the inverse of Part 1's shape table |
| `check_single_circuit` | The independent validation of a complete board (see below) |
| `validate_repair` | Checks that every original trace and obstruction is unchanged, then calls `check_single_circuit` |
| `repair_circuit` | Part 1's repair, the graph, known traces, propagation, reconstruction and validation |
| `solve`, `main` | The printing time; the command line |

**Decisions made during implementation:**
- **Forbidden edges first.** Known traces are applied in two passes, every forbidden edge before any connection. Otherwise rule 3, which runs as connections join paths, could forbid an edge before the trace that rules it out did. The board would be the same, but the statistics would credit rule 3 with edges the traces decide. Without this, an already complete benchmark board reported about 1,400 rule 3 deductions.
- **Exit status 2 for a stall.** A stall gets its own exit status, so that it can be told apart from an error (status 1); my specification asked only for a nonzero status.
- **The worklist starts again.** After the known traces are applied, the worklist is replaced by every tile, once each.
- **Messages name the cause.** A contradiction message names the decision that caused it, for example: "row 2, column 1: fewer than two connections remain possible once the connection between row 2, column 1 and row 2, column 2 is forbidden (rule 3: it would close a circuit that leaves out other tiles)".
- **Statistics.** `repair_circuit` returns a `CircuitStatistics`. Every edge is decided at most once, by exactly one reason: a known trace, rule 1, rule 2 or rule 3. So the edges always add up: E = known + rule 1 + rule 2 + rule 3 + unknown.
- **The caller's board is not changed.** Part 1 already repairs a copy, and the reconstruction makes another.

### Solved, contradiction or stalled

| Outcome | When | Result | Command line |
| --- | --- | --- | --- |
| Solved | Every edge is decided and the independent validation passes | The repaired board and its statistics | Prints only the printing time; exit status 0 |
| Contradiction | The decisions show that no single circuit is possible. For example: more than two connections, fewer than two possible, opposite decisions on one edge, a required connection closing a premature circuit, or known traces forming separate circuits | `ContradictionError`, a kind of `ValueError` | `Error: …` on stderr; exit status 1, as for any invalid input |
| Stalled | No rule can decide another edge, but some edges are still unknown | `PropagationStalled`, which is deliberately **not** a `ValueError`, and keeps the solver and statistics for diagnostics | `Stalled: …` on stderr; exit status 2 |

**A stall is not a proof that the board is impossible:** it means only that these rules have run out of deductions. The message says so, and reports:
- how many connections are undecided, out of how many;
- how many tiles have fewer than two connections, and where the first one is;
- how many separate pieces the decided connections form.

No answer is printed after a stall, and Part 1's partial total is never used for Part 2.

**Boards without traces.** A board with no traces at all, only obstructions, has no circuit. It is rejected as a contradiction ("the board has no traces, so it has no circuit"). This is an implementation decision: the puzzle does not cover it.

### Final independent circuit validation

Before the total is calculated, the repaired board is checked again by `validate_repair`. It uses neither Union-Find nor the edge states:
1. **Preservation:** every original trace and obstruction is unchanged.
2. **Every tile is a trace:** every non-obstruction tile holds one of the six shapes.
3. **Every connection is valid:** each stays on the board, never enters an obstruction, and is returned by the neighbour.
4. **One circuit:** the walk starts at the first trace and follows the circuit tile by tile, always leaving by the connection it did not arrive by. It must return to its start after exactly as many steps as there are traces.

**Why the walk proves a single circuit:**
- **Disjoint circuits:** steps 2 and 3 give every trace exactly two reciprocal connections, so the traces form disjoint closed circuits.
- **Only one:** the walk follows the one through the first trace. It visits every trace only if there is no other.
- **The underlying fact:** a finite, nonempty, connected graph in which every vertex has degree two is a single cycle.

A test makes Union-Find wrongly report every component as complete. Rule 3 then never fires, and two separate circuits are both allowed to close. The validation still rejects the result ("the circuit through row 1, column 1 has 4 traces, but the board has 8").

### Official examples

Both Part 2 examples, and Part 1's complete circuit, are reproduced exactly: every grid and every total. The tests start both from the original damaged boards and from Part 1's partially repaired boards, with the same results.

| Board | Vertices V | Edges E | Known edges | Unknown after known traces | Rule 1 | Rule 2 | Rule 3 | Merges | Printing time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Example 1 (6 × 6) | 34 | 54 | 33 | 21 | 7 | 9 | 5 | 33 | 662,985 |
| Example 2 (10 × 10) | 98 | 172 | 135 | 37 | 12 | 18 | 7 | 97 | 2,663,193 |
| The already completed circuit | 8 | 8 | 8 | 0 | 0 | 0 | 0 | 7 | 50,104 |

- **Known edges** are the edges fixed by known traces on the board Part 1 returns, including the traces Part 1 repaired.
- **One circuit each time:** every board ends as a single component: V − 1 merges, then the connection that closes the circuit.
- **Small numbers of rule 3 decisions go a long way:** in Example 1, 5 rule 3 decisions, with the degree rules acting on them, decide all 21 remaining edges.

Example 1, from Part 1's board to the circuit:

```text
F-7#F7      F-7#F7
L.....      L7|FJ|
F..JF.  →   FJLJFJ
L..7..      L7F7L7
F.....      FJ|L7|
L-J#LJ      L-J#LJ
```

### Correctness

**Edge states are monotonic.** Every edge starts unknown and receives at most one decision, through `decide`, which never changes a decided edge. An opposite decision is a contradiction, and a repeated one does nothing.

**Every decision is sound.** Assume that the board has at least one valid completion: a single circuit through every tile that agrees with every known trace. Then every decision holds in every such completion:
- **Known traces:** the completion uses exactly the connections they make.
- **Rule 1:** every tile has exactly two connections in the completion. If two of its edges are already connected, its other edges are not.
- **Rule 2:** if only two of its edges can still be connected, both are.
- **Rule 3:** connecting the edge would close a circuit through fewer than all tiles. Every tile on that circuit would then have its two connections, so it could never reach the others. The completion is a single circuit through every tile, so it does not use that edge.
- **Induction:** each decision removes no valid completion. So, by induction over the decisions, every valid completion of the original board satisfies every decision. The same argument shows that a reported contradiction means there is no valid completion.

**The components are exact.** Union-Find merges two components exactly when an edge becomes connected and its tiles were in different components. Nothing else merges them. So two tiles share a representative exactly when connected edges join them, and a component's size is its number of tiles.

**The path ends are exact.** Before the final closure, every component is a single tile or a simple path, as shown above, and its stored ends are its tiles with fewer than two connections.
- **By induction over merges:** a new connection joins an end of each of two paths. The merged path's ends are their two other ends, which is exactly what `join` stores.
- **What makes this hold:** connections inside a component never happen before the final closure, because each would be a contradiction.
- **Independent confirmation:** a test compares components and ends with a breadth-first search on stalled planted boards. It checks every component of every such board.

**Rule 3 is applied completely.** Every unknown edge inside a proper component is eventually forbidden:
- **If it touches an interior tile:** rule 1 forbids it when that tile is processed.
- **If it joins the two ends:** rule 3 forbids it immediately after the merge that made them the ends.

So when the worklist is empty, no rule can decide another edge. The repeated-sweep reference applies rule 3 to every unknown edge in every round, and reaches the same edge states on every board tested.

**Termination.**
- **Decisions:** there are finitely many edges, and every decision permanently decides one, so there are at most E decisions.
- **Worklist entries:** the worklist starts with V entries and receives two entries per decision after that, so at most V + 2E entries are ever added. Every iteration removes one, so propagation ends.
- **Rule 3 inside a decision:** it can trigger one further decision, which is a forbidden edge and so cannot merge again. The nesting is at most two deep.
- **Checked on every board:** the tests and the benchmark check processed = enqueued ≤ V + 2 × (E − known edges).

**The final circuit is correct.** A finite, nonempty, connected graph in which every vertex has degree two is a single cycle. The independent validation checks exactly this on the reconstructed board before the total is calculated.

**Processing order does not change the result.**
- **Rules 1 and 2:** their conditions, once true, stay true until they have acted.
- **Rule 3:** its condition "fewer than V tiles" can stop holding only when the component grows. A component grows through one of its ends, which then has two connections, so rule 1 forbids the old end-to-end edge anyway.
- **What is tested:** a test runs the solver taking tiles from the worklist in random order, and every alternative order in the mutation controls passes every test.

**What this does not establish.** The three rules are sound, but not complete:
- **Stalls are possible:** a fixed point may leave edges undecided even when exactly one valid circuit exists.
- **Impossibility can go undetected:** a board with no valid circuit can stall instead of being rejected.

Both happen, as the examples under Limitations show. Propagation is not a general Hamiltonian-cycle solver: deciding whether a grid graph has a Hamiltonian cycle is NP-complete in general (Itai, Papadimitriou and Szwarcfiter, 1982).

### Independent reference testing

The tests include a reference solver that applies the same three rules, but with different scheduling and different component tracking:

| | Production | Reference |
| --- | --- | --- |
| Starting point | The board Part 1 returns | The original damaged board. No Part 1 code is used, since rules 1 and 2 subsume Part 1's rule |
| Graph | Numbered edges and incident dictionaries | Its own: edges keyed by their two tiles' positions, with its own shape table |
| Rules 1 and 2 | One tile at a time from a worklist | Repeated full sweeps: every tile is examined against the same state, and all decisions are applied together after the sweep. Opposite decisions in one sweep are a contradiction |
| Components | Union-Find, updated as edges connect | Recomputed from scratch after every sweep, by breadth-first search over connected edges. There is no Union-Find and no path ends |
| Rule 3 | The edge between a path's two ends, after every merge | Every unknown edge inside the same component, if that component has fewer than V tiles, examined after every sweep |
| Premature circuits | Contradictions as decisions are made | A component with as many connected edges as tiles, but fewer than V tiles, is a contradiction |

The comparisons check outcomes (solved, stalled or contradiction), every edge's final state, and, when solved, the grid and printing time.

| Comparison | Boards | Result |
| --- | ---: | --- |
| Official examples | 3 | Same grids and printing times |
| Planted boards: five kinds, 2 to about 20 tiles a side, 10 to 100 percent damage | 250 | 170 solved and 80 stalled by both; none rejected. Same outcome and the same state for every edge on every board. Of 34,912 edges, 27,649 were decided, and every one agrees with the planted circuit. Every solved board is the planted circuit |
| Perturbed boards: planted, damaged 20 to 80 percent, then one tile replaced at random | 300 | 46 solved, 10 stalled and 244 contradictions, with the same outcome and edge states from both on every board |
| Random processing order | 60 | Taking tiles from the worklist in random order gives the same outcome and edge states |
| Count identities | 150 | E = known + rule 1 + rule 2 + rule 3 + unknown; merges = V − components; processed = enqueued ≤ V + 2 × (E − known); connected edges = merges, plus 1 for the closing connection |

Benchmark C below repeats the comparison on 15 larger boards, up to 40 × 40, with the same agreement.

**The planted boards are repaired correctly.** A separate test repairs 100 planted boards, 20 of each kind, with 10 to 50 percent damage. 95 were solved, each exactly as planted, and 5 stalled: 4 serpentine boards and 1 winding one.

**How the planted boards are made.** Every board starts as one complete circuit, which `reference_single_circuit` checks independently before any damage is applied. A valid Part 1 board may hold several loops, so it is not automatically a planted Part 2 board. Five constructions are used:
- **Winding:** Part 1's 2 × 2 loop-merging generator, over a region of cells grown at random so that it is connected. With every possible merge made, a spanning tree of merges leaves exactly one loop.
- **Around obstructions:** the same, with only 40 to 90 percent of the cells open.
- **Serpentine:** a circuit that snakes along the rows and returns up the first column, sometimes transposed.
- **Ring:** a single rectangular ring around obstructions.
- **Padded:** a winding circuit surrounded by rows and columns of obstructions.

Board sizes range from 2 to about 20 tiles a side, and damage densities from 0 to 100 percent, with fixed seeds.

### Exhaustive tiny-board oracle

For tiny boards (up to 4 × 4), a test-only backtracking search enumerates every single-circuit completion. It extends Part 1's completion enumerator with a breadth-first check for one circuit. Production never searches.

The test runs 1,500 trials with a fixed seed:
- **Odd trials** damage a randomly chosen single-circuit completion of a tiny blank board, by 30 to 100 percent. When the blank board has no circuit, the trial is skipped; 367 were.
- **Even trials** fill a board of 2 to 4 rows and columns with random tiles, obstructions and damage. Most of these have no valid circuit.

| Production's outcome | Boards | What the oracle confirmed |
| --- | ---: | --- |
| Solved | 379 | Exactly one single-circuit completion, equal to production's board |
| Stalled | 27 | Every decided edge has the same state in every completion |
| Contradiction | 727 | No completion |

**Every board without a completion was rejected.** There were 727 such boards, and all 727 were reported as contradictions; every stalled board had at least one completion. On boards this small, no impossible board stalled. The impossible board under Limitations, with 15 tiles, is larger than any board here.

The oracle does not require every forced edge to be found: stalled boards may leave edges undecided that are the same in every completion.

### Testing

[`test_part2.py`](test_part2.py) has 67 tests, using only the official examples and synthetic boards. They run in about one second. Part 1's tests are unchanged.

| Group | Tests | What is covered |
| --- | ---: | --- |
| Graph | 6 | Vertex numbering; edge counts against a direct count; no diagonal, off-board or obstruction edges; one number per edge, shared by both tiles; `edge_between`; one-tile and one-row boards |
| Edge states | 6 | Known traces' connected and forbidden edges; one state seen from both tiles; idempotent repeats; opposite decisions; conflicting known traces; the inverse shape table |
| Union-Find | 7 | Single elements; merges, sizes and transitivity; repeated unions; path compression on a hand-built chain; union by size in both argument orders; separate instances; random unions against relabelled components |
| Degree rules | 7 | Rules 1 and 2; more than two connections; fewer than two available; several possibilities; idempotent processing; a strip solved by successive deductions |
| Premature circuits | 9 | Circuits of 4 and 6 tiles with other tiles left; a required premature circuit; separate complete circuits; joining components; the final circuit closing; component sizes that exclude obstructions; a merge forbidding a distant edge; the closing check as a safety net |
| Path ends | 4 | Single tiles; extending and merging paths; repeated decisions; agreement with breadth-first search on stalled planted boards |
| Repair | 11 | The official examples from both starting points; an already complete circuit; the `F...7` example; planted boards of every kind; boards Part 1 leaves unfinished; odd numbers of tiles; disconnected regions; narrow boards; boards without traces; repeated calls and an unchanged input; preserved originals |
| Stalls | 4 | An open 4 × 4 board, with its exact message; a board with one circuit that still stalls; an impossible board that stalls; stalled planted boards deciding only planted edges |
| Validation | 4 | Valid circuits; every kind of invalid board; wrong reconstructions; validation that does not trust Union-Find |
| Reference | 5 | The official examples; planted boards; perturbed boards; random processing order; consistent counts |
| Oracle | 1 | Tiny boards against every single-circuit completion |
| Command line | 3 | Exact official outputs; errors, with exit status 1; a stall, with exit status 2. Every test uses a temporary file |

**Avoiding long assertion output.** Comparisons of whole boards use `first_difference` or a single equality test with a short message. A failing mutant then reports a few lines, not a diff of every edge.

### Mutation testing

Forty deliberate changes were made to copies of `part2.py` outside the repository: 31 defects, and 9 equivalent alternatives as controls.
- **Setup:** each copy ran with unchanged copies of `part1.py` and both test files, and no `input.txt`.
- **Limits:** each of the 67 test methods ran in its own process, with a 10-second limit and a 1 GB memory guard, six at a time. The whole experiment took 52 seconds.
- **No timeouts:** no test reached the time limit or the memory guard, so every catch below is a failed assertion or an unexpected exception.
- **Safety:** `part2.py` and `test_part2.py` were checksummed before and after, and never changed.

In the table, "errors" are tests stopped by an exception they did not expect, rather than by a failed assertion. The second column names the defect from my specification that each change implements.

| Deliberate change | Defect specified | Category | Tests that caught it (of 67) |
| --- | --- | --- | ---: |
| Obstructions included as vertices | Include obstructions as vertices | Functional | 25 (15 errors) |
| Two diagonal directions added to the graph | Include diagonal edges | Functional | 23 (5 errors) |
| Each tile's side of a connection numbered as a separate edge | Treat reciprocal directions as independent edge states | Functional | 38 (21 errors) |
| Opposite decisions ignored instead of raising an error | Permit conflicting state assignments | Functional | 2 |
| Forbidden edges merge components | Merge components using forbidden edges | Functional | 24 (20 errors) |
| Unknown edges merge components | Merge components using unknown edges | Functional | 21 (15 errors) |
| Known traces not applied | Ignore established trace constraints | Functional | 19 (9 errors) |
| Rule 1 omitted | Omit rule 1 | Functional | 18 (16 errors) |
| Rule 2 omitted | Omit rule 2 | Functional | 12 (7 errors) |
| Rule 1 applied after one connection | Use incorrect connected-degree thresholds | Functional | 24 (17 errors) |
| Forbidden edges still counted as available | Count forbidden edges as available | Functional | 15 (7 errors) |
| More than two connections not detected | Fail to detect degree contradictions | Functional | 1 |
| Fewer than two possible connections not detected | Fail to detect degree contradictions | Functional | 3 (1 error) |
| Only one tile of a decided edge scheduled | Schedule only one endpoint after an edge change | Functional | 8 (4 errors) |
| Rule 3 and the closing check both removed | Omit premature-cycle detection | Functional | 19 (10 errors) |
| Rule 3's path-end check removed | Skip the endpoint adjacency check | Functional | 15 (7 errors) |
| Closing check removed from `join` | Allow every same-component connection; forget to check a mandatory edge for premature closure | Functional | 1 |
| Every circuit rejected, including the final one | Reject every cycle, including the final circuit | Functional | 21 (16 errors) |
| Component size compared with every board position | Compare component size with the number of cells, including obstructions | Functional | 17 (13 errors) |
| Each union adds one to the size, not the absorbed component's size | Maintain incorrect component sizes | Functional | 19 (11 errors) |
| Union skipped when components join | Skip necessary unions | Functional | 26 (10 errors) |
| Union returns the absorbed representative | Apply incorrect union representative updates | Functional | 21 (7 errors) |
| Rule 3 checked only when a new end is a tile of the new connection | Ignore distant cycle deductions after a merge | Functional | 7 (2 errors) |
| Path ends set to the new connection's tiles | Maintain incorrect path endpoints | Functional | 19 (7 errors) |
| Path compression removed | None: an efficiency change to Union-Find | Efficiency | 1 |
| An empty worklist treated as a solution | Treat an empty worklist as proof of completion | Functional | 15 (14 errors) |
| Part 1's total returned after a stall | Return a partial Part 1 answer after stalling | Functional | 1 |
| Rule 3, the closing check and the walk's length check all removed | Accept multiple disconnected circuits | Functional | 21 (7 errors) |
| Final validation omitted | Omit final connectivity validation | Functional | 1 |
| Shapes read from the opposite directions | Reconstruct a shape using the wrong directions | Functional | 22 (19 errors) |
| Obstructions overwritten in the repaired board | Overwrite an original trace (see below) | Functional | 18 (17 errors) |

**Every defect was caught.**
- **The closing check is caught by one test, as expected.** With path ends tracked, a connection inside a proper component cannot happen without an earlier contradiction (see Path ends).
  - **First run:** this defect survived every test.
  - **Why a test was added:** the design requires a mandatory connection that closes a proper component to be detected, so a test now exercises the check with rule 3's path-end check switched off.
- **Some defects are caught by one test, because only one test reaches them.**
  - **More than two connections:** caught only by the test that checks this error directly. Every other test still passed, so in those tests the boards it matters for were rejected another way, for example by Part 1's repair, which runs first.
  - **Part 1's total after a stall:** only the command-line stall test calls `solve` on a board that stalls.
  - **Final validation omitted:** with the rest of the code correct, the validation never finds anything to reject. Only the test that sabotages Union-Find, so that two separate circuits are allowed to close, shows that it is needed.
  - **Path compression removed:** an efficiency change, with the same results. Only the white-box test of compression notices it.
- **Ignoring opposite decisions is caught by 2 tests.** These are the direct test, and the test of a required premature circuit. The conflicting-known-traces test no longer catches it: because forbidden edges are applied first, that board is now reported as a tile with fewer than two possible connections, which this defect does not affect.
- **An original trace cannot be overwritten on its own here.**
  - **Why:** every tile's shape is rebuilt from its edges, and known traces fix their edges. So an original trace changes only if the reconstruction itself is wrong.
  - **What covers it:** the defect that reads shapes from the opposite directions, which rewrites every corner, original or repaired. The obstruction defect covers the rest of the board.
  - **How both are caught:** by the preservation check in `validate_repair`, and by the result tests.

**The nine controls:**

| Alternative | Result |
| --- | --- |
| A stack instead of a queue | Passes every test |
| The initial worklist reversed | Passes every test |
| A tile's unknown edges decided in reverse order | Passes every test |
| The second tile of a decided edge scheduled first | Passes every test |
| Union by rank instead of by size | Passes every test |
| Edges numbered from their lower or right tile | Passes every test |
| Part 1's local repair skipped, keeping only its known-trace check | Same results. Fails only the 2 tests that check Part 1 runs first: the number of tiles Part 1 repairs, and Part 1's own message for a 3 × 3 board with no possible shape |
| Components found by searching the connected edges at every new connection, instead of Union-Find | Passes every result test. Fails 7 tests that inspect the solver's Union-Find state and path ends, or replace parts of them |
| Rule 3 by scanning every unknown edge each time the worklist empties, instead of path ends | Passes every result test. Fails 4 tests that make decisions directly, without running propagation, and expect rule 3 to have acted at the moment of the merge |

**Equivalent results, different costs.** The last two controls are the reference's approach to components and to rule 3. They give the same results, at the higher cost measured in Benchmark C. Path compression is the opposite case: removing it is a defect in cost only, so it is listed with the defects, as an efficiency change.

**The experiments changed four assertions and one test, and added one test.**
- **Four result-level assertions rejected a legitimate wording.** They required a premature circuit to be reported as a rule 3 decision. The scanning control reports the same contradiction when the closing connection is made ("closes a circuit"), which is equally correct. They now accept either wording; the tests that drive the solver directly still check the exact one.
- **The random-order test bypassed propagation.**
  - **The problem:** it replaced `propagate` itself, so it also replaced any change made to propagation, and failed under the scanning control for that reason.
  - **The fix:** it now only takes tiles from the worklist in random order.
- **The added test** exercises the closing check, as described above.
- **A production change followed, and the experiment was run again.**
  - **The change:** the known traces are now applied forbidden edges first (see Implementation).
  - **Its effect on the tests:** the conflicting-known-traces test now expects the message this produces.
  - **Which run is reported:** the counts above are from that final run.

### Synthetic performance measurements

[`benchmark_part2.py`](benchmark_part2.py) generates its own boards and never reads `input.txt`. It took about a minute and a half on the development machine.

**The boards.** Every board is built as one complete circuit with the test suite's generators, confirmed as one circuit by an independent breadth-first search, and only then damaged, with a fixed seed.
- **Even sizes:** the generator builds circuits from 2 × 2 cells, so heights and widths are even, and 24 × 40 replaces the suggested 25 × 40.
- **Obstructions:** cells left out of the circuit become obstructions. That is 10 percent of the cells on most boards, and 40 percent on the board with many obstructions. The long winding path, a serpentine circuit, has none.
- **Damage:** each tile is damaged with a fixed probability:
  - 10 percent for mostly undamaged boards;
  - 20 percent for lightly damaged boards, the board with many obstructions and the long winding path;
  - 30, 60 and 100 percent for moderately, highly and fully damaged boards.

**What is checked:**
- **Against the planted circuit:** every decided edge is compared with it, and every solved board must equal it.
- **The edge counts add up:** E = known + rule 1 + rule 2 + rule 3 + unknown.
- **The worklist bound holds:** processed = enqueued ≤ V + 2 × (E − known).

**How things are counted.** Each edge is counted once, when it is first decided, under the reason that decided it. Repeating a decision is not counted.
- **Edge decisions:** rules 1, 2 and 3 together. Edges fixed by known traces, including traces Part 1 repaired, are not included.
- **Merges / finds:** successful unions, and calls to `find`.
- **Worklist entries:** V at the start, plus two for each edge decided during propagation. Every entry was processed.

**How things are measured:**
- **Timing:** each time is the best of several runs of `repair_circuit` on the text. That includes parsing, Part 1's repair, propagation, reconstruction and the final validation. Short operations are repeated in batches of at least 0.05 seconds.
- **Stalled boards:** these are timed up to the stall.
- **Memory:** peak memory was measured with `tracemalloc` in a separate run, so tracing does not affect the timings.

**A. Official examples.** Through `solve`, which also calculates the printing time, the two examples took ---: ms and 0.269 ms, and the already completed circuit 0.787 ms. Their counts are in the table under Official examples.

**B1. Board characteristics at 100 × 100.**

| Board | Vertices V | Edges E | Damaged | Repaired by Part 1 | Damaged entering Part 2 | Edge decisions | Degree deductions | Rule 3 deductions | Merges / finds | Worklist entries | Unknown at end | Status | Time (ms) | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Already complete | 9,000 | 17,780 | 0 | 0 | 0 | 0 | 0 | 0 | 8,999 / 35,998 | 9,000 | 0 | solved | 65.5 | 7.6 MB |
| Mostly undamaged | 9,000 | 17,766 | 923 | 923 | 0 | 0 | 0 | 0 | 8,999 / 35,998 | 9,000 | 0 | solved | 66.3 | 7.6 MB |
| Lightly damaged | 9,000 | 17,764 | 1,800 | 1,775 | 25 | 27 | 20 | 7 | 8,999 / 35,998 | 9,042 | 0 | solved | 66.9 | 7.6 MB |
| Moderately damaged | 9,000 | 17,790 | 2,717 | 2,539 | 178 | 131 | 98 | 33 | 8,974 / 35,896 | 9,204 | 51 | stalled | 56.1 | 7.6 MB |
| Highly damaged | 9,000 | 17,782 | 5,410 | 2,795 | 2,615 | 684 | 511 | 173 | 7,614 / 30,456 | 10,074 | 2,728 | stalled | 55.3 | 7.4 MB |
| With many obstructions | 6,000 | 11,794 | 1,212 | 1,192 | 20 | 20 | 14 | 6 | 5,999 / 23,998 | 6,030 | 0 | solved | 45.6 | 5.1 MB |
| Long winding path | 10,000 | 19,800 | 1,936 | 1,892 | 44 | 36 | 27 | 9 | 9,996 / 39,984 | 10,054 | 8 | stalled | 59.8 | 8.5 MB |
| Fully damaged (stalls) | 9,000 | 17,780 | 9,000 | 31 | 8,969 | 30 | 17 | 13 | 72 / 288 | 9,048 | 17,694 | stalled | 24.7 | 7.4 MB |

The boards:
- **Already complete:** no damage at all, measuring the fixed cost.
- **Mostly undamaged:** Part 1 repairs every damaged tile, so Part 2 has nothing left to decide.
- **Fully damaged:** every tile damaged, so the rules have almost nothing to start from.

**B2. Increasing board size.**

| Board | Size | Vertices V | Edges E | Damaged | Repaired by Part 1 | Damaged entering Part 2 | Edge decisions | Degree deductions | Rule 3 deductions | Merges / finds | Worklist entries | Unknown at end | Status | Time (ms) | Time per tile (µs) | Peak memory |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mostly undamaged | 10 × 10 | 88 | 156 | 12 | 12 | 0 | 0 | 0 | 0 | 87 / 350 | 88 | 0 | solved | 0.6 | 6.8 | 33 kB |
| Mostly undamaged | 24 × 40 | 864 | 1,662 | 92 | 92 | 0 | 0 | 0 | 0 | 863 / 3,454 | 864 | 0 | solved | 6.2 | 7.2 | 590 kB |
| Mostly undamaged | 50 × 50 | 2,248 | 4,388 | 249 | 249 | 0 | 0 | 0 | 0 | 2,247 / 8,990 | 2,248 | 0 | solved | 16.5 | 7.3 | 1.8 MB |
| Mostly undamaged | 100 × 100 | 9,000 | 17,766 | 923 | 923 | 0 | 0 | 0 | 0 | 8,999 / 35,998 | 9,000 | 0 | solved | 66.2 | 7.4 | 7.6 MB |
| Mostly undamaged | 250 × 250 | 56,248 | 111,906 | 5,625 | 5,617 | 8 | 8 | 5 | 3 | 56,247 / 224,990 | 56,260 | 0 | solved | 423.5 | 7.5 | 48.6 MB |
| Mostly undamaged | 500 × 500 | 225,000 | 448,792 | 22,347 | 22,303 | 44 | 44 | 32 | 12 | 224,999 / 899,998 | 225,066 | 0 | solved | 1,748.3 | 7.8 | 197.5 MB |
| Lightly damaged | 10 × 10 | 88 | 156 | 19 | 19 | 0 | 0 | 0 | 0 | 87 / 350 | 88 | 0 | solved | 0.6 | 6.8 | 33 kB |
| Lightly damaged | 24 × 40 | 864 | 1,656 | 164 | 164 | 0 | 0 | 0 | 0 | 863 / 3,454 | 864 | 0 | solved | 6.2 | 7.2 | 589 kB |
| Lightly damaged | 50 × 50 | 2,248 | 4,382 | 452 | 444 | 8 | 8 | 5 | 3 | 2,247 / 8,990 | 2,260 | 0 | solved | 16.7 | 7.4 | 1.8 MB |
| Lightly damaged | 100 × 100 | 9,000 | 17,764 | 1,800 | 1,775 | 25 | 27 | 20 | 7 | 8,999 / 35,998 | 9,042 | 0 | solved | 67.5 | 7.5 | 7.6 MB |
| Lightly damaged | 250 × 250 | 56,248 | 111,898 | 11,176 | 11,006 | 170 | 151 | 113 | 38 | 56,238 / 224,952 | 56,474 | 20 | stalled | 356.4 | 6.3 | 48.6 MB |
| Lightly damaged | 500 × 500 | 225,000 | 448,896 | 44,479 | 43,613 | 866 | 833 | 622 | 211 | 224,976 / 899,904 | 226,268 | 47 | stalled | 1,469.7 | 6.5 | 196.9 MB |
| Fully damaged (stalls) | 10 × 10 | 88 | 154 | 88 | 6 | 82 | 5 | 3 | 2 | 14 / 56 | 96 | 138 | stalled | 0.3 | 3.4 | 32 kB |
| Fully damaged (stalls) | 24 × 40 | 864 | 1,664 | 864 | 9 | 855 | 4 | 2 | 2 | 19 / 76 | 870 | 1,643 | stalled | 2.4 | 2.8 | 568 kB |
| Fully damaged (stalls) | 50 × 50 | 2,248 | 4,388 | 2,248 | 17 | 2,231 | 9 | 5 | 4 | 37 / 148 | 2,262 | 4,347 | stalled | 6.1 | 2.7 | 1.7 MB |
| Fully damaged (stalls) | 100 × 100 | 9,000 | 17,780 | 9,000 | 31 | 8,969 | 30 | 17 | 13 | 72 / 288 | 9,048 | 17,694 | stalled | 24.3 | 2.7 | 7.4 MB |
| Fully damaged (stalls) | 250 × 250 | 56,248 | 111,924 | 56,248 | 73 | 56,175 | 55 | 31 | 24 | 166 / 664 | 56,336 | 111,734 | stalled | 153.0 | 2.7 | 47.0 MB |
| Fully damaged (stalls) | 500 × 500 | 225,000 | 448,822 | 225,000 | 181 | 224,819 | 185 | 107 | 78 | 433 / 1,732 | 225,302 | 448,309 | stalled | 649.0 | 2.9 | 191.2 MB |

**C. Production against the repeated-sweep reference.** Each board was given to production and to the test suite's reference.
- **Candidate cycle checks:** the unknown edges the reference examined for rule 3.
- **Sweep tile visits:** tiles × sweeps.

| Board | Size | Status | Same result | Same edge states | Sweeps | Component recomputations | Candidate cycle checks | Sweep tile visits | Worklist entries processed | Merges / finds | Reference (ms) | Production (ms) | Reference memory | Production memory |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Lightly damaged | 10 × 10 | solved | yes | yes | 2 | 2 | 0 | 176 | 88 | 87 / 350 | 0.9 | 0.64 | 85 kB | 33 kB |
| Moderately damaged | 10 × 10 | solved | yes | yes | 3 | 3 | 1 | 264 | 88 | 87 / 350 | 1.2 | 0.64 | 83 kB | 33 kB |
| With many obstructions | 10 × 10 | solved | yes | yes | 2 | 2 | 0 | 120 | 60 | 59 / 238 | 0.6 | 0.44 | 53 kB | 24 kB |
| Long winding path | 10 × 10 | solved | yes | yes | 4 | 4 | 7 | 400 | 104 | 99 / 398 | 1.6 | 0.72 | 95 kB | 38 kB |
| Fully damaged (stalls) | 10 × 10 | stalled | yes | yes | 4 | 4 | 559 | 352 | 96 | 14 / 56 | 1.2 | 0.29 | 31 kB | 32 kB |
| Lightly damaged | 20 × 20 | solved | yes | yes | 3 | 3 | 3 | 1,080 | 360 | 359 / 1,438 | 5.1 | 2.62 | 600 kB | 168 kB |
| Moderately damaged | 20 × 20 | solved | yes | yes | 4 | 4 | 22 | 1,440 | 364 | 359 / 1,438 | 6.1 | 2.67 | 588 kB | 168 kB |
| With many obstructions | 20 × 20 | solved | yes | yes | 3 | 3 | 1 | 720 | 240 | 239 / 958 | 3.3 | 1.70 | 342 kB | 102 kB |
| Long winding path | 20 × 20 | solved | yes | yes | 2 | 2 | 0 | 800 | 400 | 399 / 1,598 | 4.4 | 2.80 | 711 kB | 188 kB |
| Fully damaged (stalls) | 20 × 20 | stalled | yes | yes | 4 | 4 | 2,569 | 1,440 | 380 | 28 / 112 | 5.2 | 1.06 | 193 kB | 174 kB |
| Lightly damaged | 40 × 40 | solved | yes | yes | 4 | 4 | 16 | 5,760 | 1,444 | 1,439 / 5,758 | 25.0 | 10.56 | 2.9 MB | 1.1 MB |
| Moderately damaged | 40 × 40 | solved | yes | yes | 6 | 6 | 78 | 8,640 | 1,464 | 1,439 / 5,758 | 33.3 | 10.88 | 2.8 MB | 1.1 MB |
| With many obstructions | 40 × 40 | solved | yes | yes | 4 | 4 | 13 | 3,840 | 964 | 959 / 3,838 | 16.6 | 7.18 | 1.8 MB | 682 kB |
| Long winding path | 40 × 40 | stalled | yes | yes | 4 | 4 | 57 | 6,400 | 1,618 | 1,596 / 6,384 | 23.3 | 9.51 | 2.6 MB | 1.2 MB |
| Fully damaged (stalls) | 40 × 40 | stalled | yes | yes | 4 | 4 | 11,071 | 5,760 | 1,448 | 28 / 112 | 21.4 | 3.93 | 1.3 MB | 1.1 MB |

**D. Contribution of rule 3.** This is an experimental ablation, not a Part 2 solver. `WithoutRule3` runs rules 1 and 2 with no components and no rule 3, so it can finish a board as several separate circuits, which Part 2 does not allow.
- **Starting point:** both runs start from the board Part 1 returns.
- **Tiles determined:** tiles with two connected edges.

| Board | Vertices V | Edges unknown after known traces | Decided without rule 3 | Decided with rule 3 | Extra edges decided | Rule 3 deductions | Tiles determined without | Tiles determined with | Outcome with rule 3 | Outcome without rule 3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Part 1's F...7 example | 10 | 7 | 0 | 7 | 7 | 2 | 4 | 10 | solved | stalled |
| Two regions separated by obstructions | 8 | 0 | 0 | - | - | - | 8 | - | contradiction | all edges decided: 2 circuits |
| Official example 1 | 34 | 21 | 0 | 21 | 21 | 5 | 17 | 34 | solved | stalled |
| Official example 2 | 98 | 37 | 0 | 37 | 37 | 7 | 66 | 98 | solved | stalled |
| Mostly undamaged, 50 × 50 | 2,248 | 0 | 0 | 0 | 0 | 0 | 2,248 | 2,248 | solved | all edges decided: 1 circuit |
| Lightly damaged, 50 × 50 | 2,248 | 8 | 0 | 8 | 8 | 3 | 2,240 | 2,248 | solved | stalled |
| Moderately damaged, 50 × 50 | 2,248 | 42 | 0 | 42 | 42 | 10 | 2,207 | 2,248 | solved | stalled |
| Highly damaged, 50 × 50 | 2,248 | 786 | 0 | 195 | 195 | 48 | 1,643 | 1,789 | stalled | stalled |
| With many obstructions, 50 × 50 | 1,500 | 4 | 0 | 4 | 4 | 2 | 1,496 | 1,500 | solved | stalled |
| Long winding path, 50 × 50 | 2,500 | 12 | 0 | 12 | 12 | 4 | 2,488 | 2,500 | solved | stalled |

What the synthetic measurements show:
- **Every decision was correct, and every bound held.**
  - **Edges:** every decided edge on every board matched the planted circuit, and every solved board was the planted circuit.
  - **Counts:** the edge counts always added up, and worklist entries stayed within V + 2 × (E − known).
- **Time is linear in the number of tiles.**
  - **Solved boards:** from 88 to 225,000 tiles, mostly undamaged boards took 6.8 to 7.8 µs per tile: 1.75 seconds at 500 × 500. That is about six times Part 1's 1.0 to 1.4 µs, which is included.
  - **Most of it is a fixed cost.** At 100 × 100, the already complete board, with nothing to decide, took 65.5 ms, and the lightly damaged one, with 27 decisions, 66.9 ms.
  - **Stalled boards cost less**, about 6 µs per tile, because they stop before reconstruction and validation.
  - **Fully damaged boards cost least**, 2.7 to 3.4 µs per tile, because with almost no known traces there are few edges to decide and few merges.
- **Union-Find does four finds per merge.** A new connection calls `find` twice in `join` and twice more inside `union`, and closing the circuit adds two more. Path compression in the first pair makes the second pair take one step each.
- **Larger boards stall more often at the same damage.**
  - **At 20 percent damage:** every board up to 100 × 100 was solved, but the 250 × 250 and 500 × 500 boards stalled, with 20 and 47 edges undecided.
  - **At 30 percent:** the 100 × 100 board stalled with 51 of 17,790 edges undecided.
  - **A likely reason:** at the same density, a larger board has more damaged areas in which the rules can run out of deductions.
  - **These stalls do not mean the boards have no circuit:** every one of them has the planted circuit.
- **Memory grows linearly.**
  - **How much:** about 0.82 to 0.88 kB per tile from 100 × 100 upwards, 197.5 MB at 500 × 500. Part 1's fully damaged board of a similar size, 500 × 500, needed 23.9 MB.
  - **What holds it:** Part 2 keeps a graph, with a dictionary of incident edges for every tile, as well as Part 1's boards. How the total divides between them was not measured.
- **The reference agrees, and costs more.**
  - **Agreement:** the same outcome and the same edge states on all 15 boards, after 2 to 6 sweeps.
  - **Rule 3:** on the fully damaged boards, the reference examined 559, 2,569 and 11,071 candidate edges for rule 3, because it re-examines every unknown edge after every sweep. Production checks one pair of path ends per merge: 14, 28 and 28 merges.
  - **Time and memory:** production was 1.4 to 5.4 times faster, and used up to 3.8 times less memory.
  - **Caveat:** the reference is test code written for independence, not speed, so the operation counts are the fairer comparison.
- **Rule 3 does all of Part 2's deducing.**
  - **Rules 1 and 2 alone:** on the board Part 1 returns, they decided no edge on any board in table D, as the argument under "The two degree rules" predicts.
  - **With rule 3:** every edge decided after the known traces follows from rule 3, directly or through rules 1 and 2 acting on its decisions.
  - **Without it:** every board that needed Part 2 stalls. These are both official examples, the `F...7` board, and the lightly damaged, moderately damaged, obstruction and winding 50 × 50 boards.
  - **Highly damaged:** rule 3 decided 195 of 786 unknown edges, which was not enough to finish.
  - **Two regions:** Part 1 completes two regions separated by obstructions as two loops. Without rule 3, every edge is decided, as two separate circuits, which is not a valid Part 2 answer. With rule 3, the board is a contradiction, as it should be.

### Complexity

Let N be the number of board positions, V the non-obstruction tiles, E ≤ 2V the possible edges, and U the edges still unknown after the known traces.

| Step | Time | Why |
| --- | --- | --- |
| Parsing and Part 1's repair | O(N) | As in Part 1 |
| Graph construction | O(N) | One pass over the board; at most four directions per vertex |
| Known traces | O(V) decisions | At most four edges per trace, each decided at most once |
| Worklist | O(V + E) entries | V at the start, plus two per decision, and at most E decisions |
| One worklist entry | O(1) | At most four incident edges |
| One decision | O(α(V)) amortized | Constant work, plus for a connection two finds and a union. Path ends and `edge_between` are O(1) |
| Union-Find in total | O((V + E) α(V)) | At most V − 1 merges and O(E) finds, with path compression and union by size |
| Reconstruction | O(V) | Four incident edges per vertex |
| Independent validation | O(N) | One scan, then a walk of V steps |
| Printing time | O(N) | As in Part 1 |
| Stall diagnostics | O(V + E) | Only on a stall |
| **Overall** | **O(N + (V + E) α(V)) = O(N α(N))** | |

Here α is the inverse Ackermann function, at most 4 for any board that could exist; in practice the bound is linear.

**Space is O(N).** The space goes on:
- the parsed board and Part 1's copy;
- the vertex lookup table, a list of N entries;
- the incident dictionaries and edge lists, O(V + E);
- the edge states and reasons, O(E);
- the counts, Union-Find arrays and path ends, O(V);
- the worklist, at most V + 2E entries.

**Repeated full sweeps cost more.** The reference costs O((V + E) × T) for T sweeps, including a breadth-first search each time, and T can grow with the board. Production never scans the board for rule 3: the path-end check after each merge does that job in O(1).

**What this does not claim.** These bounds describe the agreed deduction rules, which stop at a fixed point. They say nothing about solving Hamiltonian-cycle problems in general, which this does not do.

### Limitations

- **The rules can stall on a solvable board.** This 5 × 4 board has exactly one single-circuit completion, but the three rules leave 11 connections undecided:

  ```text
  F.-.      F--7
  ...J      L7FJ
  .J.7  →   FJL7      (the only completion)
  ...|      |F7|
  L..J      LJLJ
  ```

- **The rules can stall on an impossible board.** A board of five rows of three damaged tiles has no circuit: every circuit on a grid alternates between the two colours of a chessboard, so it has an even number of tiles, and 15 is odd. None of the three rules uses that fact, so the board stalls instead of being rejected.
- **Your own input could stall.** If propagation stalls on a puzzle input, the program reports the stall and exits with status 2, without an answer. A further rule would be the next refinement to discuss; none has been added here.
- **Not a general solver.** Propagation is not a general Hamiltonian-cycle algorithm, and the linear bound applies only to these rules.
- **The measurements are synthetic.** They come from generated boards on a single machine, and vary between runs.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (both parts use it, and it is ignored by Git), then run these from the repository root:

```sh
# Solutions (each prints only the total printing time)
python3 "Day 9 - Peaceful Parlor/part1.py"
python3 "Day 9 - Peaceful Parlor/part2.py"   # repairs the whole board as one circuit

# Tests (no puzzle input needed)
python3 "Day 9 - Peaceful Parlor/test_part1.py" -v
python3 "Day 9 - Peaceful Parlor/test_part2.py" -v

# Synthetic benchmarks (optional)
python3 "Day 9 - Peaceful Parlor/benchmark_part1.py"   # about two and a half minutes
python3 "Day 9 - Peaceful Parlor/benchmark_part2.py"   # about a minute and a half
```

If Part 2's propagation stalls, `part2.py` prints no answer. It reports the stall on stderr and exits with status 2. Errors, including contradictions, exit with status 1.

## AI assistance

**Part 1.** I approached the problem geometrically, by identifying the board's corners and filling damaged corners with `F`, `7`, `L` and `J` according to their orientation. I worked out the eight boundary obstruction rules for the tiles immediately before and after an obstruction on each edge, and proposed continuing to repair the board from newly found traces, connecting known shapes with straight pipes. I suggested dividing the board around obstructions so that only affected areas would be reconsidered. In a technical discussion, we recognized that my corner and boundary rules are special cases of a single rule over each tile's four neighbours, and that corners pointing towards each other do not imply a straight run of pipes. This led to a Sudoku-like candidate elimination over the six shapes, using required, forbidden and undetermined connection states. We chose local queue-based propagation, which re-examines only the neighbours of each repair, instead of decomposing the board into regions. I specified the correctness argument to be documented, without any claim of global completeness, along with the tests, the independent full-sweep reference on planted boards, the mutation experiments and the benchmark. The following were decided during implementation:
- repairing a copy rather than the caller's board;
- allowing duplicate queue entries instead of keeping a pending set;
- the separate contradiction error and the queue statistics;
- the parsing and validation policy, and one-based positions in error messages;
- the order-independence argument;
- the two limitation examples, which were found with a test-only exhaustive search.

**Part 2.** In our Part 1 discussion we had found that the `F...7` board has two completions under Part 1's local rules. I observed that one of them is two independent circuits, which Part 2 does not allow, so the new global constraint can eliminate possibilities that local constraints cannot. When I read Part 2, I recognized that much of the problem had already been solved.

In a technical discussion, we agreed to extend the existing propagation in four ways:
- representing individual connections as edges;
- tracking connected components with Union-Find;
- preventing premature closed circuits;
- continuing until every trace is determined.

We prototyped these rules on both official Part 2 examples, which were repaired completely without guessing or backtracking.

I then specified:
- the three edge states and the rules;
- endpoint-based cycle prevention, as a more efficient alternative to rescanning, if it could be expressed cleanly and verified independently;
- the distinction between solved, contradiction and stalled, and the independent final validation;
- the tests, the reference, the oracle, the mutation experiments and the benchmarks.

The following were decided during implementation:
- applying the known traces' forbidden edges before their connections, so that rule 3 is credited only with edges the traces leave open;
- keeping the closing check in `join` as a tested safety net, although path ends make it unreachable;
- the separate `PropagationStalled` exception, its diagnostics and exit status 2;
- rejecting a board without traces;
- the statistics and their counting conventions;
- the order-independence argument;
- the limitation examples, which were confirmed with the test-only exhaustive search.

The code, tests, and documentation were written by an AI assistant (Claude, via Claude Code) working from my approach and requirements.
