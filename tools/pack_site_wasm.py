#!/usr/bin/env python3
"""Pack bindings/wasm/ecc.wasm into gzip+base64 chunks for the static web demo."""
import base64
import gzip
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WASM = ROOT / "bindings" / "wasm" / "ecc.wasm"
OUT = ROOT / "site" / "wasm" / "chunks"
CHUNK = 1200


def chunks():
    data = gzip.compress(WASM.read_bytes(), compresslevel=9, mtime=0)
    text = base64.b64encode(data).decode("ascii")
    return [text[i:i + CHUNK] for i in range(0, len(text), CHUNK)]


def main():
    if not WASM.exists():
        sys.exit(f"missing {WASM}; build WASM first")
    parts = chunks()
    if "--check" in sys.argv:
        existing = sorted(OUT.glob("chunk-*.js"))
        if len(existing) != len(parts):
            sys.exit("site wasm chunks are out of date: count differs")
        for index, part in enumerate(parts):
            path = OUT / f"chunk-{index}.js"
            if not path.exists() or path.read_text().strip() != f"export default '{part}';":
                sys.exit(f"site wasm chunks are out of date: {path.name}")
        print("site wasm chunks match bindings/wasm/ecc.wasm")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("chunk-*.js"):
        old.unlink()
    for index, part in enumerate(parts):
        (OUT / f"chunk-{index}.js").write_text(f"export default '{part}';\n")
    print(f"wrote {len(parts)} chunks to site/wasm/chunks")


if __name__ == "__main__":
    main()
