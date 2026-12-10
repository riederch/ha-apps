#!/usr/bin/env python3
"""Check repository-owned HA presentation assets without external dependencies."""

import hashlib
from pathlib import Path
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
SIGNATURE = b"\x89PNG\r\n\x1a\n"
APPS = ("gitea", "gitea_mcp", "gitea_runner", "vaultwarden", "cloudflared_auth")
BRAND = "custom_components/local_ems/brand"
EXPECTED = {
    **{f"{app}/icon.png": (128, 128) for app in APPS},
    **{f"{app}/logo.png": (250, 100) for app in APPS},
    f"{BRAND}/icon.png": (256, 256),
    f"{BRAND}/icon@2x.png": (512, 512),
    f"{BRAND}/logo.png": (512, 192),
}


def verify_png(data, expected):
    """Require a complete, decodable RGBA8 PNG with the expected dimensions."""
    if not data.startswith(SIGNATURE):
        raise ValueError("invalid PNG signature")
    offset = len(SIGNATURE)
    chunks = []
    idat = []
    saw_end = False
    while offset < len(data):
        if len(data) - offset < 12:
            raise ValueError("truncated chunk header")
        size = struct.unpack_from(">I", data, offset)[0]
        kind = data[offset + 4:offset + 8]
        end = offset + size + 8
        if end + 4 > len(data):
            raise ValueError(f"truncated {kind!r} chunk")
        payload = data[offset + 8:end]
        crc = struct.unpack_from(">I", data, end)[0]
        if zlib.crc32(kind + payload) & 0xFFFFFFFF != crc:
            raise ValueError(f"invalid CRC for {kind!r}")
        if not chunks and kind != b"IHDR":
            raise ValueError("IHDR must be the first chunk")
        if kind == b"IHDR":
            if chunks or size != 13:
                raise ValueError("invalid IHDR")
            width, height, depth, colour, compression, filtering, interlace = (
                struct.unpack(">IIBBBBB", payload)
            )
            if (width, height) != expected:
                raise ValueError(
                    f"dimensions {width}x{height}, expected {expected[0]}x{expected[1]}"
                )
            if (depth, colour, compression, filtering, interlace) != (8, 6, 0, 0, 0):
                raise ValueError("expected non-interlaced RGBA8 PNG")
        elif kind == b"IDAT":
            if idat and chunks[-1] != b"IDAT":
                raise ValueError("non-consecutive IDAT chunks")
            idat.append(payload)
        elif kind == b"IEND":
            if size or not idat or end + 4 != len(data):
                raise ValueError("invalid IEND or trailing bytes")
            saw_end = True
        elif not (kind[0] & 32):
            if kind != b"PLTE" or idat:
                raise ValueError(f"unexpected critical chunk {kind!r}")
        chunks.append(kind)
        offset = end + 4
        if saw_end:
            break
    if not saw_end:
        raise ValueError("missing IEND")
    stride = expected[0] * 4 + 1
    length = stride * expected[1]
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(b"".join(idat), length + 1)
    except zlib.error as exc:
        raise ValueError("invalid compressed pixel data") from exc
    if (
        len(raw) != length
        or not decoder.eof
        or decoder.unused_data
        or decoder.unconsumed_tail
    ):
        raise ValueError("incomplete or excess decompressed pixel data")
    if any(raw[i] > 4 for i in range(0, length, stride)):
        raise ValueError("invalid PNG scanline filter")
    return expected


def main():
    errors = []
    seen = {}
    for path, dimensions in EXPECTED.items():
        try:
            data = (ROOT / path).read_bytes()
            verify_png(data, dimensions)
            digest = hashlib.sha256(data).hexdigest()
            if digest in seen:
                raise ValueError(f"identical to {seen[digest]}")
            seen[digest] = path
            print(f"{path}: {dimensions[0]}x{dimensions[1]}, {len(data)} bytes, OK")
        except (OSError, ValueError, struct.error) as exc:
            errors.append(f"{path}: {exc}")
    for app in APPS:
        try:
            intro = (ROOT / app / "README.md").read_text(encoding="utf-8")
            if not intro.startswith("# ") or len(intro.strip()) < 80:
                raise ValueError("missing meaningful Store introduction")
        except (OSError, ValueError) as exc:
            errors.append(f"{app}/README.md: {exc}")
    if errors:
        print("Branding validation FAILED:", file=sys.stderr)
        for error in errors:
            print(f" - {error}", file=sys.stderr)
        return 1
    print(f"Branding validation OK: {len(EXPECTED)} PNGs, {len(APPS)} app introductions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
