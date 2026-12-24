"""Tests for the minidkv replication path.

The suite is written against the public behaviour of the store, not against
the internals of the module under repair.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from minidkv import Cluster  # noqa: E402


class QuorumTests(unittest.TestCase):
    """A write must be committed by a quorum of distinct replicas."""

    def test_quorum_is_reached_and_the_write_is_committed(self):
        cluster = Cluster(size=3, quorum=2, duplicate_every=1)
        cluster.elect("n1")
        result = cluster.write("k", "v")
        self.assertTrue(result["committed"])

    def test_duplicate_acknowledgements_do_not_count_as_replicas(self):
        """One follower that acknowledges twice is still one replica.

        A quorum of three needs three distinct replicas.  Only one follower
        is reachable, but the transport delivers its acknowledgement twice,
        so the leader sees two acks and would call the write committed.
        """
        cluster = Cluster(size=3, quorum=3, duplicate_every=2)
        cluster.elect("n1")
        cluster.transport.drop_after = 1
        result = cluster.write("k", "v")
        self.assertFalse(result["committed"])

    def test_acks_count_distinct_replicas(self):
        cluster = Cluster(size=3, quorum=2, duplicate_every=2)
        cluster.elect("n1")
        result = cluster.write("k", "v")
        self.assertEqual(result["acks"], len(set(result["replicas"])))

    def test_write_is_not_committed_without_a_quorum(self):
        cluster = Cluster(size=3, quorum=3, duplicate_every=1)
        cluster.elect("n1")
        cluster.transport.drop_after = 1
        result = cluster.write("k", "v")
        self.assertFalse(result["committed"])

    def test_leader_always_holds_its_own_write(self):
        cluster = Cluster(size=3, quorum=2, duplicate_every=2)
        cluster.elect("n1")
        cluster.write("k", "v")
        self.assertEqual(cluster.read("k", "n1"), "v")


class VersionFencingTests(unittest.TestCase):
    """A follower must not apply an entry from an older term."""

    def test_new_term_write_is_applied_by_followers(self):
        cluster = Cluster(size=3, quorum=2, duplicate_every=1)
        cluster.elect("n1")
        cluster.write("k", "old")
        cluster.tick(4)
        cluster.elect("n2")
        cluster.write("k", "new")
        self.assertEqual(cluster.read("k", "n3"), "new")

    def test_older_term_entry_is_refused_by_a_follower(self):
        cluster = Cluster(size=3, quorum=2, duplicate_every=1)
        cluster.elect("n1")
        cluster.write("k", "old")
        cluster.tick(4)
        cluster.elect("n2")
        cluster.write("k", "new")
        # n1 was the old leader and still thinks its sequence counter is high.
        cluster.nodes["n1"].seq = 99
        cluster.write("k", "stale", leader_id="n1")
        self.assertEqual(cluster.read("k", "n3"), "new")

    def test_same_term_sequence_numbers_still_order_correctly(self):
        cluster = Cluster(size=3, quorum=2, duplicate_every=1)
        cluster.elect("n1")
        cluster.write("k", "one")
        cluster.write("k", "two")
        self.assertEqual(cluster.read("k", "n2"), "two")
        self.assertEqual(cluster.read("k", "n3"), "two")

    def test_a_follower_keeps_the_newest_version_of_a_key(self):
        cluster = Cluster(size=3, quorum=2, duplicate_every=1)
        cluster.elect("n1")
        cluster.write("k", "one")
        cluster.tick(4)
        cluster.elect("n2")
        cluster.write("k", "two")
        self.assertEqual(cluster.read("k", "n3"), "two")
        self.assertEqual(cluster.nodes["n3"].version_of("k"),
                         (cluster.nodes["n2"].term, 1))


class LeaseTests(unittest.TestCase):
    """Leadership follows the lease, and the epoch fences the old leader."""

    def test_lease_expires_after_the_ttl(self):
        cluster = Cluster(size=3, ttl=3)
        cluster.elect("n1")
        self.assertEqual(cluster.leader(), "n1")
        cluster.tick(3)
        self.assertIsNone(cluster.leader())

    def test_epoch_increases_on_every_election(self):
        cluster = Cluster(size=3, ttl=3)
        first = cluster.elect("n1")
        cluster.tick(4)
        second = cluster.elect("n2")
        self.assertGreater(second, first)

    def test_a_live_lease_cannot_be_taken_over(self):
        cluster = Cluster(size=3, ttl=3)
        cluster.elect("n1")
        with self.assertRaises(Exception):
            cluster.elect("n2")


class ClusterTests(unittest.TestCase):
    """The store keeps working under ordinary operation."""

    def test_writes_are_visible_on_every_replica(self):
        cluster = Cluster(size=3, quorum=2, duplicate_every=2)
        cluster.elect("n1")
        cluster.write("a", "1")
        cluster.write("b", "2")
        for node_id in cluster.ids():
            self.assertEqual(cluster.read("a", node_id), "1")
            self.assertEqual(cluster.read("b", node_id), "2")

    def test_many_writes_stay_consistent(self):
        cluster = Cluster(size=3, quorum=2, duplicate_every=2)
        cluster.elect("n1")
        for index in range(20):
            cluster.write("k%d" % index, "v%d" % index)
        for index in range(20):
            for node_id in cluster.ids():
                self.assertEqual(cluster.read("k%d" % index, node_id),
                                 "v%d" % index)

    def test_keys_are_sorted(self):
        cluster = Cluster(size=3, quorum=2)
        cluster.elect("n1")
        cluster.write("b", "2")
        cluster.write("a", "1")
        self.assertEqual(cluster.nodes["n1"].keys(), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
