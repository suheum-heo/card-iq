"""Linearize CardIQ's integer planning operations for single-threaded WebAssembly HiGHS.

This is a deliberately small adapter for planning.py and billing.py. Variables
are integral, division inputs nonnegative and products use a binary tier sum.
"""

from types import SimpleNamespace

OPTIMAL, FEASIBLE, UNKNOWN = 1, 2, 0


def expr(x):
    return x if isinstance(x, Linear) else Linear({}, int(x))


class Linear:
    def __init__(self, terms, offset=0):
        self.terms = terms
        self.offset = offset

    def __add__(self, x):
        x = expr(x)
        terms = self.terms.copy()
        for k, c in x.terms.items():
            terms[k] = terms.get(k, 0) + c
            if not terms[k]:
                del terms[k]
        return Linear(terms, self.offset + x.offset)

    __radd__ = __add__

    def __mul__(self, k):
        return Linear(
            {i: v * k for i, v in self.terms.items() if v * k}, self.offset * k
        )

    __rmul__ = __mul__

    def __neg__(self):
        return self * -1

    def __sub__(self, x):
        return self + -x

    def __rsub__(self, x):
        return -self + x

    def __le__(self, x):
        return (self - x, False)

    def __ge__(self, x):
        return (x - self, False)

    def __lt__(self, x):
        return self <= x - 1

    def __gt__(self, x):
        return self >= x + 1

    def __eq__(self, x):
        return (self - x, True)

    def Not(self):
        return 1 - self


class Constraint:
    def __init__(self, model, test):
        self.model = model
        if isinstance(test, bool):
            test = (expr(int(not test)), False)
        self.lhs, self.equal = test

    def only_enforce_if(self, flag):
        assert not self.equal
        # Relax by exactly the largest possible violation when the flag is zero.
        self.lhs = self.lhs - max(0, self.model.bounds(self.lhs)[1]) * (1 - flag)


class CpModel:
    def __init__(self):
        self.limits = []
        self.constraints = []
        self.objective = expr(0)

    def new_int_var(self, lo, hi, label):
        var = Linear({len(self.limits): 1})
        self.limits.append((lo, hi))
        return var

    def new_bool_var(self, label):
        return self.new_int_var(0, 1, label)

    def bounds(self, x):
        x = expr(x)
        low = high = x.offset
        for i, v in x.terms.items():
            a, b = self.limits[i]
            low += v * (a if v > 0 else b)
            high += v * (b if v > 0 else a)
        return low, high

    def tighten(self, y, a, b):
        i = next(iter(y.terms))
        lo, hi = self.limits[i]
        self.limits[i] = (max(lo, a), min(hi, b))

    def add(self, test):
        row = Constraint(self, test)
        self.constraints.append(row)
        return row

    def add_exactly_one(self, xs):
        self.add(sum(xs) == 1)

    def maximize(self, x):
        self.objective = expr(x)

    def add_division_equality(self, y, x, d):
        a, b = self.bounds(x)
        self.tighten(y, a // d, b // d)
        self.add(d * y <= x)
        self.add(x - d * y <= d - 1)

    def extreme(self, y, xs, minimum):
        a, b = map(expr, xs)
        f = min if minimum else max
        self.tighten(y, *map(f, self.bounds(a), self.bounds(b)))
        left, right = (a - y, b - y) if minimum else (y - a, y - b)
        self.add(left >= 0)
        self.add(right >= 0)
        flag = self.new_bool_var("left")
        self.add(left <= 0).only_enforce_if(flag)
        self.add(right <= 0).only_enforce_if(flag.Not())

    def add_min_equality(self, y, xs):
        self.extreme(y, xs, True)

    def add_max_equality(self, y, xs):
        self.extreme(y, xs, False)

    def add_multiplication_equality(self, y, xs):
        # Distribute rent over the weighted sum of binary tier indicators.
        rent, tiers = xs
        lo, hi = self.bounds(rent)
        assert lo >= 0 and not tiers.offset
        terms = []
        for i, weight in tiers.terms.items():
            assert self.limits[i] == (0, 1)
            flag = Linear({i: 1})
            v = self.new_int_var(0, hi, "conditional rent")
            self.add(v <= rent)
            self.add(v <= hi * flag)
            self.add(v >= rent - hi * (1 - flag))
            terms.append(weight * v)
        self.tighten(y, *self.bounds(sum(terms)))
        self.add(y == sum(terms))


class CpSolver:
    def __init__(self):
        self.parameters = SimpleNamespace(max_time_in_seconds=5)

    def value(self, x):
        x = expr(x)
        return x.offset + sum(v * self.solution[i] for i, v in x.terms.items())

    def solve(self, m):
        if not m.limits:
            self.solution = []
            return OPTIMAL
        import highspy as hs
        import numpy as np

        h = hs.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("threads", 1)
        h.setOptionValue("time_limit", self.parameters.max_time_in_seconds)
        h.setOptionValue("mip_rel_gap", 0.0)
        h.setOptionValue("mip_feasibility_tolerance", 1e-8)
        n = len(m.limits)
        ids = np.arange(n, dtype=np.int32)
        bounds = np.asarray(m.limits, dtype=float)
        h.addVars(n, bounds[:, 0].copy(), bounds[:, 1].copy())
        h.changeColsIntegrality(n, ids, np.ones(n, dtype=np.uint8))
        h.changeColsCost(
            n, ids, np.array([-m.objective.terms.get(i, 0) for i in ids], dtype=float)
        )
        starts, indices, coef, lower, upper = [], [], [], [], []
        for row in m.constraints:
            x = row.lhs
            starts.append(len(indices))
            indices.extend(x.terms)
            coef.extend(x.terms.values())
            lower.append(-x.offset if row.equal else -hs.kHighsInf)
            upper.append(-x.offset)
        status = h.addRows(
            len(lower),
            np.array(lower, float),
            np.array(upper, float),
            len(indices),
            np.array(starts, np.int32),
            np.array(indices, np.int32),
            np.array(coef, float),
        )
        if status == hs.HighsStatus.kError:
            return UNKNOWN
        h.run()
        sol = h.getSolution()
        if not sol.value_valid:
            return UNKNOWN
        self.solution = [round(v) for v in sol.col_value]
        # Never report a plan that fails exact integer checks after MIP tolerances.
        if any(not a <= v <= b for v, (a, b) in zip(self.solution, m.limits)):
            return UNKNOWN
        for row in m.constraints:
            v = self.value(row.lhs)
            if v > 0 or (row.equal and v):
                return UNKNOWN
        return (
            OPTIMAL if h.getModelStatus() == hs.HighsModelStatus.kOptimal else FEASIBLE
        )
