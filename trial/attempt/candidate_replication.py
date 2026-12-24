"""The replication path of minidkv.

Fix for the two defects described in the task statement.

D1: the follower compared `entry.seq` with `node.last_seq`.  Sequence
numbers restart at 1 in every new term, so a follower that had applied
seq=7 of term 1 refused the first write of term 2 as stale, and an entry of
a deposed term with a high sequence number was accepted.  The comparison now
uses the whole version (epoch, seq) against the version the follower has
actually applied.

D2: the leader counted acknowledgements instead of replicas.  The transport
delivers the same acknowledgement more than once, so one follower could
fake a quorum.  The acknowledged follower ids are now collected in a set.
"""


def follower_append(node, entry):
    if entry.version() <= node.applied_version:
        return {"ok": False, "reason": "stale", "epoch": node.applied_version[0],
                "seq": entry.seq}
    node.apply_entry(entry)
    return {"ok": True, "reason": "applied", "epoch": entry.epoch, "seq": entry.seq}


def leader_replicate(leader, followers, entry, quorum, transport):
    acked = set()
    for follower in followers:
        for reply in transport(follower, entry):
            if reply.get("ok"):
                acked.add(follower.id)
    replicas = sorted(acked)
    return {"committed": (1 + len(acked)) >= quorum, "acks": len(acked),
            "replicas": replicas}
