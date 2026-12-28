#!/usr/bin/env python3
"""Identity alias confusable audit: flag confusable handles.

A handle may look like another handle because of confusable characters
or mixed scripts. Confusable does not mean identical: every handle stays
its own identity. This tool flags such handles instead of merging them.

  handles     list of identity handles (strings)
  skeleton    canonical confusable form of a handle
  confusable  two handles with the same skeleton but different bytes
  mixed script  handle using more than one script
  audit       list of problems (empty if none)
  ok          True if no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys
import unicodedata

CONFUSABLES = {
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p",
    "\u0441": "c", "\u0445": "x", "\u0443": "y", "\u0456": "i",
    "\u0458": "j", "\u04bb": "h", "\u051b": "q", "\u051d": "w",
    "\u03b1": "a", "\u03b5": "e", "\u03bf": "o", "\u03c1": "p",
    "\u03bd": "v", "\u03c7": "x", "\u03b9": "i", "\u03ba": "k",
    "\u0410": "A", "\u0412": "B", "\u0415": "E", "\u041a": "K",
    "\u041c": "M", "\u041d": "H", "\u041e": "O", "\u0420": "P",
    "\u0421": "C", "\u0422": "T", "\u0425": "X",
    "\u0391": "A", "\u0392": "B", "\u0395": "E", "\u039a": "K",
    "\u039c": "M", "\u039d": "N", "\u039f": "O", "\u03a1": "P",
    "\u03a4": "T", "\u03a7": "X",
}


def char_script(ch):
    cp = ord(ch)
    if cp < 0x80:
        if ch.isalpha():
            return "Latin"
        return "Common"
    if 0x00C0 <= cp <= 0x024F:
        return "Latin"
    if 0x0370 <= cp <= 0x03FF:
        return "Greek"
    if 0x0400 <= cp <= 0x052F:
        return "Cyrillic"
    if ch.isdigit():
        return "Common"
    return "Other"


def skeleton(s):
    s = unicodedata.normalize("NFKC", s)
    s = s.casefold()
    return "".join(CONFUSABLES.get(ch, ch) for ch in s)


def confusable(a, b):
    return a != b and skeleton(a) == skeleton(b)


def confusable_pairs(handles):
    out = []
    n = len(handles)
    for i in range(n):
        for j in range(i + 1, n):
            if confusable(handles[i], handles[j]):
                out.append((handles[i], handles[j]))
    return out


def mixed_script(handle):
    scripts = set()
    for ch in handle:
        sc = char_script(ch)
        if sc not in ("Common", "Other"):
            scripts.add(sc)
    return len(scripts) > 1


def mixed_script_handles(handles):
    return [h for h in handles if mixed_script(h)]


def audit(handles):
    problems = []
    for h in mixed_script_handles(handles):
        problems.append("mixed script: %s" % h)
    for a, b in confusable_pairs(handles):
        problems.append("confusable: %s ~ %s" % (a, b))
    return problems


def ok(handles):
    return audit(handles) == []


def identity_key(handle):
    # Confusable handles are NOT collapsed: identity stays the raw handle.
    return handle


def run():
    handles = [
        "alice",
        "al\u0456ce",   # Cyrillic i
        "bob",
        "\u0430lice",   # Cyrillic a
        "carol",
        "lat\u00edn_cyr\u0456llic",
    ]
    print("handles:")
    for h in handles:
        print("  %s (skeleton: %s)" % (h, skeleton(h)))
    print("")
    print("confusable pairs:")
    for a, b in confusable_pairs(handles):
        print("  %s ~ %s" % (a, b))
    print("")
    print("mixed script:")
    for h in mixed_script_handles(handles):
        print("  %s" % h)
    print("")
    print("problems:")
    for p in audit(handles):
        print("  - %s" % p)
    print("ok: %s" % ok(handles))
    print("")
    print("confusable handles stay distinct identities.")
    return 0


def selftest():
    # skeleton normalizes confusables
    assert skeleton("a") == "a"
    assert skeleton("\u0430") == "a"   # Cyrillic a
    # confusable detection
    assert confusable("alice", "al\u0456ce") is True
    assert confusable("alice", "bob") is False
    assert confusable("x", "x") is False
    # confusable_pairs
    pairs = confusable_pairs(["abc", "ab\u0441", "xyz"])
    assert ("abc", "ab\u0441") in pairs
    assert len(pairs) == 1
    # mixed script
    assert mixed_script("lat\u00edn_cyr\u0456llic") is True
    assert mixed_script("purelatin") is False
    assert mixed_script("123") is False
    # mixed_script_handles
    assert mixed_script_handles(["pure", "m\u0456xed"]) == ["m\u0456xed"]
    # audit
    probs = audit(["abc", "ab\u0441"])
    assert any("confusable" in p for p in probs)
    probs2 = audit(["m\u0456xed"])
    assert any("mixed script" in p for p in probs2)
    assert audit(["clean", "names"]) == []
    assert ok(["clean", "names"]) is True
    assert ok(["abc", "ab\u0441"]) is False
    # identity not collapsed
    assert identity_key("ab\u0441") == "ab\u0441"
    assert identity_key("abc") != identity_key("ab\u0441")
    # empty
    assert audit([]) == []
    assert ok([]) is True
    assert confusable_pairs([]) == []
    assert mixed_script_handles([]) == []

    print("selftest PASS")
    print("  skeleton, confusable pairs")
    print("  mixed script, audit, ok")
    print("  identity not collapsed, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
