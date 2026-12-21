#!/usr/bin/env python3
"""One datum, several bindings.

The claim behind the bindings is that one sealed file decodes to the same
bytes in every language. This tool seals one datum with Python and decodes
it with Python, JavaScript and WASM, then compares.

Commands:
  run            seal and decode with all available bindings
  selftest       fixed checks

Exit 0 on success. No file is written.

Note: Go is not installed in this environment, so it is not run here. Its
coverage is bindings/go/vectors_test.go, which checks the same vectors.
"""

import base64
import json
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "bindings", "python"))
import ecc  # noqa: E402

JS_NODE = r'''
const fs = require('fs');
const { decode64RawLen } = await import('./bindings/js/ecc.js');
'''


def seal_datum(data):
    return ecc.encode_bytes64_raw_len(data)


def decode_python(sealed):
    return ecc.decode_bytes64_raw_len(sealed)


def node_script(sealed_b64):
    # returns a JS program that decodes with both JS and WASM bindings
    return r'''
import { readFileSync } from 'fs';
const b64 = process.env.SEALED_B64;
const bytes = Uint8Array.from(Buffer.from(b64, 'base64'));
const results = {};

// JavaScript binding
try {
  const mod = await import(process.argv[2]);
  const r = mod.decode64RawLen(bytes);
  results.js = Array.from(r);
} catch (e) {
  results.js_error = String(e);
}

// WASM binding
try {
  const wasm = await import(process.argv[3]);
  const r = await wasm.decode('64rawlen', bytes);
  results.wasm = Array.from(r.data);
} catch (e) {
  results.wasm_error = String(e);
}

process.stdout.write(JSON.stringify(results));
'''


def run_all():
    rng = random.Random(42)
    data = bytes(rng.randrange(256) for _ in range(37))
    sealed = seal_datum(data)

    tmpdir = tempfile.mkdtemp()
    script = os.path.join(tmpdir, "decode.mjs")
    with open(script, "w") as f:
        f.write(node_script(None))

    env = dict(os.environ)
    env["SEALED_B64"] = base64.b64encode(sealed).decode("ascii")
    js_path = os.path.join(ROOT, "bindings", "js", "ecc.js")
    wasm_path = os.path.join(ROOT, "bindings", "wasm", "index.mjs")
    proc = subprocess.run(
        ["node", script, js_path, wasm_path],
        capture_output=True, text=True, env=env, timeout=60,
    )
    if proc.returncode != 0:
        print("node failed: %s" % proc.stderr)
        return 1
    res = json.loads(proc.stdout)

    py_out = decode_python(sealed)

    print("datum: %d bytes, sealed: %d bytes" % (len(data), len(sealed)))
    print("")
    print("binding     result")
    print("python      %s" % ("ZERO" if bytes(py_out) == data else "MISMATCH"))
    for name in ("js", "wasm"):
        if name + "_error" in res:
            print("%-11s ERROR: %s" % (name, res[name + "_error"]))
        else:
            out = bytes(res[name])
            print("%-11s %s" % (name, "ZERO" if out == data else "MISMATCH"))

    ok = (bytes(py_out) == data
          and res.get("js") == list(data)
          and res.get("wasm") == list(data))
    print("")
    if ok:
        print("all available bindings agree: the datum comes back unchanged.")
    else:
        print("MISMATCH: the bindings disagree.")
    print("")
    print("Go is not run here (no go binary). See bindings/go/vectors_test.go.")
    return 0 if ok else 1


def selftest():
    # round trip on a known datum through python
    data = b"hello, ecc"
    sealed = seal_datum(data)
    assert decode_python(sealed) == data
    # a 1-byte datum
    data2 = b"\x42"
    sealed2 = seal_datum(data2)
    assert decode_python(sealed2) == data2
    # empty datum
    sealed0 = seal_datum(b"")
    assert decode_python(sealed0) == b""
    print("selftest PASS")
    print("  round trips for 11-byte, 1-byte and empty data")
    print("  run `one_datum.py run` to compare Python, JS and WASM")
    return 0


def main():
    ap = __import__("argparse").ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["run", "selftest"])
    a = ap.parse_args()
    if a.command == "run":
        return run_all()
    return selftest()


if __name__ == "__main__":
    sys.exit(main())
