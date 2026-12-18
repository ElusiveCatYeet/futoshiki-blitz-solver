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

# Static per-size structure (peers / units / arc masks), built once and
# reused across the whole batch: with T <= 32 puzzles of the same N this
# avoids rebuilding identical tables for every puzzle.
_STRUCTURE = {}

# Popcount lookup for domain masks (N <= 8, so masks fit in 8 bits; the
# table is sized generously so a stray larger N still works). A list index
# beats an int.bit_count() method call in the MRV scan, which profiling
# showed running over a million times on a sparse 32-puzzle batch.
_POPCOUNT = [bin(i).count("1") for i in range(1 << 12)]


def _structure(n):
    cached = _STRUCTURE.get(n)
    if cached is not None:
        return cached
    nn = n * n
    peers = []
    for r in range(n):
        base = r * n
        for c in range(n):
            p = [base + cc for cc in range(n) if cc != c]
            p += [rr * n + c for rr in range(n) if rr != r]
            peers.append(tuple(p))
    units = [tuple(range(r * n, r * n + n)) for r in range(n)]
    units += [tuple(r * n + c for r in range(n)) for c in range(n)]
    # cell_units[i]: indices of the row unit and column unit containing i,
    # used to re-scan only the units a propagation round actually touched.
    cell_units = [(i // n, n + i % n) for i in range(nn)]
    full = (1 << n) - 1
    # Arc masks: above[mn] keeps values > mn, below[mx] keeps values < mx.
    above = tuple(full & ~((1 << mn) - 1) for mn in range(n + 1))
    below = tuple((1 << (mx - 1)) - 1 if mx else 0 for mx in range(n + 1))
    cached = (tuple(peers), tuple(units), tuple(cell_units), above, below)
    _STRUCTURE[n] = cached
    return cached


def solve_one(n, grid, cons):
    """Return the solved grid as a flat list of n*n ints."""
    nn = n * n
    full = (1 << n) - 1
    peers, units, cell_units, above_masks, below_masks = _structure(n)

    # Inequality neighbours. Duplicate clues (which would make propagation
    # redo the same arc work) are dropped; a self-clue is unsatisfiable.
    greater = [[] for _ in range(nn)]  # greater[i]: cells that must exceed i
    lesser = [[] for _ in range(nn)]   # lesser[i]: cells that must be below i
    seen = set()
    uniq_cons = []
    for a, b in cons:
        if a == b:
            raise ValueError("unsatisfiable puzzle")
        if (a, b) in seen:
            continue
        seen.add((a, b))
        uniq_cons.append((a, b))
        greater[a].append(b)
        lesser[b].append(a)
    cons = uniq_cons
    # Static MRV tie-break degree, computed once instead of per search node.
    degree = [len(peers[i]) + len(greater[i]) + len(lesser[i])
              for i in range(nn)]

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
        just shrank; on success the (grown) queue lists every cell that
        changed, which the caller uses to limit hidden-single rescans.
        Returns None on contradiction."""
        inqueue = bytearray(nn)
        for i in queue:
            inqueue[i] = 1
        head = 0
        while head < len(queue):
            i = queue[head]
            head += 1
            inqueue[i] = 0
            d = dom[i]
            if d == 0:
                return None
            if d & (d - 1) == 0:  # singleton: remove value from peers
                nd_mask = ~d
                for p in peers[i]:
                    pd = dom[p]
                    if pd & d:
                        pd &= nd_mask
                        if pd == 0:
                            return None
                        dom[p] = pd
                        if not inqueue[p]:
                            inqueue[p] = 1
                            queue.append(p)
            # Inequality arcs: neighbours above i must exceed min(i);
            # neighbours below i must stay under max(i).
            mn = (d & -d).bit_length()       # smallest possible value
            mx = d.bit_length()              # largest possible value
            above_mask = above_masks[mn]     # values > mn
            below_mask = below_masks[mx]     # values < mx
            for b in greater[i]:
                bd = dom[b]
                nbd = bd & above_mask
                if nbd != bd:
                    if nbd == 0:
                        return None
                    dom[b] = nbd
                    if not inqueue[b]:
                        inqueue[b] = 1
                        queue.append(b)
            for a in lesser[i]:
                ad = dom[a]
                nad = ad & below_mask
                if nad != ad:
                    if nad == 0:
                        return None
                    dom[a] = nad
                    if not inqueue[a]:
                        inqueue[a] = 1
                        queue.append(a)
        return queue

    def hidden_singles(dom, unit_ids):
        """Assign any value that fits in exactly one cell of a row/column.
        Only unit_ids are scanned: a unit can gain a hidden single only
        when one of its cells shrank, so rescanning untouched units (the
        old behaviour, and the profiled hot spot) is pure waste.
        Returns list of changed cells, or None on contradiction."""
        changed = []
        for uid in unit_ids:
            unit = units[uid]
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

    def dirty_units(cells):
        """Sorted row/column unit ids touched by the given cells."""
        seen = bytearray(2 * n)
        for i in cells:
            r_uid, c_uid = cell_units[i]
            seen[r_uid] = 1
            seen[c_uid] = 1
        return [uid for uid in range(2 * n) if seen[uid]]

    def search(dom, unit_ids):
        # Propagate + hidden singles until stable, rescanning only the
        # units whose cells changed in the previous round. Assignments a
        # hidden-single scan makes in other units are safe: those cells
        # seed the next propagation, whose touched units are rescanned.
        while True:
            changed = hidden_singles(dom, unit_ids)
            if changed is None:
                return None
            if not changed:
                break
            queue = propagate(dom, changed)
            if queue is None:
                return None
            unit_ids = dirty_units(queue)
        # Pick the MRV cell (fewest candidates > 1); tie-break by degree.
        best = -1
        best_count = n + 1
        best_deg = -1
        for i in range(nn):
            d = dom[i]
            cnt = _POPCOUNT[d]
            if 1 < cnt < best_count or (
                cnt == best_count and cnt > 1 and degree[i] > best_deg
            ):
                best = i
                best_count = cnt
                best_deg = degree[i]
        if best < 0:
            return dom  # every cell is a singleton: solved
        d = dom[best]
        while d:
            bit = d & -d
            d ^= bit
            child = dom[:]
            child[best] = bit
            queue = propagate(child, [best])
            if queue is not None:
                result = search(child, dirty_units(queue))
                if result is not None:
                    return result
        return None

    if propagate(dom, list(range(nn))) is None:
        raise ValueError("unsatisfiable puzzle")
    solved = search(dom, range(2 * n))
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
