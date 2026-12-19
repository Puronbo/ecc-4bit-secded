"""Python binding for libecc."""

from __future__ import annotations

import ctypes
import os
import pathlib
from typing import Dict, Optional, Tuple

HEADER_SIZE = 10
MODES = ("4", "64", "64raw", "64rawlen")


class EccDecodeStats(ctypes.Structure):
    _fields_ = [
        ("bytes", ctypes.c_size_t),
        ("corrected_bits", ctypes.c_size_t),
        ("uncorrectable", ctypes.c_size_t),
    ]


def _load() -> ctypes.CDLL:
    override = os.environ.get("ECC_LIB")
    if override:
        return ctypes.CDLL(override)

    here = pathlib.Path(__file__).resolve().parent
    folders = [here]
    if len(here.parents) > 1:
        folders.append(here.parents[1])
    patterns = (
        "libecc.so",
        "libecc.dylib",
        "ecc.dll",
        "_native*.so",
        "_native*.pyd",
        "_native*.dylib",
    )
    for folder in folders:
        if not folder.is_dir():
            continue
        for pattern in patterns:
            for path in sorted(folder.glob(pattern)):
                try:
                    return ctypes.CDLL(str(path))
                except OSError:
                    continue
    raise OSError(
        "libecc not found; run `make shared`, install the package, or set ECC_LIB"
    )


_lib = _load()

_lib.ecc_encode.argtypes = [ctypes.c_uint8]
_lib.ecc_encode.restype = ctypes.c_uint8
_lib.ecc_decode.argtypes = [
    ctypes.c_uint8,
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.POINTER(ctypes.c_int),
    ctypes.POINTER(ctypes.c_int),
]
_lib.ecc_decode.restype = ctypes.c_int
_lib.ecc_encoded_size.argtypes = [ctypes.c_size_t]
_lib.ecc_encoded_size.restype = ctypes.c_size_t
_lib.ecc_encode_buffer.argtypes = [
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_uint8),
]
_lib.ecc_encode_buffer.restype = ctypes.c_int
_lib.ecc_decode_buffer.argtypes = [
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.POINTER(ctypes.c_size_t),
]
_lib.ecc_decode_buffer.restype = ctypes.c_int

_lib.ecc64_encode.argtypes = [ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint8)]
_lib.ecc64_encode.restype = None
_lib.ecc64_decode.argtypes = [
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.POINTER(ctypes.c_uint64),
    ctypes.POINTER(ctypes.c_int),
    ctypes.POINTER(ctypes.c_int),
]
_lib.ecc64_decode.restype = ctypes.c_int
_lib.ecc64_encoded_size.argtypes = [ctypes.c_size_t]
_lib.ecc64_encoded_size.restype = ctypes.c_size_t
_lib.ecc64_decoded_capacity.argtypes = [ctypes.c_size_t]
_lib.ecc64_decoded_capacity.restype = ctypes.c_size_t
_lib.ecc64_encode_buffer.argtypes = [
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_uint8),
]
_lib.ecc64_encode_buffer.restype = ctypes.c_int
_lib.ecc64_decode_buffer.argtypes = [
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.POINTER(ctypes.c_size_t),
    ctypes.POINTER(ctypes.c_size_t),
]
_lib.ecc64_decode_buffer.restype = ctypes.c_int
_lib.ecc64_raw_encoded_size.argtypes = [ctypes.c_size_t]
_lib.ecc64_raw_encoded_size.restype = ctypes.c_size_t
_lib.ecc64_raw_decoded_capacity.argtypes = [ctypes.c_size_t]
_lib.ecc64_raw_decoded_capacity.restype = ctypes.c_size_t
_lib.ecc64_encode_buffer_raw.argtypes = [
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_uint8),
]
_lib.ecc64_encode_buffer_raw.restype = ctypes.c_int
_lib.ecc64_decode_buffer_raw.argtypes = [
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.POINTER(ctypes.c_size_t),
    ctypes.POINTER(ctypes.c_size_t),
]
_lib.ecc64_decode_buffer_raw.restype = ctypes.c_int
_lib.ecc_decode_buffer_stats.argtypes = [
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.POINTER(ctypes.c_size_t),
    ctypes.POINTER(EccDecodeStats),
]
_lib.ecc_decode_buffer_stats.restype = ctypes.c_int
_lib.ecc64_decode_buffer_stats.argtypes = [
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.POINTER(ctypes.c_size_t),
    ctypes.POINTER(ctypes.c_size_t),
    ctypes.POINTER(EccDecodeStats),
]
_lib.ecc64_decode_buffer_stats.restype = ctypes.c_int
_lib.ecc64_decode_buffer_raw_stats.argtypes = [
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.POINTER(ctypes.c_size_t),
    ctypes.POINTER(ctypes.c_size_t),
    ctypes.POINTER(EccDecodeStats),
]
_lib.ecc64_decode_buffer_raw_stats.restype = ctypes.c_int
_lib.ecc_repair_buffer.argtypes = [
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.POINTER(ctypes.c_size_t),
    ctypes.POINTER(EccDecodeStats),
    ctypes.c_void_p,
    ctypes.c_void_p,
]
_lib.ecc_repair_buffer.restype = ctypes.c_int
_lib.ecc64_repair_buffer.argtypes = _lib.ecc_repair_buffer.argtypes
_lib.ecc64_repair_buffer.restype = ctypes.c_int
_lib.ecc64_repair_buffer_raw.argtypes = _lib.ecc_repair_buffer.argtypes
_lib.ecc64_repair_buffer_raw.restype = ctypes.c_int
_lib.ecc_header_write.argtypes = [ctypes.POINTER(ctypes.c_uint8), ctypes.c_int]
_lib.ecc_header_write.restype = ctypes.c_int
_lib.ecc_header_write_hash.argtypes = [ctypes.POINTER(ctypes.c_uint8), ctypes.c_int, ctypes.c_uint32]
_lib.ecc_header_write_hash.restype = ctypes.c_int
_lib.ecc_header_read.argtypes = [ctypes.POINTER(ctypes.c_uint8), ctypes.c_size_t]
_lib.ecc_header_read.restype = ctypes.c_int
_lib.ecc_header_read_hash.argtypes = [ctypes.POINTER(ctypes.c_uint8), ctypes.c_size_t]
_lib.ecc_header_read_hash.restype = ctypes.c_uint32

_FILE_MODE = {"4": 1, "64": 2, "64raw": 3, "64rawlen": 4}
_FILE_MODE_NAMES = {1: "4", 2: "64", 3: "64raw", 4: "64rawlen"}


def encode(data: int) -> int:
    """Encode a 4-bit value and return the 8-bit codeword."""
    return int(_lib.ecc_encode(data & 0x0F))


def decode(codeword: int) -> Tuple[int, bool, int]:
    """Decode a codeword. Return (data, corrected, error_pos)."""
    data = ctypes.c_uint8()
    corrected = ctypes.c_int()
    pos = ctypes.c_int()
    result = _lib.ecc_decode(
        codeword & 0xFF,
        ctypes.byref(data),
        ctypes.byref(corrected),
        ctypes.byref(pos),
    )
    if result != 0:
        raise ValueError("uncorrectable codeword")
    return int(data.value), bool(corrected.value), int(pos.value)


def encode_bytes(data: bytes) -> bytes:
    """Encode each byte as two codewords."""
    source = (ctypes.c_uint8 * len(data)).from_buffer_copy(data) if data else None
    size = int(_lib.ecc_encoded_size(len(data)))
    if size == 0 and data:
        raise OverflowError("input is too large")
    output = (ctypes.c_uint8 * max(size, 1))()
    if _lib.ecc_encode_buffer(source, len(data), output) != 0:
        raise ValueError("encode failed")
    return bytes(output[:size])


def decode_bytes(data: bytes) -> bytes:
    """Decode bytes produced by encode_bytes."""
    if len(data) % 2:
        raise ValueError("encoded length must be even")
    source = (ctypes.c_uint8 * len(data)).from_buffer_copy(data) if data else None
    size = len(data) // 2
    output = (ctypes.c_uint8 * max(size, 1))()
    bad = ctypes.c_size_t()
    if _lib.ecc_decode_buffer(source, len(data), output, ctypes.byref(bad)) != 0:
        raise ValueError(f"uncorrectable at output byte {bad.value}")
    return bytes(output[:size])


def encode64(data: int) -> bytes:
    """Encode a 64-bit value and return a 9-byte codeword."""
    output = (ctypes.c_uint8 * 9)()
    _lib.ecc64_encode(data & 0xFFFFFFFFFFFFFFFF, output)
    return bytes(output)


def decode64(codeword: bytes) -> Tuple[int, bool, int]:
    """Decode a 9-byte codeword. Return (data, corrected, error_pos)."""
    if len(codeword) != 9:
        raise ValueError("codeword must be 9 bytes")
    source = (ctypes.c_uint8 * 9).from_buffer_copy(codeword)
    data = ctypes.c_uint64()
    corrected = ctypes.c_int()
    pos = ctypes.c_int()
    result = _lib.ecc64_decode(
        source, ctypes.byref(data), ctypes.byref(corrected), ctypes.byref(pos)
    )
    if result != 0:
        raise ValueError("uncorrectable codeword")
    return int(data.value), bool(corrected.value), int(pos.value)


def encode_bytes64(data: bytes) -> bytes:
    """Encode bytes with the 64-bit code, including the length word."""
    size = int(_lib.ecc64_encoded_size(len(data)))
    if size == 0 and data:
        raise OverflowError("input is too large")
    source = (ctypes.c_uint8 * len(data)).from_buffer_copy(data) if data else None
    output = (ctypes.c_uint8 * max(size, 1))()
    if _lib.ecc64_encode_buffer(source, len(data), output) != 0:
        raise ValueError("encode failed")
    return bytes(output[:size])


def decode_bytes64(data: bytes) -> bytes:
    """Decode bytes produced by encode_bytes64."""
    if len(data) == 0 or len(data) % 9:
        raise ValueError("encoded length must be a multiple of 9")
    capacity = int(_lib.ecc64_decoded_capacity(len(data)))
    source = (ctypes.c_uint8 * len(data)).from_buffer_copy(data)
    output = (ctypes.c_uint8 * max(capacity, 1))()
    written = ctypes.c_size_t()
    bad = ctypes.c_size_t()
    if (
        _lib.ecc64_decode_buffer(
            source,
            len(data),
            output,
            ctypes.byref(written),
            ctypes.byref(bad),
        )
        != 0
    ):
        raise ValueError(f"uncorrectable at output byte {bad.value}")
    return bytes(output[: written.value])


def encode_bytes64_raw(data: bytes) -> bytes:
    """Encode bytes with the 64-bit code and no length word."""
    size = int(_lib.ecc64_raw_encoded_size(len(data)))
    if size == 0 and data:
        raise OverflowError("input is too large")
    source = (ctypes.c_uint8 * len(data)).from_buffer_copy(data) if data else None
    output = (ctypes.c_uint8 * max(size, 1))()
    if _lib.ecc64_encode_buffer_raw(source, len(data), output) != 0:
        raise ValueError("encode failed")
    return bytes(output[:size])


def decode_bytes64_raw(data: bytes) -> bytes:
    """Decode raw bytes. The result keeps the zero padding of the last block."""
    if len(data) % 9:
        raise ValueError("encoded length must be a multiple of 9")
    capacity = int(_lib.ecc64_raw_decoded_capacity(len(data)))
    source = (ctypes.c_uint8 * len(data)).from_buffer_copy(data) if data else None
    output = (ctypes.c_uint8 * max(capacity, 1))()
    written = ctypes.c_size_t()
    bad = ctypes.c_size_t()
    if (
        _lib.ecc64_decode_buffer_raw(
            source,
            len(data),
            output,
            ctypes.byref(written),
            ctypes.byref(bad),
        )
        != 0
    ):
        raise ValueError(f"uncorrectable at output byte {bad.value}")
    return bytes(output[: written.value])


def encode_bytes64_raw_len(data: bytes) -> bytes:
    """Encode bytes with the 64-bit raw code, prefixed by an 8-byte length."""
    prefix = len(data).to_bytes(8, "little")
    return encode_bytes64_raw(prefix + data)


def decode_bytes64_raw_len(data: bytes) -> bytes:
    """Decode raw 64-bit bytes written by encode_bytes64_raw_len."""
    raw = decode_bytes64_raw(data)
    if len(raw) < 8:
        raise ValueError("bad length")
    length = int.from_bytes(raw[:8], "little")
    if length > len(raw) - 8:
        raise ValueError("bad length")
    return raw[8 : 8 + length]


def _stats_dict(stats: EccDecodeStats) -> Dict[str, int]:
    return {
        "bytes": int(stats.bytes),
        "corrected_bits": int(stats.corrected_bits),
        "uncorrectable": int(stats.uncorrectable),
    }


def decode_bytes_stats(data: bytes) -> Tuple[bytes, Dict[str, int]]:
    """Decode 4-bit bytes and return (data, stats)."""
    if len(data) % 2:
        raise ValueError("encoded length must be even")
    source = (ctypes.c_uint8 * len(data)).from_buffer_copy(data) if data else None
    size = len(data) // 2
    output = (ctypes.c_uint8 * max(size, 1))()
    bad = ctypes.c_size_t()
    stats = EccDecodeStats()
    if (
        _lib.ecc_decode_buffer_stats(
            source, len(data), output, ctypes.byref(bad), ctypes.byref(stats)
        )
        != 0
    ):
        raise ValueError(f"uncorrectable at output byte {bad.value}")
    return bytes(output[:size]), _stats_dict(stats)


def decode_bytes64_stats(data: bytes) -> Tuple[bytes, Dict[str, int]]:
    """Decode 64-bit bytes and return (data, stats)."""
    if len(data) == 0 or len(data) % 9:
        raise ValueError("encoded length must be a multiple of 9")
    capacity = int(_lib.ecc64_decoded_capacity(len(data)))
    source = (ctypes.c_uint8 * len(data)).from_buffer_copy(data)
    output = (ctypes.c_uint8 * max(capacity, 1))()
    written = ctypes.c_size_t()
    bad = ctypes.c_size_t()
    stats = EccDecodeStats()
    if (
        _lib.ecc64_decode_buffer_stats(
            source,
            len(data),
            output,
            ctypes.byref(written),
            ctypes.byref(bad),
            ctypes.byref(stats),
        )
        != 0
    ):
        raise ValueError(f"uncorrectable at output byte {bad.value}")
    return bytes(output[: written.value]), _stats_dict(stats)


def decode_bytes64_raw_stats(data: bytes) -> Tuple[bytes, Dict[str, int]]:
    """Decode raw 64-bit bytes and return (data, stats)."""
    if len(data) % 9:
        raise ValueError("encoded length must be a multiple of 9")
    capacity = int(_lib.ecc64_raw_decoded_capacity(len(data)))
    source = (ctypes.c_uint8 * len(data)).from_buffer_copy(data) if data else None
    output = (ctypes.c_uint8 * max(capacity, 1))()
    written = ctypes.c_size_t()
    bad = ctypes.c_size_t()
    stats = EccDecodeStats()
    if (
        _lib.ecc64_decode_buffer_raw_stats(
            source,
            len(data),
            output,
            ctypes.byref(written),
            ctypes.byref(bad),
            ctypes.byref(stats),
        )
        != 0
    ):
        raise ValueError(f"uncorrectable at output byte {bad.value}")
    return bytes(output[: written.value]), _stats_dict(stats)


def decode_bytes64_raw_len_stats(data: bytes) -> Tuple[bytes, Dict[str, int]]:
    """Decode raw 64-bit bytes written by encode_bytes64_raw_len and return stats."""
    if len(data) % 9:
        raise ValueError("encoded length must be a multiple of 9")
    raw, raw_stats = decode_bytes64_raw_stats(data)
    if len(raw) < 8:
        raise ValueError("bad length")
    length = int.from_bytes(raw[:8], "little")
    if length > len(raw) - 8:
        raise ValueError("bad length")
    out = raw[8 : 8 + length]
    stats = dict(raw_stats)
    stats["bytes"] = length
    return out, stats


def _repair(func, data: bytes, label: str) -> bytes:
    source = (ctypes.c_uint8 * len(data)).from_buffer_copy(data) if data else None
    output = (ctypes.c_uint8 * max(len(data), 1))()
    bad = ctypes.c_size_t()
    stats = EccDecodeStats()
    if func(
        source,
        len(data),
        output,
        ctypes.byref(bad),
        ctypes.byref(stats),
        None,
        None,
    ) != 0:
        raise ValueError(f"{label} repair failed at byte {bad.value}")
    return bytes(output[: len(data)])


def repair_bytes(data: bytes) -> bytes:
    """Correct one-bit errors in 4-bit encoded bytes and return valid bytes."""
    return _repair(_lib.ecc_repair_buffer, data, "4-bit")


def repair_bytes64(data: bytes) -> bytes:
    """Correct one-bit errors in 64-bit encoded bytes and return valid bytes."""
    return _repair(_lib.ecc64_repair_buffer, data, "64-bit")


def repair_bytes64_raw(data: bytes) -> bytes:
    """Correct one-bit errors in raw 64-bit bytes and return valid bytes."""
    return _repair(_lib.ecc64_repair_buffer_raw, data, "64-bit raw")


def repair_bytes64_raw_len(data: bytes) -> bytes:
    """Correct one-bit errors in raw 64-bit bytes written by encode_bytes64_raw_len."""
    return _repair(_lib.ecc64_repair_buffer_raw, data, "64-bit raw len")


def _crc32(data: bytes) -> int:
    crc = 0xFFFFFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xEDB88320
            else:
                crc >>= 1
    return crc ^ 0xFFFFFFFF


def header_for(mode: str, content_hash: int = 0) -> bytes:
    """Return the ECCF header for mode ('4', '64', or '64raw')."""
    if mode not in _FILE_MODE:
        raise ValueError("unknown mode")
    out = (ctypes.c_uint8 * HEADER_SIZE)()
    if _lib.ecc_header_write_hash(out, _FILE_MODE[mode], content_hash) != 0:
        raise ValueError("header write failed")
    return bytes(out)


def add_header(mode: str, data: bytes) -> bytes:
    """Put the mode header before encoded data."""
    return header_for(mode, 0) + bytes(data)


def read_header(data: bytes) -> Optional[Dict[str, object]]:
    """Read an ECCF header. Return None when there is no header."""
    if len(data) < 6:
        return None
    if data[0:4] != b"ECCF":
        return None
    version = data[4]
    if version == 1:
        source = (ctypes.c_uint8 * 6).from_buffer_copy(data[:6])
        result = _lib.ecc_header_read(source, 6)
        if result == -5:
            raise ValueError("bad header version")
        if result == -6:
            raise ValueError("bad header mode")
        if result <= 0:
            return None
        offset = 6
        hash_val = 0
    elif version == 2:
        if len(data) < HEADER_SIZE:
            raise ValueError("bad header")
        source = (ctypes.c_uint8 * HEADER_SIZE).from_buffer_copy(data[:HEADER_SIZE])
        result = _lib.ecc_header_read(source, HEADER_SIZE)
        if result == -5:
            raise ValueError("bad header version")
        if result == -6:
            raise ValueError("bad header mode")
        if result <= 0:
            return None
        offset = HEADER_SIZE
        hash_val = _lib.ecc_header_read_hash(source, HEADER_SIZE)
    else:
        raise ValueError("bad header version")
    return {"mode": _FILE_MODE_NAMES[result], "version": version,
            "hash": hash_val, "data": bytes(data[offset:])}


def encode_with_header(mode: str, data: bytes) -> bytes:
    """Encode data with the selected mode and add the ECCF header."""
    if mode == "64":
        encoded = encode_bytes64(data)
    elif mode == "64raw":
        encoded = encode_bytes64_raw(data)
    elif mode == "64rawlen":
        encoded = encode_bytes64_raw_len(data)
    elif mode == "4":
        encoded = encode_bytes(data)
    else:
        raise ValueError("unknown mode")
    hash_data = data
    if mode == "64raw":
        pad = (8 - len(data) % 8) % 8
        hash_data = data + b"\x00" * pad
    return header_for(mode, _crc32(hash_data)) + bytes(encoded)


def decode_with_header(data: bytes, mode: Optional[str] = None) -> bytes:
    """Decode data using its header mode, or mode when there is no header."""
    header = read_header(data)
    expected_hash = 0
    has_hash = False
    if header is not None:
        mode = str(header["mode"])
        data = header["data"]  # type: ignore[assignment]
        if int(header.get("version", 1)) >= 2:
            expected_hash = int(header.get("hash", 0))
            has_hash = True
    if mode == "64":
        out = decode_bytes64(data)
    elif mode == "64raw":
        out = decode_bytes64_raw(data)
    elif mode == "64rawlen":
        out = decode_bytes64_raw_len(data)
    elif mode == "4":
        out = decode_bytes(data)
    else:
        raise ValueError("mode required when there is no header")
    if has_hash and expected_hash != 0:
        if _crc32(out) != expected_hash:
            raise ValueError("bad content hash")
    return out


if __name__ == "__main__":
    codeword = encode(0x05)
    print(f"0x05 -> 0x{codeword:02x}")
    print(decode(codeword))
    code64 = encode64(0x0123456789ABCDEF)
    print(f"0x0123456789abcdef -> {code64.hex()}")
    print(decode64(code64))
