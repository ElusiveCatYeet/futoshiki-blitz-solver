# Benchmark: python3 bench.py
# Times solve_batch on the hardest shape the brief allows (T=32, N=8)
# at several clue densities. Sparse batches are the slow ones: fewer
# givens means propagation settles less and search branches more.
import random
import time

from main import solve_batch
from tests import gen


def make_batch(keep, ncons, seed=7):
    rng = random.Random(seed)
    lines = ["32"]
    for _ in range(32):
        grid, cons, _ = gen(8, rng, keep, ncons)
        lines.append(f"8 {len(cons)}")
        lines += [" ".join(map(str, row)) for row in grid]
        lines += [" ".join(map(str, c)) for c in cons]
    return "\n".join(lines) + "\n"


def main():
    for keep, ncons in ((0.18, 40), (0.10, 30), (0.05, 15), (0.0, 20)):
        data = make_batch(keep, ncons)
        solve_batch(data)  # warm the per-size structure cache
        times = []
        for _ in range(7):
            t0 = time.perf_counter()
            solve_batch(data)
            times.append(time.perf_counter() - t0)
        times.sort()
        print(f"keep={keep:<5} clues={ncons:<3} "
              f"best {times[0] * 1000:6.1f} ms  "
              f"median {times[3] * 1000:6.1f} ms  (32 x 8x8)")


if __name__ == "__main__":
    main()
