"""The cluster: nodes, a lease table, a logical clock and a lossy transport.

The transport is deliberately unreliable: the same acknowledgement can reach
the leader more than once (an at-least-once transport), and messages may be
dropped.  That is what makes the two rules in `minidkv.replication`
non-trivial.
"""
from .clock import Clock
from .lease import LeaseTable
from .node import Entry, Node
from .replication import follower_append, leader_replicate


class Transport:
    """An at-least-once transport between the leader and the followers.

    `duplicate_every` says how many copies of one acknowledgement reach the
    leader for every request that is actually delivered.  With
    `duplicate_every=2` the leader sees the same acknowledgement twice, which
    is what a retrying client over a duplicating network produces.

    `drop_after` drops every request after that many delivered requests.
    """

    def __init__(self, duplicate_every=2, drop_after=None):
        self.duplicate_every = duplicate_every
        self.drop_after = drop_after
        self.sent = 0
        self.delivered = 0

    def send(self, follower, entry):
        """Deliver `entry` to `follower` and return the acknowledgements."""
        self.sent += 1
        if self.drop_after is not None and self.sent > self.drop_after:
            return []
        self.delivered += 1
        reply = follower_append(follower, entry)
        if self.duplicate_every > 1:
            return [reply] * self.duplicate_every
        return [reply]


class Cluster:
    """A cluster of `size` replicas with lease-based leadership."""

    def __init__(self, size=3, ttl=3, quorum=2, duplicate_every=2):
        self.clock = Clock()
        self.lease = LeaseTable(ttl)
        self.nodes = {}
        for index in range(size):
            node_id = "n%d" % (index + 1)
            self.nodes[node_id] = Node(node_id, self.clock)
        self.quorum = quorum
        self.transport = Transport(duplicate_every=duplicate_every)

    def ids(self):
        """Return the node ids of this cluster, in order."""
        return list(self.nodes.keys())

    def tick(self, ticks=1):
        """Advance the logical clock."""
        return self.clock.advance(ticks)

    def elect(self, node_id):
        """Make `node_id` the leader under a new epoch.

        The new leader starts a new term: its sequence numbers restart at 1.
        The previous leader keeps its own term and its own sequence counter,
        which is exactly why a version needs both parts.
        """
        epoch = self.lease.acquire(node_id, self.clock.now())
        leader = self.nodes[node_id]
        leader.reset_seq()
        leader.term = epoch
        return epoch

    def leader(self):
        """Return the node id currently holding a valid lease, or None."""
        return self.lease.current(self.clock.now())

    def write(self, key, value, leader_id=None):
        """Write `key` through the leader and replicate it.

        The entry is stamped with the writing node's own term and its own
        sequence counter, not with the cluster-wide current epoch.
        """
        leader_id = leader_id or self.leader()
        if leader_id is None:
            raise RuntimeError("no leader holds the lease")
        leader = self.nodes[leader_id]
        seq = leader.next_seq()
        entry = Entry(leader.term, seq, key, value)
        leader.prepare(entry)
        followers = [node for nid, node in self.nodes.items() if nid != leader_id]
        result = leader_replicate(leader, followers, entry, self.quorum,
                                  self.transport.send)
        result["epoch"] = leader.term
        result["seq"] = seq
        return result

    def read(self, key, node_id):
        """Read `key` from the given replica."""
        return self.nodes[node_id].read(key)
