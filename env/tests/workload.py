"""A deterministic scenario that measures the safety of the replication path.

Two scenarios run in order, both fixed and free of randomness:

A. quorum safety.  A quorum of three needs three distinct replicas.  Only
   one follower is reachable, but the transport delivers its acknowledgement
   twice.  A write reported as committed while fewer than the quorum hold
   it is an *unsafe commit*.

B. fencing after a failover.  A new leader takes over in a new term and
   writes; the deposed leader then writes again with its own older term.
   Entries of the old term that a follower applies are *stale applied*, and
   replicas that do not show the value the new leader acknowledged are *lost
   updates*.

The counters are the budgets of `task.md` §4:

    unsafe_commits   must be 0
    stale_applied    must be 0
    lost_updates     must be 0

Run it directly:

    python3 tests/workload.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from minidkv import Cluster  # noqa: E402


def scenario_quorum():
    """A duplicated acknowledgement must not fake a quorum."""
    cluster = Cluster(size=3, ttl=3, quorum=3, duplicate_every=2)
    cluster.elect("n1")
    cluster.transport.drop_after = 1
    result = cluster.write("k", "v")
    holders = [node_id for node_id in cluster.ids()
               if cluster.read("k", node_id) == "v"]
    unsafe = 1 if result["committed"] and len(holders) < cluster.quorum else 0
    return {
        "unsafe_commits": unsafe,
        "acks_reported": result["acks"],
        "replicas_reported": len(set(result["replicas"])),
        "holders": len(holders),
        "quorum": cluster.quorum,
    }


def scenario_failover():
    """A deposed leader must not overwrite the new leader's write."""
    cluster = Cluster(size=3, ttl=3, quorum=2, duplicate_every=1)
    cluster.elect("n1")
    cluster.write("k", "v1")

    cluster.tick(4)
    cluster.elect("n2")
    cluster.write("k", "v2")
    current_term = cluster.nodes["n2"].term

    # The deposed leader keeps writing with its own, older term.
    cluster.nodes["n1"].seq = 99
    cluster.write("k", "v-stale", leader_id="n1")

    stale_applied = 0
    for node_id in cluster.ids():
        if node_id == "n1":
            continue  # the deposed leader always has its own entry
        for entry in cluster.nodes[node_id].log:
            if entry.epoch < current_term and entry.value == "v-stale":
                stale_applied += 1

    holders = [node_id for node_id in cluster.ids()
               if cluster.read("k", node_id) == "v2"]
    return {
        "stale_applied": stale_applied,
        "lost_updates": len(cluster.ids()) - len(holders),
        "holders": len(holders),
        "term": current_term,
    }


def measure():
    """Run both scenarios and return the merged counters."""
    metrics = {}
    metrics.update(scenario_quorum())
    metrics.update(scenario_failover())
    return metrics


if __name__ == "__main__":
    import json
    print(json.dumps(measure(), sort_keys=True))
