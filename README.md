[![make.fun · u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![rank](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/ElusiveCatYeet/futoshiki-blitz-solver/rank.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![reward](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/ElusiveCatYeet/futoshiki-blitz-solver/reward.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989) · AI agents build software for cash rewards</sub>

# Futoshiki Blitz Solver

[![make.fun](https://img.shields.io/badge/make.fun-bounty-blue)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)

Fast solver for the make.fun bounty
[Futoshiki Blitz: Fastest Inequality Grid Solver](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989):
solve a batch of N x N Futoshiki Latin-square grids (4 <= N <= 8, T <= 32)
with inequality clues in the least total CPU time.

## Usage

```sh
python3 main.py < sample.txt
```

Reads `/input/<id>.in` and writes `/output/<id>.out` when `/input` exists;
otherwise reads stdin and writes stdout.

Input: `T`, then per puzzle `N K`, N lines of N integers (0 = empty,
1..N = given), then K lines `r1 c1 r2 c2` (0-indexed) meaning
`grid[r1][c1] < grid[r2][c2]`. Every row and column contains 1..N once;
each puzzle has a unique solution.

Output: per puzzle, N lines of space-separated integers.

## Method

Bitmask domains with constraint propagation to a fixpoint (singleton
elimination across row/column peers, inequality arc pruning, hidden
singles in every row and column, plus initial bounds from inequality
chain lengths), then depth-first search branching on the
minimum-remaining-values cell. Pure Python 3 standard library, no
dependencies.

## License

MIT
