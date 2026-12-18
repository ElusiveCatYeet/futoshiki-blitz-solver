# Self-contained tests for the Futoshiki solver: python3 tests.py
#
# Generates puzzles from known Latin squares (row/column/symbol
# permutations of the cyclic square), blanks cells, adds inequality
# clues consistent with the generating solution, then verifies every
# solver output is a Latin square honouring all givens and clues.
# With many givens kept, the solution is forced and must equal the
# generating square exactly.
import random
import subprocess
import sys

from main import solve_batch, solve_one


def gen(n, rng, keep, ncons):
    base = [[(r + c) % n + 1 for c in range(n)] for r in range(n)]
    rows, cols, syms = list(range(n)), list(range(n)), list(range(1, n + 1))
    rng.shuffle(rows)
    rng.shuffle(cols)
    rng.shuffle(syms)
    sol = [[syms[base[rows[r]][cols[c]] - 1] for c in range(n)]
           for r in range(n)]
    grid = [[sol[r][c] if rng.random() < keep else 0 for c in range(n)]
            for r in range(n)]
    pairs = []
    for r in range(n):
        for c in range(n):
            if c + 1 < n:
                pairs.append(((r, c), (r, c + 1)))
            if r + 1 < n:
                pairs.append(((r, c), (r + 1, c)))
    rng.shuffle(pairs)
    cons = []
    for (r1, c1), (r2, c2) in pairs[:ncons]:
        if sol[r1][c1] < sol[r2][c2]:
            cons.append((r1, c1, r2, c2))
        else:
            cons.append((r2, c2, r1, c1))
    return grid, cons, sol


def check(n, grid, cons, flat):
    sol = [flat[r * n:(r + 1) * n] for r in range(n)]
    want = list(range(1, n + 1))
    for r in range(n):
        assert sorted(sol[r]) == want, f"row {r} not Latin: {sol[r]}"
        assert sorted(sol[i][r] for i in range(n)) == want, "col not Latin"
        for c in range(n):
            if grid[r][c]:
                assert sol[r][c] == grid[r][c], "given violated"
    for r1, c1, r2, c2 in cons:
        assert sol[r1][c1] < sol[r2][c2], "inequality violated"


def main():
    rng = random.Random(20261218)
    total = 0
    # Every size, from heavily-given to empty-with-clues-only.
    for n in (4, 5, 6, 7, 8):
        for keep, ncons in ((0.9, 2 * n), (0.3, 3 * n), (0.1, 4 * n),
                            (0.0, 5 * n)):
            for _ in range(6):
                grid, cons, sol = gen(n, rng, keep, ncons)
                flat_grid = [v for row in grid for v in row]
                flat_cons = [(r1 * n + c1, r2 * n + c2)
                             for r1, c1, r2, c2 in cons]
                solved = solve_one(n, flat_grid, flat_cons)
                check(n, grid, cons, solved)
                if keep >= 0.9:
                    assert solved == [v for row in sol for v in row]
                total += 1
    # Duplicate clues must not change the answer.
    grid, cons, _ = gen(6, rng, 0.3, 10)
    flat_grid = [v for row in grid for v in row]
    flat_cons = [(r1 * 6 + c1, r2 * 6 + c2) for r1, c1, r2, c2 in cons]
    assert solve_one(6, flat_grid, flat_cons) == \
        solve_one(6, flat_grid, flat_cons * 5)
    total += 1
    # Unsatisfiable inputs raise instead of returning garbage.
    for bad_grid, bad_cons in (
        ([1, 1] + [0] * 14, []),          # duplicate given in a row
        ([0] * 16, [(0, 0)]),             # self-inequality
        ([0] * 16, [(0, 1), (1, 0)]),     # inequality cycle
    ):
        try:
            solve_one(4, bad_grid, bad_cons)
        except ValueError:
            total += 1
        else:
            raise AssertionError("unsatisfiable puzzle not detected")
    # Batch I/O round-trip through solve_batch and through the CLI.
    grid, cons, _ = gen(5, rng, 0.4, 8)
    text = "1\n5 %d\n%s\n%s\n" % (
        len(cons),
        "\n".join(" ".join(map(str, row)) for row in grid),
        "\n".join(" ".join(map(str, c)) for c in cons))
    out = solve_batch(text)
    check(5, grid, cons, list(map(int, out.split())))
    cli = subprocess.run([sys.executable, "main.py"], input=text,
                         capture_output=True, text=True, check=True)
    assert cli.stdout == out, "CLI output differs from solve_batch"
    assert solve_batch("") == ""
    total += 3
    print(f"OK {total} checks passed")


if __name__ == "__main__":
    main()
