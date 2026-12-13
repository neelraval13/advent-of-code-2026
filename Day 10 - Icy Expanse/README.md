# Day 10: Icy Expanse

Puzzle: <https://adventofcode.com/2026/day/10>

Robots stand in icy regions, and each one has to end up in a shelter. A region is drawn with one character per tile: `@` is a robot, `S` a shelter, `#` a time crystal that blocks movement, and `.` open ice. Blank lines separate the regions. The answer is the product of the regions' totals.

- **Part 1:** robots are instructed one at a time. A region's total is the fewest individual movements that put every robot in a shelter of its own.
- **Part 2:** every instruction is broadcast to all the robots in a region. A region's total is the fewest broadcasts after which all of them are in shelters at the same time.

## How this day was developed

This day was developed differently from the others.

1. **First version, in a chat.** Both parts were designed, implemented and tested with another AI assistant in a chat-based Python environment while I was away from my laptop. The tests and benchmarks there used only the official examples and synthetic boards.
2. **My own input, separately.** During that chat I explicitly authorized the assistant to run the solutions on my pasted puzzle input. Some of the pasted rows needed transcription corrections. Those runs were separate from the tests and benchmarks, and nothing from them is in this repository.
3. **Back at my laptop.** I ran both solutions myself on my original input, and both answers matched the earlier ones.
4. **Independent review.** The code, proofs, tests and benchmarks were then reviewed with Claude Code, without access to my input. The review kept both algorithms, corrected one small defect in Part 2's optional statistics, added 40 tests, and ran the mutation experiments and benchmarks below.

## Part 1

### My original reasoning

- **Regions first:** split the input into rectangular regions, and collect the positions of the robots, shelters and crystals in each.
- **Maze traversal:** treat each region as a maze, and find the distances with a search. I first suggested combining Dijkstra's algorithm and A*.
- **Allocation:** calculate the distance from every robot to every shelter, take the shortest pair, remove that robot and shelter, and repeat.

### Refinements agreed in discussion

**BFS is enough.** Every movement costs the same, so breadth-first search already finds shortest paths, with no priority queue. One search from a robot also gives its distance to *every* shelter. A* aims at a single target, so it has no advantage here. It became useful in Part 2.

**Greedy allocation can be suboptimal.** In `S..@S.@`, the closest pair is one step apart:

| Choice | First robot | Second robot | Total |
| --- | ---: | ---: | ---: |
| Greedy: the first robot takes the shelter next to it | 1 | 6 | 7 |
| Best: the first robot goes left | 3 | 2 | 5 |

**Minimum-cost assignment fixes this.** Choosing a different shelter for every robot with the smallest total is the assignment problem, which the Hungarian algorithm solves exactly.

### The agreed algorithm

1. Split the input into regions, and check that each is rectangular and uses only the four tiles.
2. Split each region into connected components of walkable tiles. Robots can only use shelters in their own component.
3. A component with more robots than shelters is impossible. One without robots costs nothing.
4. Run BFS from each robot to get its distance to every shelter in the component.
5. A single robot takes its nearest shelter. Several robots are assigned by the rectangular Hungarian algorithm, which allows spare shelters.
6. Add up the components, and multiply the regions. All arithmetic uses exact integers.

### Why collisions do not raise the cost

Two robots can never share a tile, so it is not obvious that independent shortest paths can all be walked. They cannot always be walked as assigned, but the *cost* is still right. The argument uses three rules: robots are interchangeable, they move one at a time, and a shelter does not hold a robot that enters it.

**No schedule can be cheaper.** When a schedule finishes, the robots are in different shelters, so it defines an assignment. Each robot has moved at least its shortest distance, so the schedule costs at least as much as the cheapest assignment.

**Some schedule is that cheap.** Take a cheapest assignment, and send one unit of flow along a shortest path for each of its pairs. At every tile, this holds:

> flow out − flow in = (1 if a robot is here now) − (1 if this shelter was chosen)

1. **Remove cycles.** Cancelling flow that runs in a circle does not change the balance at any tile.
2. **Find a robot that can move.** While flow remains, follow it backwards until no more comes in, and forwards until no more goes out. Without cycles, both ends exist. By the balance, the first tile holds a robot and the last one is empty. So somewhere between them, a tile with a robot sends flow to an empty tile.
3. **Move it.** Move that robot across that edge and remove one unit of flow from it. The move is legal, the balance still holds at both tiles, and no cycle can appear.
4. **Finish.** Each move uses up one unit. When none is left, the robots are exactly on the chosen shelters, after no more moves than the assignment's cost.

The two bounds meet, so the cheapest assignment gives the exact minimum. It also follows that a cheapest assignment never has a cycle to cancel: cancelling one would give a schedule below the lower bound.

**What this does not show:** that each robot reaches the shelter it was assigned. In the corridor `@@SS`, both assignments cost 4, but the one in which the robots would have to pass each other cannot be carried out. The other can, at the same cost. The solver returns only the cost, not a schedule.

**The rule about shelters matters.** If shelters held their robots, `@@SS` would be impossible, because the far shelter can only be reached through the near one.

The tests carry out this argument: they build the flow on random boards, play the resulting schedule move by move, and check that it is legal and has exactly the minimum length. Starting from arbitrary assignments, cycles do occur, and the schedule is never longer than the assignment's cost.

### Complexity

For a component with V tiles, R robots and S shelters, where R ≤ S, and N tiles in the region:

| Step | Time | Space |
| --- | --- | --- |
| Parsing and components | O(N) | O(N) |
| One BFS per robot | O(RV) | O(V) |
| Distance matrix | O(RS) | O(RS) |
| Hungarian assignment | O(R²S) | O(S) beyond the matrix |

These count arithmetic operations, and add up over the components. In the measurements, BFS takes almost all of the time.

## Part 2

### What changes

- **One command moves every robot** in the region. A robot that is blocked stays where it is while the others move.
- **Shelters do not hold robots.** A robot in a shelter follows the next command if it can.
- **The goal is simultaneous:** all the robots must be in shelters after the same broadcast.
- **Every broadcast costs one,** however many robots it moves.

The robots can no longer be handled separately. In `@S#.S@.`, each robot is one step from its shelter, but the answer is 3 (`LLR`): the second robot has to enter its shelter, leave it and come back.

### The approach agreed in discussion

**Search the robots' positions together.** A state is the tuple of all the robots' positions, and each state has four successors, one per command. BFS over these states would be exact, but their number is the product of the component sizes.

**This is where A\* becomes useful.** There is now a single goal state and a very large graph, so a good lower bound on the remaining broadcasts avoids most of the search.

**The lower bound comes from smaller puzzles.** Keep only some of the robots, and calculate the exact number of broadcasts *they* need from every combination of their positions. Each such table is a pattern database:
- **Individual patterns** hold one robot each: its own shortest distance.
- **Pairwise patterns** hold two robots each. They also see the conflicts between the two, and are the default.

The estimate is the **largest** value over all the patterns. They must not be added up, because one broadcast can bring several robots closer at once.

### Building a pattern with reverse BFS

Each table is filled by one BFS backwards from the goal. Walking backwards is not the same as moving in the opposite direction, because blocked moves cannot be undone. In the corridor `@.S`, consider the command *right*:

| After moving right, the robot is on | It may have come from |
| --- | --- |
| `@` (the left end) | nowhere |
| `.` (the middle) | the left end |
| `S` (the right end) | the middle, or `S` itself, blocked by the wall |

So for each command, the solver stores every position's true predecessors, including itself if it can be blocked there. The predecessors of a combined state are all the combinations of its robots' predecessors *under the same command*. Under each command, every state has exactly one successor, so a pattern with P states has exactly 4P predecessor links to follow.

Combined positions are numbered in mixed radix, and the distances are stored as 4-byte integers, with −1 for states that cannot reach the goal.

### Why the answer is optimal

Write d(s) for a pattern's distance from state s, and h(s) for the largest over all patterns.

- **h never overestimates (admissible).** The robots are in separate components, so they do not affect each other. Any solution for all of them, restricted to a pattern's robots, solves the smaller puzzle. So d(s) is at most the true distance.
- **h falls by at most one per broadcast (consistent).** If a command leads from s to t, then d(s) ≤ 1 + d(t): use that command, then the best solution from t. Taking the largest value preserves this. At the goal, h is 0.
- **Infinite distances are safe to prune.** If a pattern cannot reach its goal from s, the full puzzle cannot either, nor can any state reached from s.

With a consistent estimate, A* first takes each state from the queue at its lowest cost. So the first time the goal is taken out, its cost is optimal. If the queue runs empty, every state that might still reach the goal has been tried, and the region is impossible.

**Details of the search:**
- **Improved costs:** a state can be reached by a longer route first. It is queued again when a shorter one is found, and the outdated entry is skipped later.
- **Broadcasts that move nobody** lead back to the same state at a higher cost, so they are ignored.
- **Ties** are broken towards states with more broadcasts already made. This affects only the amount of work.

**Full-pattern shortcut.** If one pattern holds every robot, its distance at the start *is* the answer, or shows that there is none. No search is needed. With the default pairs, this applies to every region with one or two robots.

**Witness.** On request, the solver also returns a sequence of commands, read from the parent links, or by descending the full pattern one step at a time. The tests replay it on the grid. This shows that the answer can be achieved; that it is optimal rests on the argument above and on the independent reference.

### Scope

**Each component with a robot must have exactly one robot and one shelter.** Anything else is rejected with an error. This restriction is deliberate: robots sharing a component could block each other, which needs collision rules that this solver does not have. The official examples and the puzzle input I ran both satisfy it.

### Complexity

Let K be the number of robots, nᵢ the size of robot i's component, and P = n₁ × n₂ × … × n_K the number of joint states.

| Part | Time | Space |
| --- | --- | --- |
| Moves and predecessors | O(Σ nᵢ) | O(Σ nᵢ) |
| Pairwise patterns | O(Σ nᵢnⱼ) over all pairs | 4 bytes × Σ nᵢnⱼ, plus the BFS queue |
| Patterns of k robots | O(k × Σ of their products) | 4 bytes × Σ of their products |
| Search, with E states expanded | O(E × K²) for the pair lookups, plus O(E) queue operations, each O(K log E) | O(K) for each state reached and each queue entry |

- **Queue entries:** each expanded state adds at most four, so outdated entries cannot grow without limit. Each comparison can cost O(K), because ties compare the position tuples.
- **Parent links** are kept only when a witness is requested.
- **The worst case is still exponential.** E can reach P, which grows exponentially with the number of robots. The patterns usually avoid this, but do not guarantee it: one impossible region below makes the search try every state it can reach.

### Resource trade-offs

**Patterns are filled in completely before the search starts,** however easy the region is. This has two consequences.

- **Pattern sizes above two grow quickly.** There is no limit in the code: `pattern_size` is only capped at the number of robots. For six robots with 60 tiles each, size 2 needs 0.2 MB, size 3 needs 17 MB, and size 6 would try to allocate 187 GB.
- **Even the default can be large.** Two robots in components of 10,000 tiles would need a 400 MB table, although individual patterns might solve the region almost at once.

**Possible safeguards, not implemented:**

| Option | Advantage | Cost |
| --- | --- | --- |
| Refuse patterns above a fixed number of entries | A clear error instead of running out of memory | Rejects regions that a smaller pattern could solve |
| Use individual patterns when a pair's table would be too large | Still exact, since any pattern gives a valid bound | Possibly far more states to search |
| Choose the pattern size from the component sizes | Could avoid the slow cases measured below | Another rule to tune and justify |

None is needed at the size of the official examples, so the agreed algorithm is unchanged.

## Verification

### Official examples

| | Region 1 | Region 2 | Region 3 | Product |
| --- | ---: | ---: | ---: | ---: |
| Part 1 | 28 | 36 | 48 | 48,384 |
| Part 2 | 21 | 16 | 34 | 11,424 |

Individual and pairwise patterns give the same Part 2 answers. An independent forward search confirms them, and every witness replays correctly.

### Unit tests

There are 71 tests: 33 for Part 1 and 38 for Part 2. The first version had 31, which are all kept. Together they take about three seconds.

**What the review found in the original tests.** The reference searches were independent, but the random Part 2 boards were too easy. Of 200, only 2 reached a successful A* search. The others had one or two robots, which the shortcut answers, or were rejected from the patterns alone. None had crystals inside a room, and none reached the point where the search itself proves a region impossible.

**Independent references.** None of these uses the code it checks:

| Checked | Reference | Cases |
| --- | --- | --- |
| Part 1 totals | BFS over legal robot positions, with collisions | 500 random boards, and all 8,192 boards of 1 × 6 and 2 × 3 tiles |
| Assignment | All permutations; dynamic programming over sets of shelters | 300 and 250 matrices |
| BFS distances and components | Repeated relaxation of every edge | 300 boards |
| The collision argument | Schedules built from the flow and replayed | 193 boards |
| Part 2 totals | Forward BFS over joint positions, on coordinates | 200 original boards, 160 boards with crystals and 3 or 4 robots at every pattern size, and all 16,384 corridors of 7 tiles |
| Pattern distances | Backward search of a graph built only from forward moves | Every state of every subset of robots, on 12 regions |
| Admissible and consistent | The same exact distances | Every state and command, on 12 regions |

On the 160 boards with crystals, 76 were solved, 78 were rejected because of a single pair, and 6 could only be rejected by the search: every pair of robots could be synchronized, but not all of them together.

**Larger boards.** Regions with five and six robots have too many states for the forward search. They are planted instead: random broadcasts are played first, and the shelters are put where the robots end up. The tests check that different pattern sizes agree and that the witnesses work.

**A one-off larger comparison** during the review used references written separately from the test suite. It ran twice with different random seeds: on all 90,112 boards of four tiny sizes, 8,000 random Part 1 boards, 12,120 matrices, and 22,065 Part 2 comparisons. There were no differences.

### A defect found and corrected

Part 2's answers were correct, but its optional statistics were incomplete. They were not filled in for a region without robots, and the shortcut left out the number of visited states. A caller reusing one dictionary would keep an earlier region's values:

```python
stats = {}
shortest_broadcast(('@..S',), stats=stats)   # 3, with the witness RRR
shortest_broadcast(('...',), stats=stats)    # 0, but the witness was still RRR
```

Every kind of region now sets every value, and a test covers it. `solve` and the command line never use these statistics, so no answer was affected.

### Mutation testing

The first version came with seven experiments on Part 1, six of which were caught, and none on Part 2. The review ran a broader set. Deliberate changes were made to scratch copies without any puzzle input, and each was run against the tests for its own part. Each test ran in its own process, with a 10-second limit and a 1 GB memory guard. Every change was tried on both the original tests and the final ones, to see what the new tests add.

| Kind of change | Part 1 | Part 2 | Caught by the original tests | Caught now |
| --- | ---: | ---: | ---: | ---: |
| Functional defects | 24 | 31 | 50 of 55 | 55 of 55 |
| Diagnostic defects (messages, exit status, statistics) | 3 | 3 | 0 of 6 | 6 of 6 |
| Correct but slower | 0 | 3 | - | - |
| Redundant safety check removed | 0 | 1 | - | - |
| Equivalent alternatives | 7 | 9 | - | - |

In the tables below, the last two columns count the tests that failed, out of the number in brackets.

**Part 1**

| Deliberate change | Kind | Original tests (15) | All tests (33) |
| --- | --- | ---: | ---: |
| Regions added instead of multiplied | Functional | 2 | 5 |
| Only the last component of a region counted | Functional | 4 | 9 |
| Movement up missing | Functional | 4 | 10 |
| Movement right missing | Functional | 8 | 17 |
| Movement through crystals allowed | Functional | 5 | 13 |
| Movement wraps around the left and top edges | Functional | 9 | 17 |
| Every BFS step counted as two | Functional | 8 | 16 |
| Depth-first instead of breadth-first distances | Functional | 1 | 3 |
| Greedy: cheapest remaining pair first | Functional | 2 | 4 |
| Greedy: each robot in turn takes its nearest free shelter | Functional | 2 | 4 |
| Every robot takes its nearest shelter, even a taken one | Functional | 2 | 5 |
| Hungarian: row potentials not updated | Functional | 2 | 7 |
| Hungarian: column potentials not updated | Functional | 1 | 4 |
| Hungarian: column potentials updated with the wrong sign | Functional | 2 | 6 |
| Hungarian: remaining slacks not reduced | Functional | 2 | 6 |
| Hungarian: previous column not recorded | Functional | 3 | 9 |
| Hungarian: only the last column of the path reassigned | Functional | 3 | 9 |
| Only the first R shelters considered | Functional | 2 | 7 |
| A lone robot takes the first shelter, not the nearest | Functional | 2 | 3 |
| Components not separated | Functional | 4 | 11 |
| Both checks for too few shelters removed | Functional | 3 | 7 |
| Uneven rows accepted | Functional | 1 | 3 |
| Unknown tiles accepted | Functional | 1 | 3 |
| Blank lines do not separate regions | Functional | 3 | 7 |
| Early check for too few shelters removed | Diagnostic | 0 | 1 |
| Exit status 0 after an error | Diagnostic | 0 | 1 |
| Only file errors caught | Diagnostic | 0 | 1 |

**Part 2**

| Deliberate change | Kind | Original tests (16) | All tests (38) |
| --- | --- | ---: | ---: |
| Search moves only the first robot | Functional | 6 | 14 |
| Movement through crystals allowed | Functional | 7 | 19 |
| Search rejects a broadcast that blocks any robot | Functional | 6 | 11 |
| Robots stay in their shelters | Functional | 6 | 20 |
| Witness: up and down exchanged after the search | Functional | 1 | 4 |
| Witness: left and right exchanged in the shortcut | Functional | 0 | 2 |
| Each moving robot costs one instruction | Functional | 5 | 13 |
| Opposite moves instead of true predecessors | Functional | 7 | 18 |
| Blocked moves missing from the predecessors | Functional | 8 | 20 |
| Pattern lookup multiplies by the wrong size | Functional | 0 | 6 |
| Pattern construction multiplies by the wrong size | Functional | 1 | 9 |
| Pattern goal is the starting state | Functional | 6 | 18 |
| Pair pattern distances increase by two | Functional | 6 | 17 |
| Other pattern distances increase by two | Functional | 3 | 13 |
| Pattern built from the first robots, whatever its indices | Functional | 4 | 11 |
| Shortcut accepts an unreachable start | Functional | 3 | 8 |
| Pattern distances added instead of the maximum | Functional | 3 | 7 |
| Finished when any robot is in its shelter | Functional | 6 | 13 |
| Finished when all robots but the last are in shelters | Functional | 4 | 10 |
| Path cost missing from the priority | Functional | 3 | 8 |
| Largest priority first | Functional | 5 | 10 (1 timeout) |
| Improved costs rejected | Functional | 1 | 5 |
| Current entries treated as stale | Functional | 6 | 14 |
| Shortcut taken with the first pair only | Functional | 6 | 15 |
| Witness: first parent kept | Functional | 1 | 4 |
| Witness not reversed | Functional | 1 | 4 |
| Witness: shortcut takes any unvisited reachable state | Functional | 0 | 1 |
| Regions added instead of multiplied | Functional | 1 | 2 |
| Shared components accepted | Functional | 1 | 4 |
| Extra shelters accepted | Functional | 0 | 2 |
| Exhausted search returns a number | Functional | 0 | 3 |
| Pattern size not checked | Diagnostic | 0 | 1 |
| Statistics missing for a region without robots | Diagnostic | 0 | 1 |
| Exit status 0 after an error | Diagnostic | 0 | 1 |
| Unreachable projections not used to prune | Slower | 0 | 0 |
| Smallest pattern distance instead of the largest | Slower | 0 | 1 (timeout) |
| Stale entries expanded again | Slower | 0 | 0 |
| Start not checked before the search | Safety check | 0 | 0 |

**About the defects:**
- **Five functional defects survived the original Part 2 tests.** The most serious were a wrong index calculation in the pattern lookup, and a search that returned a number for an impossible region.
- **Part 1's earlier survivor is confirmed as a diagnostic change.** In the first version's experiment, removing the early check for too few shelters survived. The answers cannot change: one robot without a shelter fails on an empty minimum, and several robots are rejected by the assignment's own check. Only the message gets worse ("min() iterable argument is empty"). A command-line test now checks the message. Removing *both* checks is a functional defect, and is caught.
- **Timeouts:** one, on the largest-priority-first defect, which 9 other tests catch by assertion. No test reached the memory guard.

**Changes that are not functional defects:**
- **Correct but slower.** These pass every correctness check:
  - **Smallest pattern distance instead of the largest:** still a valid bound, but weak. Example 3 expands 8,255 states instead of 74. One test stops at the time limit.
  - **Unreachable states not pruned:** made no difference on the official examples. Impossible regions are then found by exhausting the search.
  - **Outdated queue entries expanded again:** at most 8 extra states on the boards measured.
- **The check before the search is redundant.** If the start cannot reach a pattern's goal, neither can any later state, so the search would stop after one step anyway.
- **Stopping when the goal is first generated** looks like a classic A* mistake, but is equivalent here. Let C be the optimal cost, and g the cost of the state being expanded. That state satisfies g + h ≤ C, and h ≥ 1 because it is not the goal. So the goal is generated at cost g + 1 ≤ C.

**Equivalent alternatives:**
- **Part 1, all 7 pass every test:** another order of directions; depth-first component collection; the Hungarian algorithm for single robots too; reversed robots; ties broken the other way; BFS without early stopping; assignment by dynamic programming.
- **Part 2, 7 of 9 pass every test:** stopping when the goal is generated; commands in reverse order; ties towards shorter paths; patterns in another order; individual patterns by default; positions numbered from the far end; pairs built by the general code.
- **The other two skip the agreed shortcut:** a search despite a full pattern, and Dijkstra without any estimate. Their answers are right, but they fail the two tests that require the shortcut to expand nothing. Dijkstra also reaches the time limit on the six-robot region.

## Benchmarks

Measured on my MacBook with official examples and fixed-seed synthetic boards. Times are the best of three runs, and peak memory was measured separately with `tracemalloc`. My runs of the original scripts before the review gave similar times: 117.6 ms for Part 1's largest board, and 7.2 ms and 2.4 ms for Part 2's third example.

### Part 1

| Board | Tiles | Robots | Shelters | Components and BFS (ms) | Assignment (ms) | Total (ms) | Peak memory | Movements | Extra with greedy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Open, 10 rows | 220 | 10 | 10 | 1.99 | 0.02 | 2.00 | 28 kB | 210 | 0 |
| Open, 20 rows | 840 | 20 | 20 | 15.07 | 0.06 | 15.15 | 98 kB | 820 | 0 |
| Open, 40 rows | 3,280 | 40 | 40 | 117.45 | 0.19 | 116.99 | 596 kB | 3,240 | 0 |
| 10 corridors, separated | 798 | 10 | 10 | 0.64 | 0.01 | 0.63 | 43 kB | 410 | 0 |
| 10 corridors, joined | 798 | 10 | 10 | 7.48 | 0.02 | 7.52 | 94 kB | 410 | 0 |
| 30 corridors, separated | 2,478 | 30 | 30 | 1.99 | 0.04 | 1.94 | 166 kB | 1,230 | 0 |
| 30 corridors, joined | 2,478 | 30 | 30 | 66.80 | 0.11 | 67.29 | 395 kB | 1,230 | 0 |
| 15 shelters on 30 × 30 open tiles | 900 | 15 | 15 | 12.06 | 0.11 | 12.13 | 95 kB | 112 | 20 |
| 60 shelters on 30 × 30 open tiles | 900 | 15 | 60 | 12.65 | 0.13 | 12.77 | 102 kB | 39 | 0 |
| 240 shelters on 30 × 30 open tiles | 900 | 15 | 240 | 12.98 | 0.40 | 13.33 | 133 kB | 22 | 0 |
| 0% crystals on 40 × 40 tiles | 1,600 | 20 | 30 | 28.56 | 0.27 | 28.83 | 321 kB | 127 | 26 |
| 20% crystals on 40 × 40 tiles | 1,600 | 20 | 30 | 22.41 | 0.17 | 22.66 | 231 kB | 156 | 4 |
| 35% crystals on 40 × 40 tiles | 1,600 | 20 | 30 | 14.63 | 0.13 | 14.72 | 100 kB | 174 | 4 |

- **BFS takes almost all the time.** The assignment takes 0.4 ms at most. Adding shelters hardly matters, while adding robots adds a full BFS each.
- **Components save work.** Thirty corridors take 2 ms when separated, and 67 ms when joined, because every robot then searches the whole board.
- **Greedy allocation really costs more:** up to 26 extra movements on the scattered boards.

### Part 2

| Region | Robots | Pattern size | Pattern entries | Answer | Expanded | Patterns (ms) | Search (ms) | Total (ms) | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Example 1 | 3 | 1 | 51 | 21 | 119 | 0.16 | 0.58 | 0.74 | 0.06 MB |
| Example 1 | 3 | 2 | 867 | 21 | 21 | 0.47 | 0.23 | 0.70 | 0.03 MB |
| Example 1 | 3 | 3 (full) | 4,913 | 21 | 0 | 18.60 | 0.13 | 18.74 | 0.06 MB |
| Example 2 | 4 | 1 | 68 | 16 | 120 | 0.21 | 0.78 | 0.99 | 0.06 MB |
| Example 2 | 4 | 2 | 1,734 | 16 | 28 | 0.95 | 0.36 | 1.31 | 0.05 MB |
| Example 2 | 4 | 3 | 19,652 | 16 | 16 | 74.59 | 0.27 | 74.86 | 0.16 MB |
| Example 3 | 3 | 1 | 93 | 34 | 1,260 | 0.29 | 5.65 | 5.94 | 0.36 MB |
| Example 3 | 3 | 2 | 2,883 | 34 | 74 | 1.71 | 0.59 | 2.30 | 0.09 MB |
| Example 3 | 3 | 3 (full) | 29,791 | 34 | 0 | 116.18 | 0.23 | 116.42 | 0.26 MB |
| 24 corridors | 24 | 1 | 120 | 4 | 4 | 0.41 | 0.33 | 0.74 | 0.07 MB |
| 24 corridors | 24 | 2 | 6,900 | 4 | 4 | 4.02 | 0.74 | 4.76 | 0.18 MB |
| Planted, 5 rooms of 5 × 5 | 5 | 1 | 102 | 12 | 3,641 | 0.33 | 22.37 | 22.69 | 1.20 MB |
| Planted, 5 rooms of 5 × 5 | 5 | 2 | 4,155 | 12 | 89 | 2.45 | 1.31 | 3.77 | 0.10 MB |
| Planted, 5 rooms of 5 × 5 | 5 | 3 | 84,494 | 12 | 12 | 325.49 | 0.44 | 325.93 | 0.55 MB |
| Planted, 6 rooms of 5 × 5 | 6 | 1 | 110 | 13 | 7,047 | 0.35 | 50.71 | 51.06 | 2.78 MB |
| Planted, 6 rooms of 5 × 5 | 6 | 2 | 5,028 | 13 | 373 | 2.92 | 5.67 | 8.59 | 0.22 MB |
| Impossible, 3 corridors | 3 | 1 | 15 | none | 15 | 0.05 | 0.09 | 0.14 | 0.01 MB |
| Impossible, 3 corridors | 3 | 2 | 75 | none | 0 | 0.02 | 0.04 | 0.06 | 0.01 MB |
| Impossible, 4 rooms of 4 × 4 | 4 | 1 | 52 | none | 13,350 | 0.17 | 55.13 | 55.30 | 1.76 MB |
| Impossible, 4 rooms of 4 × 4 | 4 | 2 | 1,013 | none | 13,350 | 0.56 | 63.80 | 64.36 | 1.75 MB |
| Impossible, 4 rooms of 4 × 4 | 4 | 3 | 8,762 | none | 0 | 24.95 | 0.13 | 25.09 | 0.10 MB |
| 2 open rooms of 30 × 30 | 2 | 1 | 1,800 | 58 | 58 | 5.67 | 4.98 | 10.65 | 1.12 MB |
| 2 open rooms of 30 × 30 | 2 | 2 (full) | 810,000 | 58 | 0 | 485.09 | 4.79 | 489.88 | 5.99 MB |

- **Pairs pay off on difficult regions.** On Example 3 they cut the expanded states from 1,260 to 74 and the time from 5.9 to 2.3 ms. With six robots, 7,047 states become 373, and 51 ms become 8.6 ms.
- **They cost more on easy ones.** When the individual estimate is already exact, the tables are wasted work: 4.8 ms instead of 0.7 ms for 24 corridors, and 490 ms instead of 11 ms for two open rooms of 30 × 30. Example 2 is slightly slower with pairs, although it expands fewer states.
- **Patterns of three** led straight to the goal on every solvable board measured, but building them alone took longer than the whole pairwise solution.
- **Impossible regions vary.** Two robots in opposite corridors are rejected from their table at once. In the four rooms, every pair can be synchronized, so pairs do not help: all 13,350 reachable states are tried. A pattern of three finds the conflict without any search.

The full output has more boards, and also the number of patterns, the states reached and the largest queue.

## Limitations

- **Part 2 is not a general solver** for several robots sharing a component.
- **Part 2 remains exponential** in the number of robots in the worst case, and has no limit on time or memory.
- **A region without robots has a total of zero,** which makes the product zero. The puzzle's examples do not cover this.
- **Part 1 returns only the cost,** not a schedule.
- **The timings** come from one machine and vary between runs.

## Running

Requires Python 3.10 or later. Save your own puzzle input as `input.txt` in this directory (both parts use it, and it is ignored by Git), then run these from the repository root:

```sh
# Solutions (each prints only the product; another file can be given as an argument)
python3 "Day 10 - Icy Expanse/part1.py"
python3 "Day 10 - Icy Expanse/part2.py"

# Tests (no puzzle input needed)
python3 "Day 10 - Icy Expanse/test_part1.py" -v
python3 "Day 10 - Icy Expanse/test_part2.py" -v

# Benchmarks (optional)
python3 "Day 10 - Icy Expanse/benchmark_part1.py"   # about 3 seconds
python3 "Day 10 - Icy Expanse/benchmark_part2.py"   # about 45 seconds
```

Invalid or impossible input prints a message on stderr and exits with status 1.

## AI assistance

**My ideas.** I proposed splitting the input into regions, traversing each one as a maze, calculating every robot-to-shelter distance, and allocating shelters greedily. I also suggested combining Dijkstra's algorithm and A*.

**Refined in technical discussion.** BFS replaced Dijkstra and A* in Part 1, and minimum-cost assignment replaced the greedy allocation, after a counterexample showed that greedy can fail. For Part 2, my earlier suggestion of A* became useful, and we agreed on searching the joint positions with pattern databases.

**First implementation.** Another AI assistant wrote the first version of the code, tests and documentation in a chat, working from the agreed approach.

**Independent review.** Claude, via Claude Code, then reviewed that version against my review specification. It contributed the statistics correction, the 40 additional tests, the note that an optimal assignment never has a cycle to cancel, the Part 2 mutation experiments and broader Part 1 ones, the extended benchmarks, and this revision of the documentation.

I ran both solutions on my own input, and I handle all Git operations.
