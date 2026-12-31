import ecc

VECTORS = [
    (0x00, 0x00), (0x01, 0x87), (0x02, 0x99), (0x03, 0x1E),
    (0x04, 0xAA), (0x05, 0x2D), (0x06, 0x33), (0x07, 0xB4),
    (0x08, 0x4B), (0x09, 0xCC), (0x0A, 0xD2), (0x0B, 0x55),
    (0x0C, 0xE1), (0x0D, 0x66), (0x0E, 0x78), (0x0F, 0xFF),
]

VECTORS64 = [
    (0x0000000000000000, "000000000000000000"),
    (0x0000000000000001, "070000000000000080"),
    (0x0000000000000005, "2d0000000000000000"),
    (0x0123456789ABCDEF, "fcde7935e259d14880"),
    (0xAAAAAAAAAAAAAAAA, "d22a55d5aaaaaa2ad5"),
    (0xFFFFFFFFFFFFFFFF, "ffffffffffffffffff"),
]


def main() -> None:
    for data, code in VECTORS:
        assert ecc.encode(data) == code
        got, corrected, pos = ecc.decode(code)
        assert got == data and not corrected and pos == 0

        for bit in range(8):
            got, corrected, pos = ecc.decode(code ^ (1 << bit))
            assert got == data and corrected and pos == bit + 1

    assert ecc.encode_bytes(b"") == b""
    assert ecc.decode_bytes(b"") == b""

    payload = bytes([0x00, 0x0F, 0xA5, 0x5A, 0xFF])
    encoded = ecc.encode_bytes(payload)
    assert ecc.decode_bytes(encoded) == payload

    broken = bytearray(encoded)
    broken[2] ^= 0x04
    assert ecc.decode_bytes(bytes(broken)) == payload

    broken[2] ^= 0x04
    broken[2] ^= 0x0C
    try:
        ecc.decode_bytes(bytes(broken))
    except ValueError:
        pass
    else:
        raise AssertionError("double-bit error was not rejected")

    for data, hex_code in VECTORS64:
        code = bytes.fromhex(hex_code)
        assert ecc.encode64(data) == code
        got, corrected, pos = ecc.decode64(code)
        assert got == data and not corrected and pos == 0

        for bit in range(72):
            bad = bytearray(code)
            bad[bit // 8] ^= 1 << (bit % 8)
            got, corrected, pos = ecc.decode64(bytes(bad))
            assert got == data and corrected and pos == bit + 1

    data = bytes([0x00, 0x0F, 0xA5, 0x5A, 0xFF, 0x12, 0x34])
    code64 = ecc.encode64(0x0123456789ABCDEF)
    bad = bytearray(code64)
    bad[0] ^= 0x01
    bad[1] ^= 0x01
    try:
        ecc.decode64(bytes(bad))
    except ValueError:
        pass
    else:
        raise AssertionError("64-bit double-bit error was not rejected")

    for length in range(len(data) + 1):
        part = data[:length]
        encoded = ecc.encode_bytes64(part)
        assert len(encoded) == ((length + 7) // 8 + 1) * 9
        assert ecc.decode_bytes64(encoded) == part

    encoded = ecc.encode_bytes64(data)
    broken = bytearray(encoded)
    broken[3] ^= 0x20
    assert ecc.decode_bytes64(bytes(broken)) == data

    broken[3] ^= 0x20
    broken[3] ^= 0x60
    try:
        ecc.decode_bytes64(bytes(broken))
    except ValueError:
        pass
    else:
        raise AssertionError("64-bit double-bit error was not rejected")

    assert ecc.encode_bytes64_raw(b"") == b""
    assert ecc.decode_bytes64_raw(b"") == b""

    for length in range(len(data) + 1):
        part = data[:length]
        raw = ecc.encode_bytes64_raw(part)
        blocks = (length + 7) // 8
        assert len(raw) == blocks * 9
        decoded_raw = ecc.decode_bytes64_raw(raw)
        assert decoded_raw == part + b"\x00" * (blocks * 8 - length)

    raw = ecc.encode_bytes64_raw(data)
    broken_raw = bytearray(raw)
    broken_raw[3] ^= 0x04
    assert ecc.decode_bytes64_raw(bytes(broken_raw)) == data + b"\x00"

    broken_raw[3] ^= 0x04
    broken_raw[3] ^= 0x0C
    try:
        ecc.decode_bytes64_raw(bytes(broken_raw))
    except ValueError:
        pass
    else:
        raise AssertionError("64-bit raw double-bit error was not rejected")

    try:
        ecc.decode_bytes64_raw(b"12345678")
    except ValueError:
        pass
    else:
        raise AssertionError("64-bit raw bad length was not rejected")

    # Buffer test vectors from SPEC.md.
    vector_in = bytes.fromhex("000fa55aff12")
    vector_out = bytes.fromhex("0000ff002dd2d22dffff9987")
    assert ecc.encode_bytes(vector_in) == vector_out
    broken_vector = bytearray(vector_out)
    broken_vector[2] ^= 0x08
    assert ecc.decode_bytes(bytes(broken_vector)) == vector_in

    hello = b"hello"
    hello_buf = bytes.fromhex("c2568c0ddb1b0000802d0000000000000000")
    hello_raw = bytes.fromhex("c2568c0ddb1b000080")
    assert ecc.encode_bytes64(hello) == hello_buf
    assert ecc.decode_bytes64(hello_buf) == hello
    assert ecc.encode_bytes64_raw(hello) == hello_raw
    assert ecc.decode_bytes64_raw(hello_raw) == hello + b"\x00" * 3
    broken = bytearray(hello_buf)
    broken[0] ^= 0x10
    assert ecc.decode_bytes64(bytes(broken)) == hello
    broken[0] ^= 0x01
    try:
        ecc.decode_bytes64(bytes(broken))
    except ValueError:
        pass
    else:
        raise AssertionError("64-bit buffer vector double error not rejected")
    broken_raw = bytearray(hello_raw)
    broken_raw[0] ^= 0x10
    assert ecc.decode_bytes64_raw(bytes(broken_raw)) == hello + b"\x00" * 3
    broken_raw[0] ^= 0x01
    try:
        ecc.decode_bytes64_raw(bytes(broken_raw))
    except ValueError:
        pass
    else:
        raise AssertionError("64-bit raw vector double error not rejected")

    # Stats and repair for all modes.
    payload = b"hello stats"
    for mode, encode, decode_stats, repair in (
        ("4", ecc.encode_bytes, ecc.decode_bytes_stats, ecc.repair_bytes),
        ("64", ecc.encode_bytes64, ecc.decode_bytes64_stats, ecc.repair_bytes64),
        ("64raw", ecc.encode_bytes64_raw, ecc.decode_bytes64_raw_stats, ecc.repair_bytes64_raw),
        ("64rawlen", ecc.encode_bytes64_raw_len, ecc.decode_bytes64_raw_len_stats, ecc.repair_bytes64_raw_len),
    ):
        encoded = encode(payload)
        decoded, stats = decode_stats(encoded)
        expected = payload if mode not in ("64raw",) else payload + b"\x00" * ((8 - len(payload) % 8) % 8)
        if mode == "64rawlen":
            expected = payload
        assert decoded == expected
        assert stats["bytes"] == len(expected)
        assert stats["corrected_bits"] == 0
        assert stats["uncorrectable"] == 0
        broken = bytearray(encoded)
        broken[0] ^= 0x01
        fixed = repair(bytes(broken))
        assert fixed == encoded
        decoded, stats = decode_stats(fixed)
        assert decoded == expected and stats["corrected_bits"] == 0
        broken[0] ^= 0x01
        broken[0] ^= 0x03
        try:
            repair(bytes(broken))
        except ValueError:
            pass
        else:
            raise AssertionError(f"{mode} double-bit repair was not rejected")

    # File header helpers.
    assert ecc.HEADER_SIZE == 10
    assert ecc.header_for("4") == bytes([0x45, 0x43, 0x43, 0x46, 0x02, 0x34, 0, 0, 0, 0])
    assert ecc.header_for("64")[5] == 0x36
    assert ecc.header_for("64raw")[5] == 0x52
    try:
        ecc.header_for("bad")
    except ValueError:
        pass
    else:
        raise AssertionError("bad mode header was not rejected")

    for mode, encode in (
        ("4", ecc.encode_bytes),
        ("64", ecc.encode_bytes64),
        ("64raw", ecc.encode_bytes64_raw),
        ("64rawlen", ecc.encode_bytes64_raw_len),
    ):
        wrapped = ecc.encode_with_header(mode, payload)
        header = ecc.read_header(wrapped)
        assert header is not None
        assert header["mode"] == mode and header["version"] == 2
        assert header["data"] == encode(payload)
        assert ecc.decode_with_header(wrapped) == ecc.decode_with_header(ecc.add_header(mode, encode(payload)))
        if mode not in ("64raw",):
            assert ecc.decode_with_header(wrapped) == payload
    assert ecc.read_header(b"hello") is None
    assert ecc.read_header(b"ECCF") is None
    assert ecc.decode_with_header(ecc.encode_bytes(payload), "4") == payload

    bad_version = bytearray(ecc.add_header("4", ecc.encode_bytes(payload)))
    bad_version[4] = 3
    try:
        ecc.read_header(bytes(bad_version))
    except ValueError as exc:
        assert "version" in str(exc)
    else:
        raise AssertionError("bad header version was not rejected")
    bad_mode = bytearray(ecc.add_header("4", ecc.encode_bytes(payload)))
    bad_mode[5] = 0x39
    try:
        ecc.read_header(bytes(bad_mode))
    except ValueError as exc:
        assert "mode" in str(exc)
    else:
        raise AssertionError("bad header mode was not rejected")

    bad_hash = bytearray(ecc.encode_with_header("4", payload))
    bad_hash[6] ^= 0xFF
    try:
        ecc.decode_with_header(bytes(bad_hash))
    except ValueError as exc:
        assert "hash" in str(exc)
    else:
        raise AssertionError("bad content hash was not rejected")

    # Zero-error metric and repair probability on one 64rawlen block.
    # Datum: the empty payload. Its encoding is one 72-bit block.
    datum = b""
    encoded_datum = ecc.encode_bytes64_raw_len(datum)
    assert len(encoded_datum) == 9
    assert ecc.decode_bytes64_raw_len(encoded_datum) == datum

    # One-bit flip at each of the 72 positions: datum is recovered, E = 0.
    for bit in range(72):
        broken = bytearray(encoded_datum)
        broken[bit // 8] ^= 1 << (bit % 8)
        decoded, stats = ecc.decode_bytes64_raw_len_stats(bytes(broken))
        assert decoded == datum
        assert stats["corrected_bits"] == 1
        assert stats["uncorrectable"] == 0

    # Two-bit flip inside the block: detected and refused.
    for first in range(72):
        for second in range(first + 1, 72):
            broken = bytearray(encoded_datum)
            broken[first // 8] ^= 1 << (first % 8)
            broken[second // 8] ^= 1 << (second % 8)
            try:
                ecc.decode_bytes64_raw_len_stats(bytes(broken))
            except ValueError:
                pass
            else:
                raise AssertionError(
                    f"64rawlen double-bit error not rejected at {first},{second}"
                )

    # Random bit flips: measured repair rate matches the SECDED formula
    # P = (1-p)^n + n*p*(1-p)^(n-1), with n = 72 bits per block.
    import random

    rng = random.Random(0)
    n_bits = 72
    p = 0.01
    trials = 20000
    repaired = 0
    for _ in range(trials):
        broken = bytearray(encoded_datum)
        for bit in range(n_bits):
            if rng.random() < p:
                broken[bit // 8] ^= 1 << (bit % 8)
        try:
            decoded, stats = ecc.decode_bytes64_raw_len_stats(bytes(broken))
        except ValueError:
            continue
        if decoded == datum and stats["uncorrectable"] == 0:
            repaired += 1
    measured = repaired / trials
    expected = (1 - p) ** n_bits + n_bits * p * (1 - p) ** (n_bits - 1)
    assert abs(measured - expected) < 0.02, (measured, expected)

    # Zero codeword: one normal word, one state, not a bit. Its closest
    # nonzero neighbours are 4 bits away in both modes.
    weights = [bin(ecc.encode(d)).count("1") for d in range(1, 16)]
    assert min(weights) == 4
    assert weights.count(4) == 14
    neighbor = ecc.encode64((1 << 0) | (1 << 1))
    assert sum(bin(b).count("1") for b in neighbor) == 4

    print("PASS: python binding")


if __name__ == "__main__":
    main()
