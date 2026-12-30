#!/usr/bin/env python3
"""Check that the packed WASM chunks are present and non-empty.

This is a lightweight integrity check. It does not rebuild the WASM bundle.
Run tools/build_wasm.sh (needs Emscripten) for a full rebuild.
"""
import os
import sys

CHUNK_DIR = os.path.join("site", "wasm", "chunks")


def main():
    if not os.path.isdir(CHUNK_DIR):
        print("missing chunk dir: %s" % CHUNK_DIR, file=sys.stderr)
        return 1
    files = sorted(f for f in os.listdir(CHUNK_DIR) if f.endswith(".js"))
    if not files:
        print("no chunk files in %s" % CHUNK_DIR, file=sys.stderr)
        return 1
    bad = 0
    for name in files:
        path = os.path.join(CHUNK_DIR, name)
        size = os.path.getsize(path)
        if size == 0:
            print("empty chunk: %s" % name, file=sys.stderr)
            bad += 1
            continue
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            head = f.read(64)
        if "chunk" not in head.lower() and "export" not in head.lower():
            print("unexpected chunk header: %s" % name, file=sys.stderr)
            bad += 1
    print("chunks: %d, bad: %d" % (len(files), bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
