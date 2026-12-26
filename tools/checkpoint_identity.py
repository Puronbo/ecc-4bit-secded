#!/usr/bin/env python3
"""Checkpoint identity: anchors on a long line of decisions.

The assumed USRT-REAL-738 follows the depth question (REAL-736) and the idea
list that followed REAL-737. REAL-736 showed a limit: dropping the last
decisions leaves a shorter line that verifies with no problem. Only the
outside datum of the whole line catches that loss. This tool stores small
checkpoints beside the line: a list of (node id, datum) pairs taken every K
steps, sealed with the same codec.

  cost      one checkpoint is about 100 raw bytes. A list every 50 steps
            costs a small fraction of the line.
  length    a checkpoint at the last decision anchors the length of the line.
            A tail loss up to K-1 steps inside the last gap stays hidden.
  cut       a cut in the middle gives one tree problem and one checkpoint
            problem, at the same place.
  edit      an edit with a moved link still verifies the tree. A checkpoint
            at that node catches it without the outside datum of the line.
  limit     a forger who edits the node and rewrites its checkpoint passes
            every check. The outside datum of the checkpoint list catches it.

Commands:
  run       run the five cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import depth_identity as di  # noqa: E402
import lineage_identity as li  # noqa: E402

_STEPS = 200
_SPACINGS = (1, 10, 25, 50, 100)


def make_cp(node):
    """One checkpoint: the id and datum of a node, stored outside the line."""
    return {"id": node["id"], "datum": node["datum"]}


def checkpoints(nodes, every):
    """Checkpoints on every `every`-th decision, including the last one."""
    return [make_cp(n) for n in nodes[1:]
            if int(n["id"][1:]) % every == 0
            or n["id"] == "R%d" % (len(nodes) - 1)]


def seal_list(cps):
    raw = bi.canonical({"checkpoints": cps})
    return bi.ecc.encode_bytes64_raw_len(raw), bi.sha(raw), raw


def check(nodes, cps):
    """Check each checkpoint against the line. Return a list of problems."""
    by_id = {n["id"]: n for n in nodes}
    problems = []
    for cp in cps:
        n = by_id.get(cp["id"])
        if n is None:
            problems.append("missing checkpoint %s" % cp["id"])
        elif n["datum"] != cp["datum"]:
            problems.append("checkpoint mismatch at %s" % cp["id"])
    return problems


def run():
    line = di.chain(_STEPS)
    l_seal, l_dl, l_raw = di.seal(line)
    print("line: %d decisions, %d nodes, %d raw bytes, %d blocks, %d sealed"
          % (_STEPS, len(line), len(l_raw), len(l_seal) // 9, len(l_seal)))
    print("")

    # 1. Cost of a checkpoint list.
    print("every  cps  raw    sealed  bytes/cp  extra sealed  overhead")
    cp_seal = {}
    for k in _SPACINGS:
        cps = checkpoints(line, k)
        cs, cdl, craw = seal_list(cps)
        cp_seal[k] = (cs, cdl, craw, cps)
        print("%5d  %3d  %5d  %6d  %8.1f  %12d  %7.2f%%"
              % (k, len(cps), len(craw), len(cs), len(craw) / len(cps),
                 len(cs), 100.0 * len(cs) / len(l_seal)))
    print("")

    # 2. Full line and the anchored length.
    cps = checkpoints(line, 50)
    print("full line with checkpoints every 50: %d checkpoints (at %s)"
          % (len(cps), ", ".join(cp["id"] for cp in cps)))
    print("  tree problems: %s" % (li.verify_nodes(line) or "none"))
    print("  checkpoint problems: %s" % (check(line, cps) or "none"))
    print("  last checkpoint anchors %s: the line has %d decisions"
          % (cps[-1]["id"], _STEPS))
    print("")

    # 3. Tail loss: caught at the end, hidden inside the last gap.
    short = line[:176]  # 175 decisions: R1 .. R175
    probs = check(short, cps)
    print("tail: keep 175 of 200 decisions")
    print("  with checkpoints every 50 (last at R200):")
    print("    problems: %s" % probs)
    inner = [cp for cp in cps if cp["id"] != "R200"]
    print("  with checkpoints to R150 only:")
    print("    problems: %s" % (check(short, inner) or "none"))
    print("    the 25 lost decisions sit in the last gap of 50: hidden")
    longer = di.chain(_STEPS + 1)
    print("  add one decision R201 after R200:")
    print("    problems: %s" % (check(longer, cps) or "none"))
    print("")

    # 4. Cut in the middle.
    cut = [n for n in line if n["id"] != "R100"]
    print("cut: drop R100")
    print("  tree problems: %s" % li.verify_nodes(cut))
    print("  checkpoint problems: %s" % check(cut, cps))
    print("")

    # 5. Edit with a moved link; the checkpoint catches it.
    bad = copy.deepcopy(line)
    i = next(k for k, n in enumerate(bad) if n["id"] == "R100")
    old = bad[i]["datum"]
    bad[i]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-x")
    bad[i]["datum"] = bi.sha(bi.canonical(bad[i]["record"]))
    bad[i]["choice"] = {"c": "charlie-x"}
    bad[i]["basis"] = {"c": "new"}
    bad[i + 1]["parent_datums"] = [
        bad[i]["datum"] if p == old else p
        for p in bad[i + 1]["parent_datums"]]
    print("edit: change R100 and move the link at R101")
    print("  tree problems: %s" % (li.verify_nodes(bad) or "none"))
    print("  checkpoint problems: %s" % (check(bad, cps) or "none"))
    print("  the line's outside datum differs: %s"
          % (bi.sha(bi.canonical({"nodes": bad})) != l_dl))
    print("")

    # 6. Forge the node and its checkpoint too.
    forged = copy.deepcopy(bad)
    cps_f = copy.deepcopy(cps)
    for cp in cps_f:
        if cp["id"] == "R100":
            cp["datum"] = forged[i]["datum"]
    fs, fdl, fraw = seal_list(cps_f)
    print("forge: change R100 and rewrite its checkpoint")
    print("  tree problems: %s" % (li.verify_nodes(forged) or "none"))
    print("  checkpoint problems: %s" % (check(forged, cps_f) or "none"))
    print("  the stored checkpoint datum %s disagrees with the forged list %s"
          % (cp_seal[50][1][:16], fdl[:16]))
    print("  only the outside datum of the checkpoint list catches it: %s"
          % (cp_seal[50][1] != fdl))
    print("")

    # 7. A flip in the sealed checkpoint list.
    cs, cdl, craw, _cps = cp_seal[50]
    ok = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(cs, [0])) == craw
    print("fault: one bit flipped in the sealed checkpoint list")
    print("  repaired: %s   datum matches: %s"
          % (ok, bi.sha(bi.ecc.decode_bytes64_raw_len(
              bi.flip_bits(cs, [0]))) == cdl))
    print("  blocks in the checkpoint list: %d" % (len(cs) // 9))
    print("")
    print("a checkpoint list costs 0.09% to 7.50% of a long line, by spacing.")
    print("a last checkpoint anchors the length. a cut still shows at one")
    print("child. a checkpoint catches a local edit. a forger who rewrites")
    print("the checkpoint is caught only by the outside datum.")
    return 0


def selftest():
    line = di.chain(_STEPS)
    assert li.verify_nodes(line) == []

    # 1. A checkpoint list scales with the spacing.
    sizes = {}
    for k in (10, 50):
        cps = checkpoints(line, k)
        cs, cdl, craw = seal_list(cps)
        sizes[k] = len(craw)
        assert check(line, cps) == []
    assert len(checkpoints(line, 50)) == 4
    assert len(checkpoints(line, 1)) == _STEPS
    assert (sizes[50] - sizes[10]) / 10 < 130

    # 2. A tail loss past the last checkpoint is caught.
    cps = checkpoints(line, 50)
    short = line[:176]
    probs = check(short, cps)
    assert probs == ["missing checkpoint R200"], probs

    # 3. A tail loss inside the last gap is hidden.
    inner = [cp for cp in cps if cp["id"] != "R200"]
    assert check(short, inner) == []
    assert li.verify_nodes(short) == []
    assert check(di.chain(_STEPS + 1), cps) == []

    # 4. A cut gives one tree problem and one checkpoint problem.
    cut = [n for n in line if n["id"] != "R100"]
    assert li.verify_nodes(cut)[0].startswith("missing parent datum at R101")
    assert check(cut, cps) == ["missing checkpoint R100"]

    # 5. A moved-link edit passes the tree and fails the checkpoint.
    bad = copy.deepcopy(line)
    i = next(k for k, n in enumerate(bad) if n["id"] == "R100")
    old = bad[i]["datum"]
    bad[i]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-x")
    bad[i]["datum"] = bi.sha(bi.canonical(bad[i]["record"]))
    bad[i]["choice"] = {"c": "charlie-x"}
    bad[i]["basis"] = {"c": "new"}
    bad[i + 1]["parent_datums"] = [
        bad[i]["datum"] if p == old else p
        for p in bad[i + 1]["parent_datums"]]
    assert li.verify_nodes(bad) == []
    assert check(bad, cps) == ["checkpoint mismatch at R100"]

    # 6. A forged checkpoint passes; the outside datum differs.
    cps_f = copy.deepcopy(cps)
    for cp in cps_f:
        if cp["id"] == "R100":
            cp["datum"] = bad[i]["datum"]
    assert check(bad, cps_f) == []
    s1, d1, _r1 = seal_list(cps)
    s2, d2, _r2 = seal_list(cps_f)
    assert d1 != d2

    # 7. A flip in the sealed checkpoint list is repaired.
    sealed, dl, raw = seal_list(cps)
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw

    print("selftest PASS")
    print("  a checkpoint list every 50 steps passes on the full line")
    print("  a tail loss past R200 is caught; a loss inside the last gap is not")
    print("  dropping R100 gives one tree problem and one checkpoint problem")
    print("  a moved-link edit passes the tree and fails the checkpoint")
    print("  a rewritten checkpoint passes; the outside datum differs")
    print("  the sealed checkpoint list repairs a one-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
