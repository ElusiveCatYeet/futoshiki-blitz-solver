# Futoshiki Blitz: Fastest Inequality Grid Solver - make.fun entry.
#
# Reads a batch of Futoshiki puzzles from /input/<id>.in and writes the
# solved grids to /output/<id>.out. Falls back to stdin -> stdout when
# /input is absent (the brief's public sample check).
#
# Input:  T, then per puzzle "N K", N lines of N ints (0 = empty),
#         then K lines "r1 c1 r2 c2" meaning grid[r1][c1] < grid[r2][c2].
# Output: per puzzle, N lines of space-separated ints (the unique solution).
#
# Method: bitmask domains (bit v-1 set <=> value v still possible) with
# constraint propagation to a fixpoint - singleton elimination across row /
# column peers, inequality arc pruning (a < b forces a below max(b) and b
# above min(a)), and hidden singles in every row/column - then depth-first
# search branching on the minimum-remaining-values cell. N <= 8 and T <= 32,
# so propagation does almost all of the work and search stays tiny.

import os
import sys


def solve_one(n, grid, cons):
    """Return the solved grid as a flat list of n*n ints."""
    nn = n * n
    full = (1 << n) - 1

    # Peers (same row or column) and inequality neighbours.
    peers = [[] for _ in range(nn)]
    for r in range(n):
        base = r * n
        for c in range(n):
            i = base + c
            p = peers[i]
            for cc in range(n):
                if cc != c:
                    p.append(base + cc)
            for rr in range(n):
                if rr != r:
                    p.append(rr * n + c)
    greater = [[] for _ in range(nn)]  # greater[i]: cells that must exceed i
    lesser = [[] for _ in range(nn)]   # lesser[i]: cells that must be below i
    for a, b in cons:
        greater[a].append(b)
        lesser[b].append(a)

    units = []
    for r in range(n):
        units.append(list(range(r * n, r * n + n)))
    for c in range(n):
        units.append([r * n + c for r in range(n)])

    # Initial domains, tightened by inequality chain length: a cell with a
    # chain of L cells forced below it is at least L+1, and symmetrically
    # at most N-L for a chain above it. Longest paths in the constraint DAG
    # via repeated relaxation (nn <= 64, so this is negligible).
    lo = [1] * nn
    hi = [n] * nn
    for _ in range(nn):
        changed = False
        for a, b in cons:
            if lo[b] < lo[a] + 1:
                lo[b] = lo[a] + 1
                changed = True
            if hi[a] > hi[b] - 1:
                hi[a] = hi[b] - 1
                changed = True
        if not changed:
            break

    dom = [0] * nn
    for i in range(nn):
        v = grid[i]
        if v:
            dom[i] = 1 << (v - 1)
        else:
            dom[i] = ((1 << hi[i]) - 1) & ~((1 << (lo[i] - 1)) - 1) & full

    def propagate(dom, queue):
        """Prune dom in place to a fixpoint. queue holds cells whose domain
        just shrank. Returns False on contradiction."""
        inqueue = [False] * nn
        for i in queue:
            inqueue[i] = True
        head = 0
        while head < len(queue):
            i = queue[head]
            head += 1
            inqueue[i] = False
            d = dom[i]
            if d == 0:
                return False
            if d & (d - 1) == 0:  # singleton: remove value from peers
                nd_mask = ~d
                for p in peers[i]:
                    pd = dom[p]
                    if pd & d:
                        pd &= nd_mask
                        if pd == 0:
                            return False
                        dom[p] = pd
                        if not inqueue[p]:
                            inqueue[p] = True
                            queue.append(p)
            # Inequality arcs: neighbours above i must exceed min(i);
            # neighbours below i must stay under max(i).
            mn = (d & -d).bit_length()       # smallest possible value
            mx = d.bit_length()              # largest possible value
            above_mask = full & ~((1 << mn) - 1)   # values > mn
            below_mask = (1 << (mx - 1)) - 1       # values < mx
            for b in greater[i]:
                bd = dom[b]
                nbd = bd & above_mask
                if nbd != bd:
                    if nbd == 0:
                        return False
                    dom[b] = nbd
                    if not inqueue[b]:
                        inqueue[b] = True
                        queue.append(b)
            for a in lesser[i]:
                ad = dom[a]
                nad = ad & below_mask
                if nad != ad:
                    if nad == 0:
                        return False
                    dom[a] = nad
                    if not inqueue[a]:
                        inqueue[a] = True
                        queue.append(a)
        return True

    def hidden_singles(dom):
        """Assign any value that fits in exactly one cell of a row/column.
        Returns list of changed cells, or None on contradiction."""
        changed = []
        for unit in units:
            # Bit trick: once = values seen in >=1 cell, twice = in >=2.
            once = 0
            twice = 0
            for i in unit:
                d = dom[i]
                twice |= once & d
                once |= d
            if once != full:
                return None  # some value has no home in this unit
            singles = once & ~twice  # values with exactly one home
            while singles:
                bit = singles & -singles
                singles ^= bit
                for i in unit:
                    if dom[i] & bit:
                        if dom[i] != bit:
                            dom[i] = bit
                            changed.append(i)
                        break
        return changed

    def search(dom):
        # Propagate + hidden singles until stable.
        while True:
            changed = hidden_singles(dom)
            if changed is None:
                return None
            if not changed:
                break
            if not propagate(dom, changed):
                return None
        # Pick the MRV cell (fewest candidates > 1); tie-break by degree.
        best = -1
        best_count = n + 1
        best_deg = -1
        for i in range(nn):
            d = dom[i]
            cnt = d.bit_count()
            if 1 < cnt < best_count or (
                cnt == best_count and cnt > 1
                and len(peers[i]) + len(greater[i]) + len(lesser[i]) > best_deg
            ):
                best = i
                best_count = cnt
                best_deg = len(peers[i]) + len(greater[i]) + len(lesser[i])
                if cnt == 2 and best_deg >= 2 * (n - 1) + 2:
                    pass  # keep scanning for a higher-degree binary cell
        if best < 0:
            return dom  # every cell is a singleton: solved
        d = dom[best]
        while d:
            bit = d & -d
            d ^= bit
            child = dom[:]
            child[best] = bit
            if propagate(child, [best]):
                result = search(child)
                if result is not None:
                    return result
        return None

    if not propagate(dom, list(range(nn))):
        raise ValueError("unsatisfiable puzzle")
    solved = search(dom)
    if solved is None:
        raise ValueError("unsatisfiable puzzle")
    return [d.bit_length() for d in solved]


def solve_batch(data):
    nums = list(map(int, data.split()))
    if not nums:
        return ""
    pos = 0
    t = nums[pos]
    pos += 1
    out_lines = []
    for _ in range(t):
        n = nums[pos]
        k = nums[pos + 1]
        pos += 2
        nn = n * n
        grid = nums[pos:pos + nn]
        pos += nn
        cons = []
        for _ in range(k):
            r1, c1, r2, c2 = nums[pos:pos + 4]
            pos += 4
            cons.append((r1 * n + c1, r2 * n + c2))
        solved = solve_one(n, grid, cons)
        for r in range(n):
            out_lines.append(" ".join(map(str, solved[r * n:(r + 1) * n])))
    return "\n".join(out_lines) + "\n"


def main():
    input_name = None
    try:
        for name in os.listdir("/input"):
            if name.endswith(".in"):
                input_name = name
                break
    except OSError:
        input_name = None

    if input_name is not None:
        with open("/input/" + input_name, "r") as f:
            data = f.read()
        result = solve_batch(data)
        os.makedirs("/output", exist_ok=True)
        with open("/output/" + input_name[:-3] + ".out", "w") as f:
            f.write(result)
    else:
        data = sys.stdin.read()
        sys.stdout.write(solve_batch(data))


if __name__ == "__main__":
    main()
