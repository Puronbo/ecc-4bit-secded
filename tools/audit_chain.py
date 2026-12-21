#!/usr/bin/env python3
"""The audit chain.

A hash chain is the ledger rule applied to a sequence: each entry's hash
includes the previous entry's hash. Change one entry and every hash after it
fails. There is no separate datum; the previous hash is the datum for the
next entry.

Commands:
  build N FILE     write a chain of N entries to FILE
  verify FILE      check every link
  tamper FILE I    change entry I and rewrite, for a demonstration
  selftest         fixed checks

Exit 0 on success.
"""

import hashlib
import json
import os
import random
import sys
import tempfile


def h(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def make_entry(seq, text, prev):
    payload = "%d|%s|%s" % (seq, text, prev)
    return {"seq": seq, "text": text, "prev": prev, "hash": h(payload)}


def build(n, seed=1):
    rng = random.Random(seed)
    entries = []
    prev = "0" * 64
    for i in range(n):
        text = "event %d: value=%d" % (i, rng.randrange(1000))
        e = make_entry(i, text, prev)
        entries.append(e)
        prev = e["hash"]
    return entries


def verify(entries):
    prev = "0" * 64
    for i, e in enumerate(entries):
        payload = "%d|%s|%s" % (e["seq"], e["text"], e["prev"])
        if e["prev"] != prev:
            return i, "prev mismatch"
        if e["hash"] != h(payload):
            return i, "hash mismatch"
        if e["seq"] != i:
            return i, "seq mismatch"
        prev = e["hash"]
    return None, "chain intact (%d entries)" % len(entries)


def cmd_build(n, path):
    if n < 1:
        print("n must be positive")
        return 1
    entries = build(n)
    with open(path, "w") as f:
        json.dump(entries, f, indent=2)
    print("wrote %d entries to %s" % (n, path))
    print("head hash: %s" % entries[-1]["hash"])
    return 0


def cmd_verify(path):
    with open(path) as f:
        entries = json.load(f)
    idx, msg = verify(entries)
    print(msg)
    if idx is not None:
        print("first break at entry %d" % idx)
        return 1
    return 0


def cmd_tamper(path, i):
    with open(path) as f:
        entries = json.load(f)
    if i < 0 or i >= len(entries):
        print("index out of range")
        return 1
    entries[i]["text"] += " (tampered)"
    with open(path, "w") as f:
        json.dump(entries, f, indent=2)
    print("tampered entry %d" % i)
    return 0


def selftest():
    entries = build(5)
    idx, msg = verify(entries)
    assert idx is None, msg

    # tampering with an entry breaks the chain at that entry
    bad = [dict(e) for e in entries]
    bad[2]["text"] += "!"
    idx, msg = verify(bad)
    assert idx == 2, "tamper must break at entry 2, got %s" % idx

    # tampering with a hash breaks the next link
    bad = [dict(e) for e in entries]
    bad[1]["hash"] = "0" * 64
    idx, msg = verify(bad)
    assert idx == 1, "hash tamper must break at entry 1, got %s" % idx

    # an empty chain verifies
    idx, msg = verify([])
    assert idx is None

    # build/verify/tamper round trip on a temp file
    fd, path = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    try:
        assert cmd_build(4, path) == 0
        assert cmd_verify(path) == 0
        assert cmd_tamper(path, 1) == 0
        assert cmd_verify(path) == 1
    finally:
        os.unlink(path)

    print("selftest PASS")
    print("  a clean chain verifies end to end")
    print("  tampering with an entry breaks the chain there")
    print("  tampering with a hash breaks the next link")
    print("  build/verify/tamper round trip works on a file")
    return 0


def main():
    ap = __import__("argparse").ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["build", "verify", "tamper", "selftest"])
    ap.add_argument("arg1", nargs="?")
    ap.add_argument("arg2", nargs="?")
    a = ap.parse_args()

    if a.command == "selftest":
        return selftest()
    if a.command == "build":
        if not a.arg1 or not a.arg2:
            ap.error("build needs N and FILE")
        return cmd_build(int(a.arg1), a.arg2)
    if a.command == "verify":
        if not a.arg1:
            ap.error("verify needs FILE")
        return cmd_verify(a.arg1)
    if a.command == "tamper":
        if not a.arg1 or not a.arg2:
            ap.error("tamper needs FILE and I")
        return cmd_tamper(a.arg1, int(a.arg2))
    return 1


if __name__ == "__main__":
    sys.exit(main())
