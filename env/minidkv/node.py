"""One replica of the minidkv store.

A replica keeps the log of the entries it has applied, the visible
key-value state, and the version bookkeeping the replication path needs.
"""
from .store import Store


class Entry:
    """One write in the replicated log.

    `epoch` is the leader term that produced the entry; it is the fencing
    token.  `seq` is the position of the entry inside that term and restarts
    at 1 in every new term.  The pair (epoch, seq) is what the store compares.
    """

    __slots__ = ("epoch", "seq", "key", "value")

    def __init__(self, epoch, seq, key, value):
        self.epoch = int(epoch)
        self.seq = int(seq)
        self.key = key
        self.value = value

    def version(self):
        """Return the comparable version of this entry: (epoch, seq)."""
        return (self.epoch, self.seq)

    def __repr__(self):
        return "Entry(epoch=%d, seq=%d, key=%r)" % (self.epoch, self.seq, self.key)


class Node:
    """A replica of the store.

    `term` is the leader term this replica leads in; it is 0 while it is a
    follower.  `applied_version` is the newest version the replica has
    applied and `last_seq` is the highest sequence number it has ever seen.
    They are kept apart on purpose: a sequence number alone says nothing
    about which term produced it.
    """

    def __init__(self, node_id, clock):
        self.id = node_id
        self.clock = clock
        self.log = []
        self.state = Store()
        self.applied_version = (0, 0)
        self.last_seq = 0
        self.seq = 0
        self.term = 0

    def next_seq(self):
        """Return the next sequence number of this node's current term."""
        self.seq += 1
        return self.seq

    def reset_seq(self):
        """Start a new term: sequence numbers restart at 1."""
        self.seq = 0

    def apply_entry(self, entry):
        """Apply an entry to the log and the state; return True when visible."""
        self.log.append(entry)
        self.last_seq = max(self.last_seq, entry.seq)
        if entry.version() > self.applied_version:
            self.applied_version = entry.version()
        return self.state.apply(entry.version(), entry.key, entry.value)

    def prepare(self, entry):
        """Apply an entry this node produced itself as the leader."""
        return self.apply_entry(entry)

    def read(self, key):
        """Return the visible value of `key` on this replica, or None."""
        return self.state.get(key)

    def version_of(self, key):
        """Return the visible version of `key` on this replica, or None."""
        return self.state.version(key)

    def keys(self):
        """Return the visible keys on this replica, in ascending order."""
        return self.state.keys()
