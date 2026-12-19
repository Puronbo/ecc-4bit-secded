#!/usr/bin/env python3
"""Generate simple PNG icons for the extension and web demo."""

import pathlib
import struct
import sys
import zlib

ROWS = [0x00, 0x87, 0x99, 0x1E, 0xAA, 0x2D, 0x33, 0xB4]
BG = (15, 17, 21, 255)
ON = (79, 140, 255, 255)
OFF = (28, 35, 51, 255)


def pixel(x, y, size):
    margin = max(1, size // 8)
    grid = size - 2 * margin
    if x < margin or y < margin or x >= margin + grid or y >= margin + grid:
        return BG
    cell = grid / 8.0
    col = min(7, int((x - margin) / cell))
    row = min(7, int((y - margin) / cell))
    return ON if (ROWS[row] >> col) & 1 else OFF


def chunk(kind, data):
    return (
        struct.pack(">I", len(data))
        + kind
        + data
        + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    )


def make_png(size):
    raw = bytearray()
    for y in range(size):
        raw.append(0)
        for x in range(size):
            raw.extend(pixel(x, y, size))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def main():
    if len(sys.argv) < 4:
        print("usage: gen_icons.py <output_dir> <prefix> <size> [<size>...]", file=sys.stderr)
        return 2
    out_dir = pathlib.Path(sys.argv[1])
    prefix = sys.argv[2]
    out_dir.mkdir(parents=True, exist_ok=True)
    for text in sys.argv[3:]:
        size = int(text)
        path = out_dir / f"{prefix}{size}.png"
        path.write_bytes(make_png(size))
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
