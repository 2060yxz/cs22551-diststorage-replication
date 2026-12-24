"""The lease table: who may act as leader, and under which epoch.

A lease is held for a fixed number of ticks.  Taking over an expired lease
bumps the epoch.  The epoch is the fencing token: every write carries the
epoch of the leader that prepared it, and a replica that has already seen a
higher epoch must refuse an entry from a lower one.
"""


class LeaseHeld(Exception):
    """Raised when another node still holds a valid lease.

    The attributes carry the current holder and epoch so a caller can report
    them without asking the table again.
    """

    def __init__(self, holder, epoch):
        super().__init__("lease held by %s at epoch %d" % (holder, epoch))
        self.holder = holder
        self.epoch = epoch


class LeaseTable:
    """The cluster's single source of truth about leadership.

    The table is shared by every node of the cluster: it models the lease
    service all replicas consult, not a per-node guess.
    """

    def __init__(self, ttl=3):
        self.ttl = int(ttl)
        self.holder = None
        self.epoch = 0
        self.expiry = 0

    def acquire(self, node_id, tick):
        """Give `node_id` the lease and return the new epoch.

        Raises LeaseHeld when another node's lease is still valid at `tick`.
        Re-acquiring your own live lease is allowed and bumps the epoch, so a
        leader that wants to fence its own stale in-flight requests can.
        """
        if self.holder is not None and self.holder != node_id and tick < self.expiry:
            raise LeaseHeld(self.holder, self.epoch)
        self.epoch += 1
        self.holder = node_id
        self.expiry = tick + self.ttl
        return self.epoch

    def valid(self, node_id, tick):
        """True when `node_id` holds a lease that has not expired at `tick`."""
        return self.holder == node_id and tick < self.expiry

    def current(self, tick):
        """Return the node holding a valid lease at `tick`, or None."""
        if self.holder is not None and tick < self.expiry:
            return self.holder
        return None
