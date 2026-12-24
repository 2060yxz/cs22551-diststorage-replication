"""The replication path of minidkv.

THIS IS THE ONLY FILE THE TASK TAKER MAY EDIT.

R2 (version fencing).  A follower must apply an entry only when the entry's
    version is newer than the newest version it has already applied.  The
    version of an entry is the pair (epoch, seq): the term that produced it
    and the position inside that term.  Sequence numbers restart at 1 in every
    new term, so a sequence number on its own cannot order entries across
    terms.

R3 (quorum counting).  A write is committed when a quorum of *distinct
    replicas* hold it.  The transport is at-least-once: the same
    acknowledgement can reach the leader more than once, so the leader must
    count the replicas that acknowledged, not the acknowledgements it
    received.

Both functions below are the shipped baseline and both are wrong.
"""


def follower_append(node, entry):
    """Apply an incoming entry on a follower and answer with an acknowledgement.

    Returns a dict: {"ok": bool, "reason": str, "epoch": int, "seq": int}.
    """
    if entry.seq <= node.last_seq:
        return {"ok": False, "reason": "stale", "epoch": node.applied_version[0],
                "seq": entry.seq}
    node.apply_entry(entry)
    return {"ok": True, "reason": "applied", "epoch": entry.epoch, "seq": entry.seq}


def leader_replicate(leader, followers, entry, quorum, transport):
    """Send one entry to the followers and decide whether it is committed.

    `transport` is called as transport(follower, entry) and returns the list
    of acknowledgements that reached the leader for that follower.  Returns a
    dict: {"committed": bool, "acks": int, "replicas": list}.
    """
    acks = 0
    replicas = []
    for follower in followers:
        for reply in transport(follower, entry):
            if reply.get("ok"):
                acks += 1
                replicas.append(follower.id)
    return {"committed": (1 + acks) >= quorum, "acks": acks, "replicas": replicas}
