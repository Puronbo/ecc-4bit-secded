"""Python binding for libecc."""

from __future__ import annotations

import ctypes
import os
import pathlib
from typing import Tuple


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


if __name__ == "__main__":
    codeword = encode(0x05)
    print(f"0x05 -> 0x{codeword:02x}")
    print(decode(codeword))
    code64 = encode64(0x0123456789ABCDEF)
    print(f"0x0123456789abcdef -> {code64.hex()}")
    print(decode64(code64))
