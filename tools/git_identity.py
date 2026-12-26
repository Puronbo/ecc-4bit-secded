#!/usr/bin/env python3
"""Git identity: seal this repository's real commit history as a lineage.

The assumed USRT-REAL-742 follows the idea map (rank 1): a trial of the tools
on real data. The tool reads the commits reachable from a fixed end commit
(REAL-741, e7b94cf) with `git rev-list` and `git cat-file`. It does not write
to the repository.

Each git commit becomes one lineage node:

  id             the short git hash
  kind           root, commit, or merge
  parent_datums  the node datums of the git parents
  record         tree hash, author line, committer line, full message
  datum          SHA-256 of the canonical record

  real      135 commits, 6 merges, 1 root. The node check passes, the sealed
            lineage repairs a bit flip, and the anchor with root and count
            gives a small path proof for the head commit.
  cut       drop one commit in the middle: one problem at its child.
  edit      edit a commit message, update its datum, move the child link:
            the node check passes and the stored lineage datum differs.
  merge     drop one parent of a real merge commit: the record datum stays
            the same and the node check passes; the outside datum catches it.
  tail      keep the oldest 100 commits: they verify, and the anchor count
            and root catch the shorter line.
  limit     git's own SHA-1 hashes are not recomputed here. The tool seals
            the commit fields with SHA-256; it does not replace git.

Commands:
  run       run the six cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import lineage_identity as li  # noqa: E402
import path_identity as pi  # noqa: E402

REPO = os.path.dirname(HERE)
_END = "e7b94cffa6a17fe8e56196cac4749e7e4ddf363c"  # REAL-741 commit
_TAIL = 100


def git(*args, input_bytes=None):
    return subprocess.run(["git", "-C", REPO] + list(args),
                          input=input_bytes, capture_output=True,
                          check=True)


def parse_commit(body):
    text = body.decode("utf-8", "replace")
    head, _sep, message = text.partition("\n\n")
    fields = {"tree": "", "parents": [], "author": "", "committer": ""}
    for line in head.splitlines():
        if line.startswith("tree "):
            fields["tree"] = line[5:]
        elif line.startswith("parent "):
            fields["parents"].append(line[7:])
        elif line.startswith("author "):
            fields["author"] = line[7:]
        elif line.startswith("committer "):
            fields["committer"] = line[10:]
    return {"tree": fields["tree"], "parents": fields["parents"],
            "author": fields["author"], "committer": fields["committer"],
            "message": message.rstrip("\n"), "raw_size": len(body)}


def read_history(end=_END):
    """Return (order, objects): oldest first, parents before children."""
    order = git("rev-list", "--reverse", "--topo-order",
                end).stdout.decode().split()
    out = git("cat-file", "--batch",
              input_bytes=("\n".join(order) + "\n").encode()).stdout
    objects = {}
    pos = 0
    for h in order:
        nl = out.index(b"\n", pos)
        parts = out[pos:nl].decode().split()
        size = int(parts[2])
        body = out[nl + 1:nl + 1 + size]
        pos = nl + 1 + size + 1
        objects[h] = parse_commit(body)
    return order, objects


def make_nodes(order, objects):
    nodes = []
    datum = {}
    for h in order:
        c = objects[h]
        rec = {"tree": c["tree"], "author": c["author"],
               "committer": c["committer"], "message": c["message"]}
        datum[h] = bi.sha(bi.canonical(rec))
    for h in order:
        c = objects[h]
        parents = [datum[p] for p in c["parents"] if p in datum]
        kind = "root" if not parents else ("merge" if len(parents) > 1
                                           else "commit")
        rec = {"tree": c["tree"], "author": c["author"],
               "committer": c["committer"], "message": c["message"]}
        nodes.append({"id": h[:7], "kind": kind, "hash": h,
                      "parent_datums": parents, "record": rec,
                      "datum": datum[h]})
    return nodes


def seal_lineage(nodes):
    raw = bi.canonical({"nodes": nodes})
    return bi.ecc.encode_bytes64_raw_len(raw), bi.sha(raw), raw


def one_child_index(nodes):
    """Index of a commit in the middle that is a parent of one child."""
    counts = {}
    for n in nodes:
        for p in n["parent_datums"]:
            counts[p] = counts.get(p, 0) + 1
    for i in range(1, len(nodes) - 1):
        if counts.get(nodes[i]["datum"], 0) == 1:
            return i
    raise RuntimeError("no single-child commit in the middle")


def edit_commit(nodes, idx):
    """Append one line to a commit message, update datum and child links."""
    bad = copy.deepcopy(nodes)
    n = bad[idx]
    old = n["datum"]
    n["record"]["message"] += "\n(edited by the trial)"
    n["datum"] = bi.sha(bi.canonical(n["record"]))
    for m in bad:
        m["parent_datums"] = [n["datum"] if p == old else p
                              for p in m["parent_datums"]]
    return bad, old, n["datum"]


def run():
    order, objects = read_history()
    nodes = make_nodes(order, objects)
    sealed, dl, raw = seal_lineage(nodes)
    kinds = {}
    for n in nodes:
        kinds[n["kind"]] = kinds.get(n["kind"], 0) + 1
    git_raw = sum(objects[h]["raw_size"] for h in order)
    print("history: %d commits, %s, end %s (REAL-741)"
          % (len(order), ", ".join("%d %s" % (v, k)
                                    for k, v in sorted(kinds.items())),
             _END[:7]))
    print("  git commit payloads: %d bytes" % git_raw)
    print("  lineage: %d nodes, %d raw bytes, %d blocks, %d sealed,"
          " %.1f raw bytes per commit"
          % (len(nodes), len(raw), len(sealed) // 9, len(sealed),
             len(raw) / len(nodes)))
    print("  lineage is %.2f times the git payload size"
          % (len(raw) / git_raw))
    print("  node check: %s   datum %s"
          % (li.verify_nodes(nodes) or "none", dl[:16]))
    print("")

    # 1. Anchor and a path proof for the head commit.
    anchor = pi.anchor_of(nodes)
    a_seal, a_dl, a_raw = pi.seal_obj({"anchor": anchor})
    head = make_nodes([order[-1]], objects)[0]
    proof = pi.make_path(nodes, len(nodes) - 1)
    _p, p_seal, p_dl, p_raw = pi.proof_seal(nodes, len(nodes) - 1)
    print("anchor: count %d, root %s, sealed %d bytes, datum %s"
          % (anchor["count"], anchor["root"][:16], len(a_seal), a_dl[:16]))
    print("  path for head %s: %d siblings, raw %d, sealed %d, blocks %d,"
          " check %s" % (head["id"], len(proof["siblings"]), len(p_raw),
                         len(p_seal), len(p_seal) // 9,
                         pi.verify_path(proof, anchor) or "none"))
    print("  proof is %.1f times smaller than the sealed lineage"
          % (len(sealed) / len(p_seal)))
    print("")

    # 2. Drop one commit in the middle.
    i = one_child_index(nodes)
    cut = [n for n in nodes if n["id"] != nodes[i]["id"]]
    probs = li.verify_nodes(cut)
    print("cut: drop commit %s (%s)" % (nodes[i]["id"],
                                        nodes[i]["record"]["message"]
                                        .splitlines()[0][:40]))
    print("  problems: %d, at %s"
          % (len(probs), probs[0] if probs else "none"))
    print("")

    # 3. Edit a commit message and move the child link.
    bad, old, new = edit_commit(nodes, i)
    print("edit: change the message of %s, new datum, moved child link"
          % nodes[i]["id"])
    print("  old datum %s, new datum %s" % (old[:16], new[:16]))
    print("  node check: %s" % (li.verify_nodes(bad) or "none"))
    _s, bad_dl, _r = seal_lineage(bad)
    print("  stored datum %s, edited datum %s, differs: %s"
          % (dl[:16], bad_dl[:16], dl != bad_dl))
    print("  without the moved link: %s"
          % (li.verify_nodes([n for n in bad if n["id"] != nodes[i]["id"]])
             or "none"))
    print("")

    # 4. Drop one parent of a real merge commit.
    j = next(k for k, n in enumerate(nodes) if n["kind"] == "merge")
    one = copy.deepcopy(nodes)
    one[j]["parent_datums"] = one[j]["parent_datums"][:1]
    _s, one_dl, _r = seal_lineage(one)
    print("merge: %s has %d parents; drop one"
          % (nodes[j]["id"], len(nodes[j]["parent_datums"])))
    print("  record datum same: %s   node check: %s"
          % (one[j]["datum"] == nodes[j]["datum"],
             li.verify_nodes(one) or "none"))
    print("  lineage datum differs from stored: %s" % (one_dl != dl))
    print("")

    # 5. Tail: keep the oldest 100 commits.
    tail = nodes[:_TAIL]
    t_seal, t_dl, t_raw = seal_lineage(tail)
    tail_anchor = pi.anchor_of(tail)
    tail_proof = pi.make_path(tail, len(tail) - 1)
    print("tail: keep the oldest %d commits of %d" % (_TAIL, len(nodes)))
    print("  node check: %s   sealed %d bytes, datum %s"
          % (li.verify_nodes(tail) or "none", len(t_seal), t_dl[:16]))
    print("  anchor count %d against %d, root differs: %s"
          % (tail_anchor["count"], anchor["count"],
             tail_anchor["root"] != anchor["root"]))
    print("  path of its last commit against the stored anchor: %s"
          % pi.verify_path(tail_proof, anchor))
    print("")

    # 6. A flip in the sealed real lineage.
    ok = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw
    print("fault: one bit flipped in the sealed lineage")
    print("  repaired: %s   datum matches: %s   blocks: %d"
          % (ok, bi.sha(bi.ecc.decode_bytes64_raw_len(
              bi.flip_bits(sealed, [0]))) == dl, len(sealed) // 9))
    print("")
    print("real history behaves like the small models: the node check is")
    print("clean, a cut shows at one child, an edit needs the outside datum,")
    print("a merge commit does not hold its parents in its record, and the")
    print("anchor (root and count) catches a shorter line and names the")
    print("head commit with a small path.")
    return 0


def selftest():
    order, objects = read_history()
    nodes = make_nodes(order, objects)
    assert len(nodes) == 135
    assert len([n for n in nodes if n["kind"] == "merge"]) == 6
    assert len([n for n in nodes if n["kind"] == "root"]) == 1
    assert li.verify_nodes(nodes) == []
    sealed, dl, raw = seal_lineage(nodes)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw
    anchor = pi.anchor_of(nodes)
    assert anchor["count"] == 135
    proof = pi.make_path(nodes, len(nodes) - 1)
    assert pi.verify_path(proof, anchor) == []

    # A commit record holds tree, author, committer, message; not parents.
    for n in nodes:
        assert set(n["record"]) == {"tree", "author", "committer", "message"}
        assert bi.sha(bi.canonical(n["record"])) == n["datum"]
    merges = [n for n in nodes if n["kind"] == "merge"]
    assert all(len(n["parent_datums"]) == 2 for n in merges)
    root = nodes[0]
    assert root["kind"] == "root" and root["parent_datums"] == []

    # 1. A cut in the middle gives one problem at the child.
    i = one_child_index(nodes)
    cut = [n for n in nodes if n["id"] != nodes[i]["id"]]
    probs = li.verify_nodes(cut)
    assert len(probs) == 1 and probs[0].startswith("missing parent datum at ")
    child = next(n for n in nodes if nodes[i]["datum"] in n["parent_datums"])
    assert probs[0].startswith("missing parent datum at %s" % child["id"])

    # 2. An edit with a moved link passes; the outside datum differs.
    bad, old, new = edit_commit(nodes, i)
    assert old != new and li.verify_nodes(bad) == []
    _s, bad_dl, _r = seal_lineage(bad)
    assert bad_dl != dl
    assert li.verify_nodes([n for n in bad if n["id"] != nodes[i]["id"]])

    # 3. A real merge commit keeps its record datum when one parent goes.
    j = next(k for k, n in enumerate(nodes) if n["kind"] == "merge")
    one = copy.deepcopy(nodes)
    one[j]["parent_datums"] = one[j]["parent_datums"][:1]
    assert one[j]["datum"] == nodes[j]["datum"]
    assert li.verify_nodes(one) == []
    _s, one_dl, _r = seal_lineage(one)
    assert one_dl != dl

    # 4. The oldest 100 commits verify; the anchor catches the shorter line.
    tail = nodes[:_TAIL]
    assert li.verify_nodes(tail) == []
    tail_anchor = pi.anchor_of(tail)
    assert tail_anchor["count"] == 100
    assert tail_anchor["root"] != anchor["root"]
    probs = pi.verify_path(pi.make_path(tail, _TAIL - 1), anchor)
    assert any(p.startswith("count mismatch") for p in probs)
    assert any(p.startswith("root mismatch") for p in probs)

    print("selftest PASS")
    print("  135 real commits, 6 merges, 1 root: node check clean")
    print("  sealed lineage repairs a one-bit flip")
    print("  the anchor path for the head commit verifies")
    print("  dropping one commit gives one problem at its child")
    print("  an edited message with a moved link passes; datum differs")
    print("  a real merge keeps its record datum when one parent goes")
    print("  the oldest 100 commits verify; the anchor catches the tail loss")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
