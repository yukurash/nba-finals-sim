"""Seeded RNG wrapper so games are reproducible and resumable across processes."""
import random


class RNG:
    def __init__(self, seed=None, state=None):
        self._r = random.Random()
        if state is not None:
            # state is a JSON-safe tuple-of-lists; convert back to what Random expects
            self._r.setstate(_destatify(state))
        elif seed is not None:
            self._r.seed(seed)

    def chance(self, p):
        """True with probability p (clamped to [0,1])."""
        if p <= 0:
            return False
        if p >= 1:
            return True
        return self._r.random() < p

    def random(self):
        return self._r.random()

    def randint(self, a, b):
        return self._r.randint(a, b)

    def uniform(self, a, b):
        return self._r.uniform(a, b)

    def weighted(self, items, weights):
        """Pick one item with the given (non-negative) weights."""
        total = sum(weights)
        if total <= 0:
            return self._r.choice(items)
        x = self._r.random() * total
        upto = 0.0
        for it, w in zip(items, weights):
            upto += w
            if x <= upto:
                return it
        return items[-1]

    def get_state(self):
        return _statify(self._r.getstate())


def _statify(state):
    # random.getstate() -> (version, tuple(int...), gauss_next or None)
    version, internal, gauss = state
    return [version, list(internal), gauss]


def _destatify(state):
    version, internal, gauss = state
    return (version, tuple(internal), gauss)
