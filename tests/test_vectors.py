#!/usr/bin/env python3
"""Run the shared test vectors against the Python binding (and C library)."""

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bindings" / "python"))

import ecc  # noqa: E402


def main() -> None:
    vectors = json.loads((ROOT / "tests" / "vectors.json").read_text(encoding="utf-8"))

    for item in vectors["ecc4"]:
        data = item["data"]
        code = item["code"]
        assert ecc.encode(data) == code
        got, corrected, pos = ecc.decode(code)
        assert got == data and not corrected and pos == 0
        for bit in range(8):
            got, corrected, pos = ecc.decode(code ^ (1 << bit))
            assert got == data and corrected and pos == bit + 1

    for item in vectors["ecc64"]:
        value = int(item["value"], 16)
        code = bytes.fromhex(item["code"])
        assert ecc.encode64(value) == code
        got, corrected, pos = ecc.decode64(code)
        assert got == value and not corrected and pos == 0
        for bit in range(72):
            bad = bytearray(code)
            bad[bit // 8] ^= 1 << (bit % 8)
            got, corrected, pos = ecc.decode64(bytes(bad))
            assert got == value and corrected and pos == bit + 1

    corrupt4 = vectors["corruption4"]
    bad = corrupt4["code"] ^ (1 << corrupt4["bit"])
    assert bad == corrupt4["corrupted"]
    assert ecc.decode(bad) == (corrupt4["data"], True, corrupt4["position"])

    corrupt64 = vectors["corruption64"]
    code = bytearray.fromhex(corrupt64["code"])
    code[corrupt64["byte"]] ^= corrupt64["mask"]
    assert ecc.decode64(bytes(code)) == (int(corrupt64["value"], 16), True, corrupt64["position"])

    for item in vectors["buffers"]["ecc4"]:
        data = bytes.fromhex(item["input"])
        encoded = bytes.fromhex(item["encoded"])
        assert ecc.encode_bytes(data) == encoded
        assert ecc.decode_bytes(encoded) == data

    for item in vectors["buffers"]["ecc64"]:
        data = bytes.fromhex(item["input"])
        encoded = bytes.fromhex(item["encoded"])
        assert ecc.encode_bytes64(data) == encoded
        assert ecc.decode_bytes64(encoded) == data

    for item in vectors["buffers"]["ecc64raw"]:
        data = bytes.fromhex(item["input"])
        encoded = bytes.fromhex(item["encoded"])
        decoded = bytes.fromhex(item["decoded"])
        assert ecc.encode_bytes64_raw(data) == encoded
        assert ecc.decode_bytes64_raw(encoded) == decoded

    for item in vectors.get("headers", []):
        mode = item["mode"]
        data = bytes.fromhex(item["input"])
        encoded = bytes.fromhex(item["encoded"])
        wrapped = bytes.fromhex(item["wrapped"])
        decoded = bytes.fromhex(item["decoded"])
        assert ecc.header_for(mode, item["hash"]) + bytes(encoded) == wrapped
        assert ecc.add_header(mode, encoded) == ecc.header_for(mode, 0) + bytes(encoded)
        hdr = ecc.read_header(wrapped)
        assert hdr is not None and hdr["mode"] == mode and hdr["version"] == 2
        assert hdr["hash"] == item["hash"]
        assert ecc.read_header(wrapped)["data"] == encoded
        assert ecc.decode_with_header(wrapped) == decoded

    print("PASS: shared test vectors (Python/C)")


if __name__ == "__main__":
    main()
