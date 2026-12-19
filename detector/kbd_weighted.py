"""KBD-R2. Fixed COH-R30 snapshot, all-zero natural Q1 only."""
import csv
import math
from pathlib import Path
from random import Random
from itertools import combinations

from threads7_audit import audit

ROOT = Path(__file__).parent
CELLS = ("android_q", "android_c", "android_minor", "ios", "win", "mac")
GRID = (.2827, .25, .30, .35, .40, .45)


def counts(include_self=False, omit28=False):
    ns = [0] * 7
    with (ROOT / "real30_cohort_sg21_audit.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            kind, label = r["sample_type"], r["stratum"]
            if r["task"] != "Q1_natural" or kind == "real_peer_max":
                continue
            if kind == "researcher_self" and not include_self or omit28 and label.endswith("_r28"):
                continue
            if int(r["sg21_r30_cand_kd_le2_flagged"]):
                raise ValueError("Nonzero Q1: stop and reassess")
            group = {"android_qwerty": 0, "android_cheonjiin": 1,
                     "android_moakey": 2, "ios": 3, "pc": 4}
            i = next((i for prefix, i in group.items() if label.startswith(prefix) or
                      (prefix.startswith("android_") and label.startswith("android_")
                       and prefix[8:] in label)), None)
            if i is None:
                if not (label.startswith("android") and "unknown" in label):
                    raise ValueError(label)
                i = 6
            ns[i] += int(r["n_represented"])
    return ns


def weights(c):
    q = (1-c)*.6352/.7173
    return [.52*q, .52*c, .52*(1-c-q), .23, .20, .05]


def exact_zero(w, n):
    """Maximize weighted risk subject to P(all zero) >= .05."""
    lo, hi = 0., 1.
    for _ in range(80):
        t = (lo+hi)/2
        cost = sum(k*max(0., math.log(a/(t*k))) for a, k in zip(w, n) if k)
        if cost > -math.log(.05):
            lo = t
        else:
            hi = t
    return sum(max(0., a-lo*k) for a, k in zip(w, n))


def summary(w, n):
    mass = sum(a for a, k in zip(w, n) if k)
    eff = mass**2 / sum(a*a/k for a, k in zip(w, n) if k)
    m = sum(k > 0 for k in n)

    def cp(alpha):
        return sum(a*(1-alpha**(1/k) if k else 1) for a, k in zip(w, n))

    return dict(covered=mass, covered19=sum(a for a, k in zip(w, n) if k >= 19),
                covered59=sum(a for a, k in zip(w, n) if k >= 59),
                observed_rate=0, missing_max=1-mass, kish=eff,
                kish_upper=1-mass*.05**(1/eff), cp_sum=cp(.05),
                bonf=cp(.05/m), exact=exact_zero(w, n))


def posterior(n, a, b, concentration, size=30000):
    """Midpoints in angle coordinates remove Jeffreys endpoint singularities."""
    rng = Random(1219)
    grid = [math.sin(math.pi*(i+.5)/4096)**2 for i in range(2048)]
    def density(u):
        likelihood = math.prod(1-u*concentration/(concentration+j)
                               for k in n for j in range(k))
        return u**(a-.5)*(1-u)**(b-.5)*likelihood
    for u in rng.choices(grid, weights=list(map(density, grid)), k=size):
        yield [rng.betavariate(u*concentration, (1-u)*concentration+k) for k in n]


def write(name, rows):
    with (ROOT / ("kbd_r2_"+name+".csv")).open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 8) if isinstance(v, float) else v
                             for k, v in row.items()})


def main():
    rows, dist = [], []
    for label, self_exp, omit in [("external", False, False), ("all", True, False),
                                  ("external_no28", False, True), ("all_no28", True, True)]:
        *base, unknown = counts(self_exp, omit)
        for c in GRID:
            w = weights(c)
            for i in (None, 0, 1, 2):
                n = base.copy()
                if i is not None:
                    n[i] += unknown
                rows.append(dict(sample=label, c=c, unknown_to="omit" if i is None else CELLS[i],
                                 **dict(zip(CELLS, n)), **summary(w, n)))
    write("bounds", rows)
    n = counts()[:-1]
    for a, b, k in [(1, 1, 10), (.5, .5, 10), (1, 4, 10), (1, 1, 1), (1, 1, 100)]:
        draws = list(posterior(n, a, b, k))
        for cell, values in zip((*CELLS, "target"), (*zip(*draws),
                [sum(x*y for x, y in zip(weights(GRID[0]), d)) for d in draws])):
            s = sorted(values)
            dist.append(dict(a=a, b=b, concentration=k, cell=cell, mean=sum(s)/len(s),
                             median=s[len(s)//2], q95=s[int(.95*len(s))-1]))
    write("posterior", dist)
    w = weights(GRID[0])
    write("synthetic", [dict(scenario=name, **dict(zip(CELLS, p)),
                            target=sum(x*y for x, y in zip(w, p)),
                            prob_zero=math.prod((1-x)**y for x, y in zip(source, n)))
                        for name, p, source in [
                            ("synthetic_empty", [0, 0, .8, 0, 0, .8], [0]*6),
                            ("synthetic_q", [.3]+[0]*5, [.3]+[0]*5),
                            ("synthetic_shift", [.1]*6, [.01]*6)]])


def combined(omit=(), include_self=False):
    ns = counts(include_self)
    for r in audit():
        if r["task"] != "Q1" or r["pid"] in omit:
            continue
        if r["sg21"]:
            raise ValueError("Nonzero public Q1")
        idx = 3 if r["os"] == "ios" else {"q": 0, "c": 1, "moakey": 2, "unknown": 6}[r["layout"]]
        ns[idx] += 1
    return ns


def worst(ns):
    return max(exact_zero(weights(c), ns) for c in GRID)


def threads_analysis():
    scenarios = dict(a=counts(), b=combined(), c=combined(include_self=True),
                     d=combined(("P2",)))
    rows, dist, sensitivity = [], [], []
    for label, ns in scenarios.items():
        *base, unknown = ns
        for c in GRID:
            for i in (None, 0, 1, 2):
                n = base.copy()
                if i is not None:
                    n[i] += unknown
                rows.append(dict(sample=label, c=c, unknown=unknown,
                                 unknown_to="omit" if i is None else CELLS[i],
                                 **dict(zip(CELLS, n)), **summary(weights(c), n)))
        for a, b, k in [(1, 1, 10), (.5, .5, 10), (1, 4, 10), (1, 1, 1), (1, 1, 100)]:
            draws = list(posterior(base, a, b, k))
            for c in GRID:
                w = weights(c)
                values = sorted(sum(x*y for x, y in zip(w, d)) for d in draws)
                dist.append(dict(sample=label, c=c, a=a, b=b, concentration=k,
                                 q95=values[int(.95*len(values))-1]))
    ids = [r["pid"] for r in audit() if r["task"] == "Q1"]
    for k in range(len(ids)+1):
        for omit in combinations(ids, k):
            n = combined(omit)[:-1]
            sensitivity.append(dict(k=k, omit="+".join(omit), exact=exact_zero(weights(GRID[0]), n),
                                    worst=worst(n)))
    write("threads_bounds", rows)
    write("threads_posterior", dist)
    write("threads_sensitivity", sensitivity)


if __name__ == "__main__":
    main()
    threads_analysis()
