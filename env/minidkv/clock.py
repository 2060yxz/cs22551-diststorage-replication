"""Logical clock for the simulated cluster.

Every lease decision, timeout and election is taken on this clock, never on
the wall clock, so a scenario replays identically on every machine.
"""


class Clock:
    """A monotonically increasing logical clock measured in ticks.

    The cluster never sleeps and never reads the system time: tests advance
    the clock by hand to simulate the passing of time.
    """

    def __init__(self, start=0):
        self._now = int(start)

    def now(self):
        """Return the current tick."""
        return self._now

    def advance(self, ticks=1):
        """Move the clock forward by `ticks` and return the new tick.

        Raises ValueError for a negative step: a logical clock never moves
        backwards, and a scenario that needs one is a scenario bug.
        """
        if ticks < 0:
            raise ValueError("the logical clock never moves backwards")
        self._now += int(ticks)
        return self._now
